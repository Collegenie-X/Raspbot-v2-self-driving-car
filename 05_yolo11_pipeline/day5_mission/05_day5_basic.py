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
     │    ① cap.read()                      실패 → D.car_stop, MAX_READ_FAIL 번이면 카메라 다시 열기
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

  ■ SPACE 키가 미션보다 우선
    - 주행 중 STOP / PARK 상태에서 SPACE → 바로 GO, SPACE_OVERRIDE_S 초 동안 미션 무시
    - GO 상태에서 SPACE → PAUSE (정지),  PAUSE 에서 SPACE → GO (미션 처음부터)

  ■ 멈춤 방지 (예외 처리 · 상황 체크)
    - 오류 · 멈춤 체크는 safety.py (E.xxx) 가 담당: [ERROR #n] · [HANG] · [KEY] 출력 + logs/ 로그 파일
    - 하드웨어: 보드(I2C) 연결 실패 · 연속 오류 → 자동 재연결 (day5_drive.SafeBot), 카메라 → 다시 열기,
                모델 없음 → 차선만 주행
    - 파이썬 자체가 죽으면 → run_forever.py 로 실행하면 자동으로 다시 실행
    - 루프 한 바퀴에서 어떤 오류가 나도 → 모터 정지 + 오류 출력 후 "다음 바퀴" 로 (종료하지 않음)
    - 키 입력(waitKey)은 오류가 나도 · 카메라가 안 와도 매 바퀴 반드시 확인 → SPACE 가 먹통이 되지 않음
    - 카메라가 계속 실패하면 종료하지 않고 카메라를 다시 연다
    - 초록불을 GREEN_TIMEOUT_S 초 넘게 못 보면 그냥 출발 (영원히 STOP 방지)
    - SPACE 로 다시 출발하면 미션 기억값(M)을 초기화 (주차 완료 · 초록불 대기 상태에서 다시 달릴 수 있게)
    - 종료는 ESC / Ctrl+C 일 때만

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
import os
import time

import cv2

import config as C
import day5_drive as D
import safety as E                      # 오류 · 멈춤 체크 · 로그 · 키 입력 (safety.py)

# 미션 기억값 (FSM 대신 "시각"과 "깃발"만 사용)
M = {}


def reset_mission():
    """미션 기억값을 처음 상태로 되돌린다 (시작할 때 · SPACE 로 다시 출발할 때)."""
    M.update({
        "stop_until": 0.0,      # 이 시각까지 정지
        "wait_green": False,    # 초록불 대기 중
        "green_since": 0.0,     # 초록불 대기를 시작한 시각 (타임아웃 확인용)
        "car_ignore": 0.0,      # 이 시각까지 car 무시
        "xx_ignore": 0.0,       # 이 시각까지 xx 무시
        "parking": False,       # 주차 접근 중
        "parked": False,        # 주차 완료
        "override_until": 0.0,  # SPACE 로 강제 출발 → 이 시각까지 미션 무시
    })


reset_mission()


def beep():
    """부저를 BEEP_S 초 동안 울린다 (켜기 → sleep → 끄기).
    흐름: mission 이 미션을 발견했을 때 부른다. sleep 동안 루프 전체가 멈춘다 (06 에서 해결).
    사용: D.bot.Ctrl_BEEP_Switch, time.sleep
    """
    try:
        D.bot.Ctrl_BEEP_Switch(1)
        time.sleep(C.BEEP_S)
    except Exception as e:
        E.report("beep", e)
    finally:
        try:
            D.bot.Ctrl_BEEP_Switch(0)     # 무슨 일이 있어도 부저는 끈다
        except Exception:
            pass


def mission(found, now):
    """YOLO 결과(found)와 지금 시각으로 "GO" / "STOP" / "PARK" 를 정한다.
    흐름: main 루프에서 SPACE 로 출발한 동안만 매 프레임 부른다. 정지 시간은 M["stop_until"] 에 기억한다.
    사용: beep, M(미션 기억값), config(C) 의 시간 · 면적 기준
    """
    if now < M["override_until"]:                     # ★ SPACE 강제 출발 중 → 미션 무시, 차선 주행
        return "GO"
    if M["parked"]:                                   # 주차 완료 → 계속 정지
        return "STOP"

    if now < M["stop_until"]:                         # 3초 정지 중
        return "STOP"

    if M["wait_green"]:                               # 초록불 → 삐익 + 출발
        if "green" in found:
            beep()
            M["wait_green"] = False
            return "GO"
        if now - M["green_since"] > C.GREEN_TIMEOUT_S:  # 너무 오래 못 봄 → 그냥 출발
            E.log("[MISSION] green timeout -> go")
            M["wait_green"] = False
            return "GO"
        return "STOP"

    if "red" in found:                                # 빨간불 → 삐익 + 3초 정지 + 초록불 대기
        beep()
        M["stop_until"] = now + C.RED_STOP_S
        M["wait_green"] = True
        M["green_since"] = M["stop_until"]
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
    """mission 결과대로 모터를 움직인다.
    흐름: GO = 차선 방향대로 주행, PARK = OO 중심 쪽으로 접근, 그 외 = 정지.
    사용: D.drive_lane, D.car_run, D.car_stop
    """
    if direction not in ("LEFT", "RIGHT", "UP"):    # 차선 판단 실패 → 안전하게 정지
        D.car_stop()
    elif action == "GO":
        D.drive_lane(direction)
    elif action == "PARK" and "oo" in found:
        cx = max(-1.0, min(1.0, float(found["oo"][1])))
        bias = cx * C.PARK_GAIN                       # OO 가 오른쪽(+) → 오른쪽으로
        D.car_run(C.SPEED_UP + bias, C.SPEED_UP - bias)
    else:
        D.car_stop()


def handle_key(key, S):
    """키 하나를 처리한다. 오류가 난 바퀴에서도 반드시 불러서 키가 먹통이 되지 않게 한다.
    S = {"motor_on", "led_on", "quit"} 상태 사전.
    """
    if key == 27:                         # ESC
        S["quit"] = True
    elif key == ord(" "):                 # SPACE
        if S["motor_on"] and S.get("action") in ("STOP", "PARK"):
            # ★ SPACE 가 미션보다 우선: STOP 이어도 바로 GO (출발 상태 유지)
            reset_mission()
            M["override_until"] = time.time() + C.SPACE_OVERRIDE_S
            E.log(f"[GO] SPACE override: {S['action']} -> GO (missions ignored {C.SPACE_OVERRIDE_S:.0f}s)")
            S["action"] = "GO"
            return
        S["motor_on"] = not S["motor_on"]
        if S["motor_on"]:
            reset_mission()               # 다시 출발 = 미션 처음부터 (STOP 에 갇히지 않게)
        else:
            D.safe_stop()
        E.log("[GO] Start" if S["motor_on"] else "[PAUSE] Stop")
    elif key in (ord("l"), ord("L")):     # L
        S["led_on"] = not S["led_on"]
        E.log(f"[LED] {'ON' if S['led_on'] else 'OFF'}")


def main():
    """준비 후 while 루프 하나에서 [카메라 → 트랙바 → 차선 → YOLO(N프레임마다) → 미션 → 모터 → LED → 화면] 반복.
    한 바퀴에서 오류가 나도 모터만 세우고 계속 돈다. 키는 매 바퀴 확인. ESC / Ctrl+C 일 때만 끝나고 shutdown 으로 정리.
    사용: D.load_detector · open_camera · reopen_camera · apply_settings · process_lane · detect · report, mission, act, handle_key
    """
    win = os.path.basename(__file__)          # 창 이름 = 파일 이름
    det = D.load_detector()               # 실패하면 이유 출력 후 종료
    cap = D.open_camera()
    D.init_servo()
    D.open_window(win)                    # 대시보드 창을 원래 크기로 미리 만들기
    D.open_settings()

    E.start_watchdog()
    S = {"motor_on": False, "led_on": C.LED_ON_START, "quit": False}
    found, boxes = {}, []                 # 마지막 YOLO 결과 (다음 YOLO 까지 재사용)
    frame_no, t_prev = 0, time.time()
    read_fail = 0
    E.log("[READY] SPACE = go/stop, L = LED, ESC = quit")
    E.log("[TIP] If keys do not work, click the dashboard window once, or press keys in this terminal")
    E.start_terminal_keys()

    try:
        while not S["quit"]:
            key = 255
            try:
                # ① 카메라 (실패하면 정지, 계속 실패하면 카메라 다시 열기)
                E.step("camera read")
                ok, frame = cap.read()
                if not ok or not D.frame_ok(frame):
                    D.safe_stop()
                    read_fail += 1
                    if read_fail >= C.MAX_READ_FAIL:
                        cap = D.reopen_camera(cap)
                        read_fail = 0
                    E.message_screen(win, "No camera frame (%d) - waiting ..." % read_fail)
                    key = E.read_key(50)      # 카메라가 없어도 키는 받는다
                    continue
                read_fail = 0

                E.step("trackbar")
                D.apply_settings(cap)                 # 트랙바 → C, 카메라 영상 값

                # ② 차선 (매 프레임)
                E.step("lane")
                direction, views, sums = D.process_lane(frame)

                # ③ YOLO (N프레임마다, 실패하면 건너뜀)
                if frame_no % max(int(C.YOLO_EVERY), 1) == 0:
                    E.step("YOLO")
                    try:
                        found, boxes = D.detect(det, frame)
                    except Exception as e:
                        E.report("YOLO", e)
                        found, boxes = {}, []
                frame_no += 1

                # ④ 미션 → ⑤ 모터 (정지 중에는 미션도 멈춤)
                if S["motor_on"]:
                    E.step("mission")
                    action = mission(found, time.time())
                    E.step("motor")
                    act(action, direction, found)
                else:
                    action = "PAUSE"
                    D.car_stop()
                E.step("LED")
                S["action"] = action                       # handle_key 가 STOP 인지 알 수 있게
                D.set_led(action, S["led_on"])

                # ⑥ 화면 + 키
                now = time.time()
                fps, t_prev = 1.0 / max(now - t_prev, 1e-3), now
                E.step("dashboard")
                E.status["why"] = why(time.time()) if S["motor_on"] else "PAUSED - press SPACE to go"
                D.show(win, D.dashboard(frame, views, boxes, direction, sums,
                                         action, S["motor_on"], fps, S["led_on"]))
                E.step("waitKey")
                key = E.read_key(1)
            except Exception as e:                    # ★ 어떤 오류든: 정지 + 출력 + 계속
                E.report("main loop", e)
                D.safe_stop()
                try:
                    E.message_screen(win, E.last_msg["text"])
                except Exception:
                    pass
                try:
                    key = E.read_key(30)      # 오류가 난 바퀴에도 키는 받는다
                except Exception:
                    time.sleep(0.03)
            finally:
                handle_key(key, S)                    # ★ continue · 오류와 상관없이 항상 키 처리
    except KeyboardInterrupt:
        E.log("\n[STOP] Ctrl+C")
    finally:
        D.shutdown(cap)                           # 모터 · 부저 · LED · 카메라 정리


if __name__ == "__main__":
    main()
