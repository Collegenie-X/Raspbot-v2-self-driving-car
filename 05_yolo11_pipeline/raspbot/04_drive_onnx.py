#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[04단계 - 라즈봇] 자율주행 + best.onnx 주사위 검출  ── 파일 하나로 완결된 버전

  - 03_self_driving/2_autoplot___rgb_filter.py (자율주행) 전체
  - 03_self_driving/settings_panel.py (설정 창)
  - onnxruntime 주사위 검출기 (torch / ultralytics 불필요)
  를 이 파일 하나에 합쳤습니다. 다른 폴더(03_self_driving, drive_hooks.py)가 없어도 실행됩니다.
  카메라 설정·서보 각도·주행 로직은 원본과 똑같습니다 (수집 때와 같은 조건 → YOLO 성능 유지).
  추가된 부분은 코드에서 '[05]' 로 검색하면 찾을 수 있습니다.
  주행 버그 수정은 '[FIX-번호]' 로 검색하세요.
    FIX-1 히스토그램 비율 정규화 (행 수 누락 → center 20% 규칙이 동작 안 함)
    FIX-2 정면 벽(좌우 비슷 + 중앙 막힘)에서 직진하던 문제 → 회피 방향 고정
    FIX-3 좌우 떨림(지그재그) → 회전 유지(hysteresis)
    FIX-4 막다른 길에서 매 프레임 랜덤 → 한 번 정한 방향 유지
    FIX-5 time.sleep 부저 → 논블로킹 (정지 판단·화면이 멈추지 않음)
    FIX-6 LED 를 매 프레임 I2C 전송 → 바뀔 때만
    FIX-7 매 프레임 print → 10프레임마다
    FIX-8 카메라 버퍼 1 (지연 감소)
    FIX-9 프레임 1회 실패로 종료 → 정지 후 재시도

준비 (라즈봇, 한 번만):
  pip install --no-cache-dir onnxruntime numpy
  PC 에서 만든 best.onnx 를 이 파일 옆의 models/ 폴더로 복사
  (Raspbot_Lib 은 라즈봇에 이미 설치된 것을 사용)

실행 (라즈봇 VNC 터미널):
  python3 04_drive_onnx.py                          # 주사위가 보이면 2초 정지 + 삐익삐익, 그 뒤 다시 주행
  python3 04_drive_onnx.py --no-stop                # 정지하지 않고 박스만 표시
  python3 04_drive_onnx.py --conf 0.3 --every 2
  python3 04_drive_onnx.py --model 다른경로/best.onnx

키: SPACE 모터 ON/OFF, P 일시정지, S 스냅샷, L LED, B 부저, ESC 종료

주사위 추론 순서 (ultralytics 와 같은 결과가 나오도록 맞춤):
  ① 레터박스: 비율을 유지한 채 320x320 으로 줄이고 남는 곳은 회색(114)으로 채움
  ② BGR → RGB, 0~255 → 0~1, (H,W,C) → (1,C,H,W)
  ③ 모델 실행 → (1, 4+클래스수, 2100) : 후보 박스 2100개의 cx, cy, w, h, 클래스 점수
  ④ 점수가 conf 이상인 후보만 남기고, 원래 사진 좌표로 되돌림
  ⑤ NMS: 많이 겹치는 박스는 점수가 가장 높은 하나만 남김
"""

# ============================
# [05] 0단계: 주사위 검출기 준비 (자율주행 초기화보다 먼저 → 모델이 없으면 바로 종료)
# ============================
import argparse
import ast
import importlib
import subprocess
import sys
from pathlib import Path


def ensure_packages():
    """[04] 필요한 pip 패키지가 없으면 자동으로 설치한다 (import 이름 → pip 이름)."""
    need = {"cv2": "opencv-python", "numpy": "numpy", "onnxruntime": "onnxruntime"}
    missing = []
    for mod, pkg in need.items():
        try:
            importlib.import_module(mod)
        except ImportError:
            missing.append(pkg)
    if not missing:
        return
    print(f"[설치] 없는 패키지: {', '.join(missing)} → pip 로 설치합니다...")
    cmd = [sys.executable, "-m", "pip", "install", "--no-cache-dir", "--prefer-binary", *missing]
    if subprocess.call(cmd) != 0:
        # 라즈베리파이 OS(Bookworm) 의 시스템 Python 은 외부 설치를 막으므로 한 번 더 시도
        if subprocess.call(cmd + ["--break-system-packages"]) != 0:
            sys.exit(f"[오류] 설치 실패. 직접 실행하세요: pip install {' '.join(missing)}")
    importlib.invalidate_caches()
    print("[설치] 완료")


ensure_packages()

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
DEFAULT_MODEL = HERE / "models" / "best.onnx"
DICE_COLOR = (0, 0, 255)          # 박스 색 (빨강, BGR)


class OnnxDetector:
    """YOLO11 검출 모델(.onnx)을 onnxruntime 만으로 실행한다."""

    def __init__(self, path: Path):
        import onnxruntime as ort
        self.sess = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        inp = self.sess.get_inputs()[0]
        self.input_name = inp.name
        self.size = int(inp.shape[2]) if isinstance(inp.shape[2], int) else 320
        meta = self.sess.get_modelmeta().custom_metadata_map      # 학습 때 저장된 클래스 이름
        self.names = ast.literal_eval(meta["names"]) if "names" in meta else {0: "dice"}

    def predict(self, frame, conf=0.5, iou=0.5):
        """frame(BGR) → [(이름, 점수, [x1, y1, x2, y2]), ...]"""
        h, w = frame.shape[:2]

        # ① 레터박스
        r = min(self.size / h, self.size / w)
        nw, nh = round(w * r), round(h * r)
        px, py = (self.size - nw) / 2, (self.size - nh) / 2
        img = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_LINEAR)
        img = cv2.copyMakeBorder(img, round(py - 0.1), round(py + 0.1), round(px - 0.1),
                                 round(px + 0.1), cv2.BORDER_CONSTANT, value=(114, 114, 114))

        # ② 모델 입력 모양으로
        blob = img[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255.0

        # ③ 실행 → (후보 수, 4+클래스수)
        out = self.sess.run(None, {self.input_name: np.ascontiguousarray(blob)})[0][0].T

        # ④ 점수로 거르기 + 원래 좌표로
        scores = out[:, 4:]
        cls = scores.argmax(1)
        sc = scores[np.arange(len(cls)), cls]
        self.last_max = float(sc.max()) if len(sc) else 0.0   # 진단용: conf 미만이어도 가장 높은 점수
        self.last_best = None                                  # 진단용: 가장 높은 후보 (이름, 점수, 박스)
        if len(sc):
            b = int(sc.argmax())
            bcx, bcy, bbw, bbh = out[b, :4]
            self.last_best = (self.names.get(int(cls[b]), str(cls[b])), float(sc[b]),
                              [max(0, (bcx - bbw / 2 - px) / r), max(0, (bcy - bbh / 2 - py) / r),
                               min(w, (bcx + bbw / 2 - px) / r), min(h, (bcy + bbh / 2 - py) / r)])
        keep = sc >= conf
        out, cls, sc = out[keep], cls[keep], sc[keep]
        if not len(sc):
            return []
        cx, cy, bw, bh = out[:, 0], out[:, 1], out[:, 2], out[:, 3]
        boxes = np.stack([(cx - bw / 2 - px) / r, (cy - bh / 2 - py) / r,
                          (cx + bw / 2 - px) / r, (cy + bh / 2 - py) / r], 1)

        # ⑤ NMS (먼저) → 사진 밖으로 나간 부분 자르기
        keep = self.nms(boxes, sc, iou)
        boxes[:, [0, 2]] = boxes[:, [0, 2]].clip(0, w)
        boxes[:, [1, 3]] = boxes[:, [1, 3]].clip(0, h)
        return [(self.names.get(int(cls[i]), str(cls[i])), float(sc[i]), boxes[i].tolist())
                for i in keep]

    @staticmethod
    def nms(boxes, scores, iou):
        """점수 높은 박스를 남기고, 그 박스와 iou 이상 겹치는 박스는 버리기를 반복."""
        area = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
        order, keep = scores.argsort()[::-1], []
        while len(order):
            i, rest = order[0], order[1:]
            keep.append(i)
            xx1 = np.maximum(boxes[i, 0], boxes[rest, 0])
            yy1 = np.maximum(boxes[i, 1], boxes[rest, 1])
            xx2 = np.minimum(boxes[i, 2], boxes[rest, 2])
            yy2 = np.minimum(boxes[i, 3], boxes[rest, 3])
            inter = (xx2 - xx1).clip(0) * (yy2 - yy1).clip(0)
            order = rest[inter / (area[i] + area[rest] - inter + 1e-9) <= iou]
        return keep


def diagnose_frame(frame, max_score, conf):
    """[진단] 주사위가 안 잡힐 때 원인 추정: 초점(흐림) / 밝기 / 점수 부족."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    sharp = cv2.Laplacian(gray, cv2.CV_64F).var()   # 작을수록 흐림 (초점 문제)
    bright = gray.mean()
    why, codes = [], []
    if sharp < 60:
        codes.append("BLUR/FOCUS")
        why.append(f"BLUR(sharp {sharp:.0f}<60) → 렌즈 초점/흔들림/렌즈 오염 확인")
    if bright < 50:
        codes.append("TOO DARK")
        why.append(f"TOO DARK(bright {bright:.0f}) → 조명 밝게 / Cam Brightness 올리기")
    elif bright > 200:
        codes.append("TOO BRIGHT")
        why.append(f"TOO BRIGHT(bright {bright:.0f}) → 반사/역광, Cam Brightness 내리기")
    if conf * 0.5 <= max_score < conf:
        codes.append(f"LOW SCORE {max_score:.2f}")
        why.append(f"NEAR MISS(best {max_score:.2f} < conf {conf}) → --conf {max(0.1, max_score - 0.05):.2f} 시도")
    elif max_score < conf * 0.5:
        codes.append("NO DICE")
        why.append(f"NO DICE-LIKE OBJECT(best {max_score:.2f}) → 주사위가 화면에 있는지, 너무 멀거나 작은지 확인")
    return sharp, bright, why, codes


def draw_yolo_status(img, text, level):
    """[에러 출력] 카메라 화면 아래쪽에 YOLO 상태 표시. level: ok / warn / error"""
    if not text:
        return
    color = {"ok": (0, 160, 0), "warn": (0, 140, 255), "error": (0, 0, 220)}[level]
    font = cv2.FONT_HERSHEY_SIMPLEX
    h, w = img.shape[:2]
    cv2.rectangle(img, (0, h - 22), (w, h), color, -1)
    cv2.putText(img, f"YOLO: {text}"[:48], (4, h - 7), font, 0.42, (255, 255, 255), 1, cv2.LINE_AA)


def draw_dice(img, dets, ms):
    """[05] 검출 결과(dice)를 카메라 화면에 그리기."""
    font = cv2.FONT_HERSHEY_SIMPLEX
    S = img.shape[1] / 320                                                 # 640 폭이면 2배 (패널로 줄어듦)
    fs, ft = 0.4 * S, max(2, int(2 * S))                                   # 큰 글씨 + 굵게
    for name, conf, (x1, y1, x2, y2) in dets:
        p1, p2 = (int(x1), int(y1)), (int(x2), int(y2))
        cv2.rectangle(img, p1, p2, DICE_COLOR, max(4, int(4 * S)))         # 두꺼운 빨간 박스
        label = f"{name} {conf * 100:.0f}%"                                # 예: dice 89%
        (tw, th), base = cv2.getTextSize(label, font, fs, ft)
        ty = p1[1] - 6 if p1[1] - th - 10 >= 0 else p1[1] + th + 8         # 위에 공간 없으면 박스 안쪽
        cv2.rectangle(img, (p1[0], ty - th - 6), (p1[0] + tw + 8, ty + base), DICE_COLOR, -1)
        cv2.putText(img, label, (p1[0] + 4, ty), font, fs, (255, 255, 255), ft, cv2.LINE_AA)
    if dets:                                                               # 오른쪽 위: 찾은 개수
        text = f"FOUND: {dets[0][0].upper()} x{len(dets)}  {ms:.0f}ms"
        (tw, th), _ = cv2.getTextSize(text, font, 0.5, 2)
        x = img.shape[1] - tw - 10
        cv2.rectangle(img, (x - 4, 4), (img.shape[1] - 4, 10 + th), DICE_COLOR, -1)
        cv2.putText(img, text, (x, 8 + th), font, 0.5, (255, 255, 255), 2, cv2.LINE_AA)


class SettingsPanel:
    # 트랙바는 창에 직접 붙으므로 대시보드 옆에 추가되는 폭은 없음
    WIDTH = 0

    def __init__(self, window_name, items):
        self.win = window_name
        self.sliders = {}  # 키 → (트랙바 이름, 최대값)
        cv2.namedWindow(self.win, cv2.WINDOW_NORMAL)

        for item in items:
            if isinstance(item, str):
                continue  # 그룹 제목은 코드 정리용 (화면에는 표시하지 않음)
            key, label, default, maximum = item
            cv2.createTrackbar(label, self.win, int(default), int(maximum), lambda _x: None)
            self.sliders[key] = (label, int(maximum))

        self.height = 0

    # ── 값 읽기/쓰기 ──
    def get(self, key):
        return cv2.getTrackbarPos(self.sliders[key][0], self.win)

    def set(self, key, value):
        label, maximum = self.sliders[key]
        cv2.setTrackbarPos(label, self.win, int(max(0, min(value, maximum))))

    def all(self):
        return {key: self.get(key) for key in self.sliders}

    def compose(self, image):
        """트랙바는 창에 직접 붙어 있으므로 이미지는 그대로 반환"""
        return image


_ap = argparse.ArgumentParser(description="자율주행 + best.onnx 주사위 검출 (onnxruntime 전용)")
_ap.add_argument("--model", default=str(DEFAULT_MODEL), help="best.onnx 경로")
_ap.add_argument("--conf", type=float, default=0.5, help="검출 기준 점수 (낮을수록 많이 검출)")
_ap.add_argument("--every", type=int, default=3, help="N 프레임마다 YOLO 실행 (주행을 부드럽게)")
_ap.add_argument("--no-stop", action="store_true", help="주사위를 봐도 소리 내지 않음 (박스만 표시)")
_ap.add_argument("--beep", type=float, default=0.5, help="주사위 발견 시 삐익 소리 길이(초)")
_ap.add_argument("--resume-delay", type=float, default=3.0, help="주사위가 사라진 뒤 출발까지 기다릴 시간(초)")
ARGS = _ap.parse_args()

_model_path = Path(ARGS.model).expanduser()
if not _model_path.exists() or _model_path.suffix != ".onnx":
    raise SystemExit(f"[ERROR] Model not found: {_model_path}")
try:
    DETECTOR = OnnxDetector(_model_path)
except ImportError:
    raise SystemExit("[ERROR] pip install onnxruntime")
except Exception as e:
    raise SystemExit(f"[ERROR] 모델을 열 수 없음 ({type(e).__name__}): {e}\n"
                     "        → best.onnx 가 깨졌거나 onnxruntime 버전이 낮음. PC 에서 다시 export 후 복사")
DETECTOR.last_max = 0.0
DETECTOR.last_best = None
try:   # 시작 전 시험 추론 1회 (입력/출력 모양 확인)
    _out = DETECTOR.sess.run(None, {DETECTOR.input_name:
                                    np.zeros((1, 3, DETECTOR.size, DETECTOR.size), np.float32)})[0]
    _nc = _out.shape[1] - 4
    print(f"Model: {_model_path.name} | input {DETECTOR.size}x{DETECTOR.size} | "
          f"output {tuple(_out.shape)} | classes {DETECTOR.names}")
    if _nc != len(DETECTOR.names):
        print(f"[WARN] 출력 클래스 수({_nc}) ≠ 이름 수({len(DETECTOR.names)}) → 다른 모델일 수 있음")
except Exception as e:
    raise SystemExit(f"[ERROR] 시험 추론 실패 ({type(e).__name__}): {e}\n"
                     "        → YOLO11 detect 모델(.onnx, imgsz=320)인지 확인")
print()


# ============================================================
# 아래부터 03_self_driving/2_autoplot___rgb_filter.py 원본 (변경 부분은 [05] 표시)
# ============================================================
import sys
import os

# ============================
# 1단계: 라이브러리 및 모듈 import
# ============================
print("=" * 50)
print("  STEP 1: Loading Libraries...")
print("=" * 50)

# Raspbot 라이브러리 경로 추가
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # 이 폴더의 Raspbot_Lib.py 사용

import cv2
import numpy as np
import random
import time
from Raspbot_Lib import Raspbot

print("Libraries loaded successfully\n")

# ============================
# 사용자 설정 영역
# ============================
print("=" * 50)
print("  STEP 2: Loading Configuration...")
print("=" * 50)

# 기본 속도 설정 (-255 ~ 255)
DEFAULT_SPEED_UP = 15
DEFAULT_SPEED_DOWN = 8

# 라인 검출 설정
DEFAULT_DETECT_VALUE = 120
DEFAULT_BRIGHTNESS = 32
DEFAULT_CONTRAST = 0

# ⭐ RGB 가중치 설정 (빛 반사 필터링)
DEFAULT_R_WEIGHT = 30  # 빨강 채널 가중치 (0-100)
DEFAULT_G_WEIGHT = 40  # 초록 채널 가중치 (0-100)
DEFAULT_B_WEIGHT = 60  # 파랑 채널 가중치 (0-100) - 빛 반사 필터링에 효과적

# 방향 판단 임계값
DEFAULT_DIRECTION_THRESHOLD = 35000
DEFAULT_UP_THRESHOLD = 220000

# 중앙 윤곽선 체크 임계값 (0.0 ~ 1.0)
CENTER_CLEAR_THRESHOLD = 0.2  # 20% 미만이면 중앙이 뚫림 = 직진 (좌우 차이 없을 때만)

# 서보 모터 각도
DEFAULT_SERVO_1 = 95  # 좌우 각도 (0~180)
DEFAULT_SERVO_2 = 0  # 상하 각도 (0~110)

# 디버그 모드
DEBUG_MODE = True

# LED 효과 사용
USE_LED_EFFECTS = True
LED_ON_START = True

# 부저 사용
USE_BEEP = True
BEEP_ON_START = True
BEEP_ON_TURN = False

# 모터 사용 (처음엔 정지 상태 → SPACE 를 누르면 출발, 다시 누르면 정지)
mouse_use = False

# 상태 변수
led_state = False  # LED 상태
beep_state = False  # 부저 상태
frame_count = 0  # 프레임 카운터

print("Configuration loaded successfully")
print(f"⭐ RGB Filter: R={DEFAULT_R_WEIGHT}, G={DEFAULT_G_WEIGHT}, B={DEFAULT_B_WEIGHT}\n")

# ============================
# 2단계: 하드웨어 초기화
# ============================
print("=" * 50)
print("  STEP 3: Initializing Hardware...")
print("=" * 50)


def initialize_raspbot():
    """Raspbot 하드웨어 초기화"""
    try:
        bot = Raspbot()
        print("Raspbot hardware initialized successfully")
        return bot
    except Exception as e:
        print(f"Failed to initialize Raspbot: {e}")
        sys.exit(1)


def initialize_camera(width=320, height=240):
    """카메라 초기화 및 설정"""
    try:
        print("\nInitializing camera...")

        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        cap.set(cv2.CAP_PROP_BRIGHTNESS, DEFAULT_BRIGHTNESS)
        cap.set(cv2.CAP_PROP_CONTRAST, DEFAULT_CONTRAST)
        cap.set(cv2.CAP_PROP_SATURATION, 50)
        cap.set(cv2.CAP_PROP_EXPOSURE, 100)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)   # [FIX-8] 오래된 프레임이 쌓이지 않게 (지연 감소)

        ret, frame = cap.read()
        if not ret or frame is None:
            raise Exception("Cannot read frame from camera")

        actual_height, actual_width = frame.shape[:2]
        print(f"USB camera initialized successfully")
        print(f"   - Requested resolution: {width}x{height}")
        print(f"   - Actual resolution: {actual_width}x{actual_height}")

        return cap
    except Exception as e:
        print(f"\nFailed to initialize camera: {e}\n")
        raise


def setup_initial_hardware_state(bot):
    """초기 하드웨어 상태 설정"""
    # LED 초기화
    bot.Ctrl_WQ2812_ALL(0, 0)  # 시작 시 LED OFF
    print("LED initialized (OFF)")

    # 부저 초기화
    bot.Ctrl_BEEP_Switch(0)
    print("Beeper initialized (OFF)")

    # 부저 테스트 (옵션)
    if BEEP_ON_START and USE_BEEP:
        bot.Ctrl_BEEP_Switch(1)
        time.sleep(0.2)
        bot.Ctrl_BEEP_Switch(0)
        print("Beeper test completed")

    # 서보 모터 초기 위치
    bot.Ctrl_Servo(1, DEFAULT_SERVO_1)
    bot.Ctrl_Servo(2, DEFAULT_SERVO_2)
    print(
        f"Servo motors initialized (S1:{DEFAULT_SERVO_1}deg, S2:{DEFAULT_SERVO_2}deg)"
    )

    # 모터 정지
    for i in range(4):
        bot.Ctrl_Muto(i, 0)
    print("Motors stopped and initialized")
    print("=" * 50 + "\n")


# Raspbot 및 카메라 초기화
bot = initialize_raspbot()

try:
    cap = initialize_camera()
except Exception as e:
    del bot
    sys.exit(1)

setup_initial_hardware_state(bot)

# ============================
# 3단계: 트랙바 및 윈도우 설정
# ============================
print("=" * 50)
print("  STEP 4: Setting up Trackbars and Windows...")
print("=" * 50)


def nothing(x):
    """트랙바 콜백 함수"""
    pass


# ⭐ 설정 창: OpenCV 트랙바 대신 커스텀 패널 (항목 간격/그룹 제목 지원)
# (05번: settings_panel.py 를 따로 두지 않도록 SettingsPanel 클래스는 파일 위쪽에 포함됨)

SETTINGS_ITEMS = [
    "Camera direction (servo)",
    ("servo_1_angle", "Cam Pan  L<->R deg", DEFAULT_SERVO_1, 180),
    ("servo_2_angle", "Cam Tilt Dn<->Up deg", DEFAULT_SERVO_2, 110),
    "Look area (ROI)",
    ("roi_top_y", "Look Area Top", 695, 1000),
    ("roi_bottom_y", "Look Area Bottom", 812, 1000),
    "Line detection",
    ("detect_value", "Line Brightness Cut", DEFAULT_DETECT_VALUE, 150),
    "RGB filter (reflection)",
    ("r_weight", "RGB Filter  R weight", DEFAULT_R_WEIGHT, 100),
    ("g_weight", "RGB Filter  G weight", DEFAULT_G_WEIGHT, 100),
    ("b_weight", "RGB Filter  B weight", DEFAULT_B_WEIGHT, 100),
    "Decision thresholds",
    ("direction_threshold", "Turn if L-R diff >", DEFAULT_DIRECTION_THRESHOLD, 500000),
    ("up_threshold", "Wall if L/R avg >", DEFAULT_UP_THRESHOLD, 500000),   # [FIX-2] 의미 수정
    "Motor speed",
    ("motor_up_speed", "Speed Fast(straight)", DEFAULT_SPEED_UP, 255),
    ("motor_down_speed", "Speed Slow(turn)", DEFAULT_SPEED_DOWN, 255),
    "Camera image",
    ("brightness", "Cam Brightness", DEFAULT_BRIGHTNESS, 100),
    ("contrast", "Cam Contrast", DEFAULT_CONTRAST, 100),
    ("saturation", "Cam Color(Saturation)", 0, 100),
    ("gain", "Cam Gain(Sensitivity)", 0, 100),
]
# ⭐ UI 개선: 4개의 개별 창 → 하나의 대시보드 창 (2x2 + 하단 상태바)
DASHBOARD_WINDOW = "Raspbot Dashboard"
PANEL_W, PANEL_H = 320, 240
# 대시보드는 원래 크기 그대로 표시 (패널 1칸 = 320x240, 확대/축소 없음)
# 설정 트랙바는 별도 창 ("Camera Settings"), 대시보드는 영상만 표시
settings_panel = SettingsPanel("Camera Settings", SETTINGS_ITEMS)
cv2.resizeWindow("Camera Settings", 500, 750)
# AUTOSIZE: 이미지 크기 = 창 크기 (여백 없이 꽉 채움), GUI_NORMAL: Qt 툴바/상태바 숨김
cv2.namedWindow(DASHBOARD_WINDOW, cv2.WINDOW_AUTOSIZE | cv2.WINDOW_GUI_NORMAL)
dash_win_w = PANEL_W * 2
# 한 화면에 나란히 배치: 왼쪽 = 대시보드, 오른쪽 = 설정 창 (겹치지 않게)
cv2.moveWindow(DASHBOARD_WINDOW, 0, 0)
cv2.moveWindow("Camera Settings", dash_win_w + 10, 0)

print("Settings panel and windows configured successfully")
print("⭐ RGB weight sliders added for light reflection filtering\n")

# ============================
# 4단계: 이미지 처리 함수 정의
# ============================
print("=" * 50)
print("  STEP 5: Defining Image Processing Functions")
print("=" * 50)


def apply_roi_visualization(frame, pts_src, actual_w, actual_h, top_y, bottom_y):
    """ROI 영역 시각화"""
    pts = pts_src.reshape((-1, 1, 2)).astype(np.int32)
    frame_with_rect = cv2.polylines(
        frame.copy(), [pts], isClosed=True, color=(0, 255, 0), thickness=2
    )

    cv2.putText(
        frame_with_rect,
        f"Resolution: {actual_w}x{actual_h}",
        (10, 20),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (0, 255, 255),
        2,
    )
    cv2.putText(
        frame_with_rect,
        f"ROI Top: {top_y} / Bottom: {bottom_y}",
        (10, 40),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (0, 255, 255),
        2,
    )
    return frame_with_rect


def calculate_roi_points(actual_w, actual_h, roi_top_y, roi_bottom_y):
    """ROI 포인트 계산"""
    top_y = int(roi_top_y * actual_h / 1000)
    bottom_y = int(roi_bottom_y * actual_h / 1000)
    top_y = max(0, min(top_y, actual_h - 1))
    bottom_y = max(0, min(bottom_y, actual_h - 1))

    if top_y >= bottom_y:
        top_y = max(0, bottom_y - 50)

    margin = 10
    pts_src = np.float32(
        [
            [margin, bottom_y],
            [actual_w - margin, bottom_y],
            [actual_w - margin, top_y],
            [margin, top_y],
        ]
    )

    return pts_src, top_y, bottom_y


def apply_perspective_transform(frame, pts_src, target_w=320, target_h=240):
    """원근 변환 적용"""
    pts_dst = np.float32([[0, target_h], [target_w, target_h], [target_w, 0], [0, 0]])
    mat_affine = cv2.getPerspectiveTransform(pts_src, pts_dst)
    frame_transformed = cv2.warpPerspective(frame, mat_affine, (target_w, target_h))
    return frame_transformed


def weighted_gray(image, r_weight, g_weight, b_weight):
    """
    ⭐ RGB 가중치 기반 그레이스케일 변환 (빛 반사 필터링)
    
    목적:
        도로 검정색 표면의 빛 반사로 인한 오검출 방지
        RGB 채널별 가중치를 조정하여 최적의 도로선 감지
    
    Args:
        image: BGR 컬러 이미지
        r_weight: 빨강 채널 가중치 (0~100)
        g_weight: 초록 채널 가중치 (0~100)
        b_weight: 파랑 채널 가중치 (0~100)
    
    Returns:
        그레이스케일 이미지 (단일 채널)
    
    사용 예시:
        밝은 환경 (빛 반사 심함): R↓(30), G=중간(40), B↑(60-80)
        어두운 환경: R↑(60), G=중간(40), B↓(30)
        
    원리:
        - 파랑 채널(B)은 빛 반사에 덜 민감
        - 빨강 채널(R)은 빛 반사에 민감
        - B 가중치를 높이면 빛 반사 영역이 상대적으로 어둡게 처리됨
    """
    # 가중치를 0~1 범위로 정규화
    r_weight /= 100.0
    g_weight /= 100.0
    b_weight /= 100.0

    # OpenCV는 BGR 순서: image[:,:,0]=B, image[:,:,1]=G, image[:,:,2]=R
    # 가중 합산으로 그레이스케일 생성
    weighted_gray_frame = cv2.addWeighted(
        cv2.addWeighted(image[:, :, 2], r_weight, image[:, :, 1], g_weight, 0),
        1.0,
        image[:, :, 0],
        b_weight,
        0,
    )
    
    return weighted_gray_frame


def detect_road_lines(color_frame, gray_frame, detect_value):
    """
    도로선 감지 (빨간색 + 엷은 회색) - RGB 필터링 버전
    
    ⭐ 변경사항: gray_frame이 이제 RGB 가중치 기반으로 생성됨
    
    처리 방식:
    1. HSV 변환하여 빨간색 범위 감지
    2. RGB 가중치 기반 그레이스케일로 엷은 회색(흰색 계열) 감지
    3. 두 마스크 결합
    4. 노이즈 제거

    결과:
    - 빨간색/회색 도로선: 255 (흰색)
    - 검정색 도로/장애물: 0 (검정)

    히스토그램 해석:
    - 합이 클수록 = 도로선이 많음 = 막힘 또는 경계
    - 합이 작을수록 = 검정 도로가 많음 = 주행 가능
    """
    # 1. HSV 변환 (빨간색 감지를 위해)
    hsv_frame = cv2.cvtColor(color_frame, cv2.COLOR_BGR2HSV)

    # 빨간색 범위 감지 (HSV에서 빨간색은 0도 근처와 180도 근처 두 영역)
    # 빨간색 범위 1: 0-10도
    lower_red1 = np.array([0, 70, 50])
    upper_red1 = np.array([10, 255, 255])
    mask_red1 = cv2.inRange(hsv_frame, lower_red1, upper_red1)

    # 빨간색 범위 2: 170-180도
    lower_red2 = np.array([170, 70, 50])
    upper_red2 = np.array([180, 255, 255])
    mask_red2 = cv2.inRange(hsv_frame, lower_red2, upper_red2)

    # 두 빨간색 마스크 결합
    mask_red = cv2.bitwise_or(mask_red1, mask_red2)

    # 2. 엷은 회색/흰색 감지 (RGB 가중치 기반 그레이스케일 사용)
    # detect_value를 기준으로 밝은 영역 감지
    threshold_gray = max(detect_value - 30, 80)
    _, mask_gray = cv2.threshold(gray_frame, threshold_gray, 255, cv2.THRESH_BINARY)

    # 너무 어두운 부분(검정 도로)은 제외
    dark_threshold = 50  # 50 이하는 확실한 검정 도로
    _, mask_dark = cv2.threshold(gray_frame, dark_threshold, 255, cv2.THRESH_BINARY)
    mask_gray = cv2.bitwise_and(mask_gray, mask_dark)

    # 3. 빨간색과 회색 마스크 결합
    mask_lines = cv2.bitwise_or(mask_red, mask_gray)

    # 4. 노이즈 제거
    kernel = np.ones((3, 3), np.uint8)
    mask_lines = cv2.morphologyEx(mask_lines, cv2.MORPH_CLOSE, kernel)
    mask_lines = cv2.morphologyEx(mask_lines, cv2.MORPH_OPEN, kernel)

    return mask_lines


def visualize_direction_on_frame(
    binary_frame, direction, left_sum, center_sum, right_sum, rgb_weights
):
    """
    프레임에 방향 정보 시각화 (3등분 방식 + RGB 가중치 표시)

    Args:
        binary_frame: 이진화된 프레임
        direction: 결정된 방향 (LEFT/UP/RIGHT)
        left_sum: 좌측 영역 히스토그램 합
        center_sum: 중앙 영역 히스토그램 합
        right_sum: 우측 영역 히스토그램 합
        rgb_weights: RGB 가중치 튜플 (r, g, b)

    시각화 요소:
    - 방향 표시 (DIR: LEFT/UP/RIGHT)
    - 히스토그램 합계 (작을수록 도로 많음)
    - 3등분 영역 구분선 및 라벨
    - ⭐ RGB 가중치 표시
    """
    # 컬러 이미지로 변환 (텍스트 표시를 위해)
    frame_color = cv2.cvtColor(binary_frame, cv2.COLOR_GRAY2BGR)
    h, w = frame_color.shape[:2]

    # 방향 텍스트 배경
    overlay = frame_color.copy()
    cv2.rectangle(overlay, (0, 0), (w, 110), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.7, frame_color, 0.3, 0, frame_color)

    # 방향 텍스트 표시
    direction_text = f"DIR: {direction}"
    direction_color = (0, 255, 0) if direction == "UP" else (0, 255, 255)
    cv2.putText(
        frame_color,
        direction_text,
        (10, 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.0,
        direction_color,
        2,
    )

    # 히스토그램 값 표시
    hist_text = f"L:{left_sum:7d} C:{center_sum:7d} R:{right_sum:7d}"
    cv2.putText(
        frame_color,
        hist_text,
        (10, 60),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        (255, 255, 255),
        1,
    )

    # 비율 표시 (작을수록 주행 가능)
    # [FIX-1] 1/3 영역의 최대값 = (폭/3) * 높이 * 255
    max_third = max(1.0, (w / 3) * binary_frame.shape[0] * 255)
    left_ratio = left_sum / max_third
    center_ratio = center_sum / max_third
    right_ratio = right_sum / max_third

    ratio_text = (
        f"Ratio(Low=OK) - L:{left_ratio:.2f} C:{center_ratio:.2f} R:{right_ratio:.2f}"
    )
    cv2.putText(
        frame_color,
        ratio_text,
        (10, 80),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.4,
        (200, 200, 200),
        1,
    )

    # ⭐ RGB 가중치 표시
    r_w, g_w, b_w = rgb_weights
    rgb_text = f"RGB Filter: R:{r_w} G:{g_w} B:{b_w}"
    cv2.putText(
        frame_color,
        rgb_text,
        (10, 100),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.35,
        (150, 255, 255),
        1,
    )

    # 3등분 구분선 표시
    left_line = w // 3
    right_line = 2 * w // 3

    # 왼쪽 구분선 (파란색)
    cv2.line(frame_color, (left_line, 0), (left_line, h), (255, 0, 0), 2)
    # 오른쪽 구분선 (파란색)
    cv2.line(frame_color, (right_line, 0), (right_line, h), (255, 0, 0), 2)

    # LEFT/CENTER/RIGHT 라벨 (하단)
    label_y = h - 10
    cv2.putText(
        frame_color,
        "LEFT",
        (w // 6 - 20, label_y),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (255, 255, 0),
        2,
    )
    cv2.putText(
        frame_color,
        "CENTER",
        (w // 2 - 35, label_y),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (0, 255, 0),
        2,
    )
    cv2.putText(
        frame_color,
        "RIGHT",
        (5 * w // 6 - 25, label_y),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (255, 255, 0),
        2,
    )

    return frame_color


def process_frame(frame, detect_value, roi_top_y, roi_bottom_y, r_weight, g_weight, b_weight):
    """
    프레임 처리 및 도로선 검출 (RGB 필터링 버전)

    처리 단계:
    1. 실제 해상도 확인 및 ROI 계산
    2. ROI 영역 시각화
    3. 원근 변환 적용
    4. ⭐ RGB 가중치 기반 그레이스케일 변환 (빛 반사 필터링)
    5. 도로선 감지 (빨간색 + 엷은 회색)
    """
    # 1. 실제 해상도 확인 및 ROI 계산
    actual_h, actual_w = frame.shape[:2]
    pts_src, top_y, bottom_y = calculate_roi_points(
        actual_w, actual_h, roi_top_y, roi_bottom_y
    )

    # 2. ROI 영역 시각화
    frame_with_rect = apply_roi_visualization(
        frame, pts_src, actual_w, actual_h, top_y, bottom_y
    )

    # 3. 원근 변환 적용
    frame_transformed = apply_perspective_transform(frame, pts_src)

    # 4. ⭐ RGB 가중치 기반 그레이스케일 변환 (빛 반사 필터링)
    gray_frame = weighted_gray(frame_transformed, r_weight, g_weight, b_weight)

    # 5. 도로선 감지 (빨간색 + 엷은 회색)
    binary_frame = detect_road_lines(frame_transformed, gray_frame, detect_value)

    # ⭐ 화면 출력은 대시보드에서 한 번에 처리
    return binary_frame, {
        "frame": frame_with_rect,
        "transformed": frame_transformed,
        "gray": gray_frame,
    }


# ============================
# ⭐ 대시보드 UI 함수
# ============================
def _fit_panel(img, title):
    """이미지를 패널 크기로 맞추고 제목 배지를 붙임"""
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    panel = cv2.resize(img, (PANEL_W, PANEL_H))
    (tw, th), _ = cv2.getTextSize(title, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
    cv2.rectangle(panel, (0, PANEL_H - th - 10), (tw + 10, PANEL_H), (40, 40, 40), -1)
    cv2.putText(panel, title, (5, PANEL_H - 6), cv2.FONT_HERSHEY_SIMPLEX,
                0.45, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.rectangle(panel, (0, 0), (PANEL_W - 1, PANEL_H - 1), (80, 80, 80), 1)
    return panel


def draw_histogram_bar(histogram, width, height, direction_threshold):
    """열 히스토그램 그래프 (도로선 분포를 막대로 표시)"""
    canvas = np.full((height, width, 3), 25, np.uint8)
    if len(histogram) == 0:
        return canvas
    hist = cv2.resize(histogram.astype(np.float32).reshape(1, -1), (width, 1)).ravel()
    peak = max(float(hist.max()), 1.0)
    third = width // 3
    for x, v in enumerate(hist):
        h = int(v / peak * (height - 20))
        zone = 0 if x < third else (1 if x < 2 * third else 2)
        color = [(255, 200, 0), (0, 220, 0), (255, 200, 0)][zone]
        cv2.line(canvas, (x, height - 1), (x, height - 1 - h), color, 1)
    for x in (third, 2 * third):
        cv2.line(canvas, (x, 0), (x, height), (255, 80, 80), 1)
    cv2.putText(canvas, "Column histogram (high = road line)", (5, 14),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1, cv2.LINE_AA)
    return canvas


def draw_status_bar(width, direction, params, fps, paused, show_help):
    """하단 상태바: 방향 화살표, 모터/LED 상태, FPS, 단축키"""
    bar = np.full((70, width, 3), 15, np.uint8)
    colors = {"UP": (0, 220, 0), "LEFT": (0, 200, 255), "RIGHT": (0, 200, 255)}
    c = colors.get(direction, (200, 200, 200))
    cx, cy = 35, 35
    arrows = {"UP": ((cx, cy + 20), (cx, cy - 20)),
              "LEFT": ((cx + 20, cy), (cx - 20, cy)),
              "RIGHT": ((cx - 20, cy), (cx + 20, cy))}
    if direction in arrows:
        cv2.arrowedLine(bar, *arrows[direction], c, 4, tipLength=0.5)
    cv2.putText(bar, direction, (70, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, c, 2, cv2.LINE_AA)

    motor_txt = "PAUSED" if paused else ("MOTOR ON" if mouse_use else "MOTOR OFF")
    motor_col = (0, 165, 255) if paused else ((0, 220, 0) if mouse_use else (0, 0, 255))
    if dice_stop and mouse_use and not paused:                     # [05] 주사위 때문에 정지 중
        motor_txt, motor_col = "DICE STOP", (0, 255, 255)
        if dice_waiting:                                           # 사라진 뒤 출발까지 남은 시간
            left = max(0.0, ARGS.resume_delay - (time.time() - dice_last_seen))
            motor_txt = f"GO {left:.1f}s"
    cv2.putText(bar, motor_txt, (70, 58), cv2.FONT_HERSHEY_SIMPLEX, 0.5, motor_col, 1, cv2.LINE_AA)

    # LED 바 표시: 실제 켜진 색의 막대 8칸 (꺼지면 어두운 칸)
    lx = 200
    cv2.putText(bar, "LED", (lx, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (230, 230, 230), 1, cv2.LINE_AA)
    name, col = LED_COLORS.get(led_color, ("OFF", (70, 70, 70)))
    for i in range(8):
        x = lx + 34 + i * 11
        cv2.rectangle(bar, (x, 16), (x + 8, 30), col, -1)
    cv2.putText(bar, name if led_state else "OFF", (lx + 126, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                col if led_state else (150, 150, 150), 1, cv2.LINE_AA)
    info = (f"FPS {fps:4.1f} | Spd {params['motor_up_speed']}/{params['motor_down_speed']}"
            f" | RGB {params['r_weight']}/{params['g_weight']}/{params['b_weight']}")
    cv2.putText(bar, info, (lx + 190, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (230, 230, 230), 1, cv2.LINE_AA)
    cv2.putText(bar, "[ESC]Exit [SPACE]Motor [P]Pause [S]Snapshot [L]LED [B]Beep [H]Help",
                (200, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (150, 150, 150), 1, cv2.LINE_AA)
    return bar


def draw_help_overlay(img):
    """도움말 오버레이 (H 키)"""
    lines = [
        "HELP",
        "ESC   : Exit",
        "SPACE : Motor ON/OFF",
        "P     : Pause driving (car stops)",
        "S     : Save snapshot (dashboard PNG)",
        "L / B : LED bar / Beeper toggle",
        "H     : Close help",
        "",
        "Bright/reflective: R30 G40 B60~80",
        "Dark: R60 G40 B30",
    ]
    overlay = img.copy()
    x0, y0, x1 = 60, 40, img.shape[1] - 60
    y1 = y0 + 30 + 24 * len(lines)
    cv2.rectangle(overlay, (x0, y0), (x1, y1), (20, 20, 20), -1)
    cv2.addWeighted(overlay, 0.85, img, 0.15, 0, img)
    for i, t in enumerate(lines):
        cv2.putText(img, t, (x0 + 20, y0 + 30 + i * 24), cv2.FONT_HERSHEY_SIMPLEX,
                    0.6 if i == 0 else 0.5, (0, 255, 255) if i == 0 else (240, 240, 240),
                    2 if i == 0 else 1, cv2.LINE_AA)
    return img


# ============================
# ⭐ 4번 패널: 구역 분석 → 결정 (2_autoplot___rgb_filter.py 와 같은 구성)
# ============================
_FONT = cv2.FONT_HERSHEY_SIMPLEX
_GREEN, _YELLOW, _RED = (0, 220, 0), (0, 220, 255), (0, 0, 255)
_WHITE, _GRAY = (255, 255, 255), (160, 160, 160)

# 규칙 번호는 decide_direction() 이 _dir_state["rule"] 에 기록 (회전 유지/벽 고정 포함)
_RULES = ["1  |R-L| > DirTh", "2  C < 20%", "3  wall: avg > UpTh", "4  freer side"]


def _ratio_color(ratio):
    """도로선 비율에 따른 색: 초록(주행 가능) / 노랑 / 빨강(막힘)"""
    if ratio < CENTER_CLEAR_THRESHOLD:
        return _GREEN
    return _YELLOW if ratio < 0.5 else _RED


def _draw_arrow(img, direction, center, size):
    """결정 방향 화살표 (직진=초록, 회전=노랑)"""
    cx, cy = center
    color = _GREEN if direction == "UP" else _YELLOW
    if direction == "UP":
        start, end = (cx, cy + size), (cx, cy - size)
    elif direction == "LEFT":
        start, end = (cx + size, cy), (cx - size, cy)
    else:
        start, end = (cx - size, cy), (cx + size, cy)
    cv2.arrowedLine(img, start, end, color, 8, tipLength=0.45)


def draw_analysis_panel(mask, direction, left_sum, center_sum, right_sum, params):
    """④ 분석 패널: 구역 막대 / 결정 방향 화살표 / 좌우 균형 게이지 / 규칙 목록"""
    img = np.full((PANEL_H, PANEL_W, 3), 22, np.uint8)
    cv2.rectangle(img, (0, 0), (PANEL_W, 22), (30, 30, 30), -1)
    cv2.putText(img, "4. Zone analysis -> Decision", (6, 16), _FONT, 0.5, _YELLOW, 1, cv2.LINE_AA)

    # 구역별 도로선 비율 막대 (구역 넓이 x 높이 대비 %)
    mh, mw = mask.shape[:2]
    widths = (mw // 3, 2 * mw // 3 - mw // 3, mw - 2 * mw // 3)
    top, bottom, bar_w, gap, x0 = 48, 118, 38, 18, 10
    for i, (name, s) in enumerate(zip("LCR", (left_sum, center_sum, right_sum))):
        ratio = s / max(widths[i] * mh * 255, 1)
        x = x0 + i * (bar_w + gap)
        bar_h = int(min(ratio, 1.0) * (bottom - top))
        cv2.rectangle(img, (x, top), (x + bar_w, bottom), (70, 70, 70), 1)
        cv2.rectangle(img, (x, bottom - bar_h), (x + bar_w, bottom), _ratio_color(ratio), -1)
        pct = f"{ratio:.0%}"
        (tw, _), _ = cv2.getTextSize(pct, _FONT, 0.42, 1)
        cv2.putText(img, pct, (x + (bar_w - tw) // 2, top - 5), _FONT, 0.42, _WHITE, 1, cv2.LINE_AA)
        cv2.putText(img, name, (x + 13, bottom + 15), _FONT, 0.5, _GRAY, 1, cv2.LINE_AA)
    clear_y = bottom - int(CENTER_CLEAR_THRESHOLD * (bottom - top))
    right_end = x0 + 3 * bar_w + 2 * gap
    for xs in range(x0 - 4, right_end + 4, 8):  # 20% 직진 기준 점선
        cv2.line(img, (xs, clear_y), (xs + 4, clear_y), (0, 200, 0), 1)
    cv2.putText(img, "20%", (right_end + 4, clear_y + 4), _FONT, 0.35, (0, 200, 0), 1, cv2.LINE_AA)

    # 결정 방향 카드 (큰 화살표) — [05] 주사위 정지 중이면 STOP 표시
    stopped = dice_stop and not paused
    dir_color = _RED if stopped else (_GREEN if direction == "UP" else _YELLOW)
    cv2.rectangle(img, (200, 30), (310, 132), (50, 50, 50), -1)
    cv2.rectangle(img, (200, 30), (310, 132), dir_color, 1)
    if stopped:
        cv2.rectangle(img, (233, 50), (277, 94), _RED, -1)
        label = "DICE STOP"
    else:
        _draw_arrow(img, direction, (255, 72), 26)
        label = "STRAIGHT" if direction == "UP" else direction
    (tw, _), _ = cv2.getTextSize(label, _FONT, 0.55, 2)
    cv2.putText(img, label, (255 - tw // 2, 122), _FONT, 0.55, dir_color, 2, cv2.LINE_AA)

    # 좌우 균형 게이지 (R - L): 회색 구간 안 = 회전 안 함
    th = params["direction_threshold"]
    diff = right_sum - left_sum
    y, gx0, gx1 = 152, 12, 308
    cx, half = (gx0 + gx1) // 2, (gx1 - gx0) // 2
    span = max(2 * th, abs(diff) * 1.1, 1)
    th_px = int(th / span * half)
    cv2.putText(img, "L <", (gx0, y - 8), _FONT, 0.38, _GRAY, 1, cv2.LINE_AA)
    cv2.putText(img, "> R  lines balance", (gx1 - 112, y - 8), _FONT, 0.38, _GRAY, 1, cv2.LINE_AA)
    cv2.rectangle(img, (gx0, y), (gx1, y + 10), (0, 90, 120), -1)
    cv2.rectangle(img, (cx - th_px, y), (cx + th_px, y + 10), (90, 90, 90), -1)
    cv2.line(img, (cx, y - 2), (cx, y + 12), _WHITE, 1)
    mx = int(cx + np.clip(diff / span, -1, 1) * half)
    color = _YELLOW if abs(diff) > th else _WHITE
    tri = np.array([[mx, y + 11], [mx - 6, y + 21], [mx + 6, y + 21]], np.int32)
    cv2.fillPoly(img, [tri], color)
    cv2.putText(img, f"R-L = {diff:+,}   (DirTh {th:,})", (gx0, y + 34), _FONT, 0.38,
                color, 1, cv2.LINE_AA)

    # 규칙 목록 (이번 프레임에 적용된 규칙 강조, 유지/고정 중이면 * 표시)
    fired, held = _dir_state["rule"], _dir_state["held"]
    for i, text in enumerate(_RULES):
        x, yy = 8 + (i % 2) * 158, 200 + (i // 2) * 16
        active = (i + 1) == fired
        if active:
            cv2.rectangle(img, (x - 3, yy - 11), (x + 152, yy + 4), (0, 90, 0), -1)
            if held:
                text += " *hold"
        cv2.putText(img, text, (x, yy), _FONT, 0.36, _WHITE if active else (110, 110, 110),
                    1, cv2.LINE_AA)
    return img


def build_dashboard(views, analysis_panel, histogram, direction, params,
                    fps, paused, show_help):
    """2x2 패널 + 히스토그램 그래프 + 상태바를 하나의 이미지로 합성"""
    top = np.hstack([_fit_panel(views["frame"], "1. Camera + ROI + Dice"),
                     _fit_panel(views["transformed"], "2. Bird's-eye view")])
    bottom = np.hstack([_fit_panel(views["gray"], "3. RGB weighted gray"),
                        analysis_panel])
    hist = draw_histogram_bar(histogram, PANEL_W * 2, 80, params["direction_threshold"])
    status = draw_status_bar(PANEL_W * 2, direction, params, fps, paused, show_help)
    dash = np.vstack([top, bottom, hist, status])
    if show_help:
        dash = draw_help_overlay(dash)
    return dash


print("Image processing functions defined successfully")
print("⭐ RGB weighted grayscale conversion added\n")

# ============================
# 5단계: 차량 제어 함수 정의
# ============================
print("=" * 50)
print("  STEP 6: Defining Car Control Functions")
print("=" * 50)


def set_motor_speeds(motor_0, motor_1, motor_2, motor_3):
    """모터 속도 설정"""
    if not mouse_use:
        bot.Ctrl_Muto(0, 0)
        bot.Ctrl_Muto(1, 0)
        bot.Ctrl_Muto(2, 0)
        bot.Ctrl_Muto(3, 0)
        return
    bot.Ctrl_Muto(0, motor_0)
    bot.Ctrl_Muto(1, motor_1)
    bot.Ctrl_Muto(2, motor_2)
    bot.Ctrl_Muto(3, motor_3)


def car_run(speed_left, speed_right):
    """전진"""
    set_motor_speeds(speed_left, speed_left, speed_right, speed_right)


def car_stop():
    """정지"""
    set_motor_speeds(0, 0, 0, 0)


def car_left(speed_left, speed_right):
    """좌회전 (제자리 회전)"""
    set_motor_speeds(-speed_left, -speed_left, speed_right, speed_right)


def car_right(speed_left, speed_right):
    """우회전 (제자리 회전)"""
    set_motor_speeds(speed_left, speed_left, -speed_right, -speed_right)


# LED 바 색 번호 → 화면 표시용 (이름, BGR)
LED_COLORS = {0: ("RED", (0, 0, 255)), 1: ("GREEN", (0, 220, 0)), 2: ("BLUE", (255, 80, 0)),
              3: ("YELLOW", (0, 220, 255)), 4: ("PURPLE", (200, 0, 200)),
              5: ("CYAN", (255, 220, 0)), 6: ("WHITE", (255, 255, 255))}
led_color = None  # 현재 LED 바 색 번호 (None = 꺼짐)


def set_led_effect(mode):
    """LED 바 색 설정 (L 로 꺼져 있거나 mode=None 이면 끔).
    [FIX-6] 바뀔 때만 I2C 전송 (매 프레임 전송하면 루프가 느려짐)"""
    global led_color
    if not (USE_LED_EFFECTS and led_state):
        mode = None
    if mode == led_color:
        return
    if mode is None:
        bot.Ctrl_WQ2812_ALL(0, 0)
    else:
        bot.Ctrl_WQ2812_ALL(1, mode)
    led_color = mode


def log_car_action(action_name, speed=None):
    """차량 동작 로그 출력 — [FIX-7] 10프레임에 한 번만 (print 가 루프를 느리게 함)"""
    if not DEBUG_MODE or frame_count % 10:
        return
    if speed:
        print(f"{action_name} - Speed: {speed}")
    else:
        print(action_name)


def control_car(direction, up_speed, down_speed):
    """차량 제어 메인 함수"""
    if not mouse_use:
        car_stop()
        set_led_effect(None)
        return
    if direction == "UP":
        car_run(up_speed, up_speed)
        log_car_action("FORWARD", up_speed)
        set_led_effect(1)
    elif direction == "LEFT":
        car_left(down_speed, up_speed)
        log_car_action("TURN LEFT")
        set_led_effect(3)
    elif direction == "RIGHT":
        car_right(up_speed, down_speed)
        log_car_action("TURN RIGHT")
        set_led_effect(3)


print("Car control functions defined successfully\n")

# ============================
# 6단계: 서보 모터 제어 함수 정의
# ============================
print("=" * 50)
print("  STEP 7: Defining Servo Motor Control Functions")
print("=" * 50)


def rotate_servo(servo_id, angle):
    """
    서보 모터 회전

    단계:
    1. Servo 2 각도 제한 확인 (최대 110도)
    2. 서보 모터 제어
    """
    if servo_id == 2 and angle > 110:
        angle = 110
    bot.Ctrl_Servo(servo_id, angle)


print("Servo motor control functions defined successfully\n")

# ============================
# 7단계: 방향 결정 함수 정의
# ============================
print("=" * 50)
print("  STEP 8: Defining Direction Decision Functions")
print("=" * 50)


def analyze_histogram(histogram, rows=240):
    """
    히스토그램 3등분 분석

    [FIX-1] 비율 정규화 버그 수정
      histogram 은 '열마다 행(rows)개 픽셀의 합' 이므로 한 열의 최대값은 rows*255 이다.
      기존 코드는 cols*255 로만 나눠서 ratio 가 0~240 까지 나왔고,
      'center_ratio < 0.2 (20%)' 조건이 사실상 '중앙에 선이 거의 0' 일 때만 참이었다.
      → 이제 ratio 는 진짜 '선 픽셀 비율(0~1)' 이다.
    """
    length = len(histogram)
    left_end = length // 3
    right_start = 2 * length // 3

    left_sum = int(np.sum(histogram[:left_end]))
    center_sum = int(np.sum(histogram[left_end:right_start]))
    right_sum = int(np.sum(histogram[right_start:]))

    full = rows * 255.0
    left_ratio = left_sum / (left_end * full) if left_end > 0 else 0
    center_ratio = center_sum / ((right_start - left_end) * full) if right_start > left_end else 0
    right_ratio = right_sum / ((length - right_start) * full) if length > right_start else 0

    return left_sum, center_sum, right_sum, left_ratio, center_ratio, right_ratio


# [FIX-3/4] 방향 결정 상태 (프레임 사이에 기억)
TURN_HOLD_FRAMES = 4         # 회전을 시작하면 최소 이 프레임 수만큼 유지 (좌우 떨림 방지)
WALL_HOLD_SEC = 0.8          # 정면 벽 회피 방향을 고정하는 시간 (매 프레임 랜덤 → 지그재그 방지)
_dir_state = {"last": "UP", "hold": 0, "wall_dir": None, "wall_until": 0.0,
              "rule": 4, "held": False}   # rule/held: 4번 패널 규칙 강조용


def _beep_async(duration):
    """[FIX-5] 부저를 켜고 끌 시각만 기록 (time.sleep 으로 주행 루프를 멈추지 않음)."""
    global beep_off_at
    if not USE_BEEP:
        return
    bot.Ctrl_BEEP_Switch(1)
    beep_off_at = time.time() + duration


def _beep_pattern(times=2, on=0.15, off=0.1):
    """주사위 경고음 '삐익삐익' — 켜고/끌 시각 목록만 예약 (주행 루프를 멈추지 않음)."""
    global beep_schedule
    if not USE_BEEP:
        return
    now = time.time()
    beep_schedule = []
    for i in range(times):
        start = now + i * (on + off)
        beep_schedule += [(start, 1), (start + on, 0)]


def _update_beep():
    """매 프레임 호출: 예약된 시각이 된 부저 ON/OFF 를 실행."""
    global beep_off_at
    if beep_off_at and time.time() >= beep_off_at:
        bot.Ctrl_BEEP_Switch(0)
        beep_off_at = 0.0
    while beep_schedule and time.time() >= beep_schedule[0][0]:
        bot.Ctrl_BEEP_Switch(beep_schedule.pop(0)[1])


def decide_direction(
    histogram, direction_threshold, up_threshold, detect_value, roi_top_y, roi_bottom_y,
    rows=240, verbose=False,
):
    """
    히스토그램 기반 방향 결정 (3등분 분석 - 버그 수정 버전)

    우선순위:
      1. abs(R - L) > direction_threshold  → 선이 적은 쪽으로 회전
      2. center_ratio < CENTER_CLEAR_THRESHOLD → 직진 (중앙이 뚫림)
      3. [FIX-2] 중앙이 막혔는데 좌우 차이가 작음 = '정면 벽'
           - (L+R)/2 > up_threshold : 양옆도 막힘 → 벽 회피 방향을 WALL_HOLD_SEC 동안 고정
           - 아니면 선이 조금이라도 적은 쪽
         (기존: avg < threshold 일 때만 랜덤, 정면이 꽉 막혀 avg 가 크면 '직진' → 벽에 돌진)
      4. [FIX-3] 회전 유지(hysteresis): 회전 시작 후 TURN_HOLD_FRAMES 동안은
         중앙이 뚫리기 전까지 같은 방향 유지
    """
    st = _dir_state
    now = time.time()
    left_sum, center_sum, right_sum, left_ratio, center_ratio, right_ratio = (
        analyze_histogram(histogram, rows)
    )

    if verbose:
        print(f"Hist L:{left_sum:7d}({left_ratio:.2f}) C:{center_sum:7d}({center_ratio:.2f}) "
              f"R:{right_sum:7d}({right_ratio:.2f}) | L-R thr {direction_threshold}")

    def result(direction, why, rule, held=False):
        st["rule"], st["held"] = rule, held
        if direction != "UP" and direction != st["last"]:
            st["hold"] = TURN_HOLD_FRAMES
        st["last"] = direction
        if verbose:
            print(f"Decision: {direction} ({why})")
        return direction, left_sum, center_sum, right_sum

    center_clear = center_ratio < CENTER_CLEAR_THRESHOLD

    # 0. 정면 벽 회피 중이면 중앙이 뚫릴 때까지 같은 방향 유지
    if st["wall_dir"] and now < st["wall_until"] and not center_clear:
        return result(st["wall_dir"], "wall escape (latched)", 3, True)
    if center_clear:
        st["wall_dir"] = None

    # 1. 좌우 차이 (최우선)
    if abs(right_sum - left_sum) > direction_threshold:
        return result("LEFT" if right_sum > left_sum else "RIGHT", "less lines on that side", 1)

    # 회전 유지 (좌우 차이가 임계값 근처에서 오르내릴 때 떨림 방지)
    if st["hold"] > 0 and st["last"] in ("LEFT", "RIGHT") and not center_clear:
        st["hold"] -= 1
        return result(st["last"], f"turn hold {st['hold']}", 1, True)
    st["hold"] = 0

    # 2. 중앙 뚫림 → 직진
    if center_clear:
        return result("UP", "center clear", 2)

    # 3. 중앙 막힘 + 좌우 비슷 = 정면 벽
    left_right_avg = (left_sum + right_sum) // 2
    if left_right_avg > up_threshold or left_sum == right_sum:
        if not st["wall_dir"]:
            # 직전에 돌던 방향이 있으면 그대로(일관성), 없으면 랜덤 1회
            st["wall_dir"] = st["last"] if st["last"] in ("LEFT", "RIGHT") else random.choice(["LEFT", "RIGHT"])
            print(f"WARNING: wall ahead (C {center_ratio:.2f}, L-R avg {left_right_avg}) → {st['wall_dir']}")
            if mouse_use:
                _beep_async(0.15)
        st["wall_until"] = now + WALL_HOLD_SEC
        return result(st["wall_dir"], "wall ahead", 3)
    return result("LEFT" if left_sum < right_sum else "RIGHT", "center blocked, pick freer side", 4)


print("Direction decision functions defined successfully\n")

# ============================
# 보조 함수 정의
# ============================
print("=" * 50)
print("  Defining Helper Functions")
print("=" * 50)


# ── 터미널 키 입력 (OpenCV 창이 키를 못 받는 환경 대비: 터미널에서 SPACE/ESC 등) ──
import select
import atexit
try:
    import termios
    import tty
    if sys.stdin.isatty():
        _old_term = termios.tcgetattr(sys.stdin)
        tty.setcbreak(sys.stdin.fileno())   # Enter 없이 한 글자씩 읽기
        atexit.register(lambda: termios.tcsetattr(sys.stdin, termios.TCSADRAIN, _old_term))
        _TERM_KEYS = True
    else:
        _TERM_KEYS = False
except Exception:
    _TERM_KEYS = False


def _terminal_key():
    """터미널에 눌린 키가 있으면 그 코드, 없으면 255."""
    if not _TERM_KEYS:
        return 255
    if select.select([sys.stdin], [], [], 0)[0]:
        ch = sys.stdin.read(1)
        return ord(ch) & 0xFF if ch else 255
    return 255


def handle_keyboard_input():
    """
    키보드 입력 처리

    Returns:
        str: "EXIT" (종료), "CONTINUE" (계속)
    """
    global mouse_use, led_state, beep_state, paused, show_help  # 전역 변수 사용 선언

    key = cv2.waitKey(1) & 0xFF
    if key == 255:                 # OpenCV 창에 키가 안 들어왔으면 터미널 입력 확인
        key = _terminal_key()

    # 'p': 일시정지 (카메라/화면은 계속, 차량만 정지)
    if key == ord("p"):
        paused = not paused
        if paused:
            car_stop()
            set_led_effect(None)
        print(f"Driving: {'PAUSED' if paused else 'RESUMED'}")
        return "CONTINUE"

    # 'h': 도움말 토글
    if key == ord("h"):
        show_help = not show_help
        return "CONTINUE"

    # 's': 스냅샷 저장
    if key == ord("s"):
        return "SNAPSHOT"

    # ESC: 종료
    if key == 27:
        print("\nExiting...")
        return "EXIT"

    # SPACE: 모터 토글 (ON/OFF)
    elif key == 32:
        mouse_use = not mouse_use
        if mouse_use:
            paused = False  # SPACE 로 켜면 일시정지(P)도 함께 풀어 바로 출발
            print("\n" + "=" * 50)
            print("Motor: ENABLED")
            print("=" * 50)
        else:
            print("\n" + "=" * 50)
            print("Motor: DISABLED (Camera and display continue)")
            print("=" * 50)
            car_stop()  # 즉시 모터 정지
            set_led_effect(None)

    # 'l': LED 토글
    elif key == ord("l"):
        led_state = not led_state
        set_led_effect(None)  # 끄기 (켤 때는 다음 프레임에 주행 색으로 켜짐)
        print(f"LED bar: {'ON' if led_state else 'OFF'}")

    # 'b': 부저 토글
    elif key == ord("b"):
        beep_state = not beep_state
        bot.Ctrl_BEEP_Switch(1 if beep_state else 0)
        print(f"Beep: {'ON' if beep_state else 'OFF'}")

    return "CONTINUE"


def read_trackbar_values():
    """설정 패널 값 일괄 읽기"""
    return settings_panel.all()


def apply_camera_settings(cap, brightness, contrast, saturation, gain):
    """카메라 속성 설정"""
    cap.set(cv2.CAP_PROP_BRIGHTNESS, brightness)
    cap.set(cv2.CAP_PROP_CONTRAST, contrast)
    cap.set(cv2.CAP_PROP_SATURATION, saturation)
    cap.set(cv2.CAP_PROP_GAIN, gain)


def cleanup_and_exit(bot, cap):
    """정리 및 종료"""
    print("\n" + "=" * 50)
    print("  STEP 10: Cleaning up and Exiting")
    print("=" * 50)

    car_stop()
    print("Motors stopped")

    # LED 끄기
    bot.Ctrl_WQ2812_ALL(0, 0)
    print("LED turned off")

    # 부저 끄기
    bot.Ctrl_BEEP_Switch(0)
    print("Beeper turned off")

    # 서보 초기 위치
    bot.Ctrl_Servo(1, 90)
    bot.Ctrl_Servo(2, 25)
    print("Servo motors returned to initial position")

    cap.release()
    cv2.destroyAllWindows()
    print("Camera released")

    del bot
    print("Raspbot object deleted")

    print("\nCleanup completed successfully!")
    print("=" * 50)


print("Helper functions defined successfully\n")

# ============================
# 8단계: 메인 루프 실행
# ============================
print("=" * 50)
print("  STEP 9: Starting Main Loop")
print("=" * 50)
print("Controls:")
print("  ESC   : Exit")
print("  SPACE : Motor toggle (ON/OFF) - Camera continues")
print("  'l'   : Toggle LED")
print("  'b'   : Toggle Beeper")
print("=" * 50)
print("⭐ RGB Filter Feature:")
print("  Adjust R/G/B weight trackbars to filter light reflection")
print("  Bright environment: R↓(30), G=mid(40), B↑(60-80)")
print("  Dark environment: R↑(60), G=mid(40), B↓(30)")
print("=" * 50)

dice_dets, dice_ms = [], 0.0   # [05] 마지막 주사위 검출 결과 (사이 프레임은 재사용)
dice_stop = False              # [05] 주사위 때문에 멈춘 상태인지 (사라지면 자동 재개)
dice_last_seen = 0.0           # [05] 마지막으로 주사위를 본 시각
beep_schedule = []             # 삐익삐익 패턴: (시각, ON/OFF) 목록
DICE_CONFIRM = 2               # 연속 N 번 검출되어야 진짜 주사위로 인정 (오검출 정지 방지)
DICE_MIN_AREA = 150            # 이보다 작은 박스(px^2)는 무시
dice_hits = 0                  # 연속 검출 횟수
yolo_errors = 0                # 연속 추론 에러 횟수
diag_at = 0.0                  # 마지막 진단 출력 시각
yolo_msg, yolo_level = "", "ok"  # 화면에 표시할 YOLO 상태 (ok/warn/error)
DICE_STOP_SEC = 2.0            # 주사위 발견 시 정지 시간(초)
DICE_COOLDOWN = 3.0            # 다시 출발한 뒤 주사위를 무시하는 시간(초, 지나갈 시간)
dice_waiting = False           # [05] 주사위가 사라져서 출발을 기다리는 중인지
beep_off_at = 0.0              # [FIX-5] 부저를 끌 시각 (0 이면 꺼져 있음)
read_fail = 0                  # [FIX-9] 연속 프레임 읽기 실패 횟수
start_time = time.time()
led_state = LED_ON_START
beep_state = False
paused = False
show_help = False
fps = 0.0
prev_cam_settings = None  # 카메라 설정이 바뀔 때만 적용 (매 프레임 cap.set 방지)
prev_servo = None  # 서보 각도가 바뀔 때만 I2C 명령 전송
snapshot_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "snapshots")

try:
    while True:
        frame_count += 1

        # 프레임 상태 표시 (10프레임마다)
        if frame_count % 10 == 0:
            print("\n" + "-" * 50)
            print(
                f"Frame: {frame_count} | Motor: {'ON' if mouse_use else 'OFF'} | LED: {'ON' if led_state else 'OFF'} | Beep: {'ON' if beep_state else 'OFF'}"
            )
            print("-" * 50)

        # 트랙바 값 읽기
        params = read_trackbar_values()

        # 카메라 속성 설정 (변경 시에만)
        cam_settings = (
            params["brightness"],
            params["contrast"],
            params["saturation"],
            params["gain"],
        )
        if cam_settings != prev_cam_settings:
            apply_camera_settings(cap, *cam_settings)
            prev_cam_settings = cam_settings

        # 프레임 읽기
        ret, frame = cap.read()
        if not ret:
            # [FIX-9] 한 번 실패로 바로 종료하지 않음 (USB 순간 끊김) — 정지 후 재시도
            read_fail += 1
            car_stop()
            if read_fail >= 30:
                print("Cannot read frame from camera (30x). Exit.")
                break
            time.sleep(0.03)
            continue
        read_fail = 0

        # [FIX-5] 논블로킹 부저 끄기
        _update_beep()

        # ⭐ [05] 주사위 검출 (ROI 선이 그려지기 전 원본 프레임 사용, N 프레임마다)
        if frame_count % ARGS.every == 0:
            t0 = time.time()
            try:
                dice_dets = DETECTOR.predict(frame, conf=ARGS.conf)
                yolo_errors = 0
            except Exception as e:                       # 추론 에러가 나도 주행은 계속
                dice_dets = []
                yolo_errors += 1
                print(f"[YOLO ERROR #{yolo_errors}] {type(e).__name__}: {e}")
                yolo_msg, yolo_level = f"ERROR x{yolo_errors} {type(e).__name__}", "error"
                if yolo_errors == 10:
                    print("[YOLO ERROR] 10회 연속 실패 → 주사위 검출 없이 주행만 계속합니다")
            dice_ms = (time.time() - t0) * 1000
            # 작은 박스(멀리 있는 잡음)는 무시
            dice_dets = [d for d in dice_dets
                         if d[0].lower() == "dice"
                         and (d[2][2] - d[2][0]) * (d[2][3] - d[2][1]) >= DICE_MIN_AREA]
            dice_hits = min(dice_hits + 1, DICE_CONFIRM) if dice_dets else 0
            if dice_dets:
                print(f"Dice {len(dice_dets)} best {max(d[1] for d in dice_dets):.2f} "
                      f"({dice_ms:.0f}ms) hit {dice_hits}/{DICE_CONFIRM}")
            if dice_dets:
                yolo_msg, yolo_level = f"DICE {max(d[1] for d in dice_dets):.2f} hit {dice_hits}/{DICE_CONFIRM}", "ok"
            elif yolo_errors == 0:
                yolo_msg, yolo_level = f"searching... best {DETECTOR.last_max:.2f}", "ok"
            if dice_ms > 300:
                print(f"[YOLO SLOW] {dice_ms:.0f}ms → --every 4 처럼 늘려 보세요")
                yolo_msg, yolo_level = f"SLOW {dice_ms:.0f}ms (use --every 4)", "warn"
            # 진단: 안 잡히는 동안 2초마다 원인 추정 출력
            if not dice_dets and time.time() - diag_at > 2.0:
                diag_at = time.time()
                sharp, bright, why, codes = diagnose_frame(frame, DETECTOR.last_max, ARGS.conf)
                if yolo_errors == 0 and codes:
                    yolo_msg, yolo_level = " | ".join(codes), "warn"
                print(f"[YOLO] no dice | sharp {sharp:.0f} bright {bright:.0f} "
                      f"best {DETECTOR.last_max:.2f}" + ("".join("\n   - " + w for w in why)))
            # 주사위가 보이면 DICE_STOP_SEC 초 정지 + '삐익삐익' → 다시 주행
            # (다시 출발한 뒤 DICE_COOLDOWN 초 동안은 같은 주사위로 또 멈추지 않음)
            if (dice_hits >= DICE_CONFIRM and not ARGS.no_stop and not dice_stop
                    and time.time() - dice_last_seen > DICE_STOP_SEC + DICE_COOLDOWN):
                dice_stop = True
                dice_last_seen = time.time()
                car_stop()
                set_led_effect(0)                  # LED 바 빨강 = 주사위 정지
                _beep_pattern()
                print(f">>> Dice: STOP {DICE_STOP_SEC:.0f}s + BEEP BEEP")

        # 정지 시간이 끝나면 다시 주행
        if dice_stop and time.time() - dice_last_seen >= DICE_STOP_SEC:
            dice_stop = False
            print(">>> GO")

        # 서보 모터 각도 조절 (변경 시에만)
        servo = (params["servo_1_angle"], params["servo_2_angle"])
        if servo != prev_servo:
            rotate_servo(1, servo[0])
            rotate_servo(2, servo[1])
            prev_servo = servo

        # ⭐ RGB 가중치 적용하여 프레임 처리
        processed_frame, views = process_frame(
            frame, 
            params["detect_value"], 
            params["roi_top_y"], 
            params["roi_bottom_y"],
            params["r_weight"],
            params["g_weight"],
            params["b_weight"]
        )
        histogram = np.sum(processed_frame, axis=0)

        # 방향 결정 및 제어
        if DEBUG_MODE and frame_count % 10 == 0:
            print(f"\n--- Frame {frame_count} ---")
            print(f"RGB Weights: R={params['r_weight']}, G={params['g_weight']}, B={params['b_weight']}")

        direction, hist_left, hist_center, hist_right = decide_direction(
            histogram,
            params["direction_threshold"],
            params["up_threshold"],
            params["detect_value"],
            params["roi_top_y"],
            params["roi_bottom_y"],
            rows=processed_frame.shape[0],
            verbose=DEBUG_MODE and frame_count % 10 == 0,   # [FIX-7]
        )

        if not paused and not dice_stop:          # [05] 주사위가 보이는 동안은 정지 유지
            control_car(direction, params["motor_up_speed"], params["motor_down_speed"])

        # FPS 계산
        if frame_count % 10 == 0:
            elapsed = time.time() - start_time
            fps = 10 / elapsed if elapsed > 0 else 0.0
            if DEBUG_MODE:
                print(f"FPS: {fps:.1f}")
            start_time = time.time()

        # ⭐ [05] 주사위 박스를 '1. Camera + ROI' 화면에 덧그리기
        draw_dice(views["frame"], dice_dets, dice_ms)            # dice 박스만 표시 (에러/진단은 터미널)

        # ⭐ 4번 패널: 구역 분석 → 결정 (화살표 포함)
        analysis_panel = draw_analysis_panel(
            processed_frame, direction, hist_left, hist_center, hist_right, params)

        # ⭐ 대시보드 출력 (한 창에 모든 단계 + 히스토그램 + 상태)
        dashboard = build_dashboard(
            views, analysis_panel, histogram, direction, params,
            fps, paused, show_help,
        )
        dashboard = settings_panel.compose(dashboard)
        cv2.imshow(DASHBOARD_WINDOW, dashboard)

        # 키 입력 처리
        result = handle_keyboard_input()
        if result == "EXIT":
            break
        if result == "SNAPSHOT":
            os.makedirs(snapshot_dir, exist_ok=True)
            path = os.path.join(snapshot_dir, time.strftime("dash_%Y%m%d_%H%M%S.png"))
            cv2.imwrite(path, dashboard)
            print(f"Snapshot saved: {path}")

        time.sleep(0.02)

except KeyboardInterrupt:
    print("\nInterrupted by user")
except Exception as e:
    print(f"\nError occurred: {e}")
    import traceback

    traceback.print_exc()

# ============================
# 9단계: 정리 및 종료
# ============================
finally:
    cleanup_and_exit(bot, cap)

