# -*- coding: utf-8 -*-
"""
이 폴더에 함께 넣은 자율주행 소스 사본(2_autoplot___rgb_filter.py, 원본: 03_self_driving/)을 '수정하지 않고' 실행하면서
기능 몇 개만 끼워 넣는 도우미 모듈  (01_collect_drive.py, 가 사용)

왜 자율주행 소스를 그대로 쓰나?
  카메라 설정(해상도 320x240, 밝기·대비·채도·게인, 카메라 서보 각도)이 수집 때와 테스트 때
  똑같아야 YOLO 성능이 그대로 나옵니다. 별도 카메라 코드로 찍으면 색감·각도가 달라져
  "PC 에서는 잘 되는데 로봇에서는 안 되는" 문제가 생깁니다.

동작 방식:
  자율주행 소스는 함수 정의 후 파일 맨 아래에서 바로 메인 루프를 돌리는 스크립트입니다.
  그래서 소스를 '# 8단계: 메인 루프 실행' 앞(초기화 + 함수 정의)과 뒤(메인 루프)로 나눠
    ① 앞부분 실행 → 카메라·로봇·설정창 준비
    ② cap / handle_keyboard_input / build_dashboard 를 감싼 함수로 바꿔치기
    ③ 뒷부분(메인 루프) 실행
  합니다. 원본 파일은 한 글자도 바뀌지 않습니다.
"""
from __future__ import annotations

import os
from pathlib import Path

import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                    # Raspbot_Lib.py, settings_panel.py 를 이 폴더에서 찾음
DRIVE_NAME = "2_autoplot___rgb_filter.py"
MAIN_LOOP_MARK = "# 8단계: 메인 루프 실행"


class RememberingCamera:
    """cv2.VideoCapture 를 감싸서 마지막 '원본' 프레임을 기억한다.
    (대시보드에는 ROI 선·글자가 그려져 있으므로 학습/추론에는 원본 프레임을 써야 함)"""

    def __init__(self, cap):
        self._cap = cap
        self.last_frame = None

    def read(self):
        ok, frame = self._cap.read()
        if ok:
            self.last_frame = frame.copy()
        return ok, frame

    def __getattr__(self, name):          # set / release 등은 원래 객체로 전달
        return getattr(self._cap, name)


def find_drive_src() -> Path:
    """자율주행 소스 위치: 1) 환경변수 DRIVE_SRC  2) 이 폴더의 사본 (raspbot 폴더만으로 동작)"""
    env = os.environ.get("DRIVE_SRC")
    if env:
        return Path(env).expanduser()
    cand = HERE / DRIVE_NAME                     # 이 폴더에 함께 들어 있는 사본
    if cand.exists():
        return cand
    raise SystemExit(f"[ERROR] {cand} 가 없습니다. raspbot 폴더를 통째로 복사하세요.")


def run_drive(on_key=None, on_dashboard=None, no_motor=False):
    """자율주행 소스를 실행한다.

    on_key(key, g)          : 키 하나를 먼저 받아 처리. True 를 돌려주면 원래 키 처리는 건너뜀.
    on_dashboard(views, g)  : 대시보드를 그리기 직전 호출. views["frame"] 에 그림을 덧그릴 수 있음.
    no_motor=True           : 모터를 절대 돌리지 않음 (카메라 화면만 사용, SPACE 로도 켤 수 없음).
    g 는 자율주행 소스의 전역 변수 dict (g["cap"].last_frame, g["mouse_use"], g["paused"], g["bot"] ...)
    """
    DRIVE_SRC = find_drive_src()
    print(f"Drive source: {DRIVE_SRC}")
    text = DRIVE_SRC.read_text(encoding="utf-8")
    cut = text.rfind("\n# ====", 0, text.index(MAIN_LOOP_MARK))
    head, tail = text[:cut], text[cut:]
    g = {"__name__": "__main__", "__file__": str(DRIVE_SRC)}

    # ① 초기화 + 함수 정의
    exec(compile(head, str(DRIVE_SRC), "exec"), g)
    cv2 = g["cv2"]

    # ② 끼워 넣기
    g["cap"] = RememberingCamera(g["cap"])

    if no_motor:
        g["mouse_use"] = False                    # 시작부터 MOTOR OFF
        bot = g.get("bot")
        if bot is not None and hasattr(bot, "Ctrl_Muto"):
            real_muto = bot.Ctrl_Muto
            bot.Ctrl_Muto = lambda motor_id, _speed: real_muto(motor_id, 0)   # 어떤 명령이 와도 속도 0
            for i in range(4):
                real_muto(i, 0)

    if on_key:
        original_key = g["handle_keyboard_input"]

        def handle_keyboard_input():
            key = cv2.waitKey(1) & 0xFF
            if on_key(key, g):
                return "CONTINUE"
            real_wait = cv2.waitKey               # 이미 읽은 키를 원래 함수에 그대로 넘김
            cv2.waitKey = lambda _ms: key
            try:
                return original_key()
            finally:
                cv2.waitKey = real_wait

        g["handle_keyboard_input"] = handle_keyboard_input

    if on_dashboard:
        original_dash = g["build_dashboard"]

        def build_dashboard(views, *args, **kwargs):
            on_dashboard(views, g)
            return original_dash(views, *args, **kwargs)

        g["build_dashboard"] = build_dashboard

    # ③ 메인 루프
    exec(compile(tail, str(DRIVE_SRC), "exec"), g)
    return g


def is_stopped(g) -> bool:
    """SPACE(모터 OFF) 또는 P(일시정지) 상태인지."""
    return (not g.get("mouse_use", True)) or g.get("paused", False)


def camera_params(g) -> dict:
    """현재 설정창 값 (카메라 밝기/채도/게인, 서보 각도 등)."""
    try:
        return g["settings_panel"].all()
    except Exception:
        return {}
