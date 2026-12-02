# Raspbot 실습 — 주사위 데이터 수집(라즈봇) → 라벨링·학습(PC) → 주행 테스트(라즈봇)

첫 실습 대상: **정육면체 그림이 있는 주사위** (클래스 1개: `dice`).

## 0. 💻 Windows PC 준비 — Python 3.12 가상환경 + requirements.txt

> ⚠️ 반드시 **Python 3.12** 로 가상환경을 만드세요. 3.13 이상은 torch·onnx 등 일부 패키지의 휠이 없어 `pip install` 이 실패할 수 있습니다.

1) Python 3.12 설치 (없을 때만): https://www.python.org/downloads/release/python-3120/ → 설치 시 **"Add python.exe to PATH"** 체크
   설치 확인 (PowerShell):

```powershell
python3.12 --version
```

2) 이 폴더로 이동 후 가상환경 만들기:

```powershell
cd 05_yolo11_pipeline\raspbot
python3.12 -m venv .venv
```

3) 가상환경 켜기 (PowerShell):

```powershell
.\.venv\Scripts\Activate
```

> "스크립트를 실행할 수 없습니다" 오류가 나면 한 번만 실행: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
> cmd 를 쓰면: `.venv\Scripts\activate.bat`

4) pip 업그레이드 후 패키지 설치:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

5) 확인:

```powershell
python -c "import ultralytics, cv2, onnxruntime; print('OK', ultralytics.__version__)"
```

다음에 다시 작업할 때는 3) 가상환경 켜기만 하면 됩니다. 끄기: `deactivate`

## 0-1. 🍎 Mac PC 준비 — Python 3.12 가상환경 + requirements.txt

1) Python 3.12 설치 (없을 때만). Homebrew 사용:

```bash
brew install python@3.12
```

설치 확인:

```bash
python3.12 --version
```

> Homebrew 가 없으면 https://www.python.org/downloads/release/python-3120/ 에서 macOS 설치 파일을 받아도 됩니다.

2) 이 폴더로 이동 후 가상환경 만들기:

```bash
cd 05_yolo11_pipeline/raspbot
python3.12 -m venv .venv
```

3) 가상환경 켜기:

```bash
source .venv/bin/activate
```

4) pip 업그레이드 후 패키지 설치:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

5) 확인:

```bash
python -c "import ultralytics, cv2, onnxruntime; print('OK', ultralytics.__version__)"
```

다음에 다시 작업할 때는 3) `source .venv/bin/activate` 만 하면 됩니다. 끄기: `deactivate`

## 🚗 라즈봇 준비



| 단계 | 어디서 | 파일 | 하는 일 | 결과 |
|---|---|---|---|---|
| 01 | 🚗 라즈봇 | `01_collect_drive.py` | 자율주행 카메라 화면 (**모터 OFF**) 에서 **SPACE(또는 C) 저장** (`--out` 으로 폴더 변경) | `data/raw/20261201-1201-22.jpg` + `capture_log.csv` |
| 02 | 💻 PC | `02_label.py` | 사진 복사 → 박스 라벨링 → 라벨 점검 | `data/labeled/` |
| 03 | 💻 PC | `03_train_export.py` | 분할 → 학습 → 검증 → 테스트 → **onnx/ncnn 변환 → zip** | `export/dice_model_20261201-1530.zip` |
| 04 | 🚗 라즈봇 | `04_drive_onnx.py` | best.onnx 로 자율주행 + dice 검출 (없는 pip 자동 설치) | 대시보드 |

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

다른 폴더에 저장하려면 (현재 폴더 기준, 예: `./dice/`):

```bash
python3 01_collect_drive.py --out dice
```

주사위를 카메라 앞에 놓고 SPACE(또는 C) 여러 번 (손으로 위치·각도 바꿔 가며) → 다음 주사위. **모터는 항상 꺼져 있어 차가 움직이지 않습니다** (SPACE 는 모터 대신 캡쳐 키).
최소 50~100장, 주사위 없는 배경 사진 10~20% 포함.

- 저장하면 화면이 잠깐 **하얗게 깜빡**이고 **삐익삐익** 두 번 소리가 납니다.
- 카메라 설정값(밝기·대비·채도·게인, 서보 각도)은 자율주행 설정창 값이 그대로 적용됩니다.
- 카메라 화면 왼쪽 위에 `CAPTURE 3 (total 57)` 처럼 이번에 찍은 장수와 폴더 전체 장수가 크게 표시됩니다.
- 저장 사진은 항상 **320×240 원본** (ROI 선·글자 없음). 카메라가 다른 크기를 주면 자동으로 줄입니다.
- VNC/모니터 없이 실행하면 바로 오류로 멈춥니다. Ctrl+C 로 끝내도 저장 개수와 `scp` 복사 명령이 출력됩니다.

**02 · PC** — 사진 가져와서 라벨링

```bash
scp -r pi@<RASPBOT_IP>:~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot/data/raw ./data/
```

```bash
python 02_label.py
```

**03 · PC** — 학습 + 변환 + 압축

```bash
python 03_train_export.py
```



**04 · 라즈봇** — `models/best.onnx` 로 자율주행 테스트 (torch/ultralytics 불필요)

PC 에서 만든 `best.onnx` 를 라즈봇의 `models/` 폴더로 복사한 뒤 실행합니다.
`opencv-python`, `numpy`, `onnxruntime` 이 없으면 **실행할 때 자동으로 pip 설치**합니다.

```bash
python3 04_drive_onnx.py
```

```bash
python3 04_drive_onnx.py --no-stop
```

```bash
python3 04_drive_onnx.py --conf 0.3 --every 2
```

키: SPACE 모터 ON/OFF, P 일시정지, S 스냅샷, L LED, B 부저, ESC 종료.
(ultralytics 로 ncnn 까지 쓰는 버전은 `05_drive_yolo_test.py`)
잘 안 잡히면 `--conf 0.3` → 01 로 돌아가 사진 보강 → 02 → 03 반복.


#### 
> pip install --no-cache-dir --prefer-binary -r requirements-pi.txt

> pip install --no-cache-dir --prefer-binary ultralytics>=8.3.0
> pip install --no-cache-dir --prefer-binary ultralytics

> pip install --no-cache-dir onnxruntime numpy
######
## 클래스 여러 개 인식하기 (멀티 클래스)

`config.yaml` 의 `classes` 에 추가하면 라벨링·학습·04 검출기가 그대로 따라가므로 여러 물체를 인식하는 모델이 됩니다.
단, **사진 수집과 라벨링은 새로 해야** 하고, 04 주행 코드는 지금 "아무 클래스나 보이면 정지" 입니다.

### 1. config.yaml 수정

```yaml
classes:
  - dice      # 0  ← 기존 순서 그대로 유지
  - cone      # 1
  - person    # 2
```

- **기존 순서를 바꾸지 마세요.** 라벨 파일에는 `0`(=dice) 같은 번호만 저장되어 있어서, 순서가 바뀌면 라벨이 다른 물체를 가리키게 됩니다.
- 새 클래스는 **맨 뒤에** 붙이세요.

### 2. 꼭 따로 해야 할 일

1. **01 사진 수집**: 새 물체 사진을 클래스마다 최소 100~200장. 한 화면에 여러 물체가 같이 나오는 사진도 있으면 좋습니다.
2. **02 라벨링**: 라벨링 도구에서 **숫자키 0~9 로 현재 클래스를 바꾼 뒤** 박스를 그립니다. (숫자키는 클래스 10개까지)
   - ⚠️ 기존 dice 사진에 새 물체가 같이 찍혀 있다면 그 사진도 다시 열어 새 물체에 박스를 추가하세요. 안 그러면 모델이 "그건 배경"이라고 잘못 배웁니다.
3. **03 학습**: 그대로 다시 실행. 클래스 이름은 `best.onnx` 안에 같이 저장됩니다.

### 3. 04 주행 코드 (선택)

- `04_drive_onnx.py` 는 모델 안의 이름을 읽어서 박스에 `cone 0.85` 처럼 **이름이 자동 표시**됩니다.
- 하지만 지금은 **어떤 클래스든 보이면 정지**하고, 박스 색도 모두 빨강입니다.
- "사람만 보면 정지, 콘이면 감속" 처럼 클래스마다 다르게 하려면 `04_drive_onnx.py` 의 `DETECTOR.predict(...)` 다음 정지 판단 부분을 수정하세요.

### 4. 이름만 dice 인 부분

- zip 파일 이름(`dice_model_*.zip`), 변수명, 화면 글자 "Dice" 는 동작과 상관없습니다.
