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

# =====================================================================
# 미션 기억값
#   상태 머신(FSM) 대신 "언제까지"(시각)와 "했는지"(깃발) 몇 개만 기억합니다.
#   시각은 time.time() 값(초). 예) stop_until = 지금 + 3 → 3초 뒤까지 정지
#   M 은 사전(dict)이라 함수 안에서 global 선언 없이 바로 고칠 수 있음
# =====================================================================
M = {
    "stop_until": 0.0,      # 이 시각까지는 무조건 정지 (빨간불 3초, 장애물 3초 공용)
    "wait_green": False,    # True = 빨간불을 봤음 → 초록불이 보일 때까지 정지
    "car_ignore": 0.0,      # 이 시각까지는 car 를 봐도 무시 (같은 차에 또 서지 않게)
    "xx_ignore": 0.0,       # 이 시각까지는 xx 를 봐도 무시 (삐익 반복 방지)
    "parking": False,       # True = OO 를 보고 주차 접근 중 (첫 삐익을 한 번만 울리려고)
    "parked": False,        # True = 주차 완료 → 프로그램을 끌 때까지 정지
}


# =====================================================================
# 1. 부저
#   켜고 → 0.3초 자고 → 끈다.
#   자는 동안 이 프로그램은 아무것도 못 함 (모터는 마지막 명령대로 계속 돎)
#   → 이것이 기본판의 한계. 06 에서는 이벤트로 바꿔서 해결
# =====================================================================
def beep():
    D.bot.Ctrl_BEEP_Switch(1)
    time.sleep(C.BEEP_S)
    D.bot.Ctrl_BEEP_Switch(0)


# =====================================================================
# 2. 미션 판단
#   입력 : found = {"red": (면적, 중심x), ...}  (YOLO 결과, day5_drive.detect 참고)
#          now   = 지금 시각(초)
#   출력 : "GO"   → 차선 따라 주행
#          "STOP" → 정지
#          "PARK" → OO 쪽으로 접근
#
#   if 문을 위에서부터 차례로 검사하고, 먼저 걸리는 것에서 return 한다.
#   → 위에 있을수록 우선순위가 높다. (예: 주차 완료는 무엇보다 우선)
#   순서를 바꾸면 동작이 바뀌니, 바꿔 보며 무엇이 달라지는지 실험해 보세요.
# =====================================================================
def mission(found, now):
    # (가) 주차가 끝났으면 다른 것은 보지 않고 계속 정지
    if M["parked"]:
        return "STOP"

    # (나) 3초 정지 시간이 아직 안 끝났으면 정지
    #      빨간불·장애물 둘 다 stop_until 을 "지금 + 3초" 로 정해 두고 여기서 기다림
    if now < M["stop_until"]:
        return "STOP"

    # (다) 빨간불 3초가 지났어도 초록불을 봐야 출발
    if M["wait_green"]:
        if "green" in found:
            beep()                                    # ② 초록불: 삐익 + 출발
            M["wait_green"] = False
            return "GO"
        return "STOP"                                 # 초록불이 아직 안 보임 → 계속 대기

    # (라) ① 빨간불: 삐익 + 3초 정지 예약 + 초록불 대기 시작
    if "red" in found:
        beep()
        M["stop_until"] = now + C.RED_STOP_S
        M["wait_green"] = True
        return "STOP"

    # (마) ③ 장애물 차: "충분히 가깝고" "무시 시간이 아닐 때"만
    #      3초 정지 예약 + 정지가 끝난 뒤에도 CAR_IGNORE_S 동안은 car 무시
    #      (3초 뒤에도 같은 차가 보이면 또 서는 무한 반복을 막음)
    if ("car" in found and found["car"][0] > C.CAR_MIN_AREA
            and now >= M["car_ignore"]):
        beep()
        M["stop_until"] = now + C.CAR_STOP_S
        M["car_ignore"] = M["stop_until"] + C.CAR_IGNORE_S
        return "STOP"

    # (바) ④ OO(주차 가능): 처음 봤을 때만 삐익 → OO 쪽으로 접근
    #      박스가 PARK_DONE_AREA 만큼 커지면(= 충분히 가까우면) 삐익 + 주차 완료
    if "oo" in found:
        if not M["parking"]:
            beep()
            M["parking"] = True
        if found["oo"][0] >= C.PARK_DONE_AREA:
            beep()
            M["parked"] = True
            return "STOP"
        return "PARK"

    # (사) ④ XX(주차 금지): 삐익만 하고 멈추지 않음 (return 없이 아래 GO 로 내려감)
    #      XX_IGNORE_S 동안은 다시 울리지 않음
    if "xx" in found and now >= M["xx_ignore"]:
        beep()
        M["xx_ignore"] = now + C.XX_IGNORE_S

    # (아) 아무 미션도 없으면 차선 주행
    return "GO"


def act(action, direction, found):
    """미션 판단 결과대로 모터 명령

    GO   : 차선 판단 방향(LEFT/RIGHT/UP)대로 주행
    PARK : OO 박스 중심을 향해 좌우 바퀴 속도에 차이를 줌
           중심x 가 +(오른쪽)이면 왼쪽 바퀴를 더 빠르게 → 오른쪽으로 꺾임
    그 외 : 정지
    """
    if action == "GO":
        D.drive_lane(direction)
    elif action == "PARK" and "oo" in found:
        bias = found["oo"][1] * C.PARK_GAIN           # OO 가 오른쪽(+) → 오른쪽으로
        D.car_run(C.SPEED_UP + bias, C.SPEED_UP - bias)
    else:
        D.car_stop()


# =====================================================================
# 3. 메인 루프
# =====================================================================
def main():
    # ---------- 준비: 하나라도 실패하면 이유를 출력하고 종료 (day5_drive 참고) ----------
    det = D.load_detector()               # YOLO 모델 (없거나 깨졌으면 종료)
    cap = D.open_camera()                 # 카메라 (안 열리면 종료)
    D.init_servo()                        # 카메라 각도 맞추기
    D.open_settings()                     # 트랙바 창 (처음 위치 = config.py 값)

    found, boxes = {}, []                 # 마지막 YOLO 결과 (YOLO 를 안 돌린 프레임은 이걸 재사용)
    frame_no, t_prev = 0, time.time()
    motor_on = False                      # 처음엔 정지 상태 → SPACE 를 눌러야 출발
    led_on = C.LED_ON_START               # LED 바 켜짐 여부 (L 키로 바꿈)
    print("[READY] SPACE = 출발/정지, L = LED, ESC = 종료")
    read_fail = 0                         # 카메라 연속 실패 횟수

    # try ~ finally : 어떻게 끝나든(ESC, Ctrl+C, 오류) finally 의 shutdown 이 꼭 실행됨
    #                 → 모터가 돌고 있는 채로 프로그램이 죽는 일을 막음
    try:
        while True:
            # ① 카메라 한 장 읽기
            #    실패하면 일단 차를 세우고 잠깐 기다렸다 다시 시도
            #    MAX_READ_FAIL 번 연속 실패하면 카메라 문제로 보고 종료
            ok, frame = cap.read()
            if not ok or frame is None:
                D.car_stop()
                read_fail += 1
                if read_fail >= C.MAX_READ_FAIL:
                    print(f"[ERROR] 카메라 프레임 {read_fail}번 연속 실패 → 종료")
                    break
                time.sleep(0.05)
                continue
            read_fail = 0                         # 한 번이라도 성공하면 다시 0부터

            D.apply_settings()                    # 트랙바 값 → C 에 반영 (바로 아래부터 적용됨)

            # ② 차선 판단 (매 프레임) → direction = "LEFT" / "RIGHT" / "UP"
            direction, views, sums = D.process_lane(frame)

            # ③ YOLO (YOLO_EVERY 프레임마다 한 번)
            #    YOLO 를 돌리는 이 프레임은 오래 걸림 → 이 동안 모터 명령이 늦어짐 (기본판의 한계)
            #    추론이 한 번 실패해도 프로그램을 끝내지 않고, 결과를 비운 채 계속 감
            if frame_no % C.YOLO_EVERY == 0:
                try:
                    found, boxes = D.detect(det, frame)
                except Exception as e:
                    print("[WARN] YOLO 추론 실패:", e)
                    found, boxes = {}, []
            frame_no += 1

            # ④ 미션 판단 → ⑤ 모터
            #    출발(SPACE) 전/정지 중에는 미션도 멈춤 → "PAUSE"
            #    (차선 · YOLO 는 계속 돌아서 화면으로 튜닝은 가능, 삐익은 안 울림)
            if motor_on:
                action = mission(found, time.time())
                act(action, direction, found)
            else:
                action = "PAUSE"
                D.car_stop()
            D.set_led(action, led_on)             # LED 바 색 (바뀔 때만 전송)

            # ⑥ 화면
            #    FPS = 1초에 루프를 몇 번 도는지. 직전 프레임과의 시간 차로 계산
            now = time.time()
            fps, t_prev = 1.0 / max(now - t_prev, 1e-3), now
            cv2.imshow("Day5 basic", D.dashboard(frame, views, boxes, direction, sums,
                                                 action, motor_on, fps, led_on))
            # waitKey(1): 1ms 동안 키 입력을 기다림 (이게 있어야 창이 그려짐)
            key = cv2.waitKey(1) & 0xFF
            if key == 27:                         # ESC
                break
            if key == ord(" "):                   # SPACE: 출발 ↔ 정지
                motor_on = not motor_on
                print("[GO] 출발" if motor_on else "[PAUSE] 정지")
            if key in (ord("l"), ord("L")):       # L: LED 바 ON ↔ OFF
                led_on = not led_on
                print(f"[LED] {'ON' if led_on else 'OFF'}")
    except KeyboardInterrupt:                     # 터미널에서 Ctrl+C
        print("\n[STOP] Ctrl+C")
    except Exception as e:                        # 예상 못 한 오류: 내용을 보여주고
        print("[ERROR]", type(e).__name__, e)     # 다시 던져서 어디서 났는지(줄 번호)도 보이게 함
        raise                                     # (그래도 finally 는 먼저 실행됨)
    finally:
        D.shutdown(cap)                           # 모터 정지 → 부저 끄기 → 카메라 · 창 정리


if __name__ == "__main__":
    main()
