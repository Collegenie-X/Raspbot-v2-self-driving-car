# -*- coding: utf-8 -*-
"""
[5차시] 05 / 06 공용 부품 — 모터 · 차선(RGB 필터) · YOLO 정리 · 트랙바 · 화면

  ■ 이 파일의 역할
    05(기본판)와 06(쓰레드판)이 "똑같이" 쓰는 코드를 한곳에 모았습니다.
    05/06 파일에는 미션 판단과 메인 루프만 남겨서, 두 파일의 차이(쓰레드)가 잘 보이게 했습니다.
    05/06 에서는 `import day5_drive as D` 로 불러와 D.car_stop() 처럼 씁니다.

  ■ 들어 있는 것 (위에서부터 순서대로)
    0. 라즈봇 연결           : bot 객체 하나를 만들어 모두가 같이 씀
    1. 모터 / 서보 / 시작·종료 : set_wheels, drive_lane, open_camera, load_detector, shutdown ...
    2. 차선                  : 04_drive_onnx.py 의 RGB 필터 방식을 짧게 줄인 것
    3. YOLO 결과 정리         : 박스 목록 → {클래스: (면적, 중심)} 사전
    4. 트랙바                : 실행 중에 값을 바꿔 보는 Settings 창 (+ 카메라 밝기 · 명암 · 채도 · 감도 → apply_camera)
    5. LED 바                : 상태(GO/STOP/PARK/PAUSE)에 따라 색 바꾸기 (L 키로 켜고 끔)
    6. 화면                  : 2x2 대시보드 + 아래 상태바

  ■ 차선 처리 흐름 (process_lane)
    카메라 화면 ─▶ ROI(초록 사각형) 잘라내기 ─▶ 원근 변환(위에서 내려다본 화면)
      ─▶ RGB 가중 흑백 ─▶ 선 마스크(선=흰색, 도로=검정) ─▶ 3칸 히스토그램 ─▶ LEFT / RIGHT / UP
"""
import sys
import time

import cv2
import numpy as np

import config as C
import safety as E                      # 오류 · 멈춤 체크 (safety.py)

# ---------- 라즈봇 연결: 하드웨어가 이상해도 프로그램은 계속 ----------
I2C_FAIL_RECONNECT = 10                  # I2C 가 이 횟수만큼 연속 실패하면 보드에 다시 연결
RECONNECT_S = 3.0                        # 연결 실패 시 다시 시도하는 간격(초)


class _I2CProbe:
    """smbus 장치를 감싸서 I2C 오류를 safety 로 보고하고 연속 실패 횟수를 센다.
    (Raspbot_Lib 은 I2C 오류를 print 만 하고 삼켜서, 여기서 가로채야 어디서 났는지 알 수 있다)
    """
    def __init__(self, dev, owner):
        self._dev, self._owner = dev, owner

    def __getattr__(self, name):
        fn = getattr(self._dev, name)

        def call(*a, **k):
            try:
                r = fn(*a, **k)
                self._owner.i2c_fail = 0
                return r
            except Exception as e:
                self._owner.i2c_fail += 1
                E.report(f"I2C {name} (fail {self._owner.i2c_fail} in a row)", e)
                raise                    # Raspbot_Lib 의 except 가 받아서 넘어감
        return call


class SafeBot:
    """Raspbot 대신 쓰는 안전한 보드 객체 (bot.Ctrl_Muto(...) 처럼 똑같이 쓴다).
    - 보드 연결 실패(라즈베리파이 아님 · 전원 꺼짐 · I2C 꺼짐) → 종료하지 않고 RECONNECT_S 초마다 다시 연결
    - 명령 중 오류 → 출력만 하고 None
    - I2C 가 I2C_FAIL_RECONNECT 번 연속 실패 → 보드에 다시 연결 (전압 강하로 보드가 리셋된 경우)
    """
    def __init__(self):
        self._bot, self._next_try, self.i2c_fail = None, 0.0, 0
        self._connect()

    def _connect(self):
        try:
            from Raspbot_Lib import Raspbot
            b = Raspbot()
            b._device = _I2CProbe(b._device, self)
            self._bot, self.i2c_fail = b, 0
            E.notice("Raspbot board connected (I2C 0x2B)")
        except ImportError as e:         # smbus 없음 = 라즈베리파이가 아님
            self._bot, self._next_try = None, time.time() + 3600
            E.report("Raspbot import (not a Raspberry Pi? -> running WITHOUT motors)", e)
        except Exception as e:           # 보드 전원 · I2C 문제
            self._bot, self._next_try = None, time.time() + RECONNECT_S
            E.report(f"Raspbot connect (retry in {RECONNECT_S:.0f}s, check board power / I2C)", e)

    @property
    def connected(self):
        return self._bot is not None

    def __getattr__(self, name):
        def call(*a):
            if self.i2c_fail >= I2C_FAIL_RECONNECT:
                E.notice(f"I2C failed {self.i2c_fail} times -> reconnecting board")
                self._bot = None
                self._next_try = 0.0
            if self._bot is None:
                if time.time() < self._next_try:
                    return None          # 아직 재연결 시각이 아님 → 명령은 버림
                self._connect()
                if self._bot is None:
                    return None
            try:
                return getattr(self._bot, name)(*a)
            except Exception as e:
                E.report(f"hardware {name}{a}", e)
                return None
        return call


bot = SafeBot()

PANEL_W, PANEL_H = 320, 240                          # 대시보드 한 칸 크기
# ★ 클래스 이름은 config.CLASS_NAMES 에서 관리 (역할 → 내 모델의 클래스 이름)
REQUIRED_CLASSES = tuple(str(n).lower() for n in C.CLASS_NAMES.values())          # 모델 이름 (화면 · 검사용)
ROLE_OF = {str(n).lower(): role for role, n in C.CLASS_NAMES.items()}             # 모델 이름 → 역할 이름



def safe_stop():
    """car_stop 을 부르되, 여기서 오류가 나도 무시한다 (정지 시도 자체가 프로그램을 죽이면 안 됨).
    흐름: 메인 루프의 except, 카메라 실패, 프레임 지연 시 부른다.
    사용: car_stop, report
    """
    try:
        car_stop()
    except Exception as e:
        E.report("car_stop", e)


def frame_ok(frame):
    """프레임이 정상(3채널, 크기 > 0)인지 확인한다."""
    return frame is not None and getattr(frame, "ndim", 0) == 3 and frame.shape[0] > 0 and frame.shape[1] > 0


def reopen_camera(cap):
    """카메라를 닫고 다시 연다. 실패해도 종료하지 않고 (열리지 않은) cap 을 돌려준다.
    흐름: 카메라 읽기가 MAX_READ_FAIL 번 연속 실패하면 05 main · 06 camera_worker 가 부른다.
    사용: cap.release, cv2.VideoCapture, cap.set
    """
    E.notice("Camera read failing -> reopening camera ...")
    try:
        cap.release()
    except Exception:
        pass
    time.sleep(0.5)
    cap = cv2.VideoCapture(0)
    try:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, C.CAM_W)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, C.CAM_H)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    except Exception as e:
        E.report("camera reopen", e)
    global _cam_prev
    _cam_prev = None                      # 다시 연 카메라에 밝기 등을 다시 보내도록
    E.notice("Camera reopened" if cap.isOpened() else "Camera reopen failed, will retry")
    return cap


# =====================================================================
# 1. 모터 / 서보 / 시작·종료  (바퀴: 0 왼앞, 1 왼뒤, 2 오른앞, 3 오른뒤)
# =====================================================================
def set_wheels(m0, m1, m2, m3):
    """네 바퀴 속도를 한 번에 설정한다 (0 왼앞, 1 왼뒤, 2 오른앞, 3 오른뒤, -255~255).
    흐름: car_stop · car_run · drive_lane 이 이 함수를 거쳐 모터에 명령을 보낸다.
    사용: bot.Ctrl_Muto
    """
    for i, s in enumerate((m0, m1, m2, m3)):
        bot.Ctrl_Muto(i, int(max(-255, min(255, s))))


def car_stop():
    """네 바퀴를 모두 0 으로 → 정지.
    흐름: 04/05/06 의 PAUSE · 미션 정지 · 카메라 실패와 shutdown 에서 부른다.
    사용: set_wheels
    """
    set_wheels(0, 0, 0, 0)


def car_run(left, right):
    """왼쪽 두 바퀴 = left, 오른쪽 두 바퀴 = right 로 달린다.
    흐름: 두 값이 같으면 직진, 다르면 휘어진다. 04 의 주차 접근 · 05/06 의 act(PARK) 에서 부른다.
    사용: set_wheels
    """
    set_wheels(left, left, right, right)


def drive_lane(direction):
    """차선 방향(LEFT/RIGHT/UP)대로 움직인다 (04_drive_onnx 의 control_car 와 같음).
    흐름: process_lane 이 정한 방향을 받아, 04 의 main · 05/06 의 act(GO) 에서 부른다.
    사용: set_wheels, car_run, C.SPEED_UP · C.SPEED_DOWN
    """
    up, down = C.SPEED_UP, C.SPEED_DOWN
    if direction == "LEFT":
        set_wheels(-down, -down, up, up)
    elif direction == "RIGHT":
        set_wheels(up, up, -down, -down)
    else:
        car_run(up, up)


def init_servo():
    """카메라 서보를 C.SERVO_PAN(좌우) · C.SERVO_TILT(상하) 각도로 맞춘다.
    흐름: 04/05/06 main 시작 시 한 번, 트랙바로 각도가 바뀌면 apply_settings 가 다시 부른다.
    사용: bot.Ctrl_Servo
    """
    try:
        bot.Ctrl_Servo(1, int(C.SERVO_PAN))       # 1번 = 좌우
        bot.Ctrl_Servo(2, int(C.SERVO_TILT))      # 2번 = 상하
    except Exception as e:
        E.report("servo", e)


def open_camera():
    """카메라를 열고 첫 프레임까지 읽어서 정상인지 확인한다.
    흐름: 04/05/06 main 준비 단계에서 부른다. 실패해도 종료하지 않는다 → 루프가 계속 다시 연다.
    사용: cv2.VideoCapture, cap.set, cap.read
    """
    cap = cv2.VideoCapture(0)
    try:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, C.CAM_W)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, C.CAM_H)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # 오래된 프레임이 쌓이지 않게
        if not cap.isOpened():
            E.notice("Cannot open camera (cable? other camera app?) -> will keep retrying")
            return cap
        ok, frame = cap.read()               # 실제로 한 장 읽어서 확인
        if ok and frame_ok(frame):
            E.notice(f"Camera {frame.shape[1]}x{frame.shape[0]}")
        else:
            E.notice("Cannot read the first camera frame -> will keep retrying")
    except Exception as e:
        E.report("open camera", e)
    return cap


def load_detector():
    """C.MODEL_PATH 의 YOLO11 ONNX 모델을 불러와 검출기를 돌려준다.
    흐름: 04/05/06 main 준비 단계에서 부른다. 파일이 없거나 깨지면 None → "차선만 주행" 모드로 계속.
    사용: onnx_detector.OnnxDetector, REQUIRED_CLASSES
    """
    if not C.MODEL_PATH.exists():
        E.notice(f"Model not found: {C.MODEL_PATH} -> LANE ONLY (no YOLO missions)")
        return None
    try:
        from onnx_detector import OnnxDetector
        det = OnnxDetector(C.MODEL_PATH)
    except Exception as e:
        E.report("load model -> LANE ONLY (no YOLO missions)", e)
        return None
    names = {str(n).lower() for n in det.names.values()}
    missing = [c for c in REQUIRED_CLASSES if c not in names]
    print("[MODEL]", det.names)
    if missing:
        print(f"[WARN] Missing classes in model: {missing} -> those missions will not work")
    return det


def shutdown(cap):
    """종료 정리: 모터 정지 → 부저 끄기 → LED 끄기 → 카메라 해제 → 창 닫기.
    흐름: 05/06 main 의 finally 에서 부른다. 한 단계가 실패해도 나머지는 계속 실행한다.
    사용: car_stop, bot.Ctrl_BEEP_Switch, set_led, cap.release, cv2.destroyAllWindows
    """
    for step in (E.restore_terminal, car_stop, lambda: bot.Ctrl_BEEP_Switch(0), lambda: set_led("OFF", False),
                 cap.release, cv2.destroyAllWindows):
        try:
            step()
        except Exception as e:
            print("[WARN] Error during shutdown:", e)
    print("[END] Motors stopped, LED off, bye.")


# =====================================================================
# 2. 차선: ROI → 원근 변환 → RGB 가중 흑백 → 선 마스크 → 3칸 히스토그램
# =====================================================================
def roi_points(w, h):
    """ROI(차선을 볼 영역) 사다리꼴의 네 꼭짓점을 픽셀 좌표로 계산한다.
    흐름: process_lane 이 원근 변환 전에 부르고, dashboard 가 1번 칸에 초록 사각형으로 그린다.
    사용: C.ROI_TOP · C.ROI_BOTTOM (화면 높이 1000 기준), np.float32
    """
    bottom = max(10, min(int(C.ROI_BOTTOM * h / 1000), h - 1))
    top = max(0, min(int(C.ROI_TOP * h / 1000), bottom - 10))
    m = 10
    return np.float32([[m, bottom], [w - m, bottom], [w - m, top], [m, top]])


def weighted_gray(img):
    """R/G/B 비율을 직접 정해 흑백으로 바꾼다 (빛 반사 필터, OpenCV 는 BGR 순서).
    흐름: process_lane 이 위에서 본 화면(bird)을 넘기면 흑백을 돌려주고, 그 결과는 line_mask 로 간다.
    사용: cv2.addWeighted, C.R_WEIGHT · C.G_WEIGHT · C.B_WEIGHT
    """
    r, g, b = C.R_WEIGHT / 100, C.G_WEIGHT / 100, C.B_WEIGHT / 100
    rg = cv2.addWeighted(img[:, :, 2], r, img[:, :, 1], g, 0)
    return cv2.addWeighted(rg, 1.0, img[:, :, 0], b, 0)


def line_mask(bird, gray):
    """빨간 선(HSV) + 밝은 선(가중 흑백)을 합쳐 선 = 255, 도로 = 0 마스크를 만든다.
    흐름: process_lane 에서 weighted_gray 다음에 부르고, 결과는 decide_direction 으로 간다.
    사용: cv2.cvtColor, cv2.inRange, cv2.threshold, cv2.morphologyEx, C.DETECT_VALUE
    """
    hsv = cv2.cvtColor(bird, cv2.COLOR_BGR2HSV)
    red = cv2.inRange(hsv, (0, 70, 50), (10, 255, 255)) | cv2.inRange(hsv, (170, 70, 50), (180, 255, 255))
    _, bright = cv2.threshold(gray, max(C.DETECT_VALUE - 30, 80), 255, cv2.THRESH_BINARY)
    mask = cv2.bitwise_or(red, bright)
    k = np.ones((3, 3), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k)   # 구멍 메우기
    return cv2.morphologyEx(mask, cv2.MORPH_OPEN, k)    # 작은 점 지우기


def process_lane(frame):
    """프레임 → ROI → 원근 변환 → 가중 흑백 → 선 마스크 → 방향 까지 한 번에 처리한다.
    흐름: 04 의 show · 05/06 의 main 이 매 프레임 부른다. 반환: (방향, 화면용 이미지 사전, (L, C, R) 합).
    사용: roi_points, cv2.warpPerspective, weighted_gray, line_mask, decide_direction
    """
    h, w = frame.shape[:2]
    src = roi_points(w, h)
    dst = np.float32([[0, PANEL_H], [PANEL_W, PANEL_H], [PANEL_W, 0], [0, 0]])
    bird = cv2.warpPerspective(frame, cv2.getPerspectiveTransform(src, dst), (PANEL_W, PANEL_H))
    gray = weighted_gray(bird)
    mask = line_mask(bird, gray)
    direction, sums = decide_direction(mask)
    views = {"roi": src, "bird": bird, "gray": gray, "mask": mask}
    return direction, views, sums


def decide_direction(mask):
    """선 마스크를 왼 · 가운데 · 오른 3칸으로 나눠 선이 적은 쪽으로 방향을 정한다.
    흐름: ① 좌우 차이 > 기준 → 회전  ② 가운데 비율 < 기준 → 직진  ③ 가운데 막힘 → 덜 막힌 쪽.
    사용: np.sum(열 히스토그램), C.DIRECTION_THRESHOLD, C.CENTER_CLEAR
    """
    hist = np.sum(mask, axis=0)
    n = len(hist)
    left = int(hist[: n // 3].sum())
    center = int(hist[n // 3: 2 * n // 3].sum())
    right = int(hist[2 * n // 3:].sum())
    center_ratio = center / ((n // 3) * mask.shape[0] * 255.0)

    if abs(right - left) > C.DIRECTION_THRESHOLD:
        d = "LEFT" if right > left else "RIGHT"
    elif center_ratio < C.CENTER_CLEAR:
        d = "UP"
    else:
        d = "LEFT" if left < right else "RIGHT"
    return d, (left, center, right)


# =====================================================================
# 3. YOLO 결과 정리 → {클래스: (면적비율, 중심x -1~1)}
# =====================================================================
def detect(det, frame):
    """YOLO 를 한 번 돌려 {클래스: (면적비율, 중심x -1~1)} 와 화면용 박스 목록을 돌려준다.
    흐름: 04 main · 05 main(N프레임마다) · 06 yolo_worker 가 부르고, found 는 미션 판단으로 간다.
    사용: det.predict, C.CONF (같은 클래스는 가장 큰 박스만 남김)
    """
    found, boxes = {}, []
    if det is None or not frame_ok(frame):    # 모델 없음 · 빈 프레임 → 아무것도 못 봄
        return found, boxes
    h, w = frame.shape[:2]
    t0 = time.time()
    results = det.predict(frame, conf=max(C.CONF, 0.10))
    dt = time.time() - t0
    if dt > 1.0:                          # 추론이 비정상적으로 느림 → 화면에 알림
        E.notice(f"YOLO slow: {dt:.1f}s ({len(results)} boxes)")
    for name, score, (x1, y1, x2, y2) in results:
        if not all(np.isfinite((x1, y1, x2, y2))) or x2 <= x1 or y2 <= y1:
            continue                      # 이상한 박스는 버림
        name = str(name).lower()          # 모델 이름 (박스 · 화면에 표시)
        role = ROLE_OF.get(name, name)    # ★ 역할 이름 (미션 판단용: red, green, car, oo, xx)
        area = (x2 - x1) * (y2 - y1) / (w * h)
        cx = ((x1 + x2) / 2 / w) * 2 - 1
        if role not in found or area > found[role][0]:
            found[role] = (area, cx)
        boxes.append((name, score, (x1, y1, x2, y2)))
    return found, boxes


# =====================================================================
# 4. 트랙바 — (config 이름, 표시 이름, 최대값, 배율), 배율 100 = 트랙바 20 → 0.20
# =====================================================================
SETTINGS_ITEMS = [
    "Camera direction (servo)",
    ("SERVO_PAN", "Cam Pan  L<->R deg", 180, 1),
    ("SERVO_TILT", "Cam Tilt Dn<->Up deg", 110, 1),
    "Look area (ROI)",
    ("ROI_TOP", "Look Area Top", 1000, 1),
    ("ROI_BOTTOM", "Look Area Bottom", 1000, 1),
    "Line detection + RGB filter",
    ("DETECT_VALUE", "Line Brightness Cut", 150, 1),
    ("R_WEIGHT", "RGB Filter  R weight", 100, 1),
    ("G_WEIGHT", "RGB Filter  G weight", 100, 1),
    ("B_WEIGHT", "RGB Filter  B weight", 100, 1),
    "Decision",
    ("DIRECTION_THRESHOLD", "Turn if L-R diff >", 500000, 1),
    ("CENTER_CLEAR", "Center clear % <", 100, 100),
    "Motor speed",
    ("SPEED_UP", "Speed Fast(straight)", 255, 1),
    ("SPEED_DOWN", "Speed Slow(turn)", 255, 1),
    "Camera image",
    ("CAM_BRIGHTNESS", "Cam Brightness", 100, 1),
    ("CAM_CONTRAST", "Cam Contrast", 100, 1),
    ("CAM_SATURATION", "Cam Color(Saturation)", 100, 1),
    ("CAM_GAIN", "Cam Gain(Sensitivity)", 100, 1),
    "YOLO",
    ("CONF", "YOLO conf %", 100, 100),
]
_cam_prev = None
_panel_obj = None
_scale = {}


def open_window(name):
    """대시보드 창을 원래 크기(AUTOSIZE)로 미리 만들고 왼쪽 위에 둔다.
    흐름: 04/05/06 main 준비 단계에서 부른다. imshow 에 맡기면 06 에서 창이 작게 뜰 수 있다.
    사용: cv2.namedWindow, cv2.moveWindow
    """
    if not C.SHOW_SCREEN:                 # 화면 끔 → 창을 만들지 않음
        return
    cv2.namedWindow(name, cv2.WINDOW_AUTOSIZE | cv2.WINDOW_GUI_NORMAL)
    cv2.moveWindow(name, 0, 0)


def open_settings():
    """config 값을 처음 위치로 하는 트랙바 창(Settings)을 연다.
    흐름: 04/05/06 main 준비 단계에서 부른다. 소수 값은 배율을 곱해 정수 트랙바로 보여 준다.
    사용: settings_panel.SettingsPanel, SETTINGS_ITEMS, cv2.resizeWindow · moveWindow
    """
    global _panel_obj
    if not C.USE_TRACKBAR:                # ★ 트랙바 끔 → 창 없음, config.py 값으로 고정
        E.notice("Trackbar OFF -> using config.py values (USE_TRACKBAR = True to tune)")
        return
    from settings_panel import SettingsPanel
    items = []
    for it in SETTINGS_ITEMS:
        if isinstance(it, str):
            items.append(it)
            continue
        key, label, maximum, scale = it
        _scale[key] = scale
        items.append((key, label, round(getattr(C, key) * scale), maximum))
    _panel_obj = SettingsPanel("Settings", items)
    cv2.resizeWindow("Settings", 500, 720)
    cv2.moveWindow("Settings", PANEL_W * 2 + 10, 0)


def apply_settings(cap=None):
    """트랙바 값을 읽어 C.값 에 덮어쓴다 (배율로 나눠 원래 단위로).
    흐름: 04/05/06 메인 루프가 매 프레임 부른다. 서보는 바뀔 때만 전송, cap 을 주면 카메라 영상 값도 적용.
    사용: SettingsPanel.all, setattr, init_servo, apply_camera (06 은 cap 없이 → 카메라 쓰레드가 apply_camera)
    """
    old = (C.SERVO_PAN, C.SERVO_TILT)
    try:
        values = _panel_obj.all() if _panel_obj is not None else {}
    except cv2.error as e:                # Settings 창을 닫았을 때 등 → 이전 값 유지
        E.report("trackbar read", e)
        values = {}
    for key, val in values.items():
        if val < 0:                       # -1 = 트랙바를 못 읽음 → 이전 값 유지
            continue
        s = _scale[key]
        setattr(C, key, val / s if s != 1 else val)
    if C.ROI_BOTTOM - C.ROI_TOP < 20:     # 위 · 아래가 뒤집히면 차선 처리가 깨짐
        C.ROI_TOP = max(0, C.ROI_BOTTOM - 20)
    if (C.SERVO_PAN, C.SERVO_TILT) != old:
        init_servo()
    if cap is not None:
        apply_camera(cap)


def apply_camera(cap):
    """C 의 밝기 · 명암 · 채도 · 감도를 카메라에 보낸다 (값이 바뀔 때만).
    흐름: 04/05 는 apply_settings(cap) 안에서, 06 은 camera_worker 가 cap.read 직전에 부른다.
    사용: cap.set(CAP_PROP_BRIGHTNESS · CONTRAST · SATURATION · GAIN), _cam_prev
    """
    global _cam_prev
    cam = (C.CAM_BRIGHTNESS, C.CAM_CONTRAST, C.CAM_SATURATION, C.CAM_GAIN)
    if cam == _cam_prev:
        return
    _cam_prev = cam
    try:                                  # 카메라가 지원하지 않는 속성은 무시
        cap.set(cv2.CAP_PROP_BRIGHTNESS, cam[0])
        cap.set(cv2.CAP_PROP_CONTRAST, cam[1])
        cap.set(cv2.CAP_PROP_SATURATION, cam[2])
        cap.set(cv2.CAP_PROP_GAIN, cam[3])
    except Exception as e:
        print("[WARN] Camera setting failed:", e)


# =====================================================================
# 5. LED 바 — 색 번호: 0 빨강, 1 초록, 2 파랑, 3 노랑 (바뀔 때만 전송)
# =====================================================================
LED_COLOR = {"GO": 1, "STOP": 0, "PARK": 2, "PAUSE": 3}
_led_now = None


def set_led(action, led_on):
    """상태(GO/STOP/PARK/PAUSE)에 맞는 색으로 LED 바를 켠다. led_on=False 면 끈다.
    흐름: 05/06 메인 루프가 매 프레임 부르지만, 색이 바뀔 때만 I2C 로 보낸다. shutdown 에서도 끈다.
    사용: bot.Ctrl_WQ2812_ALL, LED_COLOR, _led_now
    """
    global _led_now
    color = LED_COLOR.get(action) if led_on else None
    if color == _led_now:
        return
    try:
        if color is None:
            bot.Ctrl_WQ2812_ALL(0, 0)
        else:
            bot.Ctrl_WQ2812_ALL(1, color)
        _led_now = color
    except Exception as e:                # LED 실패는 주행과 무관 → 출력만
        E.report("LED", e)


# =====================================================================
# 6. 대시보드 — 1 카메라 · 2 Bird's-eye · 3 RGB gray · 4 분석 + 상태바
# =====================================================================
BOX_COLOR = {str(n).lower(): C.CLASS_COLORS.get(role, (255, 255, 255))     # 모델 이름 → 박스 색
             for role, n in C.CLASS_NAMES.items()}
_FONT = cv2.FONT_HERSHEY_SIMPLEX
_GREEN, _YELLOW, _RED = (0, 220, 0), (0, 220, 255), (0, 0, 255)
_WHITE, _GRAY, _DARK = (255, 255, 255), (130, 130, 130), (70, 70, 70)


def _panel(img, title):
    """이미지 하나를 대시보드 한 칸(320x240)으로 맞추고 아래에 제목 띠를 붙인다.
    흐름: dashboard 가 네 칸을 만들 때 부른다. 흑백 이미지는 3채널로 바꿔 컬러 칸과 합친다.
    사용: cv2.cvtColor, cv2.resize, cv2.rectangle, cv2.putText
    """
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    p = cv2.resize(img, (PANEL_W, PANEL_H))
    cv2.rectangle(p, (0, PANEL_H - 20), (PANEL_W, PANEL_H), (40, 40, 40), -1)
    cv2.putText(p, title, (5, PANEL_H - 6), _FONT, 0.45, (255, 255, 255), 1)
    return p


def _ratio_color(ratio):
    """선 비율(0~1)에 따른 표시 색을 고른다.
    흐름: analysis_panel 이 L/C/R % 글자 색을 정할 때 부른다 (초록 = 비었음, 노랑, 빨강 = 막힘).
    사용: C.CENTER_CLEAR
    """
    if ratio < C.CENTER_CLEAR:
        return _GREEN
    return _YELLOW if ratio < 0.5 else _RED


def _draw_arrow(img, direction, center, size):
    """결정된 방향을 큰 화살표로 그린다 (직진 = 초록 위, 회전 = 노랑 좌/우).
    흐름: analysis_panel 의 방향 카드에서 부른다.
    사용: cv2.arrowedLine
    """
    cx, cy = center
    color = _GREEN if direction == "UP" else _YELLOW
    if direction == "UP":
        start, end = (cx, cy + size), (cx, cy - size)
    elif direction == "LEFT":
        start, end = (cx + size, cy), (cx - size, cy)
    else:
        start, end = (cx - size, cy), (cx + size, cy)
    cv2.arrowedLine(img, start, end, color, 6, tipLength=0.45)


def _yolo_rows(boxes, w, h):
    """박스 목록을 클래스별 (최고 점수, 최대 면적비율)로 묶는다.
    흐름: analysis_panel 이 YOLO 감지 목록을 그릴 때 부른다. 면적은 실제 프레임 크기(w, h) 기준.
    사용: boxes (detect 의 두 번째 반환값)
    """
    rows = {}
    for name, score, (x1, y1, x2, y2) in boxes:
        area = (x2 - x1) * (y2 - y1) / float(w * h)        # 실제 프레임 크기 기준
        best = rows.get(name, (0.0, 0.0))
        rows[name] = (max(best[0], score), max(best[1], area))
    return rows


def analysis_panel(mask, direction, sums, boxes, frame_size):
    """4번 칸: 열 히스토그램 + L/C/R % + 방향 카드 + 좌우 균형 + YOLO 감지 목록을 그린다.
    흐름: dashboard 가 부른다. 맨 아래 20px 는 _panel 의 제목 띠가 덮으므로 그 위까지만 그린다.
    사용: _ratio_color, _draw_arrow, _yolo_rows, REQUIRED_CLASSES, BOX_COLOR
    """
    img = np.full((PANEL_H, PANEL_W, 3), 22, np.uint8)
    mh, mw = mask.shape[:2]

    # ① 열 히스토그램 (세로줄 흰 비율 0~1) + 3칸 경계 + 직진 기준 점선
    gx0, gx1, gy0, gy1 = 6, 200, 22, 92
    col = np.sum(mask, axis=0) / (mh * 255.0)
    col = cv2.resize(col.astype(np.float32).reshape(1, -1), (gx1 - gx0, 1)).ravel()
    third = (gx1 - gx0) // 3
    for i, v in enumerate(col):
        zone = 0 if i < third else (1 if i < 2 * third else 2)
        color = (255, 200, 0) if zone != 1 else (0, 200, 0)
        h = int(min(v, 1.0) * (gy1 - gy0))
        cv2.line(img, (gx0 + i, gy1), (gx0 + i, gy1 - h), color, 1)
    cv2.rectangle(img, (gx0, gy0), (gx1, gy1), _DARK, 1)
    for x in (gx0 + third, gx0 + 2 * third):
        cv2.line(img, (x, gy0), (x, gy1), (255, 80, 80), 1)
    clear_y = gy1 - int(C.CENTER_CLEAR * (gy1 - gy0))
    for xs in range(gx0, gx1, 8):
        cv2.line(img, (xs, clear_y), (xs + 4, clear_y), _GREEN, 1)

    # 칸별 % (decide_direction 과 같은 계산)
    widths = (mw // 3, 2 * mw // 3 - mw // 3, mw - 2 * mw // 3)
    for i, (name, s) in enumerate(zip("LCR", sums)):
        ratio = s / max(widths[i] * mh * 255, 1)
        cv2.putText(img, f"{name} {ratio:.0%}", (gx0 + 4 + i * third, 16), _FONT, 0.45,
                    _ratio_color(ratio), 1, cv2.LINE_AA)

    # ② 방향 카드
    dir_color = _GREEN if direction == "UP" else _YELLOW
    cv2.rectangle(img, (208, 8), (314, 92), (45, 45, 45), -1)
    cv2.rectangle(img, (208, 8), (314, 92), dir_color, 1)
    _draw_arrow(img, direction, (261, 42), 22)
    label = "STRAIGHT" if direction == "UP" else direction
    (tw, _), _ = cv2.getTextSize(label, _FONT, 0.5, 2)
    cv2.putText(img, label, (261 - tw // 2, 84), _FONT, 0.5, dir_color, 2, cv2.LINE_AA)

    # ③ 좌우 균형 (R - L): 회색 구간 밖이면 회전
    th = max(C.DIRECTION_THRESHOLD, 1)
    diff = sums[2] - sums[0]
    y, bx0, bx1 = 104, 10, 310
    cx, half = (bx0 + bx1) // 2, (bx1 - bx0) // 2
    span = max(2 * th, abs(diff) * 1.1, 1)
    th_px = int(th / span * half)
    cv2.rectangle(img, (bx0, y), (bx1, y + 8), (0, 90, 120), -1)
    cv2.rectangle(img, (cx - th_px, y), (cx + th_px, y + 8), (90, 90, 90), -1)
    cv2.line(img, (cx, y - 2), (cx, y + 10), _WHITE, 1)
    mx = int(cx + np.clip(diff / span, -1, 1) * half)
    g_color = _YELLOW if abs(diff) > th else _WHITE
    cv2.fillPoly(img, [np.array([[mx, y + 9], [mx - 5, y + 17], [mx + 5, y + 17]], np.int32)], g_color)
    cv2.putText(img, f"L<  R-L {diff:+,}  (turn > {th:,})  >R", (bx0, y + 30), _FONT, 0.36,
                g_color, 1, cv2.LINE_AA)

    # ④ YOLO 감지 목록 (감지되면 색 + DETECTED)
    rows = _yolo_rows(boxes, *frame_size)
    for i, name in enumerate(REQUIRED_CLASSES):
        yy = 152 + i * 13
        if name in rows:
            score, area = rows[name]
            color = BOX_COLOR.get(name, _WHITE)
            role = ROLE_OF.get(name, name)
            if role == "car":
                note = "near -> STOP" if area > C.CAR_MIN_AREA else "far (ignore)"
            elif role == "oo":
                note = f"park {min(area / C.PARK_DONE_AREA, 1):.0%}"
            else:
                note = f"area {area:.1%}"
            cv2.circle(img, (12, yy - 4), 4, color, -1)
            cv2.putText(img, f"{name.upper():5s} DETECTED {score:.0%}  {note}", (22, yy), _FONT, 0.38,
                        color, 1, cv2.LINE_AA)
        else:
            cv2.circle(img, (12, yy - 4), 4, _GRAY, 1)
            cv2.putText(img, f"{name:5s} -", (22, yy), _FONT, 0.38, _GRAY, 1, cv2.LINE_AA)
    return img


def dashboard(frame, views, boxes, direction, sums, action, motor_on, fps, led_on=False, panels=None, fps_text=None):
    """2x2 대시보드 + 상태바를 한 장의 이미지로 만들어 돌려준다.
    fps_text: 주면 "FPS 14.0" 대신 이 글자를 상태바에 표시 (07: "LOOP 15.0 CAM 15.0 YOLO 6.1").
    panels: 보여 줄 화면 번호. 안 주면 config.SCREEN_PANELS (예: (1, 4) → 1번 · 4번만 한 줄로).
    흐름: 04 의 show · 05/06 의 main 이 매 프레임 부르고, 결과를 cv2.imshow 로 띄운다.
    사용: _panel, analysis_panel, cv2.polylines · rectangle · putText, np.hstack · vstack
    """
    cam = frame.copy()
    cv2.polylines(cam, [views["roi"].astype(np.int32)], True, (0, 255, 0), 2)
    for name, score, (x1, y1, x2, y2) in boxes:
        if not all(np.isfinite((x1, y1, x2, y2))):
            continue
        c = BOX_COLOR.get(name, (0, 0, 255))          # 모르는 클래스는 빨강
        S = cam.shape[1] / PANEL_W                    # 640 폭 → 패널(320)로 줄어드니 2배로 그림
        p1, p2 = (int(x1), int(y1)), (int(x2), int(y2))
        cv2.rectangle(cam, p1, p2, c, max(4, int(4 * S)))              # 박스 테두리 두껍게
        label = f"{name} {score * 100:.0f}%"                            # 예: dice 89%
        fs, ft = 0.4 * S, max(2, int(2 * S))                            # 큰 글씨 + 굵게
        (tw, th), base = cv2.getTextSize(label, _FONT, fs, ft)
        ty = p1[1] - 6 if p1[1] - th - 10 >= 0 else p1[1] + th + 8      # 위에 공간 없으면 박스 안쪽
        cv2.rectangle(cam, (p1[0], ty - th - 6), (p1[0] + tw + 8, ty + base), c, -1)   # 글자 배경
        txt_c = (0, 0, 0) if sum(c) > 400 else (255, 255, 255)        # 밝은 배경이면 검은 글씨
        cv2.putText(cam, label, (p1[0] + 4, ty), _FONT, fs, txt_c, ft, cv2.LINE_AA)

    analysis = analysis_panel(views["mask"], direction, sums, boxes, (frame.shape[1], frame.shape[0]))

    if panels is None:
        panels = C.SCREEN_PANELS
    makers = {1: lambda: _panel(cam, "1. Camera + ROI + YOLO"),
              2: lambda: _panel(views["bird"], "2. Bird's-eye view"),
              3: lambda: _panel(views["gray"], "3. RGB weighted gray"),
              4: lambda: _panel(analysis, "4. Lane % + YOLO detect")}
    shown = [makers[n]() for n in panels if n in makers] or [makers[1]()]
    if len(shown) == 4:                                  # 2x2
        body = np.vstack([np.hstack(shown[:2]), np.hstack(shown[2:])])
    else:                                                # 1~3개 → 한 줄
        body = np.hstack(shown)
    W = body.shape[1]

    # 상태바: GO 초록 / STOP 빨강 / PARK 노랑 / PAUSE 회색
    bar = np.full((40, W, 3), 15, np.uint8)
    color = {"GO": (0, 220, 0), "STOP": (0, 0, 255), "PARK": (0, 255, 255)}.get(action, (160, 160, 160))
    cv2.putText(bar, f"{action}", (10, 28), _FONT, 0.8, color, 2)
    if E.status["why"]:                     # 왜 멈췄는지 (예: WAIT GREEN 12s, PARKED)
        bar = np.vstack([bar, np.full((22, W, 3), 15, np.uint8)])
        cv2.putText(bar, E.status["why"][:80], (10, 56), _FONT, 0.45, (0, 220, 255), 1)
    cv2.putText(bar, f"MOTOR {'ON' if motor_on else 'OFF'}  LED {'ON' if led_on else 'OFF'}  {fps_text or f'FPS {fps:.1f}'}"
                     + ("" if fps_text else " | SPACE go/stop  L led  ESC quit"),   # 글자가 길면 키 안내 생략
                (120, 26), _FONT, 0.42, (200, 200, 200), 1)
    if E.last_msg["text"] and time.time() - E.last_msg["t"] < 5.0:   # 최근 5초 안의 오류 → 빨간 글씨
        bar[:] = (0, 0, 60)
        cv2.putText(bar, E.last_msg["text"], (10, 26), _FONT, 0.42, (80, 80, 255), 1)
    return np.vstack([body, bar])


def show(win, img):
    """대시보드를 화면에 띄운다. config 의 SHOW_SCREEN(끄기) · SCREEN_SCALE(크기) 를 따른다.
    흐름: 04/05/06/07 이 cv2.imshow 대신 부른다.
    """
    if not C.SHOW_SCREEN:
        return
    if C.SCREEN_SCALE != 1.0:
        img = cv2.resize(img, None, fx=C.SCREEN_SCALE, fy=C.SCREEN_SCALE, interpolation=cv2.INTER_AREA)
    cv2.imshow(win, img)
