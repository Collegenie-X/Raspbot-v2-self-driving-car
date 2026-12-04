# -*- coding: utf-8 -*-
"""
[5차시] 05_day5_basic.py / 06_day5_thread.py 공용 설정 파일

  ■ 이 파일의 역할
    - 코드 안에 숫자를 직접 쓰지 않고, 모든 숫자를 여기 한곳에 모아 둡니다.
    - 05 · 06 · day5_drive.py 는 `import config as C` 로 불러와 C.SPEED_UP 처럼 씁니다.
    - 그래서 "속도를 바꾸고 싶다" → 코드를 뒤지지 말고 이 파일만 고치면 됩니다.

  ■ 트랙바와의 관계
    - 프로그램을 켜면 여기 값이 트랙바(Settings 창)의 "처음 위치"가 됩니다.
    - 실행 중 트랙바를 움직이면 메모리 속 C.값 이 바뀝니다. (이 파일 자체는 안 바뀜)
    - 끄면 트랙바 값은 사라지므로, 마음에 드는 값은 여기에 직접 옮겨 적으세요.
    - 트랙바에 없는 값(미션 시간, 면적 등)은 이 파일에서만 바꿀 수 있습니다.

  ■ YOLO11 클래스 이름
    red(빨간불), green(초록불), car(장애물 차), oo(주차 가능), xx(주차 금지)
    → PC 에서 학습할 때 data.yaml 의 names 와 같아야 합니다. (대소문자는 상관없음)
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent

# ---------- 모델 / 카메라 ----------
MODEL_PATH = HERE / "models" / "best.onnx"   # 클래스: red, green, car, oo, xx
CONF = 0.45            # YOLO 신뢰도 (높이면 오검출↓, 놓침↑)
YOLO_EVERY = 3         # 05 전용: N 프레임마다 YOLO 1번
CAM_W, CAM_H = 320, 240
MAX_READ_FAIL = 30     # 카메라 연속 실패 횟수 → 카메라 다시 열기 (종료하지 않음)
STALE_FRAME_S = 1.0    # 06 전용: 프레임이 이 시간(초) 넘게 안 오면 모터 정지

# ---------- 카메라 영상 (0~100, 트랙바 "Camera image") ----------
CAM_BRIGHTNESS = 32    # 밝기 (어두우면 ↑)
CAM_CONTRAST = 0       # 명암 대비 (선과 바닥 차이를 키우려면 ↑)
CAM_SATURATION = 0     # 채도 (0 = 거의 흑백, 신호등 색이 약하면 ↑)
CAM_GAIN = 0           # 감도 (어두운 곳에서 ↑, 높이면 노이즈↑)

# ---------- 서보 ----------
SERVO_PAN = 95         # 좌우 (0~180)
SERVO_TILT = 0         # 상하 (0~110), 신호등이 안 보이면 조금 올리기

# ---------- 모터 속도 (-255~255) ----------
SPEED_UP = 15          # 직진 / 회전 바깥 바퀴
SPEED_DOWN = 8         # 회전 안쪽 바퀴 (뒤로)

# ---------- 차선: ROI (화면 높이 1000 기준) ----------
ROI_TOP = 695
ROI_BOTTOM = 812

# ---------- 차선: RGB 필터 (0~100, 반사가 심하면 B↑ R↓) ----------
R_WEIGHT = 30
G_WEIGHT = 40
B_WEIGHT = 60
DETECT_VALUE = 120     # 선 밝기 기준 (높이면 반사↓, 흐린 선 놓침↑)

# ---------- 차선: 방향 판단 ----------
DIRECTION_THRESHOLD = 35000   # |R - L| 이 이보다 크면 회전
CENTER_CLEAR = 0.2            # 가운데 선 비율이 이보다 작으면 직진

# ---------- LED 바 ----------
LED_ON_START = True    # 시작할 때 LED 켜기 (L 키로 ON/OFF)

# ---------- 미션 ----------
BEEP_S = 0.3           # 삐익 길이(초)
RED_STOP_S = 3.0       # 빨간불 정지 시간 → 이후 초록불 대기
CAR_STOP_S = 3.0       # 장애물 차 정지 시간
CAR_IGNORE_S = 2.0     # 출발 후 car 무시 시간 (같은 차에 또 서지 않게)
CAR_MIN_AREA = 0.03    # car 박스 면적 비율 > 이 값이면 "가까운 차"
PARK_DONE_AREA = 0.18  # OO 박스 면적 비율 ≥ 이 값이면 주차 완료
PARK_GAIN = 10         # OO 중심 오차 → 좌우 속도 차
XX_IGNORE_S = 3.0      # XX 삐익 후 무시 시간
SPACE_OVERRIDE_S = 3.0 # STOP 중 SPACE → GO 후 이 시간(초) 동안 미션 무시 (같은 빨간불 · 차에 바로 다시 서지 않게)
GREEN_TIMEOUT_S = 15.0 # 초록불을 이 시간(초) 넘게 못 보면 그냥 출발 (영원히 멈춤 방지)
