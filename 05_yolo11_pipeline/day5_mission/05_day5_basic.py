#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[5차시 ①] 자율주행 + YOLO11 미션 — 기본판 (Raspbot V2 전용, while 루프 1개)

  ■ 미션
    1) 신호등 빨간색(red)  → 삐익 + 3초 정지 → 초록불 대기
    2) 신호등 초록색(green) → 삐익 + 출발
    3) 장애물 자동차(car)   → 삐익 + 3초 정지 → 출발
    4) 자율 주차 OO / XX    → OO: 삐익 + OO 쪽으로 접근 → 가까우면 정지(주차 완료)
                              XX: 삐익 한 번 + 계속 주행 (주차 금지)

  ■ 구조: while 루프 하나가 모든 일을 "차례대로" 한다
      ┌─▶ ① 카메라 한 장 읽기
      │   ② 차선 판단 (매 프레임)
      │   ③ YOLO 검출 (YOLO_EVERY 프레임마다 한 번)
      │   ④ 미션 판단 → GO / STOP / PARK
      │   ⑤ 모터 명령
      │   ⑥ 화면 + 키 입력
      └───┘

  ■ 전체 동작 순서 (함수 호출)
    main()
     ├─ [준비] D.load_detector(모델) → D.open_camera(카메라) → D.init_servo()
     │         → D.open_window(대시보드 창) → D.open_settings(트랙바 창)
     │
     ├─ [반복] while True:   (try 안)
     │    ① cap.read()                      실패 → D.car_stop, MAX_READ_FAIL 번이면 종료
     │    ② D.apply_settings(cap)           트랙바 값 → C 에 반영 + 카메라 밝기 · 명암 · 채도 · 감도
     │    ③ D.process_lane(frame)           → direction(LEFT/RIGHT/UP), views, sums
     │    ④ D.detect(det, frame)            YOLO_EVERY 프레임마다만 실행, 나머지는 이전 found 재사용
     │    ⑤ motor_on 이면
     │         action = mission(found, now) → "GO" / "STOP" / "PARK"  (필요하면 beep())
     │         act(action, direction, found) → D.drive_lane / D.car_run / D.car_stop
     │       아니면 action = "PAUSE", D.car_stop()
     │    ⑥ D.set_led(action, led_on)       색이 바뀔 때만 LED 전송
     │    ⑦ D.dashboard(...) → cv2.imshow → cv2.waitKey
     │    ⑧ 키 확인                          ESC 종료 / SPACE motor_on 토글 / L led_on 토글
     │
     └─ [종료] finally: D.shutdown(cap)     모터 → 부저 → LED → 카메라 → 창 순서로 정리

  ■ mission() 판단 순서 (위에서 먼저 걸리면 return)
    parked → STOP  /  stop_until 전 → STOP  /  wait_green → green 이면 beep · GO, 아니면 STOP
    red → beep · 3초 · wait_green  /  가까운 car → beep · 3초 · car_ignore
    oo → 첫 발견 beep · PARK, 충분히 크면 beep · parked  /  xx → beep 만  /  나머지 → GO

  ■ 이 방식의 한계 (06 쓰레드판에서 해결)
    - YOLO 가 돌아가는 동안(0.1~0.2초) 차선 판단도, 모터 명령도 멈춘다
    - beep() 이 time.sleep 이라 삐익 하는 0.3초 동안 루프 전체가 멈춘다
    - 카메라가 늦게 오면 cap.read() 에서 기다린다
    → 한 가지가 느리면 전부 느려진다. 실제로 주행하며 "멈칫"을 확인해 보세요.

  ■ 파일 역할
    차선 · 모터 · 화면 · 트랙바 → day5_drive.py (D.xxx)
    숫자(초기값)               → config.py (C.xxx), 실행 중에는 트랙바로 조절

  실행:  python3 05_day5_basic.py
  키  :  SPACE 출발/정지 (처음엔 정지 상태 = 화면만 보며 튜닝), L LED 바 ON/OFF,
         ESC 종료, Ctrl+C 도 안전하게 종료
"""
import time

import cv2

import config as C
import day5_drive as D

# 미션 기억값 (FSM 대신 "시각"과 "깃발"만 사용)
M = {
    "stop_until": 0.0,      # 이 시각까지 정지
    "wait_green": False,    # 초록불 대기 중
    "car_ignore": 0.0,      # 이 시각까지 car 무시
    "xx_ignore": 0.0,       # 이 시각까지 xx 무시
    "parking": False,       # 주차 접근 중
    "parked": False,        # 주차 완료
}


def beep():
    """부저를 BEEP_S 초 동안 울린다 (켜기 → sleep → 끄기).
    흐름: mission 이 미션을 발견했을 때 부른다. sleep 동안 루프 전체가 멈춘다 (06 에서 해결).
    사용: D.bot.Ctrl_BEEP_Switch, time.sleep
    """
    D.bot.Ctrl_BEEP_Switch(1)
    time.sleep(C.BEEP_S)
    D.bot.Ctrl_BEEP_Switch(0)


def mission(found, now):
    """YOLO 결과(found)와 지금 시각으로 "GO" / "STOP" / "PARK" 를 정한다.
    흐름: main 루프에서 SPACE 로 출발한 동안만 매 프레임 부른다. 정지 시간은 M["stop_until"] 에 기억한다.
    사용: beep, M(미션 기억값), config(C) 의 시간 · 면적 기준
    """
    if M["parked"]:                                   # 주차 완료 → 계속 정지
        return "STOP"

    if now < M["stop_until"]:                         # 3초 정지 중
        return "STOP"

    if M["wait_green"]:                               # 초록불 → 삐익 + 출발
        if "green" in found:
            beep()
            M["wait_green"] = False
            return "GO"
        return "STOP"

    if "red" in found:                                # 빨간불 → 삐익 + 3초 정지 + 초록불 대기
        beep()
        M["stop_until"] = now + C.RED_STOP_S
        M["wait_green"] = True
        return "STOP"

    if ("car" in found and found["car"][0] > C.CAR_MIN_AREA
            and now >= M["car_ignore"]):              # 가까운 차 → 삐익 + 3초 정지 → 출발
        beep()
        M["stop_until"] = now + C.CAR_STOP_S
        M["car_ignore"] = M["stop_until"] + C.CAR_IGNORE_S
        return "STOP"

    if "oo" in found:                                 # OO → 접근, 가까우면 주차 완료
        if not M["parking"]:
            beep()
            M["parking"] = True
        if found["oo"][0] >= C.PARK_DONE_AREA:
            beep()
            M["parked"] = True
            return "STOP"
        return "PARK"

    if "xx" in found and now >= M["xx_ignore"]:       # XX → 삐익만, 계속 주행
        beep()
        M["xx_ignore"] = now + C.XX_IGNORE_S

    return "GO"


def act(action, direction, found):
    """mission 결과대로 모터를 움직인다.
    흐름: GO = 차선 방향대로 주행, PARK = OO 중심 쪽으로 접근, 그 외 = 정지.
    사용: D.drive_lane, D.car_run, D.car_stop
    """
    if action == "GO":
        D.drive_lane(direction)
    elif action == "PARK" and "oo" in found:
        bias = found["oo"][1] * C.PARK_GAIN           # OO 가 오른쪽(+) → 오른쪽으로
        D.car_run(C.SPEED_UP + bias, C.SPEED_UP - bias)
    else:
        D.car_stop()


def main():
    """준비 후 while 루프 하나에서 [카메라 → 트랙바 → 차선 → YOLO(N프레임마다) → 미션 → 모터 → LED → 화면] 반복.
    SPACE 로 출발/정지 토글(정지 중엔 PAUSE), 어떻게 끝나든 finally 에서 shutdown 으로 정리한다.
    사용: D.load_detector · open_camera · open_window · open_settings · apply_settings · process_lane · detect, mission, act, D.set_led · dashboard · shutdown
    """
    det = D.load_detector()               # 실패하면 이유 출력 후 종료
    cap = D.open_camera()
    D.init_servo()
    D.open_window("Day5 basic")               # 대시보드 창을 원래 크기로 미리 만들기
    D.open_settings()

    found, boxes = {}, []                 # 마지막 YOLO 결과 (다음 YOLO 까지 재사용)
    frame_no, t_prev = 0, time.time()
    motor_on = False                      # 정지 상태로 시작
    led_on = C.LED_ON_START
    print("[READY] SPACE = go/stop, L = LED, ESC = quit")
    read_fail = 0

    try:
        while True:
            # ① 카메라 (실패하면 정지, 계속 실패하면 종료)
            ok, frame = cap.read()
            if not ok or frame is None:
                D.car_stop()
                read_fail += 1
                if read_fail >= C.MAX_READ_FAIL:
                    print(f"[ERROR] Camera read failed {read_fail} times in a row -> quit")
                    break
                time.sleep(0.05)
                continue
            read_fail = 0

            D.apply_settings(cap)                 # 트랙바 → C, 카메라 영상 값

            # ② 차선 (매 프레임)
            direction, views, sums = D.process_lane(frame)

            # ③ YOLO (N프레임마다, 실패하면 건너뜀)
            if frame_no % C.YOLO_EVERY == 0:
                try:
                    found, boxes = D.detect(det, frame)
                except Exception as e:
                    print("[WARN] YOLO inference failed:", e)
                    found, boxes = {}, []
            frame_no += 1

            # ④ 미션 → ⑤ 모터 (정지 중에는 미션도 멈춤)
            if motor_on:
                action = mission(found, time.time())
                act(action, direction, found)
            else:
                action = "PAUSE"
                D.car_stop()
            D.set_led(action, led_on)

            # ⑥ 화면 + 키
            now = time.time()
            fps, t_prev = 1.0 / max(now - t_prev, 1e-3), now
            cv2.imshow("Day5 basic", D.dashboard(frame, views, boxes, direction, sums,
                                                 action, motor_on, fps, led_on))
            key = cv2.waitKey(1) & 0xFF
            if key == 27:                         # ESC
                break
            if key == ord(" "):                   # SPACE
                motor_on = not motor_on
                print("[GO] Start" if motor_on else "[PAUSE] Stop")
            if key in (ord("l"), ord("L")):       # L
                led_on = not led_on
                print(f"[LED] {'ON' if led_on else 'OFF'}")
    except KeyboardInterrupt:
        print("\n[STOP] Ctrl+C")
    except Exception as e:                        # 오류 내용 출력 후 다시 던짐 (finally 는 실행됨)
        print("[ERROR]", type(e).__name__, e)
        raise
    finally:
        D.shutdown(cap)                           # 모터 · 부저 · LED · 카메라 정리


if __name__ == "__main__":
    main()
