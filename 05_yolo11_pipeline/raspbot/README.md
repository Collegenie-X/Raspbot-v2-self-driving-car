# Raspbot 실습 — 주사위 데이터 수집(라즈봇) → 라벨링·학습(PC) → 주행 테스트(라즈봇)

첫 실습 대상: **정육면체 그림이 있는 주사위** (클래스 1개: `dice`).


> pip install --no-cache-dir --prefer-binary -r requirements-pi.txt

> pip install --no-cache-dir --prefer-binary ultralytics>=8.3.0
> pip install --no-cache-dir --prefer-binary ultralytics


> pip install --no-cache-dir onnxruntime numpy


| 단계 | 어디서 | 파일 | 하는 일 | 결과 |
|---|---|---|---|---|
| 01 | 🚗 라즈봇 | `01_collect_drive.py` | 실제 자율주행 중 **SPACE 정지 → C 저장** | `data/raw/20261201-1201-22.jpg` + `capture_log.csv` |
| 02 | 💻 PC | `02_label.py` | 사진 복사 → 박스 라벨링 → 라벨 점검 | `data/labeled/` |
| 03 | 💻 PC | `03_train_export.py` | 분할 → 학습 → 검증 → 테스트 → **onnx/ncnn 변환 → zip** | `export/dice_model_20261201-1530.zip` |
| 04 | 🚗 라즈봇 | `04_drive_yolo_test.py` | 실제 자율주행 화면에 dice 박스 표시 (옵션: 보면 정지) | 대시보드 |

`drive_hooks.py` 는 01·04 가 함께 쓰는 도우미로, **`03_self_driving/2_autoplot___rgb_filter.py` 를 수정 없이 실행**하면서 C 저장 / YOLO 표시만 끼워 넣습니다.

## 왜 실제 자율주행 소스로 찍고 테스트하나?

YOLO 는 **학습 사진과 비슷한 사진**에서 가장 잘 동작합니다. 수집과 테스트가 같은 코드를 쓰면 아래가 자동으로 같아집니다.

- 해상도 320×240, 카메라 밝기·대비·**채도·게인** (설정창 값)
- 카메라 서보 각도 (Pan/Tilt) → 주사위가 화면 어디에, 어떤 크기로 보이는지
- 주행 중 흔들림·조명 반사

설정창 값을 바꿨다면 `data/raw/capture_log.csv` 에 사진별로 기록되니, 테스트 때 같은 값으로 맞추세요.

## 사용하는 폴더

| 위치 | 필요한 것 |
|---|---|
| 🚗 라즈봇 | `05_yolo11_pipeline/raspbot/` + `03_self_driving/` (`2_autoplot___rgb_filter.py`, `settings_panel.py`) + `Raspbot_Lib` + `ultralytics`, `onnxruntime` |
| 💻 PC | `05_yolo11_pipeline/raspbot/` + `05_yolo11_pipeline/pc/scripts/` (라벨링·학습·변환 스크립트 재사용) |

## 실행 순서

**01 · 라즈봇** (VNC 터미널)

```bash
cd ~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot && python3 01_collect_drive.py
```

주사위를 하나씩 놓고 주행 → 보이면 SPACE → C 여러 번 (위치·각도 바꿔 가며) → SPACE 출발.
최소 50~100장, 주사위 없는 배경 사진 10~20% 포함.

**02 · PC** — 사진 가져와서 라벨링

```bash
scp -r pi@<라즈봇IP>:~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot/data/raw ./data/
```

```bash
python 02_label.py
```

**03 · PC** — 학습 + 변환 + 압축

```bash
python 03_train_export.py
```

```bash
scp export/dice_model_*.zip pi@<라즈봇IP>:~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot/models/
```

**04 · 라즈봇** — 최신 zip 을 자동으로 풀어서 테스트

```bash
python3 04_drive_yolo_test.py
```

```bash
python3 04_drive_yolo_test.py --stop-on-dice
```

zip 에 ncnn 이 없으면(일부 Mac 은 ncnn 변환 실패) onnx 로 동작합니다. 더 빠르게 하려면 라즈봇에서 한 번 `--make-ncnn`.
잘 안 잡히면 `--conf 0.3` → 01 로 돌아가 사진 보강 → 02 → 03 반복.
