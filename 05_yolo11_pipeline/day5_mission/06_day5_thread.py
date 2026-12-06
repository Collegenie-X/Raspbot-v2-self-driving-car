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

  ■ 전체 동작 순서 (함수 호출)
    main()
     ├─ [준비] D.load_detector → D.open_camera → D.init_servo → D.open_window → D.open_settings
     ├─ [쓰레드 시작] ★ 아래 3개가 main 과 "동시에" 돈다 (while not stop_event.is_set())
     │    camera_worker(cap) : D.apply_camera(트랙바 영상 값) → cap.read() → (lock) shared["frame"] 덮어쓰기
     │    yolo_worker(det)   : (lock) frame 복사 → D.detect() → (lock) shared["found"], ["boxes"] 덮어쓰기
     │    beep_worker()      : beep_event.wait() → 부저 ON → sleep → OFF → clear()
     │
     ├─ [메인 반복] while not stop_event.is_set():   (try 안)
     │    ① (lock) shared 에서 frame · found · boxes 복사   ← cap.read / YOLO 를 기다리지 않음
     │    ② D.apply_settings()              트랙바 → C (카메라 영상 값은 camera_worker 가 적용)
     │    ③ D.process_lane(frame)           → direction, views, sums
     │    ④ motor_on 이면 mission() → act()   (mission 안의 beep() 은 beep_event.set() 만)
     │       아니면 PAUSE, D.car_stop()
     │    ⑤ D.set_led → D.dashboard → cv2.imshow → cv2.waitKey
     │    ⑥ 키 확인                          ESC = stop_event.set() / SPACE / L
     │
     └─ [종료] finally: stop_event.set() → 쓰레드 join(1초씩) → D.shutdown(cap)
               (쓰레드를 먼저 멈춰야 닫힌 카메라를 읽으려는 오류가 안 남)

  ■ SPACE 키가 미션보다 우선
    - 주행 중 STOP / PARK 상태에서 SPACE → 바로 GO, SPACE_OVERRIDE_S 초 동안 미션 무시
    - GO 상태에서 SPACE → PAUSE (정지),  PAUSE 에서 SPACE → GO (미션 처음부터)

  ■ 멈춤 방지 (예외 처리 · 상황 체크)
    - 오류 · 멈춤 체크는 safety.py (E.xxx) 가 담당: [ERROR #n] · [HANG] · [KEY] 출력 + logs/ 로그 파일
    - 하드웨어: 보드(I2C) 연결 실패 · 연속 오류 → 자동 재연결 (day5_drive.SafeBot), 카메라 → 다시 열기,
                모델 없음 → 차선만 주행
    - 파이썬 자체가 죽으면 → run_forever.py 로 실행하면 자동으로 다시 실행
    - 각 쓰레드는 한 바퀴에서 오류가 나도 출력만 하고 계속 돈다 (쓰레드가 조용히 죽지 않음)
    - 카메라가 계속 실패하면 종료하지 않고 camera_worker 가 카메라를 다시 연다
    - 메인: 프레임이 STALE_FRAME_S 초 넘게 안 오면 모터 정지 (오래된 화면으로 달리지 않게)
    - 메인: 오류가 나도 · 프레임이 없어도 매 바퀴 waitKey → SPACE / ESC 가 항상 동작
    - 초록불 대기 GREEN_TIMEOUT_S 타임아웃, SPACE 로 다시 출발하면 미션 기억값 초기화

  ■ 쓰레드를 쓸 때 주의할 점
    - YOLO 결과는 "조금 전 프레임" 의 결과일 수 있음 (메인보다 느리게 갱신됨)
    - 화면의 FPS 는 메인 루프 속도이고, YOLO 가 1초에 몇 번 도는지와는 다름
    - OpenCV 창(imshow, 트랙바)은 메인 쓰레드에서만 다뤄야 함

  실행:  python3 06_day5_thread.py
  키  :  SPACE 출발/정지 (처음엔 정지 상태), L LED 바 ON/OFF, ESC 종료, Ctrl+C 도 안전하게 종료
"""
import os
import threading
import time

import cv2

import config as C
import day5_drive as D
import safety as E                      # 오류 · 멈춤 체크 · 로그 · 키 입력 (safety.py)

M = {}


def reset_mission():
    """미션 기억값을 처음 상태로 (시작할 때 · SPACE 로 다시 출발할 때)."""
    M.update({"stop_until": 0.0, "wait_green": False, "green_since": 0.0, "car_ignore": 0.0,
              "xx_ignore": 0.0, "parking": False, "parked": False,
              "override_until": 0.0})


reset_mission()

# ★ 쓰레드 공유 자원
stop_event = threading.Event()     # 전체 종료 신호
beep_event = threading.Event()     # 삐익 요청 신호
lock = threading.Lock()            # shared 보호
shared = {"frame": None, "frame_t": 0.0, "found": {}, "boxes": [], "cap": None}


def beep():
    """★ 직접 울리지 않고 beep_event 깃발만 올린 뒤 바로 리턴한다.
    흐름: mission 이 부르면 → beep_worker 쓰레드가 깃발을 보고 대신 삐익 한다 (메인은 안 멈춤).
    사용: beep_event.set
    """
    beep_event.set()


def camera_worker(cap):
    """★ 카메라 쓰레드: 계속 읽어서 shared["frame"] 을 최신 프레임으로 덮어쓴다.
    흐름: main 이 시작 → 메인 · YOLO 쓰레드가 이 프레임을 복사해 간다. 연속 실패하면 카메라를 다시 연다 (종료 X).
    사용: D.apply_camera, cap.read, D.reopen_camera, lock, stop_event
    """
    fail = 0
    while not stop_event.is_set():
        try:
            E.step("camera set")
            D.apply_camera(cap)                # 카메라는 이 쓰레드만 만짐
            E.step("camera read")
            ok, frame = cap.read()
            if not ok or not D.frame_ok(frame):
                fail += 1
                if fail >= C.MAX_READ_FAIL:
                    cap = D.reopen_camera(cap)
                    with lock:
                        shared["cap"] = cap    # 종료 때 새 카메라를 닫도록
                    fail = 0
                time.sleep(0.05)
                continue
            fail = 0
            with lock:
                shared["frame"] = frame
                shared["frame_t"] = time.time()
        except Exception as e:
            E.report("camera thread", e)
            time.sleep(0.1)


def yolo_worker(det):
    """★ YOLO 쓰레드: 최신 프레임을 복사해 추론하고 shared["found"] · ["boxes"] 를 갱신한다.
    흐름: main 이 시작 → 메인 루프가 결과를 꺼내 mission 에 넘긴다. 추론 중엔 lock 을 잡지 않는다.
    사용: D.detect, lock, stop_event
    """
    while not stop_event.is_set():
        if det is None:                    # 모델 없음 → 차선만 주행, 이 쓰레드는 쉰다
            time.sleep(0.5)
            continue
        with lock:
            frame = None if shared["frame"] is None else shared["frame"].copy()
        if frame is None:
            time.sleep(0.01)
            continue
        E.step("YOLO")
        try:
            found, boxes = D.detect(det, frame)
        except Exception as e:
            E.report("YOLO thread", e)
            with lock:
                shared["found"], shared["boxes"] = {}, []
            time.sleep(0.1)
            continue
        with lock:
            shared["found"], shared["boxes"] = found, boxes


def beep_worker():
    """★ 부저 쓰레드: beep_event 가 올라오면 BEEP_S 초 삐익 한다.
    흐름: beep() 이 깃발을 올림 → 여기서 받아서 울림 → 깃발을 내림. 오류가 나도 부저는 꼭 끈다.
    사용: beep_event.wait · clear, D.bot.Ctrl_BEEP_Switch, time.sleep
    """
    while not stop_event.is_set():
        try:
            E.step("beep wait")
            if beep_event.wait(timeout=0.1):
                beep_event.clear()
                E.step("beep")
                try:
                    D.bot.Ctrl_BEEP_Switch(1)
                    time.sleep(C.BEEP_S)
                finally:
                    D.bot.Ctrl_BEEP_Switch(0)
        except Exception as e:
            E.report("beep thread", e)
            time.sleep(0.1)


def mission(found, now):
    """05 와 같음: YOLO 결과(found)와 지금 시각으로 "GO" / "STOP" / "PARK" 를 정한다.
    흐름: 메인 루프에서 SPACE 로 출발한 동안만 부른다. 결과는 쓰레드가 갱신한 최신 found 를 쓴다.
    사용: beep(이벤트판), M(미션 기억값), config(C) 의 시간 · 면적 기준
    """
    if now < M["override_until"]:                     # ★ SPACE 강제 출발 중 → 미션 무시, 차선 주행
        return "GO"
    if M["parked"]:
        return "STOP"
    if now < M["stop_until"]:
        return "STOP"
    if M["wait_green"]:
        if "green" in found:
            beep()
            M["wait_green"] = False
            return "GO"
        if now - M["green_since"] > C.GREEN_TIMEOUT_S:
            E.log("[MISSION] green timeout -> go")
            M["wait_green"] = False
            return "GO"
        return "STOP"
    if "red" in found:
        beep()
        M["stop_until"] = now + C.RED_STOP_S
        M["wait_green"] = True
        M["green_since"] = M["stop_until"]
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


def why(now):
    """지금 왜 STOP / PARK 인지 설명 글자 (상태바에 표시)."""
    if now < M["override_until"]:
        return f"SPACE override: missions ignored {M['override_until'] - now:.1f}s"
    if M["parked"]:
        return "PARKED - press SPACE twice to drive again"
    if now < M["stop_until"]:
        return f"MISSION STOP {M['stop_until'] - now:.1f}s left" + (" -> then wait green" if M["wait_green"] else "")
    if M["wait_green"]:
        return f"WAIT GREEN (go anyway in {M['green_since'] + C.GREEN_TIMEOUT_S - now:.0f}s)"
    if M["parking"]:
        return "PARKING: approaching OO"
    return ""


def act(action, direction, found):
    """05 와 같음: mission 결과대로 모터를 움직인다.
    흐름: GO = 차선 방향대로 주행, PARK = OO 중심 쪽으로 접근, 그 외 = 정지.
    사용: D.drive_lane, D.car_run, D.car_stop
    """
    if direction not in ("LEFT", "RIGHT", "UP"):
        D.car_stop()
    elif action == "GO":
        D.drive_lane(direction)
    elif action == "PARK" and "oo" in found:
        bias = max(-1.0, min(1.0, float(found["oo"][1]))) * C.PARK_GAIN
        D.car_run(C.SPEED_UP + bias, C.SPEED_UP - bias)
    else:
        D.car_stop()


def handle_key(key, S):
    """키 하나를 처리한다. 오류가 난 바퀴 · 프레임이 없는 바퀴에서도 반드시 부른다."""
    if key == 27:                                  # ESC
        stop_event.set()                           # ★ 모든 쓰레드 종료
    elif key == ord(" "):                          # SPACE
        if S["motor_on"] and S.get("action") in ("STOP", "PARK"):
            # ★ SPACE 가 미션보다 우선: STOP 이어도 바로 GO (출발 상태 유지)
            reset_mission()
            M["override_until"] = time.time() + C.SPACE_OVERRIDE_S
            E.log(f"[GO] SPACE override: {S['action']} -> GO (missions ignored {C.SPACE_OVERRIDE_S:.0f}s)")
            S["action"] = "GO"
            return
        S["motor_on"] = not S["motor_on"]
        if S["motor_on"]:
            reset_mission()
        else:
            D.safe_stop()
        E.log("[GO] Start" if S["motor_on"] else "[PAUSE] Stop")
    elif key in (ord("l"), ord("L")):              # L
        S["led_on"] = not S["led_on"]
        E.log(f"[LED] {'ON' if S['led_on'] else 'OFF'}")


def main():
    """★ 쓰레드 3개(카메라 · YOLO · 부저)를 시작하고, 메인은 [최신 값 복사 → 트랙바 → 차선 → 미션 → 모터 → LED → 화면] 만 반복.
    한 바퀴에서 오류가 나도 모터만 세우고 계속, 키는 매 바퀴 확인. ESC 면 stop_event → join → shutdown.
    사용: threading.Thread, lock, stop_event, D.apply_settings · process_lane · report, mission, act, handle_key
    """
    win = os.path.basename(__file__)          # 창 이름 = 파일 이름
    det = D.load_detector()
    cap = D.open_camera()
    shared["cap"] = cap
    D.init_servo()
    D.open_window(win)                    # 대시보드 창을 원래 크기로 미리 만들기
    D.open_settings()

    threads = [
        threading.Thread(target=camera_worker, args=(cap,), daemon=True),
        threading.Thread(target=yolo_worker, args=(det,), daemon=True),
        threading.Thread(target=beep_worker, daemon=True),
    ]
    for t in threads:
        t.start()
    E.start_watchdog()

    S = {"motor_on": False, "led_on": C.LED_ON_START}
    t_prev = time.time()
    E.log("[READY] SPACE = go/stop, L = LED, ESC = quit")
    E.log("[TIP] If keys do not work, click the dashboard window once, or press keys in this terminal")
    E.start_terminal_keys()

    try:
        while not stop_event.is_set():
            key = 255
            try:
                E.step("copy shared")
                with lock:                                 # ★ 최신 값 복사해 오기
                    frame = None if shared["frame"] is None else shared["frame"].copy()
                    frame_t = shared["frame_t"]
                    found, boxes = dict(shared["found"]), list(shared["boxes"])
                if frame is None or time.time() - frame_t > C.STALE_FRAME_S:
                    D.safe_stop()                          # 프레임이 없거나 오래됨 → 정지
                    if frame is None:
                        E.message_screen(win, "No camera frame - waiting ...")
                        key = E.read_key(30)       # 화면이 없어도 키는 받는다
                        continue

                E.step("trackbar")
                D.apply_settings()                         # 트랙바는 메인에서만
                E.step("lane")
                direction, views, sums = D.process_lane(frame)
                stale = time.time() - frame_t > C.STALE_FRAME_S
                if S["motor_on"] and not stale:
                    E.step("mission")
                    action = mission(found, time.time())
                    E.step("motor")
                    act(action, direction, found)
                else:
                    action = "PAUSE" if not S["motor_on"] else "STOP"
                    D.car_stop()
                E.step("LED")
                S["action"] = action                       # handle_key 가 STOP 인지 알 수 있게
                D.set_led(action, S["led_on"])

                now = time.time()
                fps, t_prev = 1.0 / max(now - t_prev, 1e-3), now   # 메인 루프 FPS (YOLO 속도 아님)
                E.step("dashboard")
                E.status["why"] = why(time.time()) if S["motor_on"] else "PAUSED - press SPACE to go"
                D.show(win, D.dashboard(frame, views, boxes, direction, sums,
                                         action, S["motor_on"], fps, S["led_on"]))
                E.step("waitKey")
                key = E.read_key(1)
            except Exception as e:                         # ★ 어떤 오류든: 정지 + 출력 + 계속
                E.report("main loop", e)
                D.safe_stop()
                try:
                    E.message_screen(win, E.last_msg["text"])
                except Exception:
                    pass
                try:
                    key = E.read_key(30)
                except Exception:
                    time.sleep(0.03)
            finally:
                handle_key(key, S)                         # ★ 항상 키 처리
            if not threads[0].is_alive() or not threads[1].is_alive():
                if not stop_event.is_set():
                    E.log("[WARN] worker thread stopped -> restarting")
                    if not threads[0].is_alive():
                        threads[0] = threading.Thread(target=camera_worker, args=(shared["cap"],), daemon=True)
                        threads[0].start()
                    if not threads[1].is_alive():
                        threads[1] = threading.Thread(target=yolo_worker, args=(det,), daemon=True)
                        threads[1].start()
    except KeyboardInterrupt:
        E.log("\n[STOP] Ctrl+C")
    finally:
        stop_event.set()                                   # ★ 쓰레드 먼저 멈추고
        for t in threads:
            t.join(timeout=1.0)
        D.shutdown(shared["cap"])                          # 그다음 정리 (다시 연 카메라일 수도 있음)


if __name__ == "__main__":
    main()
