#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[5차시 ⓪] 미션 실행 원리 — 가장 기본 버전 (트랙바 · 대시보드 · 오류 체크는 05 와 같음)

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
    - 정지는 wait(초) 로 "그 자리에서 기다림" (기다리는 동안에도 화면 · 키는 살아 있음)
    - 초록불 대기는 작은 while 루프로 따로 기다림 (GREEN_TIMEOUT_S 넘으면 그냥 출발)
    - YOLO 를 매 프레임 돌림 (05 는 N 프레임마다, 06 은 쓰레드)
    - 예외 처리는 최소한만: 루프 한 바퀴에서 오류가 나면 정지 + 출력 후 계속 (종료 X)

  ■ 전체 동작 순서 (함수 호출)
    main()
     ├─ [준비] D.load_detector(모델) → D.open_camera(카메라) → D.init_servo()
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
     │        red  → D.car_stop → show(STOP) → beep → wait(3초)
     │               → wait_green() ─ [cap.read → D.detect → show] 를 green 볼 때까지 반복
     │               → beep → continue
     │        car  → D.car_stop → show(STOP) → beep → wait(3초) → continue
     │        oo   → 가까우면 D.car_stop → show(STOP) → beep ×2 → 주차 완료 (정지 유지, SPACE 로 다시 출발)
     │               멀면     D.car_run(느리게 직진) → continue
     │        xx   → beep (멈추지 않고 아래로)
     │    ⑧ D.drive_lane(direction)         미션이 없으면 차선 따라 주행
     │
     └─ [종료] finally: D.shutdown(cap)     모터 → 부저 → LED → 카메라 → 창 정리

  실행:  python3 04_mission_basic.py
  키  :  SPACE 출발/정지 (정지 상태로 시작, 누를 때마다 토글), ESC 종료
         ★ STOP(빨간불 · 차 · 주차 완료) 중 SPACE → 바로 GO, SPACE_OVERRIDE_S 초 동안 미션 무시
"""
import os
import time

import cv2

import config as C
import day5_drive as D
import safety as E                      # 오류 · 멈춤 체크 · 로그 · 키 입력 (safety.py)                  # 모터 · 차선 · 트랙바 · 대시보드 함수를 빌려 씀

WIN = os.path.basename(__file__)          # 창 이름 = 파일 이름


def beep():
    """부저를 BEEP_S 초 동안 울린다 (켜기 → sleep → 끄기). 오류가 나도 부저는 꼭 끈다."""
    try:
        D.bot.Ctrl_BEEP_Switch(1)
        time.sleep(C.BEEP_S)
    finally:
        D.bot.Ctrl_BEEP_Switch(0)


def show(frame, boxes, action, running):
    """차선을 판단하고 대시보드를 그린 뒤 (눌린 키, 차선 방향)을 돌려준다.
    흐름: main 루프마다 + wait · wait_green 안에서 부른다.
    사용: D.process_lane → D.dashboard → cv2.imshow → cv2.waitKey
    """
    direction, views, sums = D.process_lane(frame)
    D.show(WIN, D.dashboard(frame, views, boxes, direction, sums, action, running, 0.0))
    return E.read_key(1), direction


def yolo(det, frame):
    """YOLO 한 번. 실패하면 오류만 출력하고 "아무것도 못 봄" → 차선 주행은 계속된다."""
    try:
        return D.detect(det, frame)
    except Exception as e:
        E.report("YOLO", e)
        return {}, []


def read_frame(cap):
    """카메라 한 장. 실패하면 None (카메라가 잠깐 안 와도 프로그램은 계속)."""
    try:
        ok, frame = cap.read()
    except Exception as e:
        E.report("camera read", e)
        return None
    return frame if ok and D.frame_ok(frame) else None


def wait(det, cap, seconds, until_green=False):
    """정지한 채 기다린다. 기다리는 동안에도 화면을 그리고 키를 받는다 (time.sleep 대신).
    until_green=True 면 green 을 볼 때까지 (최대 GREEN_TIMEOUT_S 초) 기다린다.
    반환: "ok" (다 기다림) / "go" (SPACE = 기다림 건너뛰고 바로 출발) / "quit" (ESC)
    사용: read_frame, D.detect, show, D.car_stop
    """
    end = time.time() + (C.GREEN_TIMEOUT_S if until_green else seconds)
    while time.time() < end:
        left = end - time.time()
        E.status["why"] = (f"WAIT GREEN (go anyway in {left:.0f}s)" if until_green
                           else f"MISSION STOP {left:.1f}s left")
        E.step("wait (stop)")
        D.car_stop()
        frame = read_frame(cap)
        if frame is None:
            E.message_screen(WIN, "No camera frame - waiting ...")
            key = E.read_key(30)
        else:
            found, boxes = yolo(det, frame) if until_green else ({}, [])
            key, _ = show(frame, boxes, "STOP", True)
            if until_green and "green" in found:
                return "ok"
        if key == 27:
            return "quit"
        if key == ord(" "):                 # ★ SPACE 가 우선: 정지 중이어도 바로 출발
            return "go"
    if until_green:
        E.log("GREEN timeout -> go")
    return "ok"


def main():
    """준비 후 [카메라 → 트랙바 → YOLO → 대시보드 → SPACE 확인 → 미션 if 문 → 차선 주행] 반복.
    미션 if 순서가 곧 우선순위 (red > car > oo > xx > 차선). 오류가 나도 정지 후 계속, ESC 로만 종료.
    """
    det = D.load_detector()             # 모델이 없거나 깨지면 None → 차선만 주행
    cap = D.open_camera()               # 카메라가 없어도 종료하지 않음 (루프에서 다시 엶)
    D.init_servo()
    D.open_window(WIN)                  # 대시보드 창 (원래 크기)
    D.open_settings()                   # 트랙바 창 (config.USE_TRACKBAR = False 면 안 뜸)
    running = False                     # 정지 상태로 시작
    parked = False                      # 주차 완료 → SPACE 로 다시 출발할 때까지 정지
    read_fail = 0
    override_until = 0.0                # SPACE 강제 출발 후 이 시각까지 미션 무시
    E.start_watchdog()
    E.start_terminal_keys()
    E.log("SPACE = go/stop, ESC = quit")

    try:
        while True:
            try:
                E.step("camera read")
                frame = read_frame(cap)
                if frame is None:                   # 카메라가 안 와도 키는 받는다
                    read_fail += 1
                    if read_fail >= C.MAX_READ_FAIL:
                        cap, read_fail = D.reopen_camera(cap), 0
                    D.car_stop()
                    E.message_screen(WIN, "No camera frame - waiting ...")
                    key = E.read_key(50)
                    if key == 27:
                        break
                    if key == ord(" "):
                        running, parked = not running, False
                    continue
                read_fail = 0
                E.step("trackbar")
                D.apply_settings(cap)               # 트랙바 값 → 차선 · 속도 · 서보 · 카메라 영상에 반영
                E.step("YOLO")
                found, boxes = yolo(det, frame)         # {클래스: (면적비율, 중심x)}, 박스 목록

                E.step("lane + dashboard")
                E.status["why"] = ("PARKED - press SPACE twice to drive again" if parked
                                   else "" if running else "PAUSED - press SPACE to go")
                key, direction = show(frame, boxes, "GO" if running and not parked else "PAUSE", running)
                if key == 27:                       # ESC
                    break
                if key == ord(" "):                 # SPACE: 주차 완료면 바로 GO, 아니면 출발 ↔ 정지
                    if running and parked:
                        parked = False
                        override_until = time.time() + C.SPACE_OVERRIDE_S
                        E.log("SPACE override: PARKED -> GO")
                    else:
                        running, parked = not running, False
                        E.log("GO" if running else "PAUSE")
                if not running or parked:
                    D.car_stop()
                    continue
                if time.time() < override_until:    # ★ SPACE 강제 출발 중 → 미션 무시, 차선만
                    E.status["why"] = f"SPACE override: missions ignored {override_until - time.time():.1f}s"
                    E.step("motor")
                    D.drive_lane(direction)
                    continue

                # ① 빨간불: 삐익 → 3초 정지 → 초록불 대기 → ② 삐익 → 출발
                if "red" in found:
                    E.log("RED -> stop 3s, wait green")
                    D.car_stop()
                    beep()
                    r = wait(det, cap, C.RED_STOP_S)
                    if r == "ok":
                        r = wait(det, cap, 0, until_green=True)
                    if r == "quit":
                        break
                    if r == "go":
                        override_until = time.time() + C.SPACE_OVERRIDE_S
                        E.log("SPACE override: RED -> GO")
                        continue
                    E.log("GREEN -> go")
                    beep()
                    continue

                # ③ 가까운 차: 삐익 → 3초 정지 → 출발
                if "car" in found and found["car"][0] > C.CAR_MIN_AREA:
                    E.log("CAR -> stop 3s")
                    D.car_stop()
                    beep()
                    r = wait(det, cap, C.CAR_STOP_S)
                    if r == "quit":
                        break
                    if r == "go":
                        override_until = time.time() + C.SPACE_OVERRIDE_S
                        E.log("SPACE override: CAR -> GO")
                    continue

                # ④ OO: 충분히 가까우면 주차 완료, 아니면 천천히 직진해서 접근
                if "oo" in found:
                    if found["oo"][0] >= C.PARK_DONE_AREA:
                        E.log("OO -> parked (SPACE twice to drive again)")
                        D.car_stop()
                        beep()
                        beep()
                        parked = True
                        continue
                    D.car_run(C.SPEED_DOWN, C.SPEED_DOWN)
                    continue

                # ④ XX: 삐익만 하고 계속 주행
                if "xx" in found:
                    E.log("XX -> no parking")
                    beep()

                # 미션이 없으면 차선 따라 주행
                E.step("motor")
                D.drive_lane(direction)
            except Exception as e:                  # 오류 → 정지 + 출력 + 계속 (종료하지 않음)
                E.report("04 loop", e)
                D.safe_stop()
                key = E.read_key(30)
                if key == 27:
                    break
                if key == ord(" "):
                    running, parked = not running, False
    except KeyboardInterrupt:
        E.log("\n[STOP] Ctrl+C")
    finally:
        D.shutdown(cap)


if __name__ == "__main__":
    main()
