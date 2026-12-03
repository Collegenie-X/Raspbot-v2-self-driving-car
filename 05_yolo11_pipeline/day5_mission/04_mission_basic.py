#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[5차시 ⓪] 미션 실행 원리 — 가장 기본 버전 (예외 처리 없음, 트랙바 · 대시보드는 05 와 같음)

  ■ 이 파일의 목적
    "YOLO 가 무엇을 보면 → 차가 어떻게 행동하는가" 만 한눈에 보이게 만든 수업용 코드입니다.
    실제 주행은 05(기본판) / 06(쓰레드판)을 쓰세요.

  ■ 미션
    1) red   → 삐익 + 3초 정지 → green 이 보일 때까지 대기
    2) green → 삐익 + 출발
    3) car   → 삐익 + 3초 정지 → 출발
    4) oo    → 삐익 + OO 쪽으로 접근 → 충분히 가까우면 정지 (주차 완료, 프로그램 종료)
       xx    → 삐익만 하고 계속 주행 (주차 금지)

  ■ 05 와 다른 점 (일부러 단순하게)
    - 정지는 time.sleep 으로 "그 자리에서 기다림" → 그동안 화면도 멈춤
    - 초록불 대기는 작은 while 루프로 따로 기다림
    - YOLO 를 매 프레임 돌림 (05 는 N 프레임마다, 06 은 쓰레드)
    - 예외 처리 없음 → 카메라 · 모델이 없으면 그냥 오류로 멈춤

  ■ 전체 동작 순서 (함수 호출)
    main()
     ├─ [준비] OnnxDetector(모델) → cv2.VideoCapture(카메라) → D.init_servo()
     │         → D.open_window(대시보드 창) → D.open_settings(트랙바 창)
     │
     ├─ [반복] while True:
     │    ① cap.read()                      카메라 한 장
     │    ② D.apply_settings(cap)           트랙바 값 → C 에 반영 + 카메라 밝기 · 명암 · 채도 · 감도
     │    ③ D.detect(det, frame)            YOLO → found {클래스: (면적, 중심x)}, boxes
     │    ④ show(frame, boxes, GO/PAUSE)    D.process_lane → D.dashboard → imshow → waitKey
     │    ⑤ 키 확인                          ESC = 종료 / SPACE = running 토글
     │    ⑥ running 이 False 면              D.car_stop() → ① 로
     │    ⑦ 미션 if 문 (위에서 먼저 걸리면 continue)
     │        red  → D.car_stop → show(STOP) → beep → sleep(3초)
     │               → wait_green() ─ [cap.read → D.detect → show] 를 green 볼 때까지 반복
     │               → beep → continue
     │        car  → D.car_stop → show(STOP) → beep → sleep(3초) → continue
     │        oo   → 가까우면 D.car_stop → show(STOP) → beep ×2 → break (종료)
     │               멀면     D.car_run(느리게 직진) → continue
     │        xx   → beep (멈추지 않고 아래로)
     │    ⑧ D.drive_lane(direction)         미션이 없으면 차선 따라 주행
     │
     └─ [종료] D.car_stop() → cap.release() → cv2.destroyAllWindows()

  실행:  python3 04_mission_basic.py
  키  :  SPACE 출발/정지 (정지 상태로 시작, 누를 때마다 토글), ESC 종료
"""
import time

import cv2

import config as C
import day5_drive as D                  # 모터 · 차선 · 트랙바 · 대시보드 함수를 빌려 씀
from onnx_detector import OnnxDetector

WIN = "Mission basic"                   # 대시보드 창 이름


def beep():
    """부저를 BEEP_S 초 동안 울린다 (켜기 → sleep → 끄기).
    흐름: 미션을 발견했을 때 main · wait_green 이 부른다. sleep 동안 프로그램 전체가 멈춘다.
    사용: D.bot.Ctrl_BEEP_Switch, time.sleep
    """
    D.bot.Ctrl_BEEP_Switch(1)
    time.sleep(C.BEEP_S)
    D.bot.Ctrl_BEEP_Switch(0)


def show(frame, boxes, action, running):
    """차선을 판단하고 대시보드를 그린 뒤 (눌린 키, 차선 방향)을 돌려준다.
    흐름: main 루프마다 + 정지 직전(STOP 표시) + wait_green 안에서 부른다.
    사용: D.process_lane → D.dashboard → cv2.imshow → cv2.waitKey
    """
    direction, views, sums = D.process_lane(frame)
    cv2.imshow(WIN, D.dashboard(frame, views, boxes, direction, sums, action, running, 0.0))
    return cv2.waitKey(1) & 0xFF, direction


def wait_green(det, cap):
    """빨간불 3초 정지 뒤, green 이 보일 때까지 멈춰서 YOLO 만 돌린다.
    흐름: main 의 red 미션에서 부르고, green 을 보면 리턴 → main 이 주행을 다시 시작한다.
    사용: cap.read → D.detect → show
    """
    while True:
        ok, frame = cap.read()
        found, boxes = D.detect(det, frame)
        show(frame, boxes, "STOP", True)
        if "green" in found:
            return


def main():
    """준비 후 [카메라 → 트랙바 → YOLO → 대시보드 → SPACE 확인 → 미션 if 문 → 차선 주행] 반복.
    미션 if 순서가 곧 우선순위 (red > car > oo > xx > 차선), 정지는 time.sleep 으로 기다린다.
    사용: OnnxDetector, D.init_servo · open_window · open_settings · apply_settings · detect, show, beep, wait_green, D.drive_lane
    """
    det = OnnxDetector(C.MODEL_PATH)
    cap = cv2.VideoCapture(0)
    D.init_servo()
    D.open_window(WIN)                  # 대시보드 창 (원래 크기)
    D.open_settings()                   # 주행 튜닝용 트랙바 창
    running = False                     # 정지 상태로 시작
    print("SPACE = go/stop, ESC = quit")

    while True:
        ok, frame = cap.read()
        D.apply_settings(cap)           # 트랙바 값 → 차선 · 속도 · 서보 · 카메라 영상에 반영
        found, boxes = D.detect(det, frame)     # {클래스: (면적비율, 중심x)}, 박스 목록

        key, direction = show(frame, boxes, "GO" if running else "PAUSE", running)
        if key == 27:                   # ESC
            break
        if key == ord(" "):             # SPACE: 출발 ↔ 정지
            running = not running
            print("GO" if running else "PAUSE")
        if not running:
            D.car_stop()
            continue

        # ① 빨간불: 삐익 → 3초 정지 → 초록불 대기 → ② 삐익 → 출발
        if "red" in found:
            print("RED -> stop 3s, wait green")
            D.car_stop()
            show(frame, boxes, "STOP", running)
            beep()
            time.sleep(C.RED_STOP_S)
            wait_green(det, cap)
            print("GREEN -> go")
            beep()
            continue

        # ③ 가까운 차: 삐익 → 3초 정지 → 출발
        if "car" in found and found["car"][0] > C.CAR_MIN_AREA:
            print("CAR -> stop 3s")
            D.car_stop()
            show(frame, boxes, "STOP", running)
            beep()
            time.sleep(C.CAR_STOP_S)
            print("CAR -> go")
            continue

        # ④ OO: 충분히 가까우면 주차 완료, 아니면 천천히 직진해서 접근
        if "oo" in found:
            if found["oo"][0] >= C.PARK_DONE_AREA:
                print("OO -> parked")
                D.car_stop()
                show(frame, boxes, "STOP", running)
                beep()
                beep()
                break
            D.car_run(C.SPEED_DOWN, C.SPEED_DOWN)
            continue

        # ④ XX: 삐익만 하고 계속 주행
        if "xx" in found:
            print("XX -> no parking")
            beep()

        # 미션이 없으면 차선 따라 주행
        D.drive_lane(direction)

    D.car_stop()
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
