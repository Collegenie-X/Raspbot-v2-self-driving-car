#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Raspbot v2 수동 조종 + 하드웨어 점검 (0번: 자율주행 전 준비 단계)

Modified: 2026-11-30

═══════════════════════════════════════════════════════════
목적
═══════════════════════════════════════════════════════════
  자율주행(1번~)을 돌리기 전에
    - 카메라 화질(밝기/대비/채도/게인)을 맞춰 보고
    - 서보 모터(카메라 방향)를 움직여 보고
    - 키보드 W A S D 키로 차를 직접 몰아 모터가 정상인지 확인합니다.

═══════════════════════════════════════════════════════════
조작 키 ("Manual Drive" 창을 클릭한 상태에서 입력)
═══════════════════════════════════════════════════════════
  W / S / A / D     : 전진 / 후진 / 좌회전 / 우회전  (방향키도 가능)
  SPACE            : 모두 정지 (모터 정지 + 부저 OFF)
  I / K            : 카메라 위 / 아래 (서보 2)
  J / L            : 카메라 왼쪽 / 오른쪽 (서보 1)
  C                : 카메라 정면으로 (서보 초기 각도)
  + / -            : 속도 올리기 / 내리기
  E                : LED 토글      B : 부저 토글
  G                : 그리드(중앙선) 표시 토글
  P                : 스냅샷 저장 (snapshots/*.png)
  ESC / Q          : 종료

  주행 방식: W A S D 를 누르면 그 방향으로 계속 움직이고,
             SPACE를 누르면 멈춥니다. (안전을 위해 먼저 바퀴를 띄우고 테스트)

  같은 창 위쪽 트랙바: 드래그해서 값 조정

"""

import os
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
    CAM_WIDTH = 320
    CAM_HEIGHT = 240
    VIEW_W = 640  # 화면에 그릴 카메라 영상 크기
    VIEW_H = 480
    DASH_SCALE = 0.8  # 창 표시 배율

    SPEED = 30  # 기본 주행 속도 (0~255)
    TURN_SPEED = 25  # 제자리 회전 속도
    SPEED_STEP = 5  # +/- 키 한 번에 바뀌는 속도

    SERVO_1 = 95  # 좌우 (0~180)
    SERVO_2 = 0  # 상하 (0~110)
    SERVO_STEP = 5  # I/J/K/L 키 한 번에 움직이는 각도

    BRIGHTNESS = 32
    CONTRAST = 0
    SATURATION = 50
    GAIN = 0


SETTINGS_WIN = "Camera Settings"
VIEW_WIN = "Manual Drive"

GREEN = (0, 220, 0)
YELLOW = (0, 220, 255)
RED = (0, 0, 255)
ORANGE = (0, 165, 255)
WHITE = (255, 255, 255)
GRAY = (160, 160, 160)
DARK = (30, 30, 30)
FONT = cv2.FONT_HERSHEY_SIMPLEX

SETTINGS_ITEMS = [
    "Motor speed",
    ("speed", "Drive speed (fwd/back)", Config.SPEED, 255),
    ("turn_speed", "Turn speed (spin)", Config.TURN_SPEED, 255),
    "Camera direction (servo)",
    ("servo_1_angle", "Cam Pan  L<->R deg", Config.SERVO_1, 180),
    ("servo_2_angle", "Cam Tilt Dn<->Up deg", Config.SERVO_2, 110),
    "Camera image",
    ("brightness", "Cam Brightness", Config.BRIGHTNESS, 100),
    ("contrast", "Cam Contrast", Config.CONTRAST, 100),
    ("saturation", "Cam Color(Saturation)", Config.SATURATION, 100),
    ("gain", "Cam Gain(Sensitivity)", Config.GAIN, 100),
]

# 방향키 코드 (OpenCV 백엔드/OS마다 달라서 여러 값을 함께 등록)
KEY_UP = {0x260000, 65362, 63232, 2490368, ord("w"), ord("W")}
KEY_DOWN = {0x280000, 65364, 63233, 2621440, ord("s"), ord("S")}
KEY_LEFT = {0x250000, 65361, 63234, 2424832, ord("a"), ord("A")}
KEY_RIGHT = {0x270000, 65363, 63235, 2555904, ord("d"), ord("D")}


class DriveState:
    """실행 중 바뀌는 상태값"""

    def __init__(self):
        self.motion = "STOP"  # STOP / FORWARD / BACKWARD / LEFT / RIGHT
        self.led_on = False
        self.beep_on = False
        self.show_grid = True
        self.fps = 0.0
        self.last_key = "-"
        self.last_camera = None
        self.last_servo = None
        self.last_view = None


# ═══════════════════════════════════════════════════════════
# 2. 하드웨어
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
    ret, frame = cap.read()
    if not ret or frame is None:
        cap.release()
        raise RuntimeError("Cannot read frame from camera (/dev/video0)")
    h, w = frame.shape[:2]
    print(f"[OK] Camera initialized ({w}x{h})")
    return cap


def set_motors(bot, m0, m1, m2, m3):
    """M0/M1 = 왼쪽 앞/뒤, M2/M3 = 오른쪽 앞/뒤"""
    for i, speed in enumerate((m0, m1, m2, m3)):
        bot.Ctrl_Muto(i, int(speed))


def apply_motion(bot, motion, speed, turn_speed):
    """현재 동작 상태를 모터 명령으로 변환"""
    if motion == "FORWARD":
        set_motors(bot, speed, speed, speed, speed)
    elif motion == "BACKWARD":
        set_motors(bot, -speed, -speed, -speed, -speed)
    elif motion == "LEFT":
        set_motors(bot, -turn_speed, -turn_speed, turn_speed, turn_speed)
    elif motion == "RIGHT":
        set_motors(bot, turn_speed, turn_speed, -turn_speed, -turn_speed)
    else:
        set_motors(bot, 0, 0, 0, 0)


def stop_all(bot, state):
    """SPACE: 모든 동작 정지 (모터 + 부저)"""
    state.motion = "STOP"
    set_motors(bot, 0, 0, 0, 0)
    state.beep_on = False
    bot.Ctrl_BEEP_Switch(0)


def apply_camera_params(cap, params, state):
    cam = (params["brightness"], params["contrast"], params["saturation"], params["gain"])
    if cam == state.last_camera:
        return
    cap.set(cv2.CAP_PROP_BRIGHTNESS, cam[0])
    cap.set(cv2.CAP_PROP_CONTRAST, cam[1])
    cap.set(cv2.CAP_PROP_SATURATION, cam[2])
    cap.set(cv2.CAP_PROP_GAIN, cam[3])
    state.last_camera = cam


def apply_servo_params(bot, params, state):
    servo = (params["servo_1_angle"], min(params["servo_2_angle"], 110))
    if servo == state.last_servo:
        return
    bot.Ctrl_Servo(1, servo[0])
    bot.Ctrl_Servo(2, servo[1])
    state.last_servo = servo


def cleanup(bot, cap):
    print_step("Cleaning up")
    try:
        set_motors(bot, 0, 0, 0, 0)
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
# 3. 화면 (카메라 + 조종 HUD + 상태 바)
# ═══════════════════════════════════════════════════════════
MOTION_COLOR = {"STOP": RED, "FORWARD": GREEN, "BACKWARD": ORANGE,
                "LEFT": YELLOW, "RIGHT": YELLOW}


def _draw_small_arrow(img, direction, x, y, color, size=7):
    """키 안에 그리는 작은 화살표 (OpenCV 글꼴에는 ↑ 기호가 없어 직접 그림)"""
    vec = {"FORWARD": (0, -1), "BACKWARD": (0, 1), "LEFT": (-1, 0), "RIGHT": (1, 0)}[direction]
    start = (x - vec[0] * size, y - vec[1] * size)
    end = (x + vec[0] * size, y + vec[1] * size)
    cv2.arrowedLine(img, start, end, color, 2, cv2.LINE_AA, tipLength=0.5)


def draw_key_guide(img, motion, right, bottom, size=44, gap=5):
    """
    화면 우하단 조작 안내:
        [ W ↑ ]
    [ A ← ][ S ↓ ][ D → ]
    [      SPACE = STOP      ]
    현재 동작 중인 키는 색으로 강조, 정지 상태면 SPACE 바가 빨간색
    """
    pad = 8
    box_w = 3 * size + 2 * gap + 2 * pad
    box_h = 18 + 2 * size + gap + 8 + 30 + 2 * pad
    bx0, by0 = right - box_w, bottom - box_h

    overlay = img.copy()
    cv2.rectangle(overlay, (bx0, by0), (right, bottom), DARK, -1)
    cv2.addWeighted(overlay, 0.75, img, 0.25, 0, img)
    cv2.putText(img, "DRIVE KEYS (arrows OK)", (bx0 + pad, by0 + pad + 10), FONT, 0.4,
                YELLOW, 1, cv2.LINE_AA)

    kx0 = bx0 + pad
    ky0 = by0 + pad + 18
    cells = {
        "FORWARD": (kx0 + size + gap, ky0, "W"),
        "LEFT": (kx0, ky0 + size + gap, "A"),
        "BACKWARD": (kx0 + size + gap, ky0 + size + gap, "S"),
        "RIGHT": (kx0 + 2 * (size + gap), ky0 + size + gap, "D"),
    }
    for name, (x0, y0, letter) in cells.items():
        active = motion == name
        fg = (0, 0, 0) if active else WHITE
        cv2.rectangle(img, (x0, y0), (x0 + size, y0 + size),
                      MOTION_COLOR[name] if active else (60, 60, 60), -1)
        cv2.rectangle(img, (x0, y0), (x0 + size, y0 + size), WHITE if active else GRAY, 1)
        cv2.putText(img, letter, (x0 + 6, y0 + 20), FONT, 0.6, fg, 2, cv2.LINE_AA)
        _draw_small_arrow(img, name, x0 + size - 14, y0 + size - 13, fg)

    # SPACE = STOP 바
    sy0 = ky0 + 2 * size + gap + 8
    sx1 = bx0 + box_w - pad
    stopped = motion == "STOP"
    cv2.rectangle(img, (kx0, sy0), (sx1, sy0 + 30), RED if stopped else (60, 60, 60), -1)
    cv2.rectangle(img, (kx0, sy0), (sx1, sy0 + 30), WHITE if stopped else GRAY, 1)
    text = "SPACE = STOP"
    (tw, _), _ = cv2.getTextSize(text, FONT, 0.55, 2)
    cv2.putText(img, text, ((kx0 + sx1 - tw) // 2, sy0 + 21), FONT, 0.55, WHITE, 2, cv2.LINE_AA)


def draw_servo_gauge(img, pan, tilt, x0=12, y0=40):
    """서보 각도 미니 게이지 (Pan 가로 / Tilt 세로)"""
    w, h = 120, 60
    overlay = img.copy()
    cv2.rectangle(overlay, (x0, y0), (x0 + w + 40, y0 + h + 30), DARK, -1)
    cv2.addWeighted(overlay, 0.7, img, 0.3, 0, img)
    cv2.putText(img, "Servo", (x0 + 6, y0 + 16), FONT, 0.45, YELLOW, 1, cv2.LINE_AA)
    # Pan: 0~180 (가로 막대, 오른쪽이 180)
    py = y0 + 34
    cv2.line(img, (x0 + 8, py), (x0 + 8 + w, py), GRAY, 3)
    px = x0 + 8 + int(w * pan / 180)
    cv2.circle(img, (px, py), 6, GREEN, -1)
    cv2.putText(img, f"Pan {pan}", (x0 + 8, py + 20), FONT, 0.4, WHITE, 1, cv2.LINE_AA)
    # Tilt: 0~110 (세로 막대, 위가 110)
    tx = x0 + w + 26
    cv2.line(img, (tx, y0 + 10), (tx, y0 + h + 20), GRAY, 3)
    ty = y0 + h + 20 - int((h + 10) * tilt / 110)
    cv2.circle(img, (tx, ty), 6, GREEN, -1)
    cv2.putText(img, f"{tilt}", (tx - 12, y0 + h + 30 + 12), FONT, 0.4, WHITE, 1, cv2.LINE_AA)


def build_view(frame, state, params):
    view = cv2.resize(frame, (Config.VIEW_W, Config.VIEW_H))
    w, h = Config.VIEW_W, Config.VIEW_H

    # 제목 띠
    cv2.rectangle(view, (0, 0), (w, 26), DARK, -1)
    cv2.putText(view, "0. Manual drive + hardware check", (8, 18), FONT, 0.55, YELLOW, 1, cv2.LINE_AA)

    # 그리드 (카메라 중앙/3등분 확인용)
    if state.show_grid:
        for x in (w // 3, 2 * w // 3):
            cv2.line(view, (x, 26), (x, h), (255, 140, 0), 1)
        cv2.line(view, (w // 2 - 15, h // 2), (w // 2 + 15, h // 2), WHITE, 1)
        cv2.line(view, (w // 2, h // 2 - 15), (w // 2, h // 2 + 15), WHITE, 1)

    # 현재 동작 표시
    color = MOTION_COLOR[state.motion]
    (tw, _), _ = cv2.getTextSize(state.motion, FONT, 0.9, 2)
    overlay = view.copy()
    cv2.rectangle(overlay, (w - tw - 30, 34), (w - 8, 72), DARK, -1)
    cv2.addWeighted(overlay, 0.7, view, 0.3, 0, view)
    cv2.putText(view, state.motion, (w - tw - 19, 63), FONT, 0.9, color, 2, cv2.LINE_AA)

    draw_servo_gauge(view, params["servo_1_angle"], params["servo_2_angle"])
    draw_key_guide(view, state.motion, w - 10, h - 10)
    return view


def status_bar(state, params, width):
    bar = np.full((62, width, 3), 45, np.uint8)
    info = (f"Speed {params['speed']} | Turn {params['turn_speed']} | "
            f"LED {'ON' if state.led_on else 'OFF'} | Beep {'ON' if state.beep_on else 'OFF'} | "
            f"FPS {state.fps:.1f} | Key {state.last_key}")
    cv2.putText(bar, info, (10, 24), FONT, 0.5, WHITE, 1, cv2.LINE_AA)
    keys = ("[W A S D] drive [SPACE] STOP [I/K/J/L] servo [C] center "
            "[+/-] speed [E] LED [B] beep [G] grid [P] snap [ESC/Q] quit")
    cv2.putText(bar, keys, (10, 50), FONT, 0.38, GRAY, 1, cv2.LINE_AA)
    return bar


# ═══════════════════════════════════════════════════════════
# 4. 키보드 처리
# ═══════════════════════════════════════════════════════════
def handle_key(bot, panel, state):
    """Returns False 이면 종료"""
    key = cv2.waitKeyEx(1)
    if key == -1:
        return True
    low = key & 0xFF
    state.last_key = chr(low) if 32 < low < 127 and key < 256 else str(key)

    if low == 27 or key in (ord("q"), ord("Q")):
        return False
    if key == 32:
        stop_all(bot, state)
        state.last_key = "SPACE"
        print(">>> STOP ALL")
    elif key in KEY_UP:
        state.motion = "FORWARD"
    elif key in KEY_DOWN:
        state.motion = "BACKWARD"
    elif key in KEY_LEFT:
        state.motion = "LEFT"
    elif key in KEY_RIGHT:
        state.motion = "RIGHT"
    elif key in (ord("i"), ord("I")):
        panel.set("servo_2_angle", panel.get("servo_2_angle") + Config.SERVO_STEP)
    elif key in (ord("k"), ord("K")):
        panel.set("servo_2_angle", panel.get("servo_2_angle") - Config.SERVO_STEP)
    elif key in (ord("j"), ord("J")):
        panel.set("servo_1_angle", panel.get("servo_1_angle") + Config.SERVO_STEP)
    elif key in (ord("l"), ord("L")):
        panel.set("servo_1_angle", panel.get("servo_1_angle") - Config.SERVO_STEP)
    elif key in (ord("c"), ord("C")):
        panel.set("servo_1_angle", Config.SERVO_1)
        panel.set("servo_2_angle", Config.SERVO_2)
    elif key in (ord("+"), ord("=")):
        panel.set("speed", panel.get("speed") + Config.SPEED_STEP)
        panel.set("turn_speed", panel.get("turn_speed") + Config.SPEED_STEP)
    elif key in (ord("-"), ord("_")):
        panel.set("speed", panel.get("speed") - Config.SPEED_STEP)
        panel.set("turn_speed", panel.get("turn_speed") - Config.SPEED_STEP)
    elif key in (ord("e"), ord("E")):
        state.led_on = not state.led_on
        bot.Ctrl_WQ2812_ALL(1 if state.led_on else 0, 2 if state.led_on else 0)
    elif key in (ord("b"), ord("B")):
        state.beep_on = not state.beep_on
        bot.Ctrl_BEEP_Switch(1 if state.beep_on else 0)
    elif key in (ord("g"), ord("G")):
        state.show_grid = not state.show_grid
    elif key in (ord("p"), ord("P")) and state.last_view is not None:
        out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "snapshots")
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, time.strftime("manual_%Y%m%d_%H%M%S.png"))
        cv2.imwrite(path, state.last_view)
        print(f">>> Snapshot saved: {path}")
    return True


# ═══════════════════════════════════════════════════════════
# 5. 메인 루프
# ═══════════════════════════════════════════════════════════
def main():
    print_step("STEP 1: Hardware init")
    bot = init_robot()
    try:
        cap = init_camera()
    except Exception as e:
        print(f"[ERROR] {e}")
        sys.exit(1)
    set_motors(bot, 0, 0, 0, 0)
    bot.Ctrl_WQ2812_ALL(0, 0)
    bot.Ctrl_BEEP_Switch(0)

    print_step("STEP 2: UI setup")
    # 설정 트랙바는 같은 창 위쪽에 붙음 (창 하나로 조작)
    panel = SettingsPanel(VIEW_WIN, SETTINGS_ITEMS)
    cv2.resizeWindow(VIEW_WIN, int((Config.VIEW_W + SettingsPanel.WIDTH) * Config.DASH_SCALE),
                     int(max(Config.VIEW_H + 62, panel.height) * Config.DASH_SCALE))

    print_step("STEP 3: Manual drive  (W A S D drive, SPACE stop, ESC quit)")
    state = DriveState()
    frames, t0 = 0, time.time()

    try:
        while True:
            params = panel.all()
            apply_camera_params(cap, params, state)
            apply_servo_params(bot, params, state)

            ret, frame = cap.read()
            if not ret:
                print("[ERROR] Cannot read frame from camera")
                break

            apply_motion(bot, state.motion, params["speed"], params["turn_speed"])

            view = np.vstack([build_view(frame, state, params),
                              status_bar(state, params, Config.VIEW_W)])
            view = panel.compose(view)
            state.last_view = view
            cv2.imshow(VIEW_WIN, view)

            frames += 1
            if frames % 10 == 0:
                now = time.time()
                state.fps = 10 / (now - t0) if now > t0 else 0.0
                t0 = now

            if not handle_key(bot, panel, state):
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
