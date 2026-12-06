#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[5차시 ③] 자율주행 + YOLO11 미션 — 해부용 코드 설명판 (Raspbot V2 전용)
=====================================================================

  ■ 이 파일의 목적
    06_day5_thread.py 와 "똑같이 동작하는" 코드에, 한 줄 한 줄 무슨 일을 하는지 주석을 단 설명용 파일입니다.
    - 각 함수의 입력(인풋) · 출력(아웃풋) · 언제 불리는지
    - 밖에서 빌려 쓰는 함수(D.xxx, E.xxx, cap.read ...)가 무엇을 받고 무엇을 돌려주는지
    - 실제로 돌리지 않고도 "이 입력이면 이렇게 된다" 를 미리 예측해 보는 예측 테스트 (맨 아래 self_test)

  ■ 실행 방법 (두 가지)
    python3 07_day5_custom.py          → 실제 주행 (06 과 동일)
    python3 07_day5_custom.py --test   → 예측 테스트만 (카메라 · 모터 없이 mission / act 를 검사)

  ■ 등장인물 (모듈 별명)
    C = config.py      : 숫자 · 설정값 모음.  예) C.SPEED_UP = 15, C.RED_STOP_S = 3.0
    D = day5_drive.py  : 공용 부품.           예) D.process_lane(frame), D.detect(det, frame), D.drive_lane("UP")
    E = safety.py      : 오류 · 멈춤 · 키.     예) E.report("where", e), E.read_key(1), E.step("lane")

  ■ 데이터 모양 (이 파일에서 오가는 값들) ★ 가장 중요
    frame     : numpy 배열 (높이, 너비, 3) BGR 색, 보통 (240, 320, 3) uint8   ← cap.read() 가 줌
    found     : {역할: (면적비율, 중심x)}
                예) {"red": (0.021, -0.35), "car": (0.08, 0.10)}
                    면적비율 0~1 = 박스 넓이 / 화면 넓이  (클수록 가까움)
                    중심x  -1~+1 = 박스 가운데 위치 (-1 왼끝, 0 가운데, +1 오른끝)
    boxes     : [(모델 클래스 이름, 점수 0~1, (x1, y1, x2, y2)), ...]   ← 화면에 박스 그릴 때만 사용
                예) [("red", 0.91, (40.0, 12.0, 70.0, 60.0))]
    direction : "LEFT" / "RIGHT" / "UP"  (차선 판단 결과)
    action    : "GO" / "STOP" / "PARK" / "PAUSE"  (미션 판단 결과)
    key       : 정수 키 코드.  27 = ESC(또는 q), 32 = SPACE, 108 = 'l', 255 = 아무 키도 안 눌림

  ■ 전체 구조
      [camera_worker] ──frame──▶ ┌──────────┐ ◀──found, boxes── [yolo_worker]
                                 │  shared  │  (lock 으로 보호)
      [main 루프]    ◀─복사──────  └──────────┘
          차선 → mission → act → LED → 화면 → 키
             │ beep() = beep_event.set()
             ▼
      [beep_worker] 부저 ON → 0.3초 → OFF

  ■ 단계도 — 프로그램 생애 (인풋 → 아웃풋)
    ┌─────────────┬───────────────────────────────┬──────────────────────────────────┐
    │ 단계         │ 인풋                           │ 아웃풋                            │
    ├─────────────┼───────────────────────────────┼──────────────────────────────────┤
    │ 0 import    │ config.py · best.onnx 경로     │ C, D(SafeBot 연결), E(로그 파일)   │
    │ 1 준비       │ C.MODEL_PATH, C.CAM_W/H        │ det(검출기|None), cap(카메라)      │
    │             │ C.SERVO_PAN/TILT               │ 서보 각도 설정                     │
    │             │ C.SHOW_SCREEN, C.USE_TRACKBAR  │ 대시보드 창 · 트랙바 창 (있거나 없음) │
    │ 2 쓰레드 시작 │ cap, det                       │ camera / yolo / beep 쓰레드 3개    │
    │ 3 메인 루프   │ shared(frame, found), key      │ 모터 명령 · LED 색 · 화면 이미지     │
    │ 4 종료       │ ESC / Ctrl+C                   │ 쓰레드 join → 모터 0 · LED OFF · 창 닫기│
    └─────────────┴───────────────────────────────┴──────────────────────────────────┘

  ■ 동작도 — 메인 루프 한 바퀴 (값이 어떻게 흘러가나)

      shared ──(lock 복사)──▶ frame (240,320,3)   found {"red":(0.02,-0.3)}   boxes [...]
                                │                        │
                                ▼                        │
      ② D.apply_settings()   트랙바 → C.값 (OFF 면 그대로)│
                                │                        │
                                ▼                        │
      ③ D.process_lane(frame) ─▶ direction "LEFT|RIGHT|UP"
                                  views {roi,bird,gray,mask}
                                  sums  (L, C, R)        │
                                │                        │
                                ▼                        ▼
      ④ mission(found, now) ───────────────────────▶ action "GO|STOP|PARK"   (+ M 갱신, beep 깃발)
                                │
                                ▼
         act(action, direction, found) ─▶ 바퀴 4개 속도 (예: GO+UP → 15,15,15,15)
                                │
                                ▼
      ⑤ D.set_led(action, led_on) ─▶ LED 색 (GO 초록 · STOP 빨강 · PARK 파랑 · PAUSE 노랑)
                                │
                                ▼
      ⑥ D.dashboard(frame, views, boxes, direction, sums, action, ...) ─▶ 이미지
         D.show(win, 이미지) ─▶ 창 (SCREEN_SCALE 배, SCREEN_PANELS 칸)
                                │
                                ▼
      ⑦ E.read_key(1) ─▶ key (27 ESC | 32 SPACE | 108 l | 255 없음)
                                │
                                ▼
      ⑧ handle_key(key, S) ─▶ S["motor_on"] · S["led_on"] · M · stop_event 변경 ──▶ 다음 바퀴

  ■ 함수 한눈에 (인풋 → 아웃풋)
    reset_mission()                        → M 초기화
    beep()                                 → beep_event 깃발 올림 (바로 리턴)
    camera_worker(cap)                     → shared["frame"], ["frame_t"] 계속 덮어씀
    yolo_worker(det)                       → shared["found"], ["boxes"] 계속 덮어씀
    beep_worker()                          → 깃발을 보면 부저 0.3초
    mission(found, now)                    → "GO" | "STOP" | "PARK"     (+ M 변경)
    why(now)                               → 상태바 설명 문자열
    act(action, direction, found)          → 모터 명령 (반환값 없음)
    handle_key(key, S)                     → S · M · stop_event 변경
    main()                                 → 전체 실행
    self_test()                            → True(모든 예측 일치) | False   (--test)
"""
import os
import sys
import threading
import time

import cv2

import config as C
import day5_drive as D                   # ※ import 하는 순간 SafeBot 이 보드 연결을 시도한다 (실패해도 계속)
import safety as E                       # ※ import 하는 순간 logs/ 에 로그 파일을 연다


# =====================================================================
# 1. 미션 기억값 M — "상태 머신" 대신 "시각 + 깃발" 몇 개로 미션을 기억
# =====================================================================
#   시각(float) 은 time.time() 값 = 1970년부터 지난 초 (예: 1765000000.25)
#   "now < M['stop_until']" 이면 아직 정지 시간이 남은 것.
M = {}


def reset_mission():
    """미션 기억값을 처음 상태로 되돌린다.

    입력 : 없음
    출력 : 없음 (전역 사전 M 을 직접 바꿈)
    불림 : 프로그램 시작 시 1번, SPACE 로 다시 출발할 때 (handle_key)

    M 의 각 키
      stop_until     float : 이 시각까지 STOP           (red · car 발견 시 now + 3.0)
      wait_green     bool  : 초록불 기다리는 중인가       (red 정지 후 True)
      green_since    float : 초록불 대기를 시작한 시각    (타임아웃 계산용)
      car_ignore     float : 이 시각까지 car 무시         (같은 차에 또 서지 않게)
      xx_ignore      float : 이 시각까지 xx 무시          (삐익 반복 방지)
      parking        bool  : OO 쪽으로 접근 중
      parked         bool  : 주차 완료 → 계속 STOP
      override_until float : SPACE 강제 출발 → 이 시각까지 미션 무시
    """
    M.update({"stop_until": 0.0, "wait_green": False, "green_since": 0.0, "car_ignore": 0.0,
              "xx_ignore": 0.0, "parking": False, "parked": False,
              "override_until": 0.0})


reset_mission()                          # 파일을 불러오자마자 한 번 → M 이 빈 사전이 아니게


# =====================================================================
# 2. 쓰레드 공유 자원 — 여러 쓰레드가 함께 쓰는 변수 · 신호
# =====================================================================
#   threading.Event : 깃발. set() 올리기 / clear() 내리기 / is_set() 확인 / wait(초) 올라올 때까지 기다리기
#   threading.Lock  : 자물쇠. "with lock:" 안은 한 번에 한 쓰레드만 들어간다
stop_event = threading.Event()           # 올라가면 모든 쓰레드 종료 (ESC)
beep_event = threading.Event()           # 올라가면 beep_worker 가 삐익
lock = threading.Lock()                  # shared 를 동시에 읽고 쓰지 않게
shared = {
    "frame": None,                       # 최신 카메라 프레임 (camera_worker 가 씀)
    "frame_t": 0.0,                      # 그 프레임을 받은 시각 (오래된 프레임인지 확인용)
    "found": {},                         # 최신 YOLO 결과 {역할: (면적, 중심x)} (yolo_worker 가 씀)
    "boxes": [],                         # 최신 YOLO 박스 목록 (화면용)
    "cap": None,                         # 현재 카메라 객체 (다시 열면 바뀜 → 종료 때 이걸 닫음)
}


# ---------------------------------------------------------------------
# ★ 속도 측정 — "1초 동안 몇 번 했나" 를 1초마다 평균 내서 기록
#   (06 은 메인 루프 한 바퀴 시간으로만 FPS 를 계산 → 같은 프레임을 여러 번 그려도 올라가고, 값이 출렁임)
#   각 카운터는 한 쓰레드만 고치고, 메인은 "fps" 숫자 하나만 읽는다 → lock 없이도 안전
# ---------------------------------------------------------------------
RATE = {
    "loop": {"n": 0, "t0": 0.0, "fps": 0.0},   # 메인: 새 프레임을 처리한 횟수 (차선 · 미션 · 모터 · 화면)
    "cam":  {"n": 0, "t0": 0.0, "fps": 0.0},   # camera_worker: 카메라에서 받은 새 프레임 수
    "yolo": {"n": 0, "t0": 0.0, "fps": 0.0},   # yolo_worker: 끝낸 추론 횟수
}
YOLO_MS = {"last": 0.0}                         # 마지막 추론 한 번에 걸린 시간 (ms)
CYCLE = {"ms": [], "worst": 0.0}                # ★ 메인 한 바퀴(차선 → 미션 → 모터 → LED → 화면 그리기 → 키)의 시간
                                                #   ms: 지금 1초 동안의 목록, worst: 지난 1초의 가장 느린 바퀴


def cycle_done(t_start, now=None):
    """★ 보수적 측정: 메인 한 바퀴가 "화면 그리기 · 키 입력까지" 다 끝났을 때 부른다.

    입력 : t_start = 그 바퀴가 새 프레임 처리를 시작한 시각 (time.perf_counter())
    출력 : 없음 (RATE["loop"] 1 증가, CYCLE 갱신)
    - LOOP FPS 는 "완전히 끝난 바퀴" 만 센다 → 그리기 시간이 빠지지 않음
    - 1초마다 그 1초 동안 가장 느린 바퀴(worst ms)를 남긴다 → 평균에 가려진 멈칫을 보여 줌
    """
    now = time.perf_counter() if now is None else now
    CYCLE["ms"].append((now - t_start) * 1000)
    before = RATE["loop"]["t0"]
    tick("loop", now)
    if RATE["loop"]["t0"] != before and CYCLE["ms"]:     # 1초 창이 새로 시작됨 → 지난 1초 정리
        CYCLE["worst"], CYCLE["ms"] = max(CYCLE["ms"]), []


def tick(name, now=None):
    """속도 카운터 하나를 1 올린다. 1초가 지나면 fps = 횟수 / 걸린 초 로 갱신하고 다시 센다.

    입력 : name = "loop" | "cam" | "yolo",  now = 지금 시각 (테스트용, 생략하면 time.time())
    출력 : 지금까지의 fps (float) — 처음 1초 동안은 0.0
    예)   t0=100.0 부터 tick 15번, 마지막이 t=101.0 → fps = 15 / 1.0 = 15.0
    """
    r = RATE[name]
    now = time.time() if now is None else now
    if r["t0"] == 0.0:                          # 첫 호출 → 측정 시작 시각만 기록
        r["t0"] = now
        return r["fps"]
    r["n"] += 1
    dt = now - r["t0"]
    if dt >= 1.0:
        r["fps"], r["n"], r["t0"] = r["n"] / dt, 0, now
    return r["fps"]


def fps_text():
    """상태바에 쓸 속도 글자. 예) "LOOP 15.0  CAM 15.0  YOLO 6.1 (152ms)"

    LOOP : 메인이 새 프레임을 화면 그리기 · 키까지 "끝까지" 처리한 속도 (보수적)
           max = 지난 1초 중 가장 느린 한 바퀴 (이 시간 동안은 모터 명령이 안 바뀜)
    CAM  : 카메라가 실제로 보내 준 새 프레임 속도 (LOOP 는 이보다 클 수 없음)
    YOLO : YOLO 결과(found)가 1초에 몇 번 바뀌나 · 한 번에 몇 ms
    """
    return (f"LOOP {RATE['loop']['fps']:.1f} (max {CYCLE['worst']:.0f}ms)  CAM {RATE['cam']['fps']:.1f}  "
            f"YOLO {RATE['yolo']['fps']:.1f} ({YOLO_MS['last']:.0f}ms)")


def beep():
    """삐익 요청. 직접 울리지 않고 깃발만 올린 뒤 바로 돌아온다 (0초).

    입력 : 없음
    출력 : 없음
    동작 : beep_event.set()  →  beep_worker 가 깃발을 보고 대신 0.3초 울린다.
    왜   : 05 처럼 여기서 sleep(0.3) 하면 그동안 메인 루프(차선 · 모터)가 멈춘다.
    """
    beep_event.set()


# =====================================================================
# 3. 쓰레드 함수 3개 — main 과 "동시에" 돈다
# =====================================================================
def camera_worker(cap):
    """카메라 쓰레드: 쉬지 않고 읽어서 shared["frame"] 을 최신 프레임으로 덮어쓴다.

    입력 : cap = cv2.VideoCapture 객체 (D.open_camera() 가 만든 것)
    출력 : 없음 (shared["frame"], shared["frame_t"], 필요하면 shared["cap"] 을 바꿈)
    끝남 : stop_event 가 올라가면

    외부 호출
      D.apply_camera(cap)  입력 cap → 출력 없음.
                           C.CAM_BRIGHTNESS 등 4개 값이 지난번과 다를 때만 cap.set(...) 으로 카메라에 보냄.
      cap.read()           입력 없음 → 출력 (ok: bool, frame: ndarray 또는 None)
                           예) (True, array(240x320x3)) / 카메라 빠짐 → (False, None)
      D.frame_ok(frame)    입력 frame → 출력 bool. 3채널이고 크기 > 0 이면 True
      D.reopen_camera(cap) 입력 옛 cap → 출력 새 cap (실패해도 종료하지 않고 열리지 않은 cap 을 돌려줌)
      E.step("...")        지금 하는 일 이름을 기록 → 2초 넘게 안 끝나면 watchdog 가 [HANG] 출력
      E.report(where, e)   오류를 [ERROR #n] 으로 출력 + 로그 (프로그램은 계속)
    """
    fail = 0                                         # 연속 실패 횟수
    while not stop_event.is_set():
        try:
            E.step("camera set")
            D.apply_camera(cap)                      # 카메라 설정은 이 쓰레드만 만짐 (동시 접근 방지)
            E.step("camera read")
            ok, frame = cap.read()                   # ← 프레임이 올 때까지 여기서 잠깐 기다림 (이 쓰레드만)
            if not ok or not D.frame_ok(frame):
                fail += 1
                if fail >= C.MAX_READ_FAIL:          # 예) 30번 연속 실패 → 카메라 다시 열기
                    cap = D.reopen_camera(cap)
                    with lock:
                        shared["cap"] = cap          # 종료 때 "새" 카메라를 닫도록 알려 둠
                    fail = 0
                time.sleep(0.05)
                continue
            fail = 0
            with lock:                               # 짧게 잠그고 덮어쓰기만
                shared["frame"] = frame
                shared["frame_t"] = time.time()
            tick("cam")                              # ★ 새 프레임 1장 받음
        except Exception as e:
            E.report("camera thread", e)             # 오류가 나도 쓰레드는 죽지 않고 다음 바퀴
            time.sleep(0.1)


def yolo_worker(det):
    """YOLO 쓰레드: 최신 프레임을 복사해 추론하고 shared["found"] · ["boxes"] 를 덮어쓴다.

    입력 : det = OnnxDetector 객체 또는 None (모델 파일 없음 → 차선만 주행)
    출력 : 없음 (shared["found"], shared["boxes"] 를 바꿈)

    외부 호출
      D.detect(det, frame)  입력 (검출기, 프레임) → 출력 (found, boxes)
          안에서 det.predict(frame, conf=C.CONF) 를 부름
              → [(모델 이름, 점수, [x1, y1, x2, y2]), ...]  예) [("red", 0.91, [40, 12, 70, 60])]
          그다음 정리
              found = {역할: (면적비율, 중심x)}   ← config.CLASS_NAMES 로 모델 이름 → 역할 이름 번역
                      같은 역할이 여러 개면 가장 큰 박스 하나만
              boxes = [(모델 이름, 점수, (x1, y1, x2, y2)), ...]
          예) 320x240 화면에 red 박스 (40,12)~(70,60)
              면적 = 30*48 / (320*240) = 0.01875,  중심x = ((40+70)/2/320)*2-1 = -0.656
              → found = {"red": (0.01875, -0.656)}

    ★ lock 은 "복사" 와 "덮어쓰기" 순간에만 잡는다. 0.1~0.2초 걸리는 추론 중에는 잡지 않는다.
      (추론 중에 잡으면 메인 루프가 그동안 shared 를 못 읽고 멈춘다)
    """
    while not stop_event.is_set():
        if det is None:                              # 모델 없음 → 이 쓰레드는 쉬기만
            time.sleep(0.5)
            continue
        with lock:
            frame = None if shared["frame"] is None else shared["frame"].copy()   # .copy() = 내 것으로 복사
        if frame is None:                            # 아직 카메라 프레임이 한 장도 없음
            time.sleep(0.01)
            continue
        E.step("YOLO")
        try:
            t0 = time.time()
            found, boxes = D.detect(det, frame)      # ← 가장 느린 줄 (lock 없이)
            YOLO_MS["last"] = (time.time() - t0) * 1000
            tick("yolo")                             # ★ 추론 1번 끝
        except Exception as e:
            E.report("YOLO thread", e)
            with lock:
                shared["found"], shared["boxes"] = {}, []   # 오류면 "아무것도 못 봄" 으로
            time.sleep(0.1)
            continue
        with lock:
            shared["found"], shared["boxes"] = found, boxes


def beep_worker():
    """부저 쓰레드: beep_event 깃발이 올라오면 C.BEEP_S 초 삐익 한다.

    입력 : 없음   출력 : 없음
    외부 호출
      beep_event.wait(timeout=0.1)  깃발이 올라오면 True, 0.1초 안에 안 올라오면 False
                                    (timeout 이 있어야 stop_event 를 주기적으로 확인할 수 있음)
      D.bot.Ctrl_BEEP_Switch(1/0)   부저 켜기 / 끄기 (I2C). SafeBot 이라 보드가 없어도 오류 없이 None
    ★ finally 로 감싸서 sleep 중 오류가 나도 부저는 반드시 끈다 (삐~ 계속 울림 방지)
    """
    while not stop_event.is_set():
        try:
            E.step("beep wait")
            if beep_event.wait(timeout=0.1):
                beep_event.clear()                   # 깃발 내리기 (다음 요청을 받을 수 있게)
                E.step("beep")
                try:
                    D.bot.Ctrl_BEEP_Switch(1)
                    time.sleep(C.BEEP_S)             # 이 쓰레드만 잠든다 (메인은 계속 돎)
                finally:
                    D.bot.Ctrl_BEEP_Switch(0)
        except Exception as e:
            E.report("beep thread", e)
            time.sleep(0.1)


# =====================================================================
# 4. 미션 판단 — ★ 학생이 가장 많이 바꿔 볼 곳
# =====================================================================
def mission(found, now):
    """YOLO 결과와 지금 시각으로 이번 바퀴의 행동을 정한다.

    입력 : found = {역할: (면적비율, 중심x)}    예) {"red": (0.02, -0.3)}
           now   = 지금 시각 float             예) time.time()
    출력 : "GO" / "STOP" / "PARK"  (문자열 하나)
    부수효과 : M 을 바꾸고, 필요하면 beep() 으로 깃발을 올린다.

    판단 순서 = 우선순위 (위에서 먼저 return 되면 아래는 안 봄)
      ① SPACE 강제 출발 중      → GO
      ② 주차 완료               → STOP
      ③ 정지 시간이 남음         → STOP
      ④ 초록불 대기 중           → green 보이면 GO / 너무 오래면 GO / 아니면 STOP
      ⑤ red                     → STOP (3초 후 초록불 대기)
      ⑥ 가까운 car              → STOP (3초)
      ⑦ oo                      → 가까우면 STOP(주차 완료), 멀면 PARK(접근)
      ⑧ xx                      → 삐익만, GO
      ⑨ 아무것도 없음            → GO
    """
    if now < M["override_until"]:                     # ① SPACE 강제 출발 중 → 미션 무시, 차선 주행
        return "GO"
    if M["parked"]:                                   # ② 주차 완료 → SPACE 전까지 계속 정지
        return "STOP"
    if now < M["stop_until"]:                         # ③ 3초 정지 중
        return "STOP"
    if M["wait_green"]:                               # ④ 초록불 대기
        if "green" in found:
            beep()
            M["wait_green"] = False
            return "GO"
        if now - M["green_since"] > C.GREEN_TIMEOUT_S:    # 15초 넘게 못 봄 → 그냥 출발 (영원히 멈춤 방지)
            E.log("[MISSION] green timeout -> go")
            M["wait_green"] = False
            return "GO"
        return "STOP"
    if "red" in found:                                # ⑤ 빨간불
        beep()
        M["stop_until"] = now + C.RED_STOP_S          # 예) now=100.0 → 103.0 까지 정지
        M["wait_green"] = True                        # 정지가 끝나면 ④ 로 초록불 대기
        M["green_since"] = M["stop_until"]            # 타임아웃은 정지가 끝난 시각부터 계산
        return "STOP"
    if ("car" in found and found["car"][0] > C.CAR_MIN_AREA     # ⑥ 충분히 큰(=가까운) 차
            and now >= M["car_ignore"]):                       #    그리고 무시 시간이 지남
        beep()
        M["stop_until"] = now + C.CAR_STOP_S
        M["car_ignore"] = M["stop_until"] + C.CAR_IGNORE_S     # 출발 후 2초간 car 무시
        return "STOP"
    if "oo" in found:                                 # ⑦ 주차 표지
        if not M["parking"]:                          #    처음 봤을 때만 삐익
            beep()
            M["parking"] = True
        if found["oo"][0] >= C.PARK_DONE_AREA:        #    화면의 18% 이상 = 충분히 가까움
            beep()
            M["parked"] = True
            return "STOP"
        return "PARK"
    if "xx" in found and now >= M["xx_ignore"]:       # ⑧ 주차 금지 → 삐익 한 번, 3초간 무시
        beep()
        M["xx_ignore"] = now + C.XX_IGNORE_S
    return "GO"                                       # ⑨


def why(now):
    """지금 왜 STOP / PARK 인지 사람이 읽을 설명 글자를 만든다 (상태바 두 번째 줄).

    입력 : now float      출력 : 문자열 (설명할 게 없으면 "")
    예)   M["stop_until"] = now + 2.4, wait_green True → "MISSION STOP 2.4s left -> then wait green"
    """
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


# =====================================================================
# 5. 모터 명령
# =====================================================================
def act(action, direction, found):
    """mission 결과(action)를 실제 바퀴 속도로 바꾼다.

    입력 : action    "GO" / "STOP" / "PARK"
           direction "LEFT" / "RIGHT" / "UP"   (D.process_lane 의 결과)
           found     {역할: (면적, 중심x)}      (PARK 일 때 oo 의 중심x 사용)
    출력 : 없음 (모터 명령을 보냄)

    외부 호출 (바퀴 번호: 0 왼앞, 1 왼뒤, 2 오른앞, 3 오른뒤 / 속도 -255~255)
      D.drive_lane("UP")     → 네 바퀴 모두 +SPEED_UP                (직진)
      D.drive_lane("LEFT")   → 왼쪽 -SPEED_DOWN, 오른쪽 +SPEED_UP     (제자리 왼쪽 회전에 가까움)
      D.drive_lane("RIGHT")  → 왼쪽 +SPEED_UP,   오른쪽 -SPEED_DOWN
      D.car_run(left, right) → 왼쪽 두 바퀴 = left, 오른쪽 두 바퀴 = right
      D.car_stop()           → 네 바퀴 0

    PARK 계산 예) C.SPEED_UP=15, C.PARK_GAIN=10, oo 중심x = +0.4 (오른쪽)
      bias = 0.4 * 10 = 4  →  car_run(19, 11)  →  왼쪽이 빠름 → 오른쪽으로 휘며 접근
    """
    if direction not in ("LEFT", "RIGHT", "UP"):      # 차선 판단 실패 → 안전하게 정지
        D.car_stop()
    elif action == "GO":
        D.drive_lane(direction)
    elif action == "PARK" and "oo" in found:
        bias = max(-1.0, min(1.0, float(found["oo"][1]))) * C.PARK_GAIN   # 중심x 를 -1~1 로 자른 뒤 배율
        D.car_run(C.SPEED_UP + bias, C.SPEED_UP - bias)
    else:                                             # STOP, 또는 PARK 인데 oo 를 이번에 놓침
        D.car_stop()


# =====================================================================
# 6. 키 처리
# =====================================================================
def handle_key(key, S):
    """키 하나를 처리한다. 오류가 난 바퀴 · 프레임이 없는 바퀴에서도 반드시 부른다 (finally).

    입력 : key = E.read_key() 의 결과 (27 ESC / 32 SPACE / 108 l / 76 L / 255 없음)
           S   = 상태 사전 {"motor_on": bool, "led_on": bool, "action": 지난 바퀴 action}
    출력 : 없음 (S, M, stop_event 를 바꿈)

    SPACE 규칙
      motor_on=True 이고 action 이 STOP/PARK → 강제 출발 (motor_on 그대로, override_until = now + 3초)
      그 외                                → motor_on 토글 (켜질 때 미션 초기화, 꺼질 때 정지)
    """
    if key == 27:                                  # ESC (또는 q)
        stop_event.set()                           # 모든 쓰레드 · 메인 루프가 다음 확인에서 끝남
    elif key == ord(" "):                          # SPACE (32)
        if S["motor_on"] and S.get("action") in ("STOP", "PARK"):
            reset_mission()
            M["override_until"] = time.time() + C.SPACE_OVERRIDE_S
            E.log(f"[GO] SPACE override: {S['action']} -> GO (missions ignored {C.SPACE_OVERRIDE_S:.0f}s)")
            S["action"] = "GO"
            return
        S["motor_on"] = not S["motor_on"]
        if S["motor_on"]:
            reset_mission()
        else:
            D.safe_stop()                          # car_stop 인데 여기서 오류가 나도 무시
        E.log("[GO] Start" if S["motor_on"] else "[PAUSE] Stop")
    elif key in (ord("l"), ord("L")):              # L
        S["led_on"] = not S["led_on"]
        E.log(f"[LED] {'ON' if S['led_on'] else 'OFF'}")


# =====================================================================
# 7. main — 준비 → 쓰레드 시작 → 메인 루프 → 정리
# =====================================================================
def main():
    """프로그램 전체 흐름.

    [준비] 외부 호출과 결과
      D.load_detector()  → OnnxDetector 또는 None   (models/best.onnx 가 없으면 None = 차선만 주행)
      D.open_camera()    → cv2.VideoCapture          (열리지 않아도 돌려줌 → camera_worker 가 다시 엶)
      D.init_servo()     → 없음  카메라 서보를 C.SERVO_PAN · C.SERVO_TILT 각도로
      D.open_window(win) → 없음  대시보드 창 (C.SHOW_SCREEN=False 면 아무것도 안 함)
      D.open_settings()  → 없음  트랙바 창   (C.USE_TRACKBAR=False 면 아무것도 안 함 → config 값 고정)

    [메인 루프 한 바퀴] 외부 호출과 결과
      ① shared 복사                         → frame, frame_t, found, boxes
      ② D.apply_settings()                   → 없음  트랙바 값 → C.값 (트랙바 OFF 면 변화 없음)
      ③ D.process_lane(frame)                → (direction, views, sums)
            direction = "LEFT"/"RIGHT"/"UP"
            views     = {"roi": 4꼭짓점, "bird": 위에서 본 컬러, "gray": 가중 흑백, "mask": 선 마스크}
            sums      = (L합, C합, R합)  예) (120000, 3000, 45000) → R-L = -75000 → |차이|>35000 → RIGHT
      ④ mission(found, now) → action,  act(action, direction, found) → 모터
      ⑤ D.set_led(action, led_on)           → 없음  GO 초록 / STOP 빨강 / PARK 파랑 / PAUSE 노랑 (바뀔 때만 전송)
      ⑥ D.dashboard(...)                     → ndarray 이미지 (C.SCREEN_PANELS 칸 + 상태바)
         D.show(win, img)                    → 없음  C.SCREEN_SCALE 만큼 줄여 imshow
      ⑦ E.read_key(1)                        → key 정수 (창 키 → 없으면 터미널 키)
      ⑧ handle_key(key, S)                   → 없음
    """
    win = os.path.basename(__file__)          # 창 이름 = 파일 이름 "07_day5_custom.py"
    det = D.load_detector()
    cap = D.open_camera()
    shared["cap"] = cap
    D.init_servo()
    D.open_window(win)
    D.open_settings()

    threads = [                               # daemon=True: 메인이 끝나면 같이 끝나는 쓰레드
        threading.Thread(target=camera_worker, args=(cap,), daemon=True),
        threading.Thread(target=yolo_worker, args=(det,), daemon=True),
        threading.Thread(target=beep_worker, daemon=True),
    ]
    for t in threads:
        t.start()                             # 이 순간부터 4개(메인 + 3)가 동시에 돈다
    E.start_watchdog()                        # [HANG] 감시 쓰레드

    S = {"motor_on": False, "led_on": C.LED_ON_START}   # 정지 상태로 시작 (안전)
    last_t = 0.0                              # ★ 마지막으로 처리한 프레임의 시각 (같은 프레임 두 번 처리 방지)
    E.log("[READY] SPACE = go/stop, L = LED, ESC = quit")
    E.log("[TIP] If keys do not work, click the dashboard window once, or press keys in this terminal")
    E.start_terminal_keys()                   # 터미널에서 누른 키도 받기

    try:
        while not stop_event.is_set():
            key = 255                         # 기본값 = 아무 키도 없음
            try:
                # ① 최신 값 복사 (lock 은 아주 짧게)
                E.step("copy shared")
                with lock:
                    frame_t = shared["frame_t"]
                    is_new = shared["frame"] is not None and frame_t != last_t
                    frame = shared["frame"].copy() if is_new else shared["frame"]
                    found, boxes = dict(shared["found"]), list(shared["boxes"])
                if frame is not None and not is_new and time.time() - frame_t <= C.STALE_FRAME_S:
                    key = E.read_key(5)       # ★ 새 프레임이 아직 없음 → 같은 화면을 또 처리하지 않고 키만 받기
                    continue                  #   (모터는 마지막 명령을 그대로 유지)
                last_t = frame_t
                t_cycle = time.perf_counter()  # ★ 이 바퀴 시작 (끝은 키 입력 뒤 → 그리기 시간 포함)
                if frame is None or time.time() - frame_t > C.STALE_FRAME_S:
                    D.safe_stop()             # 프레임 없음 / 1초 넘게 오래됨 → 오래된 화면으로 달리지 않게 정지
                    if frame is None:
                        E.message_screen(win, "No camera frame - waiting ...")
                        key = E.read_key(30)  # 화면이 없어도 키는 받는다
                        continue              # → finally(handle_key) 실행 후 다음 바퀴

                # ② 트랙바 → ③ 차선
                E.step("trackbar")
                D.apply_settings()
                E.step("lane")
                direction, views, sums = D.process_lane(frame)

                # ④ 미션 → 모터
                stale = time.time() - frame_t > C.STALE_FRAME_S
                if S["motor_on"] and not stale:
                    E.step("mission")
                    action = mission(found, time.time())
                    E.step("motor")
                    act(action, direction, found)
                else:
                    action = "PAUSE" if not S["motor_on"] else "STOP"
                    D.car_stop()

                # ⑤ LED
                E.step("LED")
                S["action"] = action          # handle_key 가 "지금 STOP 인지" 알 수 있게
                D.set_led(action, S["led_on"])

                # ⑥ 화면
                fps = RATE["loop"]["fps"]
                E.step("dashboard")
                E.status["why"] = why(time.time()) if S["motor_on"] else "PAUSED - press SPACE to go"
                D.show(win, D.dashboard(frame, views, boxes, direction, sums,
                                        action, S["motor_on"], fps, S["led_on"], fps_text=fps_text()))

                # ⑦ 키
                E.step("waitKey")
                key = E.read_key(1)
                cycle_done(t_cycle)           # ★ 그리기 · 키까지 끝난 바퀴만 센다 (보수적)
            except Exception as e:            # 어떤 오류든: 정지 + 출력 + 계속 (종료하지 않음)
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
                handle_key(key, S)            # ⑧ continue · 오류와 상관없이 항상

            # 쓰레드가 죽었으면 다시 살리기 (정상이라면 안 일어남)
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
        stop_event.set()                      # 쓰레드 먼저 멈추고 (닫힌 카메라를 읽는 오류 방지)
        for t in threads:
            t.join(timeout=1.0)               # 최대 1초씩 끝나기를 기다림
        D.shutdown(shared["cap"])             # 모터 → 부저 → LED → 카메라 → 창


# =====================================================================
# 8. 예측 테스트 — 카메라 · 모터 없이 "이 입력이면 이렇게 된다" 를 확인
#    python3 07_day5_custom.py --test
#    ※ 먼저 종이에 결과를 예측해 적고, 실행해서 맞는지 확인해 보세요.
# =====================================================================
def self_test():
    """mission() · act() · handle_key() 를 가짜 입력으로 검사한다.
    시간은 time.time() 대신 숫자(t = 100.0 ...)를 직접 넣어 결과가 항상 같게 만든다.
    모터 함수는 "기록만 하는 가짜" 로 바꿔서, 어떤 명령이 나갔는지 확인한다.
    (config 기본값 기준: RED_STOP_S 3, CAR_STOP_S 3, CAR_IGNORE_S 2, CAR_MIN_AREA 0.03,
     PARK_DONE_AREA 0.18, PARK_GAIN 10, SPEED_UP 15, SPEED_DOWN 8, GREEN_TIMEOUT_S 15)
    """
    log = []                                  # 가짜 모터가 받은 명령 기록
    D.drive_lane = lambda d: log.append(("lane", d))
    D.car_run = lambda l, r: log.append(("run", round(l, 1), round(r, 1)))
    D.car_stop = lambda: log.append(("stop",))
    D.safe_stop = D.car_stop
    passed = total = 0

    def check(name, got, expect):
        nonlocal passed, total
        ok = got == expect
        passed += ok
        total += 1
        print(f"  [{'OK ' if ok else 'BAD'}] {name}: 예측 {expect!r} / 실제 {got!r}")

    print("\n■ 1. 아무것도 없음 → GO")
    reset_mission()
    check("mission({}, 100)", mission({}, 100.0), "GO")

    print("\n■ 2. 빨간불 → 3초 정지 → 초록불 대기 → 초록불 출발")
    reset_mission()
    check("t=100 red", mission({"red": (0.02, 0.0)}, 100.0), "STOP")
    check("  stop_until", M["stop_until"], 103.0)
    check("t=102 (정지 중, 아무것도 안 보여도)", mission({}, 102.0), "STOP")
    check("t=104 (정지 끝, 초록불 대기)", mission({}, 104.0), "STOP")
    check("t=105 green", mission({"green": (0.02, 0.0)}, 105.0), "GO")
    check("  wait_green", M["wait_green"], False)

    print("\n■ 3. 초록불을 끝내 못 봄 → 타임아웃 출발 (103 + 15 = 118 이후)")
    reset_mission()
    mission({"red": (0.02, 0.0)}, 100.0)
    check("t=117", mission({}, 117.0), "STOP")
    check("t=118.5", mission({}, 118.5), "GO")

    print("\n■ 4. 차: 멀면 무시, 가까우면 3초 정지, 출발 후 2초간 무시")
    reset_mission()
    check("면적 0.01 (먼 차)", mission({"car": (0.01, 0.0)}, 100.0), "GO")
    check("면적 0.08 (가까운 차)", mission({"car": (0.08, 0.0)}, 100.0), "STOP")
    check("  car_ignore = 103 + 2", M["car_ignore"], 105.0)
    check("t=104 같은 차 (무시 중)", mission({"car": (0.08, 0.0)}, 104.0), "GO")
    check("t=105 같은 차 (무시 끝)", mission({"car": (0.08, 0.0)}, 105.0), "STOP")

    print("\n■ 5. 빨간불과 차가 동시에 → 빨간불이 먼저 (if 순서 = 우선순위)")
    reset_mission()
    mission({"red": (0.02, 0.0), "car": (0.08, 0.0)}, 100.0)
    check("wait_green (red 처리됨)", M["wait_green"], True)
    check("car_ignore (car 는 처리 안 됨)", M["car_ignore"], 0.0)

    print("\n■ 6. 주차: 멀면 PARK(접근), 18% 이상이면 STOP(완료), 완료 후엔 계속 STOP")
    reset_mission()
    check("oo 0.05", mission({"oo": (0.05, 0.4)}, 100.0), "PARK")
    check("oo 0.20", mission({"oo": (0.20, 0.0)}, 101.0), "STOP")
    check("완료 후 아무것도 없음", mission({}, 200.0), "STOP")

    print("\n■ 7. xx: 삐익만 하고 GO, 3초간 다시 삐익 안 함")
    reset_mission()
    beep_event.clear()
    check("t=100 xx", mission({"xx": (0.05, 0.0)}, 100.0), "GO")
    check("  삐익 깃발 올라감", beep_event.is_set(), True)
    beep_event.clear()
    mission({"xx": (0.05, 0.0)}, 101.0)
    check("t=101 xx (무시 중) 삐익 깃발", beep_event.is_set(), False)

    print("\n■ 8. act: action + direction → 모터 명령")
    for args, expect in [
        (("GO", "UP", {}), ("lane", "UP")),
        (("GO", "LEFT", {}), ("lane", "LEFT")),
        (("STOP", "UP", {}), ("stop",)),
        (("GO", "???", {}), ("stop",)),                              # 차선 판단 실패 → 정지
        (("PARK", "UP", {"oo": (0.05, 0.4)}), ("run", 19.0, 11.0)),   # bias = 0.4*10 = 4
        (("PARK", "UP", {"oo": (0.05, -2.0)}), ("run", 5.0, 25.0)),   # 중심x -2 → -1 로 자름 → bias -10
        (("PARK", "UP", {}), ("stop",)),                             # PARK 인데 oo 를 놓침
    ]:
        log.clear()
        act(*args)
        check(f"act{args}", log[-1], expect)

    print("\n■ 9. handle_key: SPACE 동작")
    S = {"motor_on": False, "led_on": True}
    handle_key(32, S)
    check("PAUSE 에서 SPACE → motor_on", S["motor_on"], True)
    S["action"] = "STOP"
    handle_key(32, S)
    check("STOP 중 SPACE → 강제 출발 (motor_on 유지)", S["motor_on"], True)
    check("  override_until 설정됨", M["override_until"] > time.time(), True)
    check("  강제 출발 중 red 를 봐도", mission({"red": (0.02, 0.0)}, time.time()), "GO")
    S["action"] = "GO"
    handle_key(32, S)
    check("GO 중 SPACE → motor_on", S["motor_on"], False)
    handle_key(ord("l"), S)
    check("L → led_on", S["led_on"], False)
    handle_key(27, S)
    check("ESC → stop_event", stop_event.is_set(), True)

    print("\n■ 10. tick: 1초 평균 FPS (시각을 직접 넣어 계산)")
    RATE["cam"].update({"n": 0, "t0": 0.0, "fps": 0.0})
    tick("cam", 100.0)                                      # 측정 시작
    for i in range(1, 15):
        tick("cam", 100.0 + i / 15)                         # 1초 안에 14번 → 아직 0.0
    check("1초 전에는", RATE["cam"]["fps"], 0.0)
    check("t=101.0 에 15번째 → 15 / 1.0", tick("cam", 101.0), 15.0)
    RATE["yolo"].update({"n": 0, "t0": 0.0, "fps": 0.0})
    tick("yolo", 200.0)
    for t in (200.4, 200.8, 201.2):                         # 0.4초마다 1번 = 2.5 FPS
        last = tick("yolo", t)
    check("0.4초마다 추론 → 3 / 1.2", round(last, 2), 2.5)

    print("\n■ 11. cycle_done: 그리기까지 포함한 한 바퀴 · 가장 느린 바퀴")
    RATE["loop"].update({"n": 0, "t0": 0.0, "fps": 0.0})
    CYCLE.update({"ms": [], "worst": 0.0})
    cycle_done(299.95, 300.0)                                # 시작
    for start, end in ((300.0, 300.05), (300.05, 300.20), (300.20, 300.25), (300.25, 301.0)):
        cycle_done(start, end)                               # 50ms, 150ms(멈칫), 50ms, 750ms → 301.0 에서 1초
    check("LOOP = 4바퀴 / 1.0초", round(RATE["loop"]["fps"], 2), 4.0)
    check("max = 가장 느린 바퀴 750ms", round(CYCLE["worst"]), 750)

    print(f"\n결과: {passed}/{total} 예측 일치")
    return passed == total


if __name__ == "__main__":
    if "--test" in sys.argv:
        sys.exit(0 if self_test() else 1)
    main()
