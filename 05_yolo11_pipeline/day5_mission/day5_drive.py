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
    4. 트랙바                : 실행 중에 값을 바꿔 보는 Settings 창
    5. LED 바                : 상태(GO/STOP/PARK/PAUSE)에 따라 색 바꾸기 (L 키로 켜고 끔)
    6. 화면                  : 2x2 대시보드 + 아래 상태바

  ■ 차선 처리 흐름 (process_lane)
    카메라 화면 ─▶ ROI(초록 사각형) 잘라내기 ─▶ 원근 변환(위에서 내려다본 화면)
      ─▶ RGB 가중 흑백 ─▶ 선 마스크(선=흰색, 도로=검정) ─▶ 3칸 히스토그램 ─▶ LEFT / RIGHT / UP
"""
import sys

import cv2
import numpy as np

import config as C

# =====================================================================
# 0. 라즈봇 연결 (실패하면 이유를 알려주고 종료)
#   Raspbot() 은 I2C 로 확장보드(모터·서보·부저)와 연결합니다.
#   이 파일을 import 하는 순간 한 번 실행되고, 이후 bot 하나를 모두가 같이 씁니다.
#   PC 에서 실행하면 smbus(라즈베리파이 전용 I2C 라이브러리)가 없어서 여기서 멈춥니다.
# =====================================================================
try:
    from Raspbot_Lib import Raspbot
    bot = Raspbot()
except ImportError as e:            # smbus 없음 = 라즈베리파이가 아님
    sys.exit(f"[ERROR] Raspbot_Lib 불러오기 실패 ({e})\n  라즈베리파이(Raspbot V2)에서 실행하세요.")
except OSError as e:                # I2C 장치 없음 / 권한 없음 (확장보드 전원 꺼짐 등)
    sys.exit(f"[ERROR] 라즈봇 I2C 연결 실패 ({e})\n  확장보드 전원 · I2C 활성화(raspi-config) 확인")

# 대시보드 한 칸의 크기 (카메라 해상도와 같게 320x240)
PANEL_W, PANEL_H = 320, 240

# 미션에 꼭 필요한 YOLO 클래스. 모델에 하나라도 없으면 시작할 때 경고를 띄움
REQUIRED_CLASSES = ("red", "green", "car", "oo", "xx")


# =====================================================================
# 1. 모터 / 서보 / 시작·종료
#   바퀴 번호: 0 왼앞, 1 왼뒤, 2 오른앞, 3 오른뒤
#   속도: -255 ~ 255 (음수 = 뒤로)
# =====================================================================
def set_wheels(m0, m1, m2, m3):
    """네 바퀴 속도를 한 번에 정한다. 범위를 넘는 값은 -255~255 로 잘라서 보냄"""
    for i, s in enumerate((m0, m1, m2, m3)):
        bot.Ctrl_Muto(i, int(max(-255, min(255, s))))


def car_stop():
    """네 바퀴 모두 0 → 정지"""
    set_wheels(0, 0, 0, 0)


def car_run(left, right):
    """왼쪽 두 바퀴 = left, 오른쪽 두 바퀴 = right
    left == right 면 직진, left > right 면 오른쪽으로 휘어짐 (주차 접근에서 사용)"""
    set_wheels(left, left, right, right)


def drive_lane(direction):
    """차선 판단 결과(LEFT/RIGHT/UP)대로 움직인다. 04 의 control_car 와 같음

    LEFT  : 왼쪽 바퀴는 뒤로(-down), 오른쪽 바퀴는 앞으로(up) → 제자리에서 왼쪽으로 돎
    RIGHT : 그 반대
    UP    : 네 바퀴 모두 up → 직진
    """
    up, down = C.SPEED_UP, C.SPEED_DOWN
    if direction == "LEFT":
        set_wheels(-down, -down, up, up)
    elif direction == "RIGHT":
        set_wheels(up, up, -down, -down)
    else:
        car_run(up, up)


def init_servo():
    """카메라 서보를 config(또는 트랙바) 각도로 맞춘다. 1번 = 좌우, 2번 = 상하"""
    bot.Ctrl_Servo(1, C.SERVO_PAN)
    bot.Ctrl_Servo(2, C.SERVO_TILT)


def open_camera():
    """카메라 열기 — 열리지 않거나 첫 프레임이 없으면 이유를 출력하고 종료

    BUFFERSIZE=1 : 카메라가 프레임을 쌓아 두지 않게 함
                   (쌓이면 처리가 느릴 때 '몇 초 전 화면'을 보고 운전하게 됨)
    """
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        sys.exit("[ERROR] 카메라를 열 수 없음 — 케이블 · 다른 프로그램이 사용 중인지 확인")
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, C.CAM_W)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, C.CAM_H)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    # 열렸다고 끝이 아님: 실제로 한 장 읽어 봐야 카메라가 살아 있는지 알 수 있음
    ok, frame = cap.read()
    if not ok or frame is None:
        cap.release()
        sys.exit("[ERROR] 카메라에서 첫 프레임을 읽지 못함")
    print(f"[CAM] {frame.shape[1]}x{frame.shape[0]}")   # 실제 해상도 (요청과 다를 수 있음)
    return cap


def load_detector():
    """YOLO 모델 불러오기

    - 파일이 없으면     → 만드는 방법을 알려주고 종료
    - 파일이 깨졌으면   → 오류 내용을 보여주고 종료
    - 클래스가 모자라면 → 경고만 (예: xx 가 없으면 XX 미션만 안 될 뿐, 나머지는 동작)
    """
    from onnx_detector import OnnxDetector
    if not C.MODEL_PATH.exists():
        sys.exit(f"[ERROR] 모델 없음: {C.MODEL_PATH}\n"
                 "  PC 에서 yolo export model=best.pt format=onnx imgsz=320 후 models/ 에 복사")
    try:
        det = OnnxDetector(C.MODEL_PATH)
    except Exception as e:
        sys.exit(f"[ERROR] 모델 불러오기 실패: {e}")
    # 모델 안에 저장된 클래스 이름과 미션에 필요한 이름을 비교 (대소문자 무시)
    names = {str(n).lower() for n in det.names.values()}
    missing = [c for c in REQUIRED_CLASSES if c not in names]
    print("[MODEL]", det.names)
    if missing:
        print(f"[WARN] 모델에 없는 클래스: {missing} → 그 미션은 동작하지 않음")
    return det


def shutdown(cap):
    """종료 정리 — 어떤 이유로 끝나든(ESC, Ctrl+C, 오류) 마지막에 꼭 불림

    단계마다 try 로 감싼 이유: 예를 들어 카메라 해제에서 오류가 나도
    모터 정지·부저 끄기는 이미 끝났거나 계속 진행되도록 하기 위해서.
    (모터가 돌고 있는 채로 프로그램이 죽는 것이 가장 위험)
    """
    for step in (car_stop, lambda: bot.Ctrl_BEEP_Switch(0), lambda: set_led("OFF", False),
                 cap.release, cv2.destroyAllWindows):
        try:
            step()
        except Exception as e:
            print("[WARN] 종료 정리 중 오류:", e)
    print("[END] 모터 정지 · LED 끄기 · 종료")


# =====================================================================
# 2. 차선 (04 의 RGB 필터 방식)
# =====================================================================
def roi_points(w, h):
    """ROI(차선을 볼 영역) 사각형의 네 꼭짓점을 계산

    ROI_TOP/BOTTOM 은 화면 높이 1000 기준 → 실제 픽셀 줄 번호로 바꿈
    트랙바를 아무렇게나 움직여도 사각형이 뒤집히거나 납작해지지 않게 범위를 제한함
    (위·아래가 같아지면 원근 변환 계산이 깨짐)
    꼭짓점 순서: 왼아래, 오른아래, 오른위, 왼위 (좌우 10px 여백)
    """
    bottom = max(10, min(int(C.ROI_BOTTOM * h / 1000), h - 1))
    top = max(0, min(int(C.ROI_TOP * h / 1000), bottom - 10))   # 위가 아래보다 항상 10px 위
    m = 10
    return np.float32([[m, bottom], [w - m, bottom], [w - m, top], [m, top]])


def weighted_gray(img):
    """RGB 가중 흑백 변환 (빛 반사 필터)

    보통 흑백 변환은 R/G/B 를 정해진 비율로 섞지만, 여기서는 비율을 우리가 정함.
    조명 반사는 R 채널에서 밝게 보이는 경우가 많아서,
    R 을 줄이고 B 를 늘리면 바닥 반사가 덜 밝게(= 선으로 덜 착각) 나옴.
    OpenCV 는 BGR 순서라서 img[:, :, 2] 가 R, [1] 이 G, [0] 이 B 임에 주의.
    """
    r, g, b = C.R_WEIGHT / 100, C.G_WEIGHT / 100, C.B_WEIGHT / 100
    rg = cv2.addWeighted(img[:, :, 2], r, img[:, :, 1], g, 0)       # R×r + G×g
    return cv2.addWeighted(rg, 1.0, img[:, :, 0], b, 0)              # + B×b


def line_mask(bird, gray):
    """선 마스크 만들기: 선 = 255(흰색), 검정 도로 = 0

    ① 빨간 선 : HSV 색공간에서 빨강 범위를 찾음
               (빨강은 색상환의 0도와 180도 양쪽 끝에 걸쳐 있어서 범위가 두 개)
    ② 밝은 선 : 가중 흑백에서 (DETECT_VALUE - 30) 보다 밝은 픽셀 (최소 80)
    ③ 둘을 합침 (OR)
    ④ 노이즈 제거: CLOSE = 선 안의 작은 구멍 메우기, OPEN = 바닥의 작은 점 지우기
    """
    hsv = cv2.cvtColor(bird, cv2.COLOR_BGR2HSV)
    red = cv2.inRange(hsv, (0, 70, 50), (10, 255, 255)) | cv2.inRange(hsv, (170, 70, 50), (180, 255, 255))
    _, bright = cv2.threshold(gray, max(C.DETECT_VALUE - 30, 80), 255, cv2.THRESH_BINARY)
    mask = cv2.bitwise_or(red, bright)
    k = np.ones((3, 3), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k)
    return cv2.morphologyEx(mask, cv2.MORPH_OPEN, k)


def process_lane(frame):
    """카메라 한 장 → (방향, 화면용 이미지들, 왼/가운데/오른 합)

    원근 변환: 비스듬히 보이는 ROI 사다리꼴을 320x240 직사각형으로 펴서
              "위에서 내려다본 것처럼(Bird's-eye)" 만든다.
              → 멀리 있는 선과 가까운 선을 같은 크기로 비교할 수 있음
    """
    h, w = frame.shape[:2]
    src = roi_points(w, h)                                               # 카메라 화면의 ROI 네 점
    dst = np.float32([[0, PANEL_H], [PANEL_W, PANEL_H], [PANEL_W, 0], [0, 0]])  # 펼칠 직사각형
    bird = cv2.warpPerspective(frame, cv2.getPerspectiveTransform(src, dst), (PANEL_W, PANEL_H))
    gray = weighted_gray(bird)
    mask = line_mask(bird, gray)
    direction, sums = decide_direction(mask)
    views = {"roi": src, "bird": bird, "gray": gray, "mask": mask}       # 대시보드 그리기용
    return direction, views, sums


def decide_direction(mask):
    """3칸 히스토그램으로 방향 결정: "선이 적은 쪽 = 도로가 있는 쪽" 으로 간다

    hist : 세로줄마다 흰 픽셀 값을 더한 것 (길이 320). 선이 있는 줄일수록 큼
    화면을 왼쪽 | 가운데 | 오른쪽 3칸으로 나눠 각각 합을 구함

    판단 순서 (위에서 먼저 걸리면 끝)
      ① 좌우 차이가 크다   → 선이 많은 쪽의 반대로 회전
                            (오른쪽에 선이 많다 = 차가 오른쪽 선에 붙었다 → LEFT)
      ② 가운데가 비었다    → 직진(UP)
      ③ 가운데가 막혔다    → 조금이라도 선이 적은 쪽으로 회전 (정면에 선 = 커브 또는 벽)
    """
    hist = np.sum(mask, axis=0)
    n = len(hist)
    left = int(hist[: n // 3].sum())
    center = int(hist[n // 3: 2 * n // 3].sum())
    right = int(hist[2 * n // 3:].sum())
    # 가운데 칸이 "얼마나 하얀가" 를 0~1 로: 가운데 합 ÷ (가운데 칸이 전부 흰색일 때의 합)
    center_ratio = center / ((n // 3) * mask.shape[0] * 255.0)

    if abs(right - left) > C.DIRECTION_THRESHOLD:       # ① 좌우 차이 → 선 적은 쪽
        d = "LEFT" if right > left else "RIGHT"
    elif center_ratio < C.CENTER_CLEAR:                 # ② 가운데 뚫림 → 직진
        d = "UP"
    else:                                               # ③ 가운데 막힘 → 조금이라도 빈 쪽
        d = "LEFT" if left < right else "RIGHT"
    return d, (left, center, right)


# =====================================================================
# 3. YOLO 결과 정리
#   det.predict() 는 [(이름, 점수, [x1, y1, x2, y2]), ...] 를 돌려줌
#   미션 판단에 쓰기 쉽게 {클래스: (면적비율, 중심x)} 로 바꿈
# =====================================================================
def detect(det, frame):
    """YOLO 한 번 실행 → (found, boxes)

    found : {"red": (0.01, -0.3), "car": (0.05, 0.1), ...}
            면적비율 = 박스 넓이 ÷ 화면 넓이 (0~1, 가까울수록 큼)
            중심x   = 박스 가운데가 화면의 어디인지 (-1 왼끝, 0 가운데, +1 오른끝)
            같은 클래스가 여러 개면 가장 큰(= 가장 가까운) 박스 하나만 남김
    boxes : 화면에 그리기 위한 원래 박스 목록 전체
    """
    h, w = frame.shape[:2]
    found, boxes = {}, []
    # 트랙바로 신뢰도를 0 까지 내려도 박스가 쏟아지지 않게 최소 0.05 로 제한
    for name, score, (x1, y1, x2, y2) in det.predict(frame, conf=max(C.CONF, 0.05)):
        name = str(name).lower()                         # "OO" 로 학습했어도 "oo" 로 맞춤
        area = (x2 - x1) * (y2 - y1) / (w * h)
        cx = ((x1 + x2) / 2 / w) * 2 - 1                 # 0~1 → -1~+1 로 바꿈
        if name not in found or area > found[name][0]:     # 같은 클래스는 큰 박스만
            found[name] = (area, cx)
        boxes.append((name, score, (x1, y1, x2, y2)))
    return found, boxes


# =====================================================================
# 4. 트랙바 설정 창 (04 와 같은 settings_panel.py 사용)
#
#   동작 원리
#     ① open_settings()  : config 값을 처음 위치로 트랙바를 만든다
#     ② apply_settings() : 매 프레임 트랙바 값을 읽어 C.값 에 덮어쓴다
#     ③ 나머지 코드는 C.값 만 읽으므로, 트랙바를 움직이면 바로 주행에 반영됨
#
#   항목 형식: (config 이름, 트랙바에 보일 이름, 최대값, 배율)
#     트랙바는 정수만 다룰 수 있어서 소수 값은 "배율"을 곱해 정수로 보여 줌
#     예) CENTER_CLEAR 0.20 × 100 = 트랙바 20 → 읽을 때 20 ÷ 100 = 0.20
#   문자열 항목은 묶음 제목(코드 정리용)이며 화면에는 나오지 않음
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
    "YOLO",
    ("CONF", "YOLO conf %", 100, 100),
]
_panel_obj = None    # 만들어진 트랙바 창 (open_settings 에서 채움)
_scale = {}          # config 이름 → 배율 (apply_settings 에서 다시 나눌 때 사용)


def open_settings():
    """config.py 값을 처음 위치로 하는 트랙바 창(Settings)을 연다
    대시보드 바로 오른쪽(가로 640 + 10)에 붙여서 화면이 겹치지 않게 함"""
    global _panel_obj
    from settings_panel import SettingsPanel
    items = []
    for it in SETTINGS_ITEMS:
        if isinstance(it, str):                 # 묶음 제목은 그대로 넘김
            items.append(it)
            continue
        key, label, maximum, scale = it
        _scale[key] = scale
        # settings_panel 형식 (키, 이름, 처음값, 최대값) 으로 바꿔 줌. 처음값 = config 값 × 배율
        items.append((key, label, round(getattr(C, key) * scale), maximum))
    _panel_obj = SettingsPanel("Settings", items)
    cv2.resizeWindow("Settings", 500, 600)
    cv2.moveWindow("Settings", PANEL_W * 2 + 10, 0)


def apply_settings():
    """트랙바 값 → C 에 반영. 매 프레임 메인 루프에서 부름

    서보는 각도가 "바뀌었을 때만" 다시 보냄
    (매 프레임 보내면 I2C 통신이 쓸데없이 많아지고 서보가 떨릴 수 있음)
    ※ OpenCV 창(트랙바)은 메인 쓰레드에서만 다뤄야 하므로 06 에서도 메인 루프에서만 부름
    """
    old = (C.SERVO_PAN, C.SERVO_TILT)
    for key, val in _panel_obj.all().items():
        s = _scale[key]
        setattr(C, key, val / s if s != 1 else val)     # 배율로 나눠 원래 단위로 되돌림
    if (C.SERVO_PAN, C.SERVO_TILT) != old:
        init_servo()


# =====================================================================
# 5. LED 바 (04 의 set_led_effect 와 같은 방식)
#   Ctrl_WQ2812_ALL(켜기 1 / 끄기 0, 색 번호) 로 LED 전체를 한 색으로 켬
#   색 번호: 0 빨강, 1 초록, 2 파랑, 3 노랑, 4 보라, 5 청록, 6 흰색
# =====================================================================
LED_COLOR = {"GO": 1, "STOP": 0, "PARK": 2, "PAUSE": 3}   # 상태 → 색 번호
_led_now = None      # 지금 LED 에 켜져 있는 색 번호 (None = 꺼짐)


def set_led(action, led_on):
    """상태(action)에 맞는 색으로 LED 바를 켠다. led_on 이 False 면 끈다

    색이 "바뀔 때만" I2C 로 보냄
    (매 프레임 같은 색을 보내면 I2C 통신이 쌓여 루프가 느려짐 — 04 의 [FIX-6] 과 같은 이유)
    """
    global _led_now
    color = LED_COLOR.get(action) if led_on else None
    if color == _led_now:                # 이미 그 색(또는 이미 꺼짐) → 아무것도 안 함
        return
    if color is None:
        bot.Ctrl_WQ2812_ALL(0, 0)        # 끄기
    else:
        bot.Ctrl_WQ2812_ALL(1, color)    # 켜기
    _led_now = color


# =====================================================================
# 6. 화면 (2x2 대시보드 + 상태바)
#
#   ┌──────────────────────┬──────────────────────┐
#   │ 1. 카메라+ROI+YOLO     │ 2. 위에서 본 화면       │
#   ├──────────────────────┼──────────────────────┤
#   │ 3. RGB 가중 흑백        │ 4. 선 마스크 + 방향     │
#   ├──────────────────────┴──────────────────────┤
#   │ 상태바: GO/STOP/PARK/PAUSE · 모터 · LED · FPS · 키 안내 │
#   └─────────────────────────────────────────────┘
# =====================================================================
# 클래스별 박스 색 (OpenCV 는 BGR 순서: (파랑, 초록, 빨강))
BOX_COLOR = {"red": (0, 0, 255), "green": (0, 220, 0), "car": (255, 120, 0),
             "oo": (0, 255, 255), "xx": (255, 0, 255)}


def _panel(img, title):
    """이미지 하나를 대시보드 한 칸(320x240)으로 맞추고 아래에 제목을 붙임
    흑백(2차원) 이미지는 컬러 칸과 합칠 수 있게 3채널로 바꿈"""
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    p = cv2.resize(img, (PANEL_W, PANEL_H))
    cv2.rectangle(p, (0, PANEL_H - 20), (PANEL_W, PANEL_H), (40, 40, 40), -1)
    cv2.putText(p, title, (5, PANEL_H - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
    return p


# ---------------------------------------------------------------------
# 4번 칸: 분석 패널 (04 의 "Zone analysis -> Decision" 을 줄인 것)
#
#   ┌──────────────────────────────┬──────────┐
#   │ L 12%     C 3%      R 40%     │  ← 화살표 │  ① 열 히스토그램 + 칸별 %
#   │ ▁▂▅█▃▁   ▁  ▁    ▂▆██▇▃      │   LEFT    │  ② 결정 방향
#   │ - - - - (직진 기준선) - - - -  │          │
#   ├──────────────────────────────┴──────────┤
#   │ L <====|=====▲=====|====> R   R-L=+...   │  ③ 좌우 균형 게이지
#   ├─────────────────────────────────────────┤
#   │ ● RED    DETECTED 87%  area 1.2%         │  ④ YOLO 클래스별 감지 여부
#   │ ○ green  -                               │     (감지되면 색 + DETECTED)
#   │ ● CAR    DETECTED 75%  near → STOP       │
#   │ ○ oo     -                               │
#   │ ○ xx     -                               │
#   └─────────────────────────────────────────┘
# ---------------------------------------------------------------------
_FONT = cv2.FONT_HERSHEY_SIMPLEX
_GREEN, _YELLOW, _RED = (0, 220, 0), (0, 220, 255), (0, 0, 255)
_WHITE, _GRAY, _DARK = (255, 255, 255), (130, 130, 130), (70, 70, 70)


def _ratio_color(ratio):
    """선 비율 색: 초록 = 비었음(갈 수 있음) / 노랑 = 조금 / 빨강 = 많이 막힘"""
    if ratio < C.CENTER_CLEAR:
        return _GREEN
    return _YELLOW if ratio < 0.5 else _RED


def _draw_arrow(img, direction, center, size):
    """방향 화살표: 직진 = 초록 위쪽, 회전 = 노랑 좌/우"""
    cx, cy = center
    color = _GREEN if direction == "UP" else _YELLOW
    if direction == "UP":
        start, end = (cx, cy + size), (cx, cy - size)
    elif direction == "LEFT":
        start, end = (cx + size, cy), (cx - size, cy)
    else:
        start, end = (cx - size, cy), (cx + size, cy)
    cv2.arrowedLine(img, start, end, color, 6, tipLength=0.45)


def _yolo_rows(boxes):
    """박스 목록 → {클래스: (최고 점수, 가장 큰 면적비율)}  (화면 표시용)"""
    rows = {}
    for name, score, (x1, y1, x2, y2) in boxes:
        area = (x2 - x1) * (y2 - y1) / float(C.CAM_W * C.CAM_H)
        best = rows.get(name, (0.0, 0.0))
        rows[name] = (max(best[0], score), max(best[1], area))
    return rows


def analysis_panel(mask, direction, sums, boxes):
    """4번 칸 그리기 (320x240, 맨 아래 20px 는 _panel 의 제목 띠가 덮음)"""
    img = np.full((PANEL_H, PANEL_W, 3), 22, np.uint8)
    mh, mw = mask.shape[:2]

    # ① 열 히스토그램: 세로줄마다 "흰 픽셀 비율(0~1)" 을 막대로
    #    높이 기준을 "그 줄이 전부 흰색 = 1" 로 잡아서, 직진 기준선(CENTER_CLEAR)과 같은 단위가 됨
    gx0, gx1, gy0, gy1 = 6, 200, 22, 92                  # 그래프 영역
    col = np.sum(mask, axis=0) / (mh * 255.0)            # 길이 mw, 값 0~1
    col = cv2.resize(col.astype(np.float32).reshape(1, -1), (gx1 - gx0, 1)).ravel()
    third = (gx1 - gx0) // 3
    for i, v in enumerate(col):
        zone = 0 if i < third else (1 if i < 2 * third else 2)
        color = (255, 200, 0) if zone != 1 else (0, 200, 0)        # 가운데 칸만 초록 계열
        h = int(min(v, 1.0) * (gy1 - gy0))
        cv2.line(img, (gx0 + i, gy1), (gx0 + i, gy1 - h), color, 1)
    cv2.rectangle(img, (gx0, gy0), (gx1, gy1), _DARK, 1)
    for x in (gx0 + third, gx0 + 2 * third):                        # 3칸 경계선
        cv2.line(img, (x, gy0), (x, gy1), (255, 80, 80), 1)
    clear_y = gy1 - int(C.CENTER_CLEAR * (gy1 - gy0))               # 직진 기준선 (점선)
    for xs in range(gx0, gx1, 8):
        cv2.line(img, (xs, clear_y), (xs + 4, clear_y), _GREEN, 1)

    #    칸별 % (= decide_direction 이 쓰는 값과 같은 계산) — 그래프 위에 표시
    widths = (mw // 3, 2 * mw // 3 - mw // 3, mw - 2 * mw // 3)
    for i, (name, s) in enumerate(zip("LCR", sums)):
        ratio = s / max(widths[i] * mh * 255, 1)
        cv2.putText(img, f"{name} {ratio:.0%}", (gx0 + 4 + i * third, 16), _FONT, 0.45,
                    _ratio_color(ratio), 1, cv2.LINE_AA)

    # ② 결정 방향 카드 (큰 화살표 + 글자)
    dir_color = _GREEN if direction == "UP" else _YELLOW
    cv2.rectangle(img, (208, 8), (314, 92), (45, 45, 45), -1)
    cv2.rectangle(img, (208, 8), (314, 92), dir_color, 1)
    _draw_arrow(img, direction, (261, 42), 22)
    label = "STRAIGHT" if direction == "UP" else direction
    (tw, _), _ = cv2.getTextSize(label, _FONT, 0.5, 2)
    cv2.putText(img, label, (261 - tw // 2, 84), _FONT, 0.5, dir_color, 2, cv2.LINE_AA)

    # ③ 좌우 균형 게이지 (R - L): 회색 구간 안 = 회전 안 함, 밖 = 회전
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

    # ④ YOLO 감지 목록: 클래스마다 한 줄. 감지되면 클래스 색 + DETECTED + 점수 + 설명
    rows = _yolo_rows(boxes)
    for i, name in enumerate(REQUIRED_CLASSES):
        yy = 152 + i * 13
        if name in rows:
            score, area = rows[name]
            color = BOX_COLOR.get(name, _WHITE)
            if name == "car":
                note = "near -> STOP" if area > C.CAR_MIN_AREA else "far (ignore)"
            elif name == "oo":
                note = f"park {min(area / C.PARK_DONE_AREA, 1):.0%}"   # 100% = 주차 완료 크기
            else:
                note = f"area {area:.1%}"
            cv2.circle(img, (12, yy - 4), 4, color, -1)
            cv2.putText(img, f"{name.upper():5s} DETECTED {score:.0%}  {note}", (22, yy), _FONT, 0.38,
                        color, 1, cv2.LINE_AA)
        else:
            cv2.circle(img, (12, yy - 4), 4, _GRAY, 1)
            cv2.putText(img, f"{name:5s} -", (22, yy), _FONT, 0.38, _GRAY, 1, cv2.LINE_AA)
    return img


def dashboard(frame, views, boxes, direction, sums, action, motor_on, fps, led_on=False):
    """대시보드 이미지 한 장을 만들어 돌려줌 (cv2.imshow 로 띄우는 것은 05/06 이 함)"""
    # 1번 칸: 원본 위에 ROI(초록 사각형)와 YOLO 박스를 그림 (원본은 건드리지 않게 복사본에)
    cam = frame.copy()
    cv2.polylines(cam, [views["roi"].astype(np.int32)], True, (0, 255, 0), 2)
    for name, score, (x1, y1, x2, y2) in boxes:
        c = BOX_COLOR.get(name, (255, 255, 255))
        cv2.rectangle(cam, (int(x1), int(y1)), (int(x2), int(y2)), c, 2)
        cv2.putText(cam, f"{name} {score:.2f}", (int(x1), max(12, int(y1) - 4)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, c, 1)

    # 4번 칸: 차선 분석(히스토그램 · %) + 방향 + YOLO 감지 목록 (아래 analysis_panel 참고)
    analysis = analysis_panel(views["mask"], direction, sums, boxes)

    # 네 칸을 가로(hstack)로 붙여 두 줄을 만들고
    top = np.hstack([_panel(cam, "1. Camera + ROI + YOLO"), _panel(views["bird"], "2. Bird's-eye view")])
    bot_row = np.hstack([_panel(views["gray"], "3. RGB weighted gray"), _panel(analysis, "4. Lane % + YOLO detect")])

    # 아래 상태바: 미션 판단 결과 + 모터 · LED · FPS · 키 안내
    #   GO 초록 / STOP 빨강 / PARK 노랑 / PAUSE 회색 (SPACE 를 누르기 전 대기 상태)
    bar = np.full((40, PANEL_W * 2, 3), 15, np.uint8)
    color = {"GO": (0, 220, 0), "STOP": (0, 0, 255), "PARK": (0, 255, 255)}.get(action, (160, 160, 160))
    cv2.putText(bar, f"{action}", (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
    cv2.putText(bar, f"MOTOR {'ON' if motor_on else 'OFF'}  LED {'ON' if led_on else 'OFF'}  FPS {fps:.1f}"
                     f" | SPACE go/stop  L led  ESC quit",
                (120, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (200, 200, 200), 1)
    # 세로(vstack)로 쌓아 한 장으로
    return np.vstack([top, bot_row, bar])
