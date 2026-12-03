#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[5차시 ②] 자율주행 + YOLO11 미션 — 쓰레드 · 이벤트판 (Raspbot V2 전용)

  ■ 05 와 같은 것
    미션 판단(mission) · 모터(act) · 차선 · 화면 · 트랙바 → 05_day5_basic.py 와 똑같습니다.

  ■ 05 와 다른 것 (★ 표시) — "느린 일을 따로 떼어 내서 동시에 돌린다"
    ① 카메라 쓰레드 : 계속 읽어서 최신 프레임만 덮어씀    → 메인은 cap.read() 를 기다리지 않음
    ② YOLO 쓰레드   : 따로 추론해서 결과만 덮어씀         → 추론 중에도 차선 주행이 끊기지 않음
    ③ 부저 쓰레드   : beep_event.set() 하면 대신 울려 줌  → 삐익 하는 동안에도 메인은 계속 돎
    + stop_event    : 종료 신호. ESC 한 번에 모든 쓰레드가 함께 끝남
    + lock          : 여러 쓰레드가 같은 변수(shared)를 동시에 만지지 않게 하는 자물쇠

  ■ 구조
      [카메라 쓰레드] ──frame──▶ ┌────────┐ ◀──found── [YOLO 쓰레드]
                                │ shared │
      [메인 루프] ◀──최신 값────  └────────┘
        트랙바 → 차선 → 미션 → 모터 → 화면
           │ beep_event.set()
           ▼
      [부저 쓰레드] 삐익 (0.3초 자는 건 이 쓰레드뿐)

  ■ 쓰레드를 쓸 때 주의할 점
    - YOLO 결과는 "조금 전 프레임" 의 결과일 수 있음 (메인보다 느리게 갱신됨)
    - 화면의 FPS 는 메인 루프 속도이고, YOLO 가 1초에 몇 번 도는지와는 다름
    - OpenCV 창(imshow, 트랙바)은 메인 쓰레드에서만 다뤄야 함

  실행:  python3 06_day5_thread.py
  키  :  SPACE 출발/정지 (처음엔 정지 상태), L LED 바 ON/OFF, ESC 종료, Ctrl+C 도 안전하게 종료
"""
import threading
import time

import cv2

import config as C
import day5_drive as D

M = {"stop_until": 0.0, "wait_green": False, "car_ignore": 0.0,
     "xx_ignore": 0.0, "parking": False, "parked": False}

# ★ 쓰레드 공유 자원
stop_event = threading.Event()     # 전체 종료 신호
beep_event = threading.Event()     # 삐익 요청 신호
lock = threading.Lock()            # shared 보호
shared = {"frame": None, "found": {}, "boxes": []}


def beep():
    """★ 직접 울리지 않고 beep_event 깃발만 올린 뒤 바로 리턴한다.
    실제 삐익은 beep_worker 쓰레드가 대신 울린다."""
    beep_event.set()


def camera_worker(cap):
    """★ 카메라 쓰레드: 계속 읽어서 shared["frame"] 을 최신 것으로 덮어쓴다.
    연속으로 MAX_READ_FAIL 번 실패하면 stop_event 로 전체를 종료한다."""
    fail = 0
    while not stop_event.is_set():
        ok, frame = cap.read()
        if not ok or frame is None:
            fail += 1
            if fail >= C.MAX_READ_FAIL:
                print(f"[ERROR] Camera read failed {fail} times in a row -> quit")
                stop_event.set()
            time.sleep(0.05)
            continue
        fail = 0
        with lock:
            shared["frame"] = frame


def yolo_worker(det):
    """★ YOLO 쓰레드: 최신 프레임을 복사해 추론하고 shared["found"] 를 갱신한다.
    추론하는 동안은 lock 을 잡지 않아 메인 · 카메라 쓰레드를 막지 않는다."""
    while not stop_event.is_set():
        with lock:
            frame = None if shared["frame"] is None else shared["frame"].copy()
        if frame is None:
            time.sleep(0.01)
            continue
        try:
            found, boxes = D.detect(det, frame)
        except Exception as e:
            print("[WARN] YOLO inference failed:", e)
            time.sleep(0.1)
            continue
        with lock:
            shared["found"], shared["boxes"] = found, boxes


def beep_worker():
    """★ 부저 쓰레드: beep_event 가 올라오면 삐익 (sleep 하는 건 이 쓰레드뿐).
    도중에 오류가 나도 finally 에서 부저는 반드시 끈다."""
    while not stop_event.is_set():
        if beep_event.wait(timeout=0.1):
            beep_event.clear()
            try:
                D.bot.Ctrl_BEEP_Switch(1)
                time.sleep(C.BEEP_S)
            finally:
                D.bot.Ctrl_BEEP_Switch(0)


def mission(found, now):
    """05 와 같음: YOLO 결과로 "GO" / "STOP" / "PARK" 를 판단한다.
    위에 있는 if 일수록 우선순위가 높다."""
    if M["parked"]:
        return "STOP"
    if now < M["stop_until"]:
        return "STOP"
    if M["wait_green"]:
        if "green" in found:
            beep()
            M["wait_green"] = False
            return "GO"
        return "STOP"
    if "red" in found:
        beep()
        M["stop_until"] = now + C.RED_STOP_S
        M["wait_green"] = True
        return "STOP"
    if ("car" in found and found["car"][0] > C.CAR_MIN_AREA
            and now >= M["car_ignore"]):
        beep()
        M["stop_until"] = now + C.CAR_STOP_S
        M["car_ignore"] = M["stop_until"] + C.CAR_IGNORE_S
        return "STOP"
    if "oo" in found:
        if not M["parking"]:
            beep()
            M["parking"] = True
        if found["oo"][0] >= C.PARK_DONE_AREA:
            beep()
            M["parked"] = True
            return "STOP"
        return "PARK"
    if "xx" in found and now >= M["xx_ignore"]:
        beep()
        M["xx_ignore"] = now + C.XX_IGNORE_S
    return "GO"


def act(action, direction, found):
    """05 와 같음: 판단 결과대로 모터를 움직인다.
    GO = 차선 주행, PARK = OO 쪽으로 접근, 그 외 = 정지."""
    if action == "GO":
        D.drive_lane(direction)
    elif action == "PARK" and "oo" in found:
        bias = found["oo"][1] * C.PARK_GAIN
        D.car_run(C.SPEED_UP + bias, C.SPEED_UP - bias)
    else:
        D.car_stop()


def main():
    """★ 쓰레드 3개를 시작하고, 메인은 트랙바 · 차선 · 미션 · 모터 · 화면만 담당한다.
    종료할 때는 쓰레드를 먼저 멈춘 뒤 shutdown 으로 정리한다."""
    det = D.load_detector()
    cap = D.open_camera()
    D.init_servo()
    D.open_window("Day5 thread")               # 대시보드 창을 원래 크기로 미리 만들기
    D.open_settings()

    # ★ 쓰레드 시작 (daemon: 메인이 끝나면 같이 끝남)
    threads = [
        threading.Thread(target=camera_worker, args=(cap,), daemon=True),
        threading.Thread(target=yolo_worker, args=(det,), daemon=True),
        threading.Thread(target=beep_worker, daemon=True),
    ]
    for t in threads:
        t.start()

    t_prev = time.time()
    motor_on = False                      # 정지 상태로 시작
    led_on = C.LED_ON_START
    print("[READY] SPACE = go/stop, L = LED, ESC = quit")

    try:
        while not stop_event.is_set():
            with lock:                                     # ★ 최신 값 복사해 오기
                frame = None if shared["frame"] is None else shared["frame"].copy()
                found, boxes = dict(shared["found"]), list(shared["boxes"])
            if frame is None:
                time.sleep(0.01)
                continue

            D.apply_settings()                             # 트랙바는 메인에서만
            direction, views, sums = D.process_lane(frame)
            if motor_on:
                action = mission(found, time.time())
                act(action, direction, found)
            else:
                action = "PAUSE"
                D.car_stop()
            D.set_led(action, led_on)

            now = time.time()
            fps, t_prev = 1.0 / max(now - t_prev, 1e-3), now   # 메인 루프 FPS (YOLO 속도 아님)
            cv2.imshow("Day5 thread", D.dashboard(frame, views, boxes, direction, sums,
                                                  action, motor_on, fps, led_on))
            key = cv2.waitKey(1) & 0xFF
            if key == 27:                                  # ESC
                stop_event.set()                           # ★ 모든 쓰레드 종료
            if key == ord(" "):                            # SPACE
                motor_on = not motor_on
                print("[GO] Start" if motor_on else "[PAUSE] Stop")
            if key in (ord("l"), ord("L")):                # L
                led_on = not led_on
                print(f"[LED] {'ON' if led_on else 'OFF'}")
    except KeyboardInterrupt:
        print("\n[STOP] Ctrl+C")
    except Exception as e:
        print("[ERROR]", type(e).__name__, e)
        raise
    finally:
        stop_event.set()                                   # ★ 쓰레드 먼저 멈추고
        for t in threads:
            t.join(timeout=1.0)
        D.shutdown(cap)                                    # 그다음 정리


if __name__ == "__main__":
    main()
