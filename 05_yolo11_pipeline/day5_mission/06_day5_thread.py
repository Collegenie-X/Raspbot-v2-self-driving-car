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

# 미션 기억값 — 05 와 같음 (자세한 설명은 05_day5_basic.py 참고)
M = {"stop_until": 0.0, "wait_green": False, "car_ignore": 0.0,
     "xx_ignore": 0.0, "parking": False, "parked": False}

# =====================================================================
# ★ 0. 쓰레드끼리 같이 쓰는 것들
#
#   Event : 깃발 하나. set() 으로 올리고, is_set() 으로 확인, wait() 로 올라올 때까지 기다림
#   Lock  : 자물쇠. `with lock:` 블록 안에는 한 번에 한 쓰레드만 들어갈 수 있음
#           → 카메라 쓰레드가 frame 을 바꾸는 도중에 메인이 반쯤 바뀐 frame 을 읽는 일을 막음
# =====================================================================
stop_event = threading.Event()     # 전체 종료 신호 (모든 쓰레드가 while 조건에서 확인)
beep_event = threading.Event()     # 삐익 요청 신호 (메인이 올리고, 부저 쓰레드가 내림)
lock = threading.Lock()            # shared 를 읽고 쓸 때 꼭 잠그기
shared = {"frame": None, "found": {}, "boxes": []}   # 최신 카메라 프레임 · 최신 YOLO 결과


# =====================================================================
# ★ 1. 부저 — 직접 울리지 않고 깃발(beep_event)만 올린다 → 바로 리턴
#   05 의 beep() 은 0.3초 동안 멈추지만, 이건 즉시 끝남
#   mission() 은 05 와 똑같이 beep() 을 부르지만, 안에서 하는 일이 달라진 것
# =====================================================================
def beep():
    beep_event.set()


# =====================================================================
# ★ 2. 쓰레드 함수들
#   모두 `while not stop_event.is_set():` 모양 → 종료 신호가 오면 루프를 빠져나와 끝남
# =====================================================================
def camera_worker(cap):
    """카메라 쓰레드: 쉬지 않고 읽어서 shared["frame"] 을 최신 것으로 덮어씀

    메인 루프는 언제 꺼내 가든 "가장 최근" 프레임을 받게 됨 (오래된 프레임이 쌓이지 않음)
    연속 실패가 MAX_READ_FAIL 번이면 stop_event 를 올려 프로그램 전체를 끝냄
    """
    fail = 0
    while not stop_event.is_set():
        ok, frame = cap.read()
        if not ok or frame is None:
            fail += 1
            if fail >= C.MAX_READ_FAIL:
                print(f"[ERROR] 카메라 프레임 {fail}번 연속 실패 → 종료")
                stop_event.set()
            time.sleep(0.05)
            continue
        fail = 0
        with lock:
            shared["frame"] = frame


def yolo_worker(det):
    """YOLO 쓰레드: 최신 프레임을 복사해 와서 추론 → shared["found"] 갱신

    copy() 하는 이유: 추론하는 동안 카메라 쓰레드가 frame 을 바꿔도 영향이 없게
    lock 은 "꺼낼 때"와 "넣을 때"만 잠깐 잡음. 추론(오래 걸림) 중에는 잡지 않음
    → 잡고 있으면 그동안 메인 · 카메라 쓰레드가 줄 서서 기다리게 되어 쓰레드를 쓴 의미가 없어짐
    """
    while not stop_event.is_set():
        with lock:
            frame = None if shared["frame"] is None else shared["frame"].copy()
        if frame is None:                       # 아직 첫 프레임이 안 옴
            time.sleep(0.01)
            continue
        try:
            found, boxes = D.detect(det, frame)
        except Exception as e:                  # 추론 1번 실패는 건너뛰고 계속
            print("[WARN] YOLO 추론 실패:", e)
            time.sleep(0.1)
            continue
        with lock:
            shared["found"], shared["boxes"] = found, boxes


def beep_worker():
    """부저 쓰레드: beep_event 가 올라오면 삐익

    wait(timeout=0.1) : 깃발이 올라올 때까지 최대 0.1초 기다림
                        (timeout 이 없으면 종료할 때 영원히 기다릴 수 있어서, 0.1초마다 stop_event 확인)
    clear()           : 깃발을 내려야 다음 요청을 또 받을 수 있음
    try ~ finally     : 자는 도중 무슨 일이 생겨도 부저는 반드시 끔 (계속 울리는 사고 방지)
    """
    while not stop_event.is_set():
        if beep_event.wait(timeout=0.1):
            beep_event.clear()
            try:
                D.bot.Ctrl_BEEP_Switch(1)
                time.sleep(C.BEEP_S)
            finally:
                D.bot.Ctrl_BEEP_Switch(0)       # 무슨 일이 있어도 부저는 끈다


# =====================================================================
# 3. 미션 판단 / 모터 — 05 와 한 글자도 같음
#    (판단 순서와 각 줄의 의미는 05_day5_basic.py 의 주석 참고)
#    출력: "GO" 차선 주행 / "STOP" 정지 / "PARK" OO 쪽으로 접근
# =====================================================================
def mission(found, now):
    if M["parked"]:                                   # 주차 완료 → 계속 정지
        return "STOP"
    if now < M["stop_until"]:                         # 3초 정지 중
        return "STOP"
    if M["wait_green"]:                               # 빨간불 후 초록불 대기
        if "green" in found:
            beep()                                    # 초록불: 삐익 + 출발
            M["wait_green"] = False
            return "GO"
        return "STOP"
    if "red" in found:                                # 빨간불: 삐익 + 3초 정지 + 초록불 대기
        beep()
        M["stop_until"] = now + C.RED_STOP_S
        M["wait_green"] = True
        return "STOP"
    if ("car" in found and found["car"][0] > C.CAR_MIN_AREA
            and now >= M["car_ignore"]):              # 가까운 차: 삐익 + 3초 정지 → 출발
        beep()
        M["stop_until"] = now + C.CAR_STOP_S
        M["car_ignore"] = M["stop_until"] + C.CAR_IGNORE_S
        return "STOP"
    if "oo" in found:                                 # OO: 접근 → 가까우면 주차 완료
        if not M["parking"]:
            beep()
            M["parking"] = True
        if found["oo"][0] >= C.PARK_DONE_AREA:
            beep()
            M["parked"] = True
            return "STOP"
        return "PARK"
    if "xx" in found and now >= M["xx_ignore"]:       # XX: 삐익만, 계속 주행
        beep()
        M["xx_ignore"] = now + C.XX_IGNORE_S
    return "GO"


def act(action, direction, found):
    """GO = 차선 방향대로 / PARK = OO 중심 쪽으로 / 그 외 = 정지"""
    if action == "GO":
        D.drive_lane(direction)
    elif action == "PARK" and "oo" in found:
        bias = found["oo"][1] * C.PARK_GAIN           # OO 가 오른쪽(+) → 오른쪽으로
        D.car_run(C.SPEED_UP + bias, C.SPEED_UP - bias)
    else:
        D.car_stop()


# =====================================================================
# 4. 메인 루프 — 트랙바 · 차선 · 미션 · 모터 · 화면만 담당
#    카메라 읽기와 YOLO 는 쓰레드가 하므로, 여기서는 "최신 값을 꺼내 쓰기"만 함
# =====================================================================
def main():
    # ---------- 준비: 하나라도 실패하면 이유를 출력하고 종료 ----------
    det = D.load_detector()               # YOLO 모델
    cap = D.open_camera()                 # 카메라
    D.init_servo()                        # 카메라 각도
    D.open_settings()                     # 트랙바 창 (처음 위치 = config.py 값)

    # ★ 쓰레드 만들고 시작
    #   target = 쓰레드가 실행할 함수, args = 그 함수에 넘길 값 (값이 하나여도 끝에 쉼표!)
    #   daemon=True : 메인이 비정상으로 끝나도 쓰레드가 남아서 프로그램이 안 꺼지는 일을 막음
    threads = [
        threading.Thread(target=camera_worker, args=(cap,), daemon=True),
        threading.Thread(target=yolo_worker, args=(det,), daemon=True),
        threading.Thread(target=beep_worker, daemon=True),
    ]
    for t in threads:
        t.start()

    t_prev = time.time()
    motor_on = False                      # 처음엔 정지 상태 → SPACE 를 눌러야 출발
    led_on = C.LED_ON_START               # LED 바 켜짐 여부 (L 키로 바꿈)
    print("[READY] SPACE = 출발/정지, L = LED, ESC = 종료")
    # try ~ finally : 어떻게 끝나든 finally 에서 쓰레드 정지 → 모터 정지가 꼭 실행됨
    try:
        # 카메라 쓰레드가 stop_event 를 올려도(카메라 고장) 이 루프가 끝남
        while not stop_event.is_set():
            # ★ 최신 값 꺼내기: 잠깐만 잠그고 복사해 온 뒤 바로 풂
            #   복사본을 쓰므로, 이 아래에서 처리하는 동안 쓰레드가 값을 바꿔도 상관없음
            with lock:
                frame = None if shared["frame"] is None else shared["frame"].copy()
                found, boxes = dict(shared["found"]), list(shared["boxes"])
            if frame is None:                              # 카메라 쓰레드가 아직 첫 프레임 전
                time.sleep(0.01)
                continue

            D.apply_settings()                             # 트랙바 → C 반영 (창은 메인에서만!)
            direction, views, sums = D.process_lane(frame) # 차선 판단 (YOLO 를 기다리지 않음)
            # 출발(SPACE) 전/정지 중에는 미션도 멈춤 → "PAUSE" (05 와 같음)
            if motor_on:
                action = mission(found, time.time())       # 미션 판단 (beep 은 깃발만 올림)
                act(action, direction, found)
            else:
                action = "PAUSE"
                D.car_stop()
            D.set_led(action, led_on)                      # LED 바 색 (바뀔 때만 전송)

            # 화면 (FPS = 메인 루프 속도. YOLO 속도와는 다름)
            now = time.time()
            fps, t_prev = 1.0 / max(now - t_prev, 1e-3), now
            cv2.imshow("Day5 thread", D.dashboard(frame, views, boxes, direction, sums,
                                                  action, motor_on, fps, led_on))
            key = cv2.waitKey(1) & 0xFF
            if key == 27:                                  # ESC
                stop_event.set()                           # ★ 모든 쓰레드에 종료 알림 → 이 루프도 끝남
            if key == ord(" "):                            # SPACE: 출발 ↔ 정지
                motor_on = not motor_on
                print("[GO] 출발" if motor_on else "[PAUSE] 정지")
            if key in (ord("l"), ord("L")):                # L: LED 바 ON ↔ OFF
                led_on = not led_on
                print(f"[LED] {'ON' if led_on else 'OFF'}")
    except KeyboardInterrupt:                              # 터미널에서 Ctrl+C
        print("\n[STOP] Ctrl+C")
    except Exception as e:                                 # 예상 못 한 오류: 내용을 보여주고 다시 던짐
        print("[ERROR]", type(e).__name__, e)              # (finally 는 먼저 실행됨)
        raise
    finally:
        # ★ 정리 순서가 중요
        #   ① 쓰레드부터 멈춤 : 안 그러면 카메라를 닫은 뒤에도 카메라 쓰레드가 읽으려 해서 오류
        #   ② join(1초)       : 각 쓰레드가 끝날 때까지 최대 1초씩 기다림
        #   ③ 그다음 모터 · 부저 · 카메라 · 창 정리
        stop_event.set()
        for t in threads:
            t.join(timeout=1.0)
        D.shutdown(cap)


if __name__ == "__main__":
    main()
