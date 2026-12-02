#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Raspbot v2 자율주행 코드 v4.0 (RGB 필터 + 교육용 대시보드)

Copyright (C): 2015-2024, Shenzhen Yahboom Tech
Modified: 2026-11-30

═══════════════════════════════════════════════════════════
전체 흐름 (한 프레임 처리 과정)
═══════════════════════════════════════════════════════════
  [카메라] → ① ROI 선택 → ② 원근 변환(Bird's-eye)
         → ③ RGB 가중 그레이 변환 (빛 반사 필터링)
         → ④ 도로선 마스크(빨강 + 밝은 회색, 검정 도로 제외)
         → ⑤ 3등분 히스토그램 분석 (LEFT / CENTER / RIGHT)
         → ⑥ 방향 결정 (UP / LEFT / RIGHT) → 모터 + LED
         → ⑦ 대시보드 화면 출력

═══════════════════════════════════════════════════════════
화면 구성 ("Raspbot Dashboard" 창 하나, 2x2 격자)
═══════════════════════════════════════════════════════════
    ┌──────────────┬──────────────┐
    │ ① 원본 + ROI │ ② RGB 그레이 │
    ├──────────────┼──────────────┤
    │ ③ 도로선 마스크│ ④ 분석/결정  │
    └──────────────┴──────────────┘
    하단: 열 히스토그램 그래프 + 상태 바
  "Camera Settings" 창: 트랙바로 실시간 파라미터 조정

═══════════════════════════════════════════════════════════
단축키
═══════════════════════════════════════════════════════════
  ESC / q : 종료        SPACE : 모터 ON/OFF     p : 주행 일시정지
  s       : 스냅샷      l / b : LED / 부저      d : 디버그 로그
  h       : 도움말      1 / 2 : RGB 프리셋 (밝은 환경 / 어두운 환경)

권장 RGB 설정
  - 밝은 환경 (빛 반사): R=30, G=40, B=60~80
  - 어두운 환경:         R=60, G=40, B=30
"""

import os
import random
import sys
import time

import cv2
import numpy as np

# Raspbot 라이브러리 경로 추가
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "lib", "raspbot"))
from Raspbot_Lib import Raspbot  # noqa: E402

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from settings_panel import SettingsPanel  # noqa: E402


# ═══════════════════════════════════════════════════════════
# 1. 사용자 설정
# ═══════════════════════════════════════════════════════════
class Config:
    # 카메라 / 처리 해상도
    CAM_WIDTH = 320
    CAM_HEIGHT = 240
    PANEL_W = 320  # 대시보드 한 칸의 크기
    PANEL_H = 240
    # 대시보드는 원래 크기 그대로 표시 (패널 1칸 = 320x240, 확대/축소 없음)

    # 모터 속도 (0 ~ 255)
    SPEED_UP = 15
    SPEED_DOWN = 8

    # 라인 검출
    DETECT_VALUE = 120
    BRIGHTNESS = 32
    CONTRAST = 0
    SATURATION = 50
    DARK_CUT = 50  # 그레이 값이 이 이하면 확실한 검정 도로

    # RGB 가중치 (0~100) - B를 높이면 빛 반사 억제에 효과적
    R_WEIGHT = 30
    G_WEIGHT = 40
    B_WEIGHT = 60
    RGB_PRESETS = {
        ord("1"): ("Bright", (30, 40, 70)),
        ord("2"): ("Dark", (60, 40, 30)),
    }

    # 방향 판단 임계값 (히스토그램 합 기준)
    DIRECTION_THRESHOLD = 35000  # 좌우 차이가 이보다 크면 회전
    UP_THRESHOLD = 220000  # 좌우 평균이 이보다 작으면 막다른 길
    CENTER_CLEAR_RATIO = 0.2  # 중앙 도로선 비율이 20% 미만이면 직진

    # ROI (화면 높이의 1/1000 단위)
    ROI_TOP = 695
    ROI_BOTTOM = 812

    # 서보 기본 각도
    SERVO_1 = 95  # 좌우 (0~180)
    SERVO_2 = 0  # 상하 (0~110)

    # 기능 ON/OFF
    USE_LED = True
    USE_BEEP = True
    BEEP_ON_START = True
    DEBUG_LOG = True
    LOG_EVERY_N_FRAMES = 10


SETTINGS_WIN = "Camera Settings"
DASHBOARD_WIN = "Raspbot Dashboard"

# 색상 (BGR)
GREEN = (0, 220, 0)
YELLOW = (0, 220, 255)
RED = (0, 0, 255)
BLUE = (255, 140, 0)
WHITE = (255, 255, 255)
GRAY = (160, 160, 160)
DARK = (30, 30, 30)

FONT = cv2.FONT_HERSHEY_SIMPLEX


class RobotState:
    """실행 중 바뀌는 상태값 모음 (전역 변수 대신 사용)"""

    def __init__(self):
        self.motor_enabled = True
        self.led_on = Config.USE_LED  # l: LED 바(WS2812) ON/OFF
        self.led_color = None        # 현재 LED 바 색 번호 (None = 꺼짐)
        self.beep_on = False
        self.debug_log = Config.DEBUG_LOG
        self.frame_count = 0
        self.fps = 0.0
        self.last_camera_params = None
        self.last_servo = (None, None)
        self.paused = False          # P: 주행 일시정지 (화면은 계속)
        self.show_help = False       # H: 도움말 오버레이
        self.last_dashboard = None   # S: 스냅샷 저장용


# ═══════════════════════════════════════════════════════════
# 2. 하드웨어 초기화 / 종료
# ═══════════════════════════════════════════════════════════
def print_step(title):
    print("=" * 55)
    print(f"  {title}")
    print("=" * 55)


def init_robot():
    try:
        bot = Raspbot()
        print("[OK] Raspbot initialized")
        return bot
    except Exception as e:
        print(f"[ERROR] Raspbot init failed: {e}")
        sys.exit(1)


def init_camera():
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, Config.CAM_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, Config.CAM_HEIGHT)
    cap.set(cv2.CAP_PROP_BRIGHTNESS, Config.BRIGHTNESS)
    cap.set(cv2.CAP_PROP_CONTRAST, Config.CONTRAST)
    cap.set(cv2.CAP_PROP_SATURATION, Config.SATURATION)

    ret, frame = cap.read()
    if not ret or frame is None:
        cap.release()
        raise RuntimeError("Cannot read frame from camera (/dev/video0)")

    h, w = frame.shape[:2]
    print(f"[OK] Camera initialized ({w}x{h})")
    return cap


def beep(bot, times=1, on=0.15, off=0.1):
    if not Config.USE_BEEP:
        return
    for _ in range(times):
        bot.Ctrl_BEEP_Switch(1)
        time.sleep(on)
        bot.Ctrl_BEEP_Switch(0)
        time.sleep(off)


def reset_hardware(bot):
    bot.Ctrl_WQ2812_ALL(0, 0)
    bot.Ctrl_BEEP_Switch(0)
    bot.Ctrl_Servo(1, Config.SERVO_1)
    bot.Ctrl_Servo(2, Config.SERVO_2)
    for i in range(4):
        bot.Ctrl_Muto(i, 0)
    if Config.BEEP_ON_START:
        beep(bot, times=1, on=0.2, off=0)
    print("[OK] LED/Beep off, servos centered, motors stopped")


def cleanup(bot, cap):
    print_step("Cleaning up")
    try:
        for i in range(4):
            bot.Ctrl_Muto(i, 0)
        bot.Ctrl_WQ2812_ALL(0, 0)
        bot.Ctrl_BEEP_Switch(0)
        bot.Ctrl_Servo(1, 90)
        bot.Ctrl_Servo(2, 25)
    except Exception as e:
        print(f"[WARN] Hardware cleanup error: {e}")
    cap.release()
    cv2.destroyAllWindows()
    print("[OK] Motors stopped, camera released, windows closed")


# ═══════════════════════════════════════════════════════════
# 3. 트랙바 (실시간 파라미터 조정)
# ═══════════════════════════════════════════════════════════
# (코드에서 쓰는 키, 화면에 보이는 이름, 기본값, 최대값)
#   화면 이름은 "무엇을 / 어떻게 바뀌는지"가 보이도록 지었습니다.
TRACKBARS = [
    "Camera direction (servo)",
    ("servo_1_angle", "Cam Pan  L<->R deg", Config.SERVO_1, 180),
    ("servo_2_angle", "Cam Tilt Dn<->Up deg", Config.SERVO_2, 110),
    "Look area (ROI)",
    ("roi_top_y", "Look Area Top", Config.ROI_TOP, 1000),
    ("roi_bottom_y", "Look Area Bottom", Config.ROI_BOTTOM, 1000),
    "Line detection",
    ("detect_value", "Line Brightness Cut", Config.DETECT_VALUE, 150),
    "RGB filter (reflection)",
    ("r_weight", "RGB Filter  R weight", Config.R_WEIGHT, 100),
    ("g_weight", "RGB Filter  G weight", Config.G_WEIGHT, 100),
    ("b_weight", "RGB Filter  B weight", Config.B_WEIGHT, 100),
    "Decision thresholds",
    ("direction_threshold", "Turn if L-R diff >", Config.DIRECTION_THRESHOLD, 500000),
    ("up_threshold", "Dead End if avg <", Config.UP_THRESHOLD, 500000),
    "Motor speed",
    ("motor_up_speed", "Speed Fast(straight)", Config.SPEED_UP, 255),
    ("motor_down_speed", "Speed Slow(turn)", Config.SPEED_DOWN, 255),
    "Camera image",
    ("brightness", "Cam Brightness", Config.BRIGHTNESS, 100),
    ("contrast", "Cam Contrast", Config.CONTRAST, 100),
    ("saturation", "Cam Color(Saturation)", Config.SATURATION, 100),
    ("gain", "Cam Gain(Sensitivity)", 0, 100),
]


SETTINGS_PANEL = None  # setup_windows()에서 생성


def setup_windows():
    global SETTINGS_PANEL
    # 설정 트랙바는 별도 창 ("Camera Settings"), 대시보드는 영상만 표시
    SETTINGS_PANEL = SettingsPanel(SETTINGS_WIN, TRACKBARS)
    cv2.resizeWindow(SETTINGS_WIN, 500, 650)
    # AUTOSIZE: 이미지 크기 = 창 크기 (여백 없이 꽉 채움), GUI_NORMAL: Qt 툴바/상태바 숨김
    cv2.namedWindow(DASHBOARD_WIN, cv2.WINDOW_AUTOSIZE | cv2.WINDOW_GUI_NORMAL)
    win_w = Config.PANEL_W * 2
    # 한 화면에 나란히 배치: 왼쪽 = 대시보드, 오른쪽 = 설정 창 (겹치지 않게)
    cv2.moveWindow(DASHBOARD_WIN, 0, 0)
    cv2.moveWindow(SETTINGS_WIN, win_w + 10, 0)
    print("[OK] Windows and settings panel ready")


def read_params():
    """설정 패널 값을 딕셔너리로 반환 (예: params['detect_value'])"""
    return SETTINGS_PANEL.all()


def apply_camera_params(cap, params, state):
    """카메라 설정은 값이 바뀌었을 때만 적용 (매 프레임 set 하면 느려짐)"""
    cam = (params["brightness"], params["contrast"], params["saturation"], params["gain"])
    if cam == state.last_camera_params:
        return
    cap.set(cv2.CAP_PROP_BRIGHTNESS, cam[0])
    cap.set(cv2.CAP_PROP_CONTRAST, cam[1])
    cap.set(cv2.CAP_PROP_SATURATION, cam[2])
    cap.set(cv2.CAP_PROP_GAIN, cam[3])
    state.last_camera_params = cam


def apply_servo_params(bot, params, state):
    """서보도 값이 바뀌었을 때만 명령 전송"""
    servo = (params["servo_1_angle"], min(params["servo_2_angle"], 110))
    if servo == state.last_servo:
        return
    bot.Ctrl_Servo(1, servo[0])
    bot.Ctrl_Servo(2, servo[1])
    state.last_servo = servo


# ═══════════════════════════════════════════════════════════
# 4. 영상 처리 (Vision Pipeline)
# ═══════════════════════════════════════════════════════════
def compute_roi(frame_w, frame_h, roi_top, roi_bottom, margin=10):
    """① ROI 사다리꼴(여기서는 사각형) 꼭짓점 계산"""
    top_y = int(np.clip(roi_top * frame_h / 1000, 0, frame_h - 1))
    bottom_y = int(np.clip(roi_bottom * frame_h / 1000, 0, frame_h - 1))
    if top_y >= bottom_y:
        top_y = max(0, bottom_y - 50)
    pts = np.float32(
        [
            [margin, bottom_y],
            [frame_w - margin, bottom_y],
            [frame_w - margin, top_y],
            [margin, top_y],
        ]
    )
    return pts, top_y, bottom_y


def warp_to_birdseye(frame, pts_src, out_w, out_h):
    """② 원근 변환: ROI 영역을 위에서 내려다본 이미지로 펼침"""
    pts_dst = np.float32([[0, out_h], [out_w, out_h], [out_w, 0], [0, 0]])
    matrix = cv2.getPerspectiveTransform(pts_src, pts_dst)
    return cv2.warpPerspective(frame, matrix, (out_w, out_h))


def weighted_gray(color_img, r_w, g_w, b_w):
    """
    ③ RGB 가중 그레이스케일 (빛 반사 필터링)
      gray = R*r_w + G*g_w + B*b_w   (가중치 0~100 → 0~1)
      - B 가중치↑ → 반사광(주로 붉은/노란 조명)이 덜 밝게 보임
      - 가중치 합이 100%를 넘으면 전체가 밝아지므로 주의
    """
    b, g, r = cv2.split(color_img.astype(np.float32))
    gray = r * (r_w / 100.0) + g * (g_w / 100.0) + b * (b_w / 100.0)
    return np.clip(gray, 0, 255).astype(np.uint8)


def detect_road_lines(color_img, gray, detect_value):
    """
    ④ 도로선 마스크 만들기
      - 빨간색 선 (HSV 색상 0~10, 170~180)
      - 밝은 회색/흰색 선 (RGB 가중 그레이 기준, 검정 도로는 제외)
      결과: 도로선 = 255(흰색), 도로 = 0(검정)
    """
    hsv = cv2.cvtColor(color_img, cv2.COLOR_BGR2HSV)
    mask_red = cv2.inRange(hsv, (0, 70, 50), (10, 255, 255)) | cv2.inRange(
        hsv, (170, 70, 50), (180, 255, 255)
    )

    bright_threshold = max(detect_value - 30, 80, Config.DARK_CUT)
    _, mask_gray = cv2.threshold(gray, bright_threshold, 255, cv2.THRESH_BINARY)

    mask = cv2.bitwise_or(mask_red, mask_gray)

    kernel = np.ones((3, 3), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    return mask


def analyze_zones(mask):
    """
    ④ 마스크를 세로 3등분하여 각 구역의 도로선 양 계산
      sum   : 흰 픽셀 값의 합 (트랙바 임계값과 비교하는 값)
      ratio : 구역 안에서 도로선이 차지하는 비율 (0.0 ~ 1.0)
              → 낮을수록 주행 가능
    """
    h, w = mask.shape[:2]
    column_sum = np.sum(mask, axis=0)  # 열 별 히스토그램
    bounds = [(0, w // 3), (w // 3, 2 * w // 3), (2 * w // 3, w)]

    zones = {}
    for name, (x0, x1) in zip(("left", "center", "right"), bounds):
        s = int(np.sum(column_sum[x0:x1]))
        zones[name] = {"sum": s, "ratio": s / ((x1 - x0) * h * 255)}
    zones["histogram"] = column_sum
    return zones


# ═══════════════════════════════════════════════════════════
# 5. 방향 결정
# ═══════════════════════════════════════════════════════════
def decide_direction(zones, direction_threshold, up_threshold):
    """
    ⑤ 우선순위에 따라 방향 결정

      1) |R - L| > Direction_Threshold  → 도로선이 적은 쪽으로 회전
      2) 중앙 비율 < CENTER_CLEAR_RATIO  → 직진
      3) (L + R) / 2 < Up_Threshold     → 막다른 길: 랜덤 회전
      4) 그 외                           → 직진

    Returns: (direction, reason)
    """
    left = zones["left"]["sum"]
    right = zones["right"]["sum"]
    center_ratio = zones["center"]["ratio"]

    diff = right - left
    if abs(diff) > direction_threshold:
        direction = "LEFT" if diff > 0 else "RIGHT"
        return direction, f"1) |R-L|={abs(diff)} > {direction_threshold}"

    if center_ratio < Config.CENTER_CLEAR_RATIO:
        return "UP", f"2) center {center_ratio:.0%} < {Config.CENTER_CLEAR_RATIO:.0%}"

    avg = (left + right) // 2
    if avg < up_threshold:
        return random.choice(["LEFT", "RIGHT"]), f"3) DEAD END avg={avg} < {up_threshold}"

    return "UP", "4) default straight"


# ═══════════════════════════════════════════════════════════
# 6. 차량 제어
# ═══════════════════════════════════════════════════════════
def set_motors(bot, state, m0, m1, m2, m3):
    if not state.motor_enabled:
        m0 = m1 = m2 = m3 = 0
    for i, speed in enumerate((m0, m1, m2, m3)):
        bot.Ctrl_Muto(i, speed)


def stop_car(bot, state):
    set_motors(bot, state, 0, 0, 0, 0)


def drive(bot, state, direction, up_speed, down_speed):
    """⑥ 방향에 따라 모터와 LED 제어"""
    if direction == "UP":
        set_motors(bot, state, up_speed, up_speed, up_speed, up_speed)
        led_mode = 1
    elif direction == "LEFT":
        set_motors(bot, state, -down_speed, -down_speed, up_speed, up_speed)
        led_mode = 3
    elif direction == "RIGHT":
        set_motors(bot, state, up_speed, up_speed, -down_speed, -down_speed)
        led_mode = 3
    else:
        stop_car(bot, state)
        return
    set_led_bar(bot, state, led_mode if state.motor_enabled else None)


# LED 바 색 번호 → 화면 표시용 (이름, BGR)
LED_COLORS = {0: ("RED", (0, 0, 255)), 1: ("GREEN", (0, 220, 0)), 2: ("BLUE", (255, 80, 0)),
              3: ("YELLOW", (0, 220, 255)), 4: ("PURPLE", (200, 0, 200)),
              5: ("CYAN", (255, 220, 0)), 6: ("WHITE", (255, 255, 255))}


def set_led_bar(bot, state, color):
    """LED 바 색 설정 (l 로 꺼져 있거나 color=None 이면 끔). 바뀔 때만 명령 전송"""
    if not state.led_on:
        color = None
    if color == state.led_color:
        return
    if color is None:
        bot.Ctrl_WQ2812_ALL(0, 0)
    else:
        bot.Ctrl_WQ2812_ALL(1, color)
    state.led_color = color


# ═══════════════════════════════════════════════════════════
# 7. 대시보드 UI (교육용 시각화)
# ═══════════════════════════════════════════════════════════
def draw_label(img, text, step_color=YELLOW):
    """패널 상단에 단계 제목 띠 그리기"""
    cv2.rectangle(img, (0, 0), (img.shape[1], 22), DARK, -1)
    cv2.putText(img, text, (6, 16), FONT, 0.5, step_color, 1, cv2.LINE_AA)
    return img


def fit_panel(img):
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    return cv2.resize(img, (Config.PANEL_W, Config.PANEL_H))


def panel_camera(frame, pts_src, top_y, bottom_y):
    """① 원본 영상 + ROI 영역 표시"""
    img = frame.copy()
    overlay = img.copy()
    cv2.fillPoly(overlay, [pts_src.astype(np.int32)], (0, 255, 0))
    cv2.addWeighted(overlay, 0.25, img, 0.75, 0, img)
    cv2.polylines(img, [pts_src.astype(np.int32)], True, GREEN, 2)
    img = fit_panel(img)
    draw_label(img, "1. Camera + ROI (green)")
    cv2.putText(img, f"ROI y: {top_y} ~ {bottom_y}", (6, Config.PANEL_H - 8),
                FONT, 0.45, WHITE, 1, cv2.LINE_AA)
    return img


def panel_gray(gray, params):
    """③ RGB 가중 그레이 + 검출 기준선 이상(=선 후보) 영역을 주황으로 표시"""
    img = fit_panel(gray)
    cut = max(params["detect_value"] - 30, 80, Config.DARK_CUT)
    hot = cv2.resize(gray, (Config.PANEL_W, Config.PANEL_H)) > cut
    img[hot] = (0.6 * img[hot] + 0.4 * np.array([0, 140, 255])).astype(np.uint8)
    draw_label(img, "2. RGB weighted gray")
    cv2.putText(img, f"orange = gray > {cut}", (6, Config.PANEL_H - 8),
                FONT, 0.45, (0, 140, 255), 1, cv2.LINE_AA)
    return img


def panel_mask(mask, zones, direction):
    """③ 도로선 마스크 + 3구역 색칠 (선택된 구역 강조)"""
    img = fit_panel(mask)
    w, h = Config.PANEL_W, Config.PANEL_H
    chosen = {"LEFT": 0, "UP": 1, "RIGHT": 2}.get(direction)

    overlay = img.copy()
    for i in range(3):
        x0, x1 = i * w // 3, (i + 1) * w // 3
        color = GREEN if i == chosen else (90, 60, 0)
        cv2.rectangle(overlay, (x0, 22), (x1, h), color, -1)
    cv2.addWeighted(overlay, 0.25, img, 0.75, 0, img)

    for x in (w // 3, 2 * w // 3):
        cv2.line(img, (x, 22), (x, h), BLUE, 2)

    for i, name in enumerate(("left", "center", "right")):
        cx = i * w // 3 + w // 6
        text = f"{zones[name]['ratio']:.0%}"
        (tw, _), _ = cv2.getTextSize(text, FONT, 0.6, 2)
        cv2.putText(img, text, (cx - tw // 2, h - 10), FONT, 0.6, YELLOW, 2, cv2.LINE_AA)

    return draw_label(img, "3. Road-line mask (white=line)")


def draw_arrow(img, direction, center, size=38):
    cx, cy = center
    color = GREEN if direction == "UP" else YELLOW
    if direction == "UP":
        start, end = (cx, cy + size), (cx, cy - size)
    elif direction == "LEFT":
        start, end = (cx + size, cy), (cx - size, cy)
    else:
        start, end = (cx - size, cy), (cx + size, cy)
    cv2.arrowedLine(img, start, end, color, 8, tipLength=0.45)


RULES = [
    "1  |R-L| > DirTh   -> turn",
    "2  C < 20%         -> straight",
    "3  avg(L,R) < UpTh -> dead end",
    "4  otherwise       -> straight",
]


def ratio_color(ratio):
    """도로선 비율에 따른 색: 초록(주행 가능) / 노랑 / 빨강(막힘)"""
    if ratio < Config.CENTER_CLEAR_RATIO:
        return GREEN
    return YELLOW if ratio < 0.5 else RED


def draw_zone_bars(img, zones, x0=10, top=48, bottom=118):
    """구역별 도로선 비율 막대 + 퍼센트 숫자 + 20% 기준선"""
    max_bar = bottom - top
    bar_w, gap = 38, 18
    for i, name in enumerate(("left", "center", "right")):
        ratio = zones[name]["ratio"]
        x = x0 + i * (bar_w + gap)
        bar_h = int(min(ratio, 1.0) * max_bar)
        cv2.rectangle(img, (x, top), (x + bar_w, bottom), (70, 70, 70), 1)
        cv2.rectangle(img, (x, bottom - bar_h), (x + bar_w, bottom), ratio_color(ratio), -1)
        pct = f"{ratio:.0%}"
        (tw, _), _ = cv2.getTextSize(pct, FONT, 0.42, 1)
        cv2.putText(img, pct, (x + (bar_w - tw) // 2, top - 5), FONT, 0.42, WHITE, 1, cv2.LINE_AA)
        cv2.putText(img, name[0].upper(), (x + 13, bottom + 15), FONT, 0.5, GRAY, 1, cv2.LINE_AA)

    # 직진 기준선 (20%)
    clear_y = bottom - int(Config.CENTER_CLEAR_RATIO * max_bar)
    right_end = x0 + 3 * bar_w + 2 * gap
    for xs in range(x0 - 4, right_end + 4, 8):  # 점선
        cv2.line(img, (xs, clear_y), (xs + 4, clear_y), (0, 200, 0), 1)
    cv2.putText(img, "20%", (right_end + 4, clear_y + 4), FONT, 0.35, (0, 200, 0), 1, cv2.LINE_AA)


def draw_balance_gauge(img, diff, threshold, y=152, x0=12, x1=308):
    """
    좌우 균형 게이지 (R - L)
      가운데 회색 구간 = |R-L| <= DirTh (회전 안 함)
      마커가 회색 구간을 벗어나면 회전
    """
    cx = (x0 + x1) // 2
    half = (x1 - x0) // 2
    span = max(2 * threshold, abs(diff) * 1.1, 1)  # 화면 스케일
    th_px = int(threshold / span * half)

    cv2.putText(img, "L <", (x0, y - 8), FONT, 0.38, GRAY, 1, cv2.LINE_AA)
    cv2.putText(img, "> R  lines balance", (x1 - 112, y - 8), FONT, 0.38, GRAY, 1, cv2.LINE_AA)
    cv2.rectangle(img, (x0, y), (x1, y + 10), (0, 90, 120), -1)          # 회전 구간
    cv2.rectangle(img, (cx - th_px, y), (cx + th_px, y + 10), (90, 90, 90), -1)  # 직진 구간
    cv2.line(img, (cx, y - 2), (cx, y + 12), WHITE, 1)

    mx = int(cx + np.clip(diff / span, -1, 1) * half)
    turning = abs(diff) > threshold
    color = YELLOW if turning else WHITE
    tri = np.array([[mx, y + 11], [mx - 6, y + 21], [mx + 6, y + 21]], np.int32)
    cv2.fillPoly(img, [tri], color)
    label = f"R-L = {diff:+,}   (DirTh {threshold:,})"
    cv2.putText(img, label, (x0, y + 34), FONT, 0.38, color, 1, cv2.LINE_AA)


def draw_rule_list(img, fired, y=200):
    """규칙 1~4 중 이번 프레임에서 적용된 규칙만 강조 (2열 배치)"""
    for i, text in enumerate(RULES):
        col, row = i % 2, i // 2
        x, yy = 8 + col * 158, y + row * 16
        active = (i + 1) == fired
        if active:
            cv2.rectangle(img, (x - 3, yy - 11), (x + 152, yy + 4), (0, 90, 0), -1)
        short = text.split("->")[0].strip()
        cv2.putText(img, short, (x, yy), FONT, 0.36, WHITE if active else (110, 110, 110),
                    1, cv2.LINE_AA)


def panel_analysis(zones, direction, reason, params):
    """④ 분석 패널: 구역 막대 / 결정 방향 / 좌우 균형 게이지 / 규칙 목록"""
    w, h = Config.PANEL_W, Config.PANEL_H
    img = np.full((h, w, 3), 22, np.uint8)
    draw_label(img, "4. Zone analysis -> Decision")

    draw_zone_bars(img, zones)

    # 결정 방향 카드
    dir_color = GREEN if direction == "UP" else YELLOW
    cv2.rectangle(img, (200, 30), (310, 132), (50, 50, 50), -1)
    cv2.rectangle(img, (200, 30), (310, 132), dir_color, 1)
    draw_arrow(img, direction, (255, 72), size=26)
    label = "STRAIGHT" if direction == "UP" else direction
    (tw, _), _ = cv2.getTextSize(label, FONT, 0.55, 2)
    cv2.putText(img, label, (255 - tw // 2, 122), FONT, 0.55, dir_color, 2, cv2.LINE_AA)

    diff = zones["right"]["sum"] - zones["left"]["sum"]
    draw_balance_gauge(img, diff, params["direction_threshold"])

    fired = int(reason[0]) if reason[:1].isdigit() else 0
    draw_rule_list(img, fired)
    return img


HIST_H = 80  # 히스토그램 그래프 높이


def histogram_strip(histogram, width, height=HIST_H):
    """열 히스토그램 그래프: 도로선이 많은 열일수록 막대가 높음"""
    img = np.full((height, width, 3), 25, np.uint8)
    if len(histogram):
        hist = cv2.resize(histogram.astype(np.float32).reshape(1, -1), (width, 1)).ravel()
        peak = max(float(hist.max()), 1.0)
        third = width // 3
        for x, v in enumerate(hist):
            color = GREEN if third <= x < 2 * third else BLUE
            cv2.line(img, (x, height - 1), (x, height - 1 - int(v / peak * (height - 22))), color, 1)
        for x in (third, 2 * third):
            cv2.line(img, (x, 18), (x, height), RED, 1)
    cv2.putText(img, "5. Column histogram (high = more road line)", (6, 14),
                FONT, 0.42, YELLOW, 1, cv2.LINE_AA)
    return img


HELP_LINES = [
    "HELP",
    "ESC / q : quit",
    "SPACE   : motor ON/OFF",
    "p       : pause driving (screen keeps running)",
    "s       : save snapshot (snapshots/*.png)",
    "l / b   : LED bar / beeper toggle",
    "d       : debug log toggle",
    "1 / 2   : RGB preset  Bright(30/40/70) / Dark(60/40/30)",
    "h       : close help",
]


def help_overlay(img):
    """도움말 오버레이 (h 키)"""
    x0, y0, x1 = 60, 40, img.shape[1] - 60
    y1 = y0 + 30 + 26 * len(HELP_LINES)
    overlay = img.copy()
    cv2.rectangle(overlay, (x0, y0), (x1, y1), DARK, -1)
    cv2.addWeighted(overlay, 0.85, img, 0.15, 0, img)
    for i, t in enumerate(HELP_LINES):
        cv2.putText(img, t, (x0 + 20, y0 + 30 + i * 26), FONT, 0.6 if i == 0 else 0.5,
                    YELLOW if i == 0 else WHITE, 2 if i == 0 else 1, cv2.LINE_AA)
    return img


def status_bar(state, params, width):
    """하단 상태 바: 모터/LED/속도/FPS + 단축키 안내"""
    bar = np.full((60, width, 3), 45, np.uint8)
    if state.paused:
        motor_txt, motor_col = "PAUSED", (0, 165, 255)
    else:
        motor_txt = "MOTOR ON" if state.motor_enabled else "MOTOR OFF"
        motor_col = GREEN if state.motor_enabled else RED
    cv2.putText(bar, motor_txt, (10, 24), FONT, 0.6, motor_col, 2, cv2.LINE_AA)
    # LED 바 표시: 실제 켜진 색의 막대 8칸 (꺼지면 어두운 칸)
    lx = 140
    cv2.putText(bar, "LED", (lx, 24), FONT, 0.45, WHITE, 1, cv2.LINE_AA)
    name, col = LED_COLORS.get(state.led_color, ("OFF", (70, 70, 70)))
    for i in range(8):
        x = lx + 34 + i * 11
        cv2.rectangle(bar, (x, 12), (x + 8, 26), col, -1)
    cv2.putText(bar, name if state.led_on else "OFF", (lx + 126, 24), FONT, 0.45,
                col if state.led_on else GRAY, 1, cv2.LINE_AA)
    info = (f"Speed up/down {params['motor_up_speed']}/{params['motor_down_speed']} | "
            f"RGB {params['r_weight']}/{params['g_weight']}/{params['b_weight']} | "
            f"FPS {state.fps:.1f} | Frame {state.frame_count}")
    cv2.putText(bar, info, (lx + 190, 24), FONT, 0.38, WHITE, 1, cv2.LINE_AA)
    keys = "[ESC/q] quit [SPACE] motor [p] pause [s] snap [l] LED [b] beep [d] log [1/2] RGB preset [h] help"
    cv2.putText(bar, keys, (10, 50), FONT, 0.45, GRAY, 1, cv2.LINE_AA)
    return bar


def build_dashboard(frame, pts_src, top_y, bottom_y, warped, gray, mask,
                    zones, direction, reason, params, state):
    """⑦ 4개 패널 + 히스토그램 + 상태 바를 하나의 이미지로 합침"""
    top = np.hstack([panel_camera(frame, pts_src, top_y, bottom_y),
                     panel_gray(gray, params)])
    bottom = np.hstack([panel_mask(mask, zones, direction),
                        panel_analysis(zones, direction, reason, params)])
    grid = np.vstack([top, bottom])
    dash = np.vstack([grid, histogram_strip(zones["histogram"], grid.shape[1]),
                      status_bar(state, params, grid.shape[1])])
    return help_overlay(dash) if state.show_help else dash


# ═══════════════════════════════════════════════════════════
# 8. 키보드 / 로그
# ═══════════════════════════════════════════════════════════
def handle_key(bot, state):
    """Returns False 이면 종료"""
    key = cv2.waitKey(1) & 0xFF
    if key in (27, ord("q")):
        return False
    if key == 32:
        state.motor_enabled = not state.motor_enabled
        print(f"\n>>> Motor {'ENABLED' if state.motor_enabled else 'DISABLED'}")
        if not state.motor_enabled:
            stop_car(bot, state)
    elif key == ord("l"):
        state.led_on = not state.led_on
        set_led_bar(bot, state, None)  # 끄기 (켤 때는 다음 프레임에 주행 색으로 켜짐)
        print(f">>> LED bar {'ON' if state.led_on else 'OFF'}")
    elif key == ord("b"):
        state.beep_on = not state.beep_on
        bot.Ctrl_BEEP_Switch(1 if state.beep_on else 0)
        print(f">>> Beep {'ON' if state.beep_on else 'OFF'}")
    elif key == ord("p"):
        state.paused = not state.paused
        if state.paused:
            stop_car(bot, state)
            set_led_bar(bot, state, None)
        print(f">>> Driving {'PAUSED' if state.paused else 'RESUMED'}")
    elif key == ord("h"):
        state.show_help = not state.show_help
    elif key == ord("s") and state.last_dashboard is not None:
        out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "snapshots")
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, time.strftime("dash_%Y%m%d_%H%M%S.png"))
        cv2.imwrite(path, state.last_dashboard)
        print(f">>> Snapshot saved: {path}")
    elif key in Config.RGB_PRESETS:
        name, (r, g, b) = Config.RGB_PRESETS[key]
        for k, v in (("r_weight", r), ("g_weight", g), ("b_weight", b)):
            SETTINGS_PANEL.set(k, v)
        print(f">>> RGB preset '{name}': R{r} G{g} B{b}")
    elif key == ord("d"):
        state.debug_log = not state.debug_log
        print(f">>> Debug log {'ON' if state.debug_log else 'OFF'}")
    return True


def log_frame(state, zones, direction, reason):
    if not state.debug_log or state.frame_count % Config.LOG_EVERY_N_FRAMES:
        return
    z = zones
    print(f"[#{state.frame_count:05d}] {direction:<5} | "
          f"L {z['left']['ratio']:.0%}  C {z['center']['ratio']:.0%}  R {z['right']['ratio']:.0%} | "
          f"{reason} | FPS {state.fps:.1f}")


# ═══════════════════════════════════════════════════════════
# 9. 한 프레임 처리 + 메인 루프
# ═══════════════════════════════════════════════════════════
def process_one_frame(bot, cap, state):
    """카메라 1프레임을 읽어 ①~⑦ 전체 과정을 수행. 실패 시 False"""
    params = read_params()
    apply_camera_params(cap, params, state)
    apply_servo_params(bot, params, state)

    ret, frame = cap.read()
    if not ret:
        print("[ERROR] Cannot read frame from camera")
        return False

    h, w = frame.shape[:2]
    pts_src, top_y, bottom_y = compute_roi(w, h, params["roi_top_y"], params["roi_bottom_y"])
    warped = warp_to_birdseye(frame, pts_src, Config.CAM_WIDTH, Config.CAM_HEIGHT)
    gray = weighted_gray(warped, params["r_weight"], params["g_weight"], params["b_weight"])
    mask = detect_road_lines(warped, gray, params["detect_value"])
    zones = analyze_zones(mask)

    direction, reason = decide_direction(
        zones, params["direction_threshold"], params["up_threshold"])
    if state.paused:
        stop_car(bot, state)
    else:
        if reason.startswith("3)"):
            beep(bot, times=3)  # 막다른 길 경고음
        drive(bot, state, direction, params["motor_up_speed"], params["motor_down_speed"])

    dashboard = build_dashboard(frame, pts_src, top_y, bottom_y, warped, gray, mask,
                                zones, direction, reason, params, state)
    dashboard = SETTINGS_PANEL.compose(dashboard)
    state.last_dashboard = dashboard
    cv2.imshow(DASHBOARD_WIN, dashboard)
    log_frame(state, zones, direction, reason)
    return True


def main():
    print_step("STEP 1: Hardware init")
    bot = init_robot()
    try:
        cap = init_camera()
    except Exception as e:
        print(f"[ERROR] {e}")
        sys.exit(1)
    reset_hardware(bot)

    print_step("STEP 2: UI setup")
    setup_windows()

    print_step("STEP 3: Main loop  (ESC/q quit, SPACE motor on/off)")
    state = RobotState()
    t0 = time.time()

    try:
        while True:
            state.frame_count += 1
            if not process_one_frame(bot, cap, state):
                break

            if state.frame_count % 10 == 0:
                now = time.time()
                state.fps = 10 / (now - t0) if now > t0 else 0.0
                t0 = now

            if not handle_key(bot, state):
                print("\nExit requested")
                break
    except KeyboardInterrupt:
        print("\nInterrupted by user")
    except Exception:
        import traceback
        traceback.print_exc()
    finally:
        cleanup(bot, cap)


if __name__ == "__main__":
    main()
