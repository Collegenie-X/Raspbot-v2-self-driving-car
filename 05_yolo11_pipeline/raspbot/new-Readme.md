# 📗 new-Readme — Raspbot × YOLO11 실습 체계 정리 — 데이터 수집(라즈봇) → 라벨링·학습(PC) → 주행 테스트(라즈봇)

> 첫 실습 대상: **정육면체 그림이 있는 주사위** (클래스 1개: `dice`)
> 확장 실습: 신호등·표지판·차량 등 **여러 클래스**를 한 모델로 인식 (멀티 클래스)
>
> 📘 원리를 더 깊게 보려면 → [YOLO11_끝판_가이드.md](YOLO11_끝판_가이드.md) (30개 Part · Mermaid 도식 약 100개)

---

## 📚 목차 (Part 별 그룹)

| Part | 묶음 | 섹션 | 이런 질문에 답합니다 |
|---|---|---|---|
| **A** | 🧭 시작하기 | 0 한눈에 보기 · 1 폴더·파일 지도 · 2 PC 준비 · 3 라즈봇 준비 · 4 실행 순서 | 무엇을, 어디서, 어떤 순서로? |
| **B** | 📂 파일별 해설 | 5-1 ~ 5-9 | 각 파일의 역할·주요 함수·변수는? |
| **C** | ⚙️ config.yaml | 6 변수 완전 해설 | 각 값은 무슨 뜻이고 어느 코드가 읽나? |
| **D** | 🎲 단일 클래스 | 7 단계별 제작 + config 레시피 | 주사위 하나만 인식하려면? |
| **E** | 🚦 멀티 클래스 | 8 단계별 제작 + config 레시피 | 여러 물체를 한 모델로 인식하려면? |
| **F** | 🚀 성능 높이기 | 9 레벨별 개선 + config 레시피 | 점수가 낮으면 무엇부터 고치나? |
| **G** | 🧠 원리·알고리즘 | 10 YOLO11 원리 · 의사코드 모음 | 모델 안에서는 무슨 일이? |
| **H** | 🛠️ 문제 해결 | 11 트러블슈팅 · 12 체크리스트 | 안 될 때 어디부터? |

> 📌 표기: 🚗 = 라즈봇에서 실행, 💻 = PC 에서 실행, **[05]** / **[FIX-n]** = `04_drive_onnx.py` 안의 검색 태그

---

# Part A. 🧭 시작하기

## 0. 한눈에 보기

이 폴더(`05_yolo11_pipeline/raspbot/`)는 **라즈봇 카메라로 찍은 사진으로 YOLO11 모델을 직접 만들고, 그 모델을 다시 라즈봇 자율주행에 넣어 테스트**하는 완결된 실습 세트입니다.

```mermaid
flowchart LR
    subgraph PI1["🚗 라즈봇"]
        A["00 / 01<br/>사진 찍기"]
    end
    subgraph PC["💻 PC"]
        B["02<br/>라벨링"] --> C["03<br/>학습·검증·변환·압축"]
    end
    subgraph PI2["🚗 라즈봇"]
        D["04<br/>자율주행 + 검출"]
    end
    A -- "scp data/raw" --> B
    C -- "best.onnx 복사" --> D
    D -. "잘 안 잡히면 사진 보강" .-> A
```

| 단계 | 어디서 | 파일 | 하는 일 | 결과물 |
|---|---|---|---|---|
| 00 | 🚗 라즈봇 | `00_capture_raspbot.py` | 단독 캡처 도구 (서보·카메라 트랙바 + SPACE 저장) | `./raspbot/20261201-1201-22.jpg` |
| 01 | 🚗 라즈봇 | `01_collect_drive.py` | 자율주행 카메라 화면 그대로 (**모터 OFF**) SPACE/C 저장 | `data/raw/*.jpg` + `capture_log.csv` |
| 02 | 💻 PC | `02_label.py` | 사진 복사 → 박스 라벨링 → 라벨 점검 | `data/labeled/`, `reports/label_check.md` |
| 03 | 💻 PC | `03_train_export.py` | 분할 → 학습 → 검증 → 테스트 → onnx/ncnn 변환 → zip | `models/best.*`, `export/dice_model_*.zip` |
| 04 | 🚗 라즈봇 | `04_drive_onnx.py` | `best.onnx` 로 자율주행 + 검출 (보이면 정지·삐익) | 대시보드 화면 |

> 🔑 **핵심 원칙 하나:** 학습 사진과 실제 주행 사진은 **같은 카메라·같은 설정·같은 각도**여야 합니다.
> 그래서 01(수집)과 04(테스트)는 모두 **실제 자율주행 코드의 카메라 설정**을 그대로 씁니다.

---

## 1. 폴더·파일 지도

### 1-1. 파일 목록

```mermaid
flowchart LR
    ROOT["📁 05_yolo11_pipeline/raspbot/"]
    ROOT --> PI["🚗 라즈봇 실행 파일"]
    ROOT --> PCF["💻 PC 실행 파일"]
    ROOT --> CONF["⚙️ 설정·패키지"]
    ROOT --> DATA["📁 data/"]
    ROOT --> OUT["📦 산출물 폴더"]
    PI --> P00["00_capture_raspbot.py<br/>단독 캡처 도구"]
    PI --> P01["01_collect_drive.py<br/>자율주행 화면 캡처 · 모터 OFF"]
    PI --> PDH["drive_hooks.py<br/>자율주행 소스 끼워 넣기"]
    PI --> PSP["settings_panel.py<br/>트랙바 설정창"]
    PI --> PRL["Raspbot_Lib.py<br/>모터·서보·LED·부저 I2C"]
    PI --> P04["04_drive_onnx.py<br/>자율주행 + ONNX 검출 완결판"]
    PCF --> P02["02_label.py<br/>라벨링 + 점검"]
    PCF --> P03["03_train_export.py<br/>분할·학습·검증·변환·압축"]
    PCF --> PT["yolo11n.pt<br/>전이학습 출발점"]
    CONF --> CY["config.yaml<br/>02·03 이 읽는 설정"]
    CONF --> RQ["requirements.txt · PC"]
    CONF --> RQP["requirements-pi.txt · 라즈봇"]
    CONF --> GD["YOLO11_끝판_가이드.md"]
    DATA --> DR["raw/<br/>01 원본 사진 + capture_log.csv"]
    DATA --> DL["labeled/<br/>images · labels · classes.txt"]
    DATA --> DD["dataset/<br/>03 이 매번 새로 만드는 train·val·test + data.yaml"]
    OUT --> ORU["runs/<br/>train · val_val · val_test 기록"]
    OUT --> OM["models/<br/>best.pt · best.onnx · best_ncnn_model"]
    OUT --> OE["export/<br/>dice_model_YYYYMMDD-HHMM.zip"]
    OUT --> ORP["reports/<br/>label_check.md · label_preview"]
    OUT --> OS["snapshots/<br/>04 의 S 키 캡처"]
```

### 1-2. 누가 누구를 부르나 (의존 관계)

```mermaid
flowchart TD
    C01["01_collect_drive.py"] --> DH["drive_hooks.py"]
    DH --> AUTO["2_autoplot___rgb_filter.py<br/>(자율주행 소스 사본 또는 DRIVE_SRC)"]
    AUTO --> SP["settings_panel.py"]
    AUTO --> RL["Raspbot_Lib.py"]
    C00["00_capture_raspbot.py"] --> RL
    C04["04_drive_onnx.py<br/>(자율주행 + SettingsPanel + 검출기 내장)"] --> RL
    C04 --> ORT["onnxruntime"]
    C04 --> ONNX["models/best.onnx"]
    L02["02_label.py"] --> CFG["config.yaml"]
    T03["03_train_export.py"] --> CFG
    T03 --> UL["ultralytics"]
    T03 --> PT["yolo11n.pt"]
```

> ⚠️ `drive_hooks.py` 는 `2_autoplot___rgb_filter.py` 를 **이 폴더**에서 찾습니다. 폴더에 사본이 없으면
> `03_self_driving/2_autoplot___rgb_filter.py` 를 이 폴더로 복사하거나, 환경변수로 위치를 알려 주세요.
>
> ```bash
> DRIVE_SRC=~/Raspbot-v2-self-driving-car/03_self_driving/2_autoplot___rgb_filter.py python3 01_collect_drive.py
> ```

### 1-3. 데이터가 흘러가는 길

```mermaid
flowchart LR
    R["data/raw/*.jpg"] -->|"02 ① 복사"| I["data/labeled/images"]
    I -->|"02 ② 박스"| LB["data/labeled/labels/*.txt"]
    I & LB -->|"03 ① 분할 (라벨 있는 사진만)"| DS["data/dataset/<br/>train · val · test"]
    DS -->|"03 ② 학습"| W["runs/train/weights/best.pt"]
    W -->|"복사"| M["models/best.pt"]
    M -->|"03 ⑤ 변환"| O["models/best.onnx<br/>models/best_ncnn_model/"]
    O -->|"03 ⑥ 압축"| Z["export/dice_model_*.zip"]
```

---

## 2. PC 준비 (Windows / Mac)

> ⚠️ 반드시 **Python 3.12, 3.13** 로 가상환경을 만드세요. 3.13 이상은 torch·onnx 등 일부 패키지의 휠이 없어 `pip install` 이 실패할 수 있습니다.

### 2-1. 💻 Windows

1) Python 3.12 설치 (없을 때만): https://www.python.org/downloads/release/python-3120/ → 설치 시 **"Add python.exe to PATH"** 체크

```powershell
py -3.12 --version
```

2) 이 폴더로 이동 후 가상환경 만들기:

```powershell
cd 05_yolo11_pipeline\raspbot
py -3.12 -m venv .venv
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
pip install --prefer-binary -r requirements.txt
```

5) 확인:

```powershell
python -c "import ultralytics, cv2, onnxruntime; print('OK', ultralytics.__version__)"
```

다음에 다시 작업할 때는 3) 가상환경 켜기만 하면 됩니다. 끄기: `deactivate`

### 2-2. 🍎 Mac

```bash
brew install python@3.12
```

```bash
cd 05_yolo11_pipeline/raspbot
python3.12 -m venv .venv
source .venv/bin/activate
```

```bash
python -m pip install --upgrade pip
pip install --prefer-binary -r requirements.txt
```

```bash
python -c "import ultralytics, cv2, onnxruntime; print('OK', ultralytics.__version__)"
```

> Homebrew 가 없으면 https://www.python.org/downloads/release/python-3120/ 에서 macOS 설치 파일을 받아도 됩니다.

### 2-3. `requirements.txt` (PC) 패키지가 하는 일

| 패키지 | 쓰는 곳 | 역할 |
|---|---|---|
| `ultralytics>=8.3.0` | 03 | YOLO11 학습·검증·export (torch 를 함께 설치) |
| `opencv-python` | 02 | 라벨링 창(`cv2.imshow`) — headless 버전이면 창이 안 뜸 |
| `numpy`, `PyYAML` | 02·03 | 배열 계산, `config.yaml` 읽기 |
| `onnx`, `onnxslim` | 03 ⑤ | `.pt → .onnx` 변환과 그래프 정리 |
| `onnxruntime` | 확인용 | PC 에서도 04 와 같은 방식으로 추론해 볼 수 있음 |
| `ncnn`, `pnnx` | 03 ⑤ | `best_ncnn_model/` 변환 (실패해도 onnx 는 남음) |

---

## 3. 라즈봇 준비

```bash
sudo apt install -y python3-opencv python3-smbus
```

```bash
pip install --no-cache-dir --prefer-binary --break-system-packages -r requirements-pi.txt
```

```bash
python3 -c "import cv2, smbus, onnxruntime; print('OK', cv2.__version__)"
```

| 패키지 | 설치 방법 | 이유 |
|---|---|---|
| `cv2` | **apt** `python3-opencv` | pip 휠보다 카메라·GUI 호환이 안정적 |
| `smbus` | **apt** `python3-smbus` | `Raspbot_Lib.py` 가 `import smbus` 로 I2C 통신 |
| `onnxruntime`, `numpy`, `PyYAML` | pip | 04 의 추론 (torch 없이 가벼움) |
| `ultralytics`, `ncnn` | (주석 처리) | `.pt` / ncnn 을 라즈봇에서 직접 돌릴 때만 — 무거움 |

> 💡 `04_drive_onnx.py` 는 `cv2 / numpy / onnxruntime` 이 없으면 **실행 시 자동으로 pip 설치**를 시도합니다 (`ensure_packages()`).
> Bookworm 의 시스템 파이썬이 설치를 막으면 `--break-system-packages` 를 붙여 한 번 더 시도합니다.

---

## 4. 실행 순서 요약

### 4-1. 01 · 라즈봇 (VNC 터미널) — 사진 수집

```bash
cd ~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot && python3 01_collect_drive.py
```

다른 폴더에 저장하려면 (현재 폴더 기준, 예: `./dice/`):

```bash
python3 01_collect_drive.py
```

- 주사위를 카메라 앞에 놓고 SPACE(또는 C) 여러 번 (손으로 위치·각도 바꿔 가며) → 다음 주사위.
- **모터는 항상 꺼져 있어 차가 움직이지 않습니다** (SPACE 는 모터 대신 캡처 키).
- 저장하면 화면이 잠깐 **하얗게 깜빡**이고 **삐익삐익** 두 번 소리가 납니다.
- 화면 왼쪽 위에 `CAPTURE 3 (total 57)` 처럼 이번에 찍은 장수와 폴더 전체 장수가 표시됩니다.
- 저장 사진은 항상 **320×240 원본** (ROI 선·글자 없음).
- VNC/모니터 없이 실행하면 바로 오류로 멈춥니다. Ctrl+C 로 끝내도 저장 개수와 `scp` 명령이 출력됩니다.

### 4-2. 02 · PC — 사진 가져와서 라벨링

```bash
scp -r pi@<RASPBOT_IP>:~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot/data/raw ./data/
```

```bash
python 02_label.py
```

### 4-3. 03 · PC — 학습 + 변환 + 압축

```bash
python 03_train_export.py
```

### 4-4. 04 · 라즈봇 — 자율주행 테스트

PC 에서 만든 `best.onnx` 를 라즈봇의 `models/` 폴더로 복사한 뒤 실행합니다.

```bash
scp models/best.onnx pi@<RASPBOT_IP>:~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot/models/
```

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
(5차시 미션 주행: `day5_mission/` 폴더 — `05_day5_basic.py` 기본판, `06_day5_thread.py` 쓰레드판, 자세한 내용은 `day5_mission/README.md`)

### 4-5. 반복 루프

```mermaid
flowchart TD
    S1["① 수집 01<br/>50~100장 + 배경 10~20%"] --> S2["② 라벨링 02"]
    S2 --> S3["③ 학습 03"]
    S3 --> S4{"검증 기준 통과?<br/>mAP50 ≥ 0.70"}
    S4 -- 아니오 --> S1
    S4 -- 예 --> S5["④ 라즈봇 04 주행 테스트"]
    S5 --> S6{"현장에서<br/>잘 잡히나?"}
    S6 -- 아니오 --> S1
    S6 -- 예 --> DONE["완료 → 멀티 클래스로 확장"]
```

---

# Part B. 📂 파일별 해설

## 5. 파일별 상세 해설

> 각 파일마다 **① 역할 → ② 실행 방법 → ③ 주요 상수/변수 → ④ 주요 함수·클래스 → ⑤ 처리 순서도 → ⑥ 주의할 점** 순서로 정리합니다.

### 5-1. `00_capture_raspbot.py` — 단독 캡처 도구 🚗

#### ① 역할

자율주행 코드 없이 **카메라 화면 + 서보/카메라 트랙바 + SPACE 저장**만 하는 가장 단순한 캡처 도구입니다.
`config.yaml` 도 읽지 않으므로 **이 파일 하나(+`Raspbot_Lib.py`)만 라즈봇에 복사해도** 동작합니다.
PC 에서 실행하면 `Raspbot_Lib` 이 없어도 서보 제어만 건너뛰고 카메라 캡처는 됩니다.

#### ② 실행

```bash
python3 00_capture_raspbot.py
```

```bash
python3 00_capture_raspbot.py --pan 95 --tilt 0 --out dice
```

| 옵션 | 기본값 | 의미 |
|---|---|---|
| `--out` | `raspbot` | 저장 폴더 (현재 폴더 기준 상대 경로) |
| `--pan` | `90` | 시작 Pan 각도 (서보 1, 0~180, 90=정면) |
| `--tilt` | `25` | 시작 Tilt 각도 (서보 2, 0~110) |
| `--camera` | `0` | 카메라 번호 (`/dev/video0`) |

> 💡 자율주행 코드의 기본 각도는 **Pan 95 / Tilt 0** 입니다. 학습 사진을 주행과 같은 각도로 찍으려면 `--pan 95 --tilt 0` 을 쓰세요.

#### ③ 주요 상수

| 이름 | 값 | 의미 |
|---|---|---|
| `WIN` | `"Raspbot Capture ..."` | OpenCV 창 이름 (트랙바도 이 창에 붙음) |
| `WIDTH, HEIGHT` | `320, 240` | 저장 사진 크기 = 자율주행 해상도 |
| `KEY_SPACE, KEY_ESC` | `32, 27` | 저장 / 종료 키 코드 |
| `PAN_MAX, TILT_MAX` | `180, 110` | 서보 최대 각도 (Tilt 는 기구 한계로 110) |
| `CAMERA_SETTINGS` | 4개 튜플 | `(트랙바 이름, cv2 속성, 기본값, 최대값)` — Brightness 32 / Contrast 0 / Saturation 0 / Gain 0 |
| `PANEL_H` | `112` | 영상 아래 정보 패널 높이 (영상 위에 글씨를 쓰지 않기 위해 분리) |

> ⚠️ `Saturation 0` = 거의 흑백입니다. 자율주행 기본값과 같게 맞춘 것이므로 **학습도 흑백에 가까운 사진**으로 하게 됩니다.
> 빨강/초록 신호등처럼 **색이 중요한 클래스**를 학습하려면 수집·주행 모두 Saturation 을 올려서 **같은 값**으로 맞추세요.

#### ④ 주요 함수·클래스

| 이름 | 입력 → 출력 | 하는 일 |
|---|---|---|
| `class Servo` | — | `Raspbot_Lib.Raspbot()` 연결. 실패하면 `bot=None` 으로 두고 캡처만 계속 |
| `Servo.set(pan, tilt)` | 각도 → 없음 | **값이 바뀔 때만** `Ctrl_Servo(1, pan)`, `Ctrl_Servo(2, tilt)` I2C 전송 (매 프레임 전송하면 느려짐) |
| `info_panel(saved, total, pan, tilt, cam, last_name)` | 상태 → `ndarray` | 영상 아래 회색 패널에 저장 수·각도·카메라 설정·마지막 파일명 표시 |
| `make_filename(out)` | 폴더 → `Path` | `YYYYMMDD-HHMM-SS.jpg`, 같은 초에 여러 장이면 `-2`, `-3` … |
| `has_display()` | → `bool` | Mac/Windows 이거나 `DISPLAY`/`WAYLAND_DISPLAY` 가 있으면 True |
| `main()` | — | 인자 파싱 → 카메라 열기 → 첫 10프레임 버림(노출 안정) → 루프 |

#### ⑤ 처리 순서

```mermaid
flowchart TD
    A["main()"] --> B{"has_display()?"}
    B -- 아니오 --> X["오류 종료<br/>VNC/모니터 필요"]
    B -- 예 --> C["VideoCapture 320×240<br/>첫 10프레임 버림"]
    C --> D["Servo() + 트랙바 6개 생성"]
    D --> E["루프 시작"]
    E --> F{"카메라 트랙바 값<br/>바뀌었나?"}
    F -- 예 --> G["cap.set(속성, 값)"]
    F -- 아니오 --> H["cap.read()"]
    G --> H
    H --> I["320×240 아니면 resize"]
    I --> J["servo.set(pan, tilt)"]
    J --> K["view = frame.copy()<br/>(저장용 frame 에는 그리지 않음)"]
    K --> L["imshow(view + info_panel)"]
    L --> M{"키"}
    M -- SPACE --> N["imwrite(frame)<br/>flash 0.15초"]
    M -- ESC --> Z["release + 요약 출력"]
    N --> E
    M -- 없음 --> E
```

#### ⑥ 주의할 점

- 저장되는 것은 **`frame`(원본)** 이고, 화면에 보이는 `view` 에는 깜빡임 효과만 들어갑니다.
- 카메라 설정 트랙바는 **바뀔 때만** `cap.set` 합니다 (매 프레임 `cap.set` 하면 카메라가 버벅임).
- 01 과 달리 `capture_log.csv` 를 남기지 않습니다. 설정값을 기록하려면 01 을 쓰세요.

---

### 5-2. `01_collect_drive.py` — 자율주행 화면에서 캡처 🚗

#### ① 역할

실제 자율주행 코드(`2_autoplot___rgb_filter.py`)를 **한 글자도 고치지 않고** 그대로 실행하면서,
**모터는 절대 돌지 않게** 막고, **SPACE/C 키로 원본 프레임을 저장**하는 기능만 끼워 넣습니다.
→ 학습 사진이 **주행 때와 100% 같은 카메라 조건**(해상도·밝기·대비·채도·게인·서보 각도)으로 찍힙니다.

#### ② 실행

```bash
python3 01_collect_drive.py
```

```bash
python3 01_collect_drive.py --out dice
```

| 키 | 동작 |
|---|---|
| SPACE / C | 원본 프레임 저장 + 삐익삐익 (모터는 계속 OFF) |
| P | 일시정지 |
| L / B / H / S | 원래 자율주행 코드의 LED / 부저 / 도움말 / 스냅샷 |
| ESC | 종료 |

#### ③ 주요 상수·변수

| 이름 | 값 | 의미 |
|---|---|---|
| `HERE` | 이 파일 폴더 | 기준 경로 |
| `SAVE_DIR` | `data/raw` | 저장 폴더 (`--out` 이면 현재 폴더 기준으로 바뀜, `global` 로 수정) |
| `LOG` | `SAVE_DIR/capture_log.csv` | 사진별 카메라 설정 기록 |
| `WIDTH, HEIGHT` | `320, 240` | 저장 크기 |
| `FLASH_SEC` | `0.15` | 저장 후 화면 하얗게 깜빡이는 시간 |
| `KEY_CAPTURE` | `(32, 'c', 'C')` | 캡처 키 |
| `LOG_FIELDS` | `file, servo_1_angle, servo_2_angle, brightness, contrast, saturation, gain` | CSV 열 |
| `count` | `{"n", "total", "last", "flash_until"}` | 클로저 안에서 바꿀 수 있도록 dict 로 둔 상태값 |

#### ④ 주요 함수

| 이름 | 하는 일 |
|---|---|
| `make_filename()` | `SAVE_DIR/YYYYMMDD-HHMM-SS(-n).jpg` 경로 생성 |
| `write_log(name, params)` | `capture_log.csv` 에 한 줄 추가 (처음이면 헤더 먼저) |
| `has_display()` | 화면 유무 확인 |
| `main()` 안의 `on_key(key, g)` | 캡처 키면 `g["cap"].last_frame` 저장 → 로그 → 삐익삐익 → `True` 반환(원래 키 처리 건너뜀). 다른 키는 `False` → 원래 코드로 |
| `main()` 안의 `on_dashboard(views, g)` | 대시보드 카메라 패널(`views["frame"]`)에 깜빡임과 `CAPTURE n (total m)` 글씨를 덧그림 |
| `run_drive(on_key, on_dashboard, no_motor=True)` | `drive_hooks.py` 가 자율주행 소스를 실행 |

#### ⑤ 키 한 번이 처리되는 순서

```mermaid
sequenceDiagram
    participant U as 사용자
    participant AUTO as 자율주행 메인 루프
    participant HK as drive_hooks<br/>handle_keyboard_input
    participant C01 as 01 on_key
    participant CAM as RememberingCamera
    U->>AUTO: SPACE 누름
    AUTO->>HK: handle_keyboard_input()
    HK->>HK: key = waitKey(1)
    HK->>C01: on_key(32, g)
    C01->>CAM: g["cap"].last_frame (원본)
    C01->>C01: imwrite + write_log + 삐익삐익
    C01-->>HK: True
    HK-->>AUTO: "CONTINUE" (원래 SPACE=모터 토글은 실행 안 됨)
```

#### ⑥ 주의할 점

- `drive_hooks.run_drive` 에 `no_motor` 인자가 없으면(옛 버전) 바로 오류로 멈춥니다 → 새 `drive_hooks.py` 를 옆에 두세요.
- 저장 사진은 `last_frame` 이므로 **ROI 선·글자가 없는 원본**입니다.
- `capture_log.csv` 의 값을 04 실행 때 설정창에 똑같이 맞추면 학습·주행 조건이 일치합니다.

---

### 5-3. `drive_hooks.py` — 자율주행 소스 끼워 넣기 도우미 🚗

#### ① 역할

자율주행 소스는 "함수 정의 → 파일 맨 아래에서 바로 메인 루프"인 **스크립트**라서 import 해서 쓸 수 없습니다.
그래서 소스를 `# 8단계: 메인 루프 실행` 표시 앞뒤로 **잘라서** 두 번에 나눠 `exec` 하고, 그 사이에 함수를 **바꿔치기**합니다.

```mermaid
flowchart LR
    SRC["2_autoplot___rgb_filter.py<br/>(전체 텍스트)"] --> CUT{"'# 8단계: 메인 루프 실행'<br/>바로 앞 '# ====' 에서 자름"}
    CUT --> HEAD["head<br/>import · 초기화 · 함수 정의"]
    CUT --> TAIL["tail<br/>while True 메인 루프"]
    HEAD -->|"① exec(head, g)"| G["전역 dict g<br/>(cap, bot, handle_keyboard_input ...)"]
    G -->|"② 바꿔치기"| G2["cap → RememberingCamera<br/>bot.Ctrl_Muto → 속도 0 고정<br/>handle_keyboard_input → on_key 먼저<br/>build_dashboard → on_dashboard 먼저"]
    G2 -->|"③ exec(tail, g)"| RUN["메인 루프 실행"]
```

#### ② 주요 상수

| 이름 | 값 | 의미 |
|---|---|---|
| `HERE` | 이 파일 폴더 | `sys.path` 맨 앞에 넣어 `Raspbot_Lib.py`, `settings_panel.py` 를 여기서 찾게 함 |
| `DRIVE_NAME` | `"2_autoplot___rgb_filter.py"` | 찾을 자율주행 소스 파일명 |
| `MAIN_LOOP_MARK` | `"# 8단계: 메인 루프 실행"` | 자를 위치 표시 (원본 주석을 바꾸면 동작 안 함!) |

#### ③ 주요 함수·클래스

| 이름 | 하는 일 |
|---|---|
| `class RememberingCamera` | `cv2.VideoCapture` 를 감싸서 `read()` 할 때마다 **원본 프레임 복사본을 `last_frame` 에 저장**. 나머지 메서드(`set`, `release` …)는 `__getattr__` 으로 원래 객체에 전달 |
| `find_drive_src()` | ① 환경변수 `DRIVE_SRC` ② 이 폴더의 사본 순으로 찾고, 없으면 오류 |
| `run_drive(on_key, on_dashboard, no_motor)` | 위 그림의 ①②③ 실행. 끝나면 전역 dict `g` 반환 |
| `is_stopped(g)` | 모터 OFF(`mouse_use=False`) 또는 일시정지(`paused`) 인지 |
| `camera_params(g)` | `g["settings_panel"].all()` → 현재 설정창 값 dict (실패하면 `{}`) |

#### ④ `no_motor=True` 일 때 일어나는 일

| 조치 | 효과 |
|---|---|
| `g["mouse_use"] = False` | 시작부터 MOTOR OFF |
| `bot.Ctrl_Muto` 를 `lambda id, _speed: real(id, 0)` 로 교체 | 어떤 코드가 속도를 줘도 **항상 0** → SPACE 로도 출발 불가 |
| `real_muto(i, 0)` × 4 | 시작 즉시 바퀴 4개 정지 명령 |

#### ⑤ 키를 "다시 넣어 주는" 트릭

`handle_keyboard_input()` 원본은 안에서 `cv2.waitKey(1)` 을 직접 호출합니다. 훅이 키를 먼저 읽었으므로,
원본을 부를 때 `cv2.waitKey` 를 **잠깐 `lambda _ms: key` 로 바꿔** 이미 읽은 키를 그대로 돌려주고 `finally` 에서 원래대로 돌립니다.

---

### 5-4. `settings_panel.py` — 설정창 클래스 🚗

| 항목 | 내용 |
|---|---|
| 역할 | 항목 목록을 받아 **OpenCV 트랙바**를 한 창에 만들어 주는 작은 클래스 (자율주행 소스가 import) |
| `WIDTH = 0` | 트랙바가 창에 직접 붙으므로 대시보드 옆에 추가되는 폭 없음 |
| `__init__(window_name, items)` | `items` 의 **문자열은 그룹 제목(화면 표시 안 함)**, 튜플 `(키, 이름, 기본값, 최대값)` 은 트랙바 생성 |
| `self.sliders` | `키 → (트랙바 이름, 최대값)` |
| `get(key)` / `set(key, value)` | 값 읽기 / 0~최대값으로 잘라서 쓰기 |
| `all()` | `{키: 값}` 전체 — 01 의 `capture_log.csv` 가 이 값을 기록 |
| `compose(image)` | 이미지를 그대로 반환 (예전 커스텀 패널과의 호환용) |

```python
items = [
    "Camera direction",                       # 문자열 = 그룹 제목
    ("servo_1_angle", "Cam Pan", 95, 180),    # (키, 이름, 기본값, 최대값)
]
panel = SettingsPanel("Camera Settings", items)
params = panel.all()                          # {"servo_1_angle": 95}
```

> `04_drive_onnx.py` 는 이 클래스를 **파일 안에 복사해 두었으므로** `settings_panel.py` 없이도 동작합니다.

---

### 5-5. `Raspbot_Lib.py` — 하드웨어 제어 라이브러리 🚗

I2C(주소 `0x2B`, 버스 1)로 확장보드에 명령을 보내는 제조사 라이브러리입니다. 이 실습에서 쓰는 메서드만 정리합니다.

| 메서드 | 인자 | 하는 일 |
|---|---|---|
| `Raspbot()` | — | I2C 장치 연결 (`smbus` 필요) |
| `Ctrl_Car(motor_id, motor_dir, motor_speed)` | id 0~3, 방향 0/1, 속도 0~255 | 바퀴 하나를 방향+속도로 |
| `Ctrl_Muto(motor_id, motor_speed)` | id 0~3, 속도 −255~255 | 부호로 방향을 정하는 간편 버전 (자율주행·`no_motor` 가 사용) |
| `Ctrl_Servo(id, angle)` | 1=Pan(0~180), 2=Tilt(0~110) | 카메라 서보 각도 |
| `Ctrl_WQ2812_ALL(state, color)` | on/off, 색 번호 | LED 바 전체 |
| `Ctrl_WQ2812_brightness_ALL(R, G, B)` | 0~255 | LED 바 RGB 직접 |
| `Ctrl_BEEP_Switch(state)` | 0/1 | 부저 끄기/켜기 |
| `Ctrl_IR_Switch`, `Ctrl_Ulatist_Switch` | 0/1 | 적외선·초음파 센서 켜기 |
| `class LightShow` | — | 흐르는 불빛·숨쉬기 등 LED 효과 모음 (이 실습에서는 사용 안 함) |

---

### 5-6. `02_label.py` — 라벨링 + 점검 💻

#### ① 역할

| 단계 | 함수 | 결과 |
|---|---|---|
| ① 복사 | `copy_new_images()` | `data/raw/*.jpg` → `data/labeled/images/` (이미 있으면 건너뜀) |
| ② 라벨링 | `label_images(names)` → `LabelTool.run()` | `data/labeled/labels/<이름>.txt` + `classes.txt` |
| ③ 점검 | `check_labels(names, fix)` | `reports/label_check.md`, `reports/label_preview/*.jpg` |

#### ② 실행

```bash
python 02_label.py
```

```bash
python 02_label.py --check
```

```bash
python 02_label.py --fix
```

| 옵션 | 의미 |
|---|---|
| (없음) | 복사 + 라벨링 + 점검 |
| `--check` | 점검만 (라벨링 창 안 띄움) |
| `--fix` | 점검하면서 사진 밖으로 나간 좌표를 0~1 로 자르고, 형식이 틀린 줄을 지움 |

#### ③ 라벨링 창 조작

| 입력 | 동작 |
|---|---|
| 마우스 드래그 | 현재 클래스로 박스 그리기 (화면에서 4px 이상일 때만) |
| 오른쪽 클릭 | 커서 아래 박스 삭제 (겹치면 **가장 작은** 박스) |
| `0`~`9` | 현재 클래스 선택 (클래스 수보다 큰 숫자는 무시) |
| `d` / SPACE | 저장 후 다음 (박스 0개여도 **빈 txt** 저장 = 배경 사진) |
| `a` | 이전 사진 |
| `f` | 저장 후 **라벨 없는 다음 사진**으로 점프 |
| `u` / ESC | 마지막 박스 취소 (드래그 중이면 드래그 취소) |
| `c` | 이 사진의 박스 모두 지우기 |
| `q` | 저장 후 종료 |

#### ④ 주요 상수

| 이름 | 값 | 의미 |
|---|---|---|
| `CONFIG`, `RAW`, `IMAGES`, `LABELS`, `REPORTS` | 경로 | 이 폴더 기준 고정 경로 |
| `IMG_EXT` | `.jpg .jpeg .png .bmp` | 사진으로 인정하는 확장자 (단, 복사는 `*.jpg` 만) |
| `WIN` | `"Dice Label Tool"` | 창 이름 |
| `MAX_W, MAX_H, MAX_ZOOM` | `1280, 800, 2.0` | 큰 사진은 축소, 320×240 은 **최대 2배 확대** |
| `PANEL_H` | `110` | 사진 위 안내 패널 높이 (마우스 좌표 계산 때 빼 줌) |
| `TINY_AREA` | `0.0004` | 사진 면적의 0.04% 미만 박스 → WARN |

#### ⑤ 주요 함수·클래스

| 이름 | 하는 일 |
|---|---|
| `_need(modules)` | 패키지가 없으면 **지금 실행한 파이썬 경로**와 가상환경 설치 방법을 보여 주고 종료 |
| `load_classes()` | `config.yaml` 의 `classes` (없으면 `["dice"]`) |
| `list_images()` / `label_of(img)` | 사진 목록 / 사진 → 같은 이름 `.txt` 경로 |
| `read_labels(txt)` | YOLO txt → `[(cls, xc, yc, w, h)]` (5칸 아닌 줄은 무시) |
| `write_labels(txt, boxes)` | 소수 6자리로 저장 |
| `yolo_to_xyxy(b, w, h)` | 0~1 중심좌표 → 픽셀 모서리 좌표 |
| `color_of(c)` | 클래스별 박스 색 (5색 반복) |
| `class LabelTool` | 박스를 **원본 픽셀 좌표** `[cls, x1, y1, x2, y2]` 로 보관하다가 저장할 때만 YOLO 형식으로 변환 |
| `LabelTool.load()` | 사진 읽기 + 화면 배율 `scale` 계산 + 기존 라벨 불러오기 |
| `LabelTool.save(force)` | 바뀐 게 있거나 `force` 면 저장. **2px 미만 박스는 버림** |
| `LabelTool.on_mouse(...)` | 창 좌표 → 원본 좌표 `(x/scale, (y−PANEL_H)/scale)` 변환 후 박스 추가/삭제 |
| `LabelTool.render()` | 박스·상태줄·도움말·클래스 목록 그리기 |
| `LabelTool.goto(i)` / `next_unlabeled()` | 이동 (손상된 사진은 목록에서 제거) |
| `check_file(txt, n_cls)` | 한 파일 검사 → `(정상 박스, 에러, 경고, 수정필요)` |
| `check_labels(names, fix, n_preview=24)` | 전체 통계·경고·리포트·미리보기 24장 생성. ERROR 가 있고 `--fix` 가 아니면 종료 코드 1 |

#### ⑥ 라벨 점검이 잡아내는 것

| 구분 | 조건 | 의미 |
|---|---|---|
| ERROR | 5칸이 아님 / 숫자 아님 | 형식 오류 |
| ERROR | 클래스 ID 가 `0 ≤ c < 클래스 수` 밖 | **config.yaml 클래스를 줄였을 때** 자주 발생 |
| ERROR | w 또는 h ≤ 0 | 크기 없는 박스 |
| ERROR | 박스가 사진 밖으로 1% 넘게 나감 | 좌표 오류 (`--fix` 로 클리핑) |
| WARN | 면적 < 0.04% | 너무 작은 박스 |
| 전체 경고 | 클래스 라벨 0개 | 학습 불가 |
| 전체 경고 | 클래스 라벨 < 50개 | 권장 100~300개 이상 |
| 전체 경고 | 배경 사진 비율 > 30% | 권장 10~20% |

#### ⑦ YOLO 라벨 한 줄

```mermaid
flowchart LR
    L["0  0.512  0.430  0.180  0.240"] --> L0["0 = 클래스 번호<br/>(config.yaml classes 의 순서)"]
    L --> L1["0.512, 0.430 = 박스 중심 x, y<br/>(사진 너비·높이로 나눈 값)"]
    L --> L2["0.180, 0.240 = 박스 너비 w, 높이 h"]
```

> 주사위가 없는 배경 사진은 **빈 .txt** 가 정답입니다. ("여긴 아무것도 없다"를 배우는 사진)
> 반대로 **txt 가 아예 없는 사진은 03 에서 학습에 쓰이지 않습니다** (미라벨로 간주).

---

### 5-7. `03_train_export.py` — 학습·검증·변환·압축 💻

#### ① 6단계 한눈에

```mermaid
flowchart TD
    A["load_config()"] --> B["① split_dataset()<br/>70/20/10 + data.yaml"]
    B --> C["② train()<br/>yolo11n.pt 전이학습"]
    C --> D["③ evaluate(val)<br/>conf 0.001 · iou 0.6"]
    D --> E["④ evaluate(test)<br/>conf 0.5 (실사용 조건)"]
    E --> F["⑤ export()<br/>onnx · ncnn"]
    F --> G["⑥ make_zip()<br/>export/dice_model_*.zip"]
    H["--only-export"] -.->|"①~④ 건너뜀"| F
```

#### ② 실행

```bash
python 03_train_export.py
```

```bash
python 03_train_export.py --epochs 20
```

```bash
python 03_train_export.py --only-export
```

| 옵션 | 의미 |
|---|---|
| `--epochs N` | `config.yaml` 의 `train.epochs` 대신 N 사용 (빠른 시험용) |
| `--only-export` | 이미 있는 `models/best.pt` 를 변환·압축만 |

#### ③ 주요 상수

| 이름 | 경로 | 의미 |
|---|---|---|
| `CONFIG` | `config.yaml` | 설정 |
| `IMAGES`, `LABELS` | `data/labeled/...` | 02 결과 |
| `DATASET` | `data/dataset` | **매번 지우고 새로 만듦** (`shutil.rmtree`) |
| `RUNS` | `runs/` | ultralytics 학습·검증 기록 (`runs/train`, `runs/val_val`, `runs/val_test`) |
| `MODELS` | `models/` | `best.pt`, `best.onnx`, `best_ncnn_model/` |
| `EXPORT_DIR` | `export/` | zip |

#### ④ 주요 함수

| 함수 | 하는 일 | 핵심 코드 |
|---|---|---|
| `load_config()` | `config.yaml` 읽고 없는 섹션은 `{}` 로 채움 | `cfg.setdefault("classes", ["dice"])` |
| `pick_device(dev)` | `auto` → CUDA 있으면 `0`, 없으면 `cpu`. **Mac `mps` 는 자동 선택 안 함** (학습 중 강제 종료되는 조합이 있어서) | `torch.cuda.is_available()` |
| `split_dataset(cfg)` | 라벨 txt 가 있는 사진만 모아 `seed` 로 섞고 val → test → train 순서로 자름. `data.yaml` 생성 | `n_val = max(1, round(n*val))` |
| `train(cfg, data_yaml, epochs)` | `YOLO(model).train(...)` 후 `runs/train/weights/best.pt` → `models/best.pt` 복사 | `**tc.get("extra")` 로 증강값 전달 |
| `evaluate(cfg, data_yaml, split, title, conf, imgsz, iou)` | `val()` 로 mAP50, mAP50-95, P, R 측정 → 기준과 비교해 ✅/❌ | `m.box.map50`, `m.box.map`, `m.box.mp`, `m.box.mr` |
| `export(cfg)` | 형식마다 `YOLO(best.pt).export(format=...)`. ncnn 이 실패해도 onnx 는 유지 | `device="cpu"` |
| `make_zip(cfg)` | `best.pt`, `best.onnx`, (성공한) `best_ncnn_model/`, `model_info.txt` 를 zip | 파일명 `dice_model_YYYYMMDD-HHMM.zip` |

#### ⑤ 분할 규칙 (숫자로)

라벨 완료 사진이 100장이면:

```mermaid
flowchart LR
    N["라벨 완료 n = 100장"] --> V["n_val = max(1, round(100 × 0.2))<br/>= 20"]
    N --> T["n_test = max(1, round(100 × 0.1))<br/>= 10"]
    V & T --> TR["train = 100 − 20 − 10<br/>= 70"]
    TR --> RES["val 20 · test 10 · train 70"]
```

- 라벨 완료 사진이 **10장 미만이면 중단**합니다.
- `seed` 가 같으면 **항상 같은 분할** → 실험끼리 공정하게 비교 가능.

#### ⑥ 만들어지는 `data/dataset/data.yaml`

```yaml
path: /절대경로/05_yolo11_pipeline/raspbot/data/dataset
train: train/images
val: val/images
nc: 1
names:
  0: dice
test: test/images
```

> `nc` 와 `names` 는 **`config.yaml` 의 `classes` 에서 자동 생성**됩니다. 직접 고치지 마세요 (다음 실행 때 덮어씀).

#### ⑦ 검증(③)과 테스트(④)가 다른 이유

| | ③ 검증 val | ④ 테스트 test |
|---|---|---|
| `conf` | **0.001** (거의 전부) | **0.5** (04 주행과 같은 조건) |
| 목적 | P-R 곡선 전체로 **mAP 계산** (표준 방식) | "실제로 쓰면 몇 % 맞추나" 확인 |
| 결과 폴더 | `runs/val_val/` | `runs/val_test/` |

---

### 5-8. `04_drive_onnx.py` — 자율주행 + ONNX 검출 완결판 🚗

#### ① 역할

- `03_self_driving/2_autoplot___rgb_filter.py` (자율주행) + `settings_panel.py` + **onnxruntime 검출기**를 **한 파일**에 합친 버전.
- torch / ultralytics 없이 **onnxruntime 만으로** YOLO11 을 돌립니다.
- 추가 부분은 코드에서 **`[05]`**, 주행 버그 수정은 **`[FIX-번호]`** 로 검색하면 찾을 수 있습니다.

#### ② 실행 옵션

| 옵션 | 기본값 | 의미 |
|---|---|---|
| `--model` | `models/best.onnx` | 모델 경로 (`.onnx` 아니면 종료) |
| `--conf` | `0.5` | 검출 기준 점수 (낮을수록 많이 잡고 오검출도 늘어남) |
| `--every` | `3` | N 프레임마다 YOLO 실행 (사이 프레임은 직전 결과 재사용) |
| `--no-stop` | 꺼짐 | 박스만 표시, 정지·소리 없음 |
| `--beep` | `0.5` | 발견 시 부저 길이(초) — 현재 패턴은 `_beep_pattern()` 이 사용 |
| `--resume-delay` | `3.0` | 사라진 뒤 출발 대기(초) — 현재 정지 로직은 `DICE_STOP_SEC` 기준 |

#### ③ 파일 구조 (위에서 아래로)

```mermaid
flowchart TD
    A["[05] 0단계<br/>ensure_packages() → OnnxDetector · draw 함수 · SettingsPanel"] --> B["argparse → DETECTOR 생성<br/>시험 추론 1회 (입출력 모양 확인)"]
    B --> C["1~2단계: import · 사용자 설정 상수"]
    C --> D["3단계: 하드웨어 초기화<br/>initialize_raspbot / initialize_camera"]
    D --> E["설정창 SETTINGS_ITEMS · 대시보드 창"]
    E --> F["4~7단계: 영상 처리 · 대시보드 · 차량/서보 제어 · 방향 결정 함수"]
    F --> G["[05] 주사위 상태 변수"]
    G --> H["8단계: 메인 루프"]
    H --> I["9단계: cleanup_and_exit"]
```

#### ④ 검출 관련 주요 클래스·함수 ([05])

| 이름 | 하는 일 |
|---|---|
| `ensure_packages()` | `cv2 / numpy / onnxruntime` 이 없으면 pip 자동 설치 (실패 시 `--break-system-packages` 재시도) |
| `class OnnxDetector` | `InferenceSession(CPUExecutionProvider)` 생성. 입력 크기 `size` 를 모델에서 읽고, **클래스 이름을 모델 메타데이터 `names` 에서** 읽음 (없으면 `{0: "dice"}`) |
| `OnnxDetector.predict(frame, conf, iou)` | ①레터박스 ②blob ③실행 ④점수 필터·좌표 복원 ⑤NMS → `[(이름, 점수, [x1,y1,x2,y2])]` |
| `OnnxDetector.last_max` / `last_best` | conf 미만이어도 **가장 높은 점수와 그 후보** (진단용) |
| `OnnxDetector.nms(boxes, scores, iou)` | 점수 높은 박스를 남기고 IoU > iou 인 박스 제거 반복 |
| `diagnose_frame(frame, max_score, conf)` | 라플라시안 분산(<60 흐림), 평균 밝기(<50 어두움, >200 밝음), 점수 부족(NEAR MISS / NO DICE) 원인 추정 |
| `draw_yolo_status(img, text, level)` | 화면 아래 상태 바 (ok 초록 / warn 주황 / error 빨강) |
| `draw_dice(img, dets, ms)` | 빨간 두꺼운 박스 + `dice 89%` + 오른쪽 위 `FOUND: DICE x1 35ms` |

#### ⑤ 검출 관련 상태 변수 ([05])

| 변수 | 초기값 | 의미 |
|---|---|---|
| `dice_dets`, `dice_ms` | `[]`, `0.0` | 마지막 검출 결과와 추론 시간 (사이 프레임 재사용) |
| `DICE_CONFIRM` | `2` | **연속 2번** 검출돼야 진짜로 인정 (한 프레임 오검출로 서지 않게) |
| `DICE_MIN_AREA` | `150` | 이보다 작은 박스(px²)는 무시 (멀리 있는 잡음) |
| `dice_hits` | `0` | 연속 검출 횟수 |
| `DICE_STOP_SEC` | `2.0` | 발견 시 정지 시간 |
| `DICE_COOLDOWN` | `3.0` | 다시 출발한 뒤 같은 물체를 무시하는 시간 |
| `dice_stop`, `dice_last_seen` | `False`, `0.0` | 정지 중인지 / 정지 시작 시각 |
| `yolo_errors` | `0` | 연속 추론 에러 수 (에러가 나도 주행은 계속) |
| `diag_at` | `0.0` | 진단 출력 시각 (2초마다) |
| `beep_schedule`, `beep_off_at` | `[]`, `0.0` | 논블로킹 부저 예약 |

#### ⑥ 메인 루프 한 바퀴

```mermaid
flowchart TD
    A["트랙바 읽기 → 카메라 설정 (바뀔 때만)"] --> B["cap.read()<br/>실패 30번이면 종료 [FIX-9]"]
    B --> C["_update_beep() [FIX-5]"]
    C --> D{"frame_count % every == 0 ?"}
    D -- 예 --> E["DETECTOR.predict(frame, conf)"]
    E --> F["필터: 이름 == 'dice'<br/>AND 면적 ≥ 150"]
    F --> G["dice_hits 갱신"]
    G --> H{"hits ≥ 2 AND not --no-stop<br/>AND 쿨다운 지남?"}
    H -- 예 --> I["car_stop · LED 빨강 · 삐익삐익<br/>dice_stop = True"]
    D -- 아니오 --> J
    H -- 아니오 --> J
    I --> J{"정지 2초 지남?"}
    J -- 예 --> K["dice_stop = False (GO)"]
    J --> L["서보 · process_frame · 히스토그램"]
    K --> L
    L --> M["decide_direction()"]
    M --> N{"not paused AND not dice_stop"}
    N -- 예 --> O["control_car(direction)"]
    N --> P["draw_dice → 대시보드 → 키 입력"]
    O --> P
```

> ⚠️ **중요 — 멀티 클래스 때 꼭 볼 곳:** 필터 코드가 `d[0].lower() == "dice"` 입니다.
> 클래스 이름이 `dice` 가 아닌 모델(예: `car`, `red`, `green`)을 넣으면 **박스는 그려지지 않고 정지도 하지 않습니다.**
> 자세한 수정 방향은 [8-6](#8-6-04-주행-코드에서-클래스별로-다르게-반응하기) 을 보세요.

#### ⑦ 자율주행 쪽 주요 상수 (원본과 같음)

| 상수 | 값 | 의미 |
|---|---|---|
| `DEFAULT_SPEED_UP / DOWN` | `15 / 8` | 직진(빠름) / 회전 안쪽 바퀴(느림) 속도 |
| `DEFAULT_DETECT_VALUE` | `120` | 선으로 볼 밝기 기준 |
| `DEFAULT_BRIGHTNESS / CONTRAST` | `32 / 0` | 카메라 기본값 (01 수집과 같음) |
| `DEFAULT_R/G/B_WEIGHT` | `30 / 40 / 60` | 빛 반사를 줄이는 흑백 변환 가중치 |
| `DEFAULT_DIRECTION_THRESHOLD` | `35000` | 좌우 차이가 이보다 크면 회전 |
| `DEFAULT_UP_THRESHOLD` | `220000` | 좌우 평균이 이보다 크면 "정면 벽" |
| `CENTER_CLEAR_THRESHOLD` | `0.2` | 중앙 선 비율 20% 미만 = 뚫림 → 직진 |
| `DEFAULT_SERVO_1 / 2` | `95 / 0` | 카메라 Pan / Tilt |
| `TURN_HOLD_FRAMES` | `4` | 회전 시작 후 최소 유지 프레임 [FIX-3] |
| `WALL_HOLD_SEC` | `0.8` | 정면 벽 회피 방향 고정 시간 [FIX-2/4] |
| `mouse_use` | `False` | 모터 ON/OFF (SPACE 로 토글, 처음엔 정지) |

#### ⑧ 자율주행 쪽 주요 함수

| 함수 | 하는 일 |
|---|---|
| `initialize_raspbot()` / `initialize_camera()` | 로봇·카메라 연결 (카메라 버퍼 1 [FIX-8]) |
| `setup_initial_hardware_state(bot)` | 서보 초기 각도, LED·부저 시작 효과 |
| `calculate_roi_points` / `apply_perspective_transform` | 바닥 ROI 사다리꼴 → 위에서 본 시점(Bird's eye)으로 변환 |
| `weighted_gray(image, r, g, b)` | RGB 가중 흑백 변환 (반사 억제) |
| `detect_road_lines(...)` | 밝기 기준으로 선 마스크 |
| `process_frame(...)` | 위 단계를 묶어 처리된 마스크와 단계별 화면 `views` 반환 |
| `analyze_histogram(histogram, rows)` | 열 합계를 좌·중·우 3등분하고 비율(0~1) 계산 [FIX-1] |
| `decide_direction(...)` | 규칙 1 좌우 차 → 2 중앙 뚫림 → 3 정면 벽 → 4 더 비어 있는 쪽, + 회전 유지 |
| `control_car(direction, up, down)` | `UP / LEFT / RIGHT` → 바퀴 속도 + LED |
| `car_run / car_stop / car_left / car_right` | `set_motor_speeds` 로 4바퀴 제어 |
| `set_led_effect(mode)` | **바뀔 때만** LED I2C 전송 [FIX-6] |
| `_beep_pattern()` / `_update_beep()` | 시각 예약 방식 부저 (루프를 멈추지 않음) [FIX-5] |
| `handle_keyboard_input()` | SPACE·P·S·L·B·H·ESC 처리 |
| `build_dashboard(...)` | 2×2 패널 + 히스토그램 + 상태바를 한 창으로 |
| `cleanup_and_exit(bot, cap)` | 모터 정지, LED·부저 끄기, 카메라 해제 |

#### ⑨ 한 프레임 추론 순서 (`OnnxDetector.predict`)

```mermaid
sequenceDiagram
    participant CAM as 카메라
    participant PRE as ① 레터박스 ② blob
    participant ORT as ③ onnxruntime
    participant POST as ④ 점수 필터 ⑤ NMS
    participant DRV as 주행 판단
    CAM->>PRE: BGR 320×240
    PRE->>PRE: 비율 유지 리사이즈 + 회색(114) 여백 → 320×320
    PRE->>PRE: BGR→RGB, HWC→CHW, ÷255
    PRE->>ORT: 1×3×320×320 float32
    ORT->>POST: (1, 4+nc, 2100) → 전치 → (2100, 4+nc)
    POST->>POST: 클래스별 점수 중 최댓값 · argmax
    POST->>POST: 점수 ≥ conf 만 남김
    POST->>POST: 여백·배율 되돌려 원본 좌표
    POST->>POST: IoU > 0.5 중복 제거
    POST->>DRV: [("dice", 0.87, [x1,y1,x2,y2]), ...]
```

---

### 5-9. 그 밖의 파일·폴더

| 경로 | 설명 |
|---|---|
| `yolo11n.pt` | COCO(80 클래스)로 미리 학습된 YOLO11 nano. 03 이 **여기서 출발해 우리 클래스로 다시 학습**(전이학습) |
| `models/best.pt` | 03 이 만든 PyTorch 가중치 (PC 에서 재학습·검증용) |
| `models/best.onnx` | 04 가 쓰는 범용 형식. 안에 `names`, `imgsz` 메타데이터 포함 |
| `models/best_ncnn_model/` | 라즈베리파이 CPU 에서 가장 빠른 형식 (`model.ncnn.param` + `.bin`) — 쓰려면 `ultralytics` 또는 `ncnn` 필요 |
| `runs/train/results.png` | epoch 별 손실·mAP 그래프 ([9-6](#9-6-학습-그래프-읽는-법) 참고) |
| `runs/train/confusion_matrix*.png` | 어떤 클래스를 무엇으로 헷갈렸는지 |
| `runs/train/BoxPR_curve.png` 등 | P-R, F1, P, R 곡선 |
| `runs/train/labels.jpg` | 라벨 분포 (클래스별 개수, 박스 위치·크기 분포) |
| `runs/train/args.yaml` | 실제 학습에 쓰인 **모든** 하이퍼파라미터 (lr0, hsv_h … 기본값 포함) |
| `reports/label_check.md` | 02 점검 리포트 |
| `export/*.zip` | 라즈봇으로 옮길 묶음 + `model_info.txt` |
| `.gitignore` | `models/dice_model_*/`, `__pycache__/` 제외 |

---

# Part C. ⚙️ config.yaml

## 6. config.yaml 변수 완전 해설

### 6-1. 누가 어떤 섹션을 읽나

```mermaid
flowchart LR
    CFG["config.yaml"] --> CL["classes"]
    CFG --> SP["split"]
    CFG --> TR["train (+extra)"]
    CFG --> VA["validate"]
    CFG --> TE["test"]
    CFG --> EX["export"]
    CFG --> PN["project_name · predict"]
    CL --> L02["02_label.py<br/>클래스 키 0~9 · classes.txt · 점검"]
    CL --> T03["03_train_export.py"]
    SP --> T03
    TR --> T03
    VA --> T03
    TE --> T03
    EX --> T03
    PN -. "현재 코드에서 읽지 않음<br/>(기록·호환용)" .-> X["—"]
    T03 --> ONNX["best.onnx 메타데이터 names"]
    ONNX --> D04["04_drive_onnx.py<br/>(config.yaml 은 직접 안 읽음)"]
```

> 💡 **04 는 config.yaml 을 읽지 않습니다.** 클래스 이름은 `best.onnx` 안에 저장된 `names` 로 알게 됩니다.
> 그래서 config.yaml 을 바꿨다면 **반드시 03 을 다시 돌려 새 best.onnx 를 만들어 복사**해야 04 에 반영됩니다.

### 6-2. 원본 파일 전체 (단일 클래스 dice 시절)

```yaml
project_name: raspbot_dice

classes:
  - dice    # 0: 정육면체 그림이 있는 주사위
  # -  red
  # -  green

split:
  train: 0.7
  val: 0.2
  test: 0.1
  seed: 42
  group_by_prefix: false

train:
  model: yolo11n.pt
  epochs: 50
  imgsz: 320
  batch: 16
  device: auto
  workers: 4
  patience: 15
  seed: 42
  extra:
    fliplr: 0.5
    mosaic: 1.0
    close_mosaic: 5

validate:
  imgsz: 320
  conf: 0.001
  iou: 0.6
  thresholds: {map50: 0.70, map50_95: 0.40, precision: 0.70, recall: 0.70, per_class_map50_min: 0.60}

test: {split: test, imgsz: 320, conf: 0.5, match_iou: 0.5, max_failure_images: 20}
predict: {imgsz: 320, conf: 0.5}
export: {formats: [onnx, ncnn], imgsz: 320, half: false}
```

### 6-3. 최상위 · `classes`

| 키 | 기본값 | 읽는 곳 | 의미 · 바꾸면 생기는 일 |
|---|---|---|---|
| `project_name` | `raspbot_dice` | (없음) | 사람이 보는 이름표. 코드 동작에 영향 없음 |
| `classes` | `[dice]` | 02, 03 | **클래스 이름 목록. 순서 = 번호.** 라벨 txt 의 첫 숫자가 이 순서를 가리킴 |

`classes` 규칙 (가장 중요):

```mermaid
flowchart TD
    A["classes 를 바꾸고 싶다"] --> B{"무엇을?"}
    B -- "맨 뒤에 추가" --> OK["✅ 안전<br/>기존 라벨 그대로 유효"]
    B -- "중간에 끼우기 / 순서 바꾸기" --> BAD["❌ 기존 라벨 번호가<br/>다른 물체를 가리킴"]
    B -- "삭제" --> BAD2["❌ 그 번호 라벨이<br/>'클래스 ID 범위 밖' ERROR"]
    B -- "이름만 고치기 (철자)" --> OK2["✅ 번호가 같으면 안전<br/>단, 04 코드의 'dice' 비교 확인"]
    BAD --> FIX["라벨 txt 번호를 스크립트로 일괄 변환하거나 재라벨링"]
    BAD2 --> FIX
```

- 이름은 **영문 소문자·숫자·밑줄** 권장 (화면 표시 `cv2.putText` 가 한글을 못 그림).
- 02 의 숫자키는 `0~9` 뿐이므로 **한 번에 라벨링 가능한 클래스는 10개까지**.

### 6-4. `split` — 데이터 나누기 (03 ①)

| 키 | 기본값 | 읽는 곳 | 의미 | 권장 |
|---|---|---|---|---|
| `train` | `0.7` | (참고값) | 학습 비율. 실제로는 **val·test 를 떼고 남은 전부** | 0.7 |
| `val` | `0.2` | 03 | 검증 비율 → `best.pt` 선택과 합격 판정 | 0.15~0.2 |
| `test` | `0.1` | 03 | 최종 시험 비율. `0` 이면 테스트 생략 | 0.1 (사진 < 100장이면 0 도 가능) |
| `seed` | `42` | 03 | 섞는 순서 고정 → 실험 재현 | 바꾸지 말 것 (비교 실험 시) |
| `group_by_prefix` | `false` | (미구현) | 같은 접두어 사진을 같은 쪽에 묶는 옵션 자리 | 현재 효과 없음 |

> ⚠️ 연속 촬영 사진(1초에 여러 장)은 거의 같은 사진입니다. 그런 사진이 train 과 val 에 갈라지면 **val 점수가 실제보다 높게** 나옵니다 (정보 누설).
> 대처: 같은 장면을 너무 많이 찍지 말고, 위치·각도를 바꿔 가며 찍으세요.

### 6-5. `train` — 학습 (03 ②)

| 키 | 기본값 | ultralytics 인자 | 의미 | 조정 가이드 |
|---|---|---|---|---|
| `model` | `yolo11n.pt` | `YOLO(model)` | 출발 가중치. 이 폴더에 있으면 그 파일 사용 | Pi 실시간 → `n` 고정. 정확도 우선 → `yolo11s.pt` (약 3배 느림) |
| `epochs` | `50` | `epochs` | 전체 데이터를 몇 바퀴 볼지 | 단일 50~100, 멀티 100~200 |
| `imgsz` | `320` | `imgsz` | 학습 입력 크기 (정사각형 레터박스) | **04 · export 와 반드시 같게.** 작은 물체가 많으면 416/480 (속도 ↓) |
| `batch` | `16` | `batch` | 한 번에 보는 사진 수 | 메모리 부족 → 8, GPU 여유 → 32 |
| `device` | `auto` | `device` | `auto`→CUDA 0 또는 cpu. `mps`·`0`·`cpu` 직접 지정 가능 | Mac 에서 mps 가 죽으면 `cpu` |
| `workers` | `4` | `workers` | 사진 읽는 프로세스 수 | Windows 에서 멈추면 `0` |
| `patience` | `15` | `patience` | val 개선이 없는 epoch 이 이만큼 이어지면 조기 종료 | epochs 늘릴 때 20~30 |
| `seed` | `42` | `seed` | 가중치 초기화·증강 난수 고정 | 비교 실험 시 고정 |
| `extra` | dict | `**extra` | **ultralytics train 인자를 그대로 전달** (아래 표) | 증강·학습률 조정은 여기 |

`extra` 에 넣을 수 있는 주요 인자 (지정하지 않으면 ultralytics 기본값 — `runs/train/args.yaml` 에서 확인):

| 인자 | ultralytics 기본 | 이 폴더 값 | 의미 | 언제 바꾸나 |
|---|---|---|---|---|
| `fliplr` | 0.5 | 0.5 | 좌우 반전 확률 | **좌/우 화살표 표지판이 있으면 0.0** |
| `flipud` | 0.0 | — | 상하 반전 | 위에서 본 물체만 (주행에선 0) |
| `mosaic` | 1.0 | 1.0 | 4장을 이어 붙이는 증강 | 사진이 적을수록 효과 큼 |
| `close_mosaic` | 10 | 5 | 마지막 N epoch 은 mosaic 끔 | epochs 의 10% 정도 |
| `mixup` | 0.0 | — | 두 사진 겹치기 | 멀티 클래스·과적합 시 0.1 |
| `hsv_h` | 0.015 | — | 색상 흔들기 | 색으로 구분하는 클래스(빨강/초록)는 **0.0~0.005** |
| `hsv_s` | 0.7 | — | 채도 흔들기 | 흑백 카메라(Saturation 0)면 효과 적음 |
| `hsv_v` | 0.4 | — | 밝기 흔들기 | 조명 변화가 크면 0.5~0.6 |
| `degrees` | 0.0 | — | 회전 | 주사위처럼 돌려도 같은 물체 → 10~15 |
| `translate` | 0.1 | — | 이동 | 기본 유지 |
| `scale` | 0.5 | — | 확대/축소 | 거리 변화가 크면 0.5~0.7 |
| `lr0` / `lrf` | 0.01 / 0.01 | — | 시작 학습률 / 최종 비율 | 보통 건드리지 않음 |
| `cos_lr` | False | — | 코사인 학습률 감소 | 긴 학습에서 True |
| `optimizer` | auto | — | SGD/AdamW 자동 선택 | 기본 유지 |
| `box` / `cls` / `dfl` | 7.5 / 0.5 / 1.5 | — | 손실 가중치 | 클래스 혼동 많으면 `cls` 0.7~1.0 |
| `cache` | False | — | 사진을 메모리에 올림 | 사진 수천 장 이하면 `ram` 으로 빨라짐 |

### 6-6. `validate` — 검증 (03 ③)

| 키 | 기본값 | 의미 |
|---|---|---|
| `imgsz` | `320` | 검증 입력 크기 (train 과 같게) |
| `conf` | `0.001` | 거의 모든 예측을 포함해 **P-R 곡선 전체**로 mAP 계산 (표준). 올리면 mAP 가 왜곡됨 |
| `iou` | `0.6` | 검증 때 NMS IoU |
| `thresholds.map50` | `0.70` | IoU 0.5 기준 평균 정밀도 합격선 |
| `thresholds.map50_95` | `0.40` | IoU 0.5~0.95 평균 (박스 정확도) 합격선 |
| `thresholds.precision` | `0.70` | 잡은 것 중 진짜 비율 |
| `thresholds.recall` | `0.70` | 진짜 중 잡은 비율 |
| `thresholds.per_class_map50_min` | `0.60` | 클래스별 최소 mAP50 — **현재 03 은 이 값을 검사하지 않음** (멀티 클래스에서는 `runs/val_val` 출력으로 직접 확인) |

> 미달이어도 03 은 **경고만 하고 변환까지 진행**합니다. 합격 여부를 보고 다시 수집할지 사람이 결정합니다.

### 6-7. `test` · `predict` · `export`

| 섹션.키 | 기본값 | 읽는 곳 | 의미 |
|---|---|---|---|
| `test.split` | `test` | (참고) | 03 은 `test` 분할을 고정 사용 |
| `test.imgsz` | `320` | 03 ④ | 테스트 입력 크기 |
| `test.conf` | `0.5` | 03 ④ | **04 `--conf` 와 같게** → 주행 때 성능 예측 |
| `test.match_iou` | `0.5` | (미사용) | 정답 매칭 IoU 자리 |
| `test.max_failure_images` | `20` | (미사용) | 실패 사진 저장 개수 자리 |
| `predict.*` | `320 / 0.5` | (미사용) | 단독 추론 스크립트용 자리 |
| `export.formats` | `[onnx, ncnn]` | 03 ⑤ | 만들 형식. ncnn 변환이 PC 에서 계속 실패하면 `[onnx]` |
| `export.imgsz` | `320` | 03 ⑤ | **ONNX 입력 크기가 여기서 고정** → 04 는 이 크기를 모델에서 읽음 |
| `export.half` | `false` | 03 ⑤ | FP16. Pi CPU 는 이득이 없으니 `false` |

### 6-8. 크기(imgsz) 일관성 규칙

```mermaid
flowchart LR
    CAM["카메라 320×240"] --> T["train.imgsz"]
    T --- V["validate.imgsz"]
    V --- TE["test.imgsz"]
    TE --- E["export.imgsz"]
    E --> O["best.onnx 입력 320×320"]
    O --> P["04 OnnxDetector.size"]
    style T fill:#ffe9a8
    style E fill:#ffe9a8
```

> 네 곳(train · validate · test · export)을 **항상 같은 값**으로. 다르면 학습과 추론의 물체 크기 감각이 어긋납니다.

---

# Part D. 🎲 단일 클래스 모델

## 7. 단일 클래스 모델 만들기 (dice)

### 7-1. 단계도

```mermaid
flowchart TD
    S0["STEP 0 · 목표 정하기<br/>무엇을 · 어느 거리에서 · 어떤 조명에서"] --> S1["STEP 1 · config.yaml<br/>classes: [dice]"]
    S1 --> S2["STEP 2 · 01 수집 🚗<br/>주사위 80~150장 + 배경 15~25장"]
    S2 --> S3["STEP 3 · 02 라벨링 💻<br/>박스 1종류 · 배경은 빈 txt"]
    S3 --> S4["STEP 4 · 02 --check<br/>ERROR 0 · 미라벨 0"]
    S4 --> S5["STEP 5 · 03 학습 💻"]
    S5 --> S6{"STEP 6 · 판정<br/>mAP50 ≥ 0.70<br/>P·R ≥ 0.70"}
    S6 -- 미달 --> S2
    S6 -- 통과 --> S7["STEP 7 · best.onnx → 라즈봇"]
    S7 --> S8["STEP 8 · 04 주행 테스트 🚗"]
    S8 --> S9{"현장 OK?"}
    S9 -- 아니오 --> S2
    S9 -- 예 --> DONE["완료"]
```

### 7-2. 단계별로 할 일

| STEP | 할 일 | 명령 | 완료 기준 |
|---|---|---|---|
| 0 | 인식 대상·거리(20~80cm)·조명 결정 | — | 한 문장으로 설명 가능 |
| 1 | `config.yaml` 단일 레시피 적용 (7-3) | — | `classes` 가 `[dice]` 하나 |
| 2 | 주사위 사진 수집 | `python3 01_collect_drive.py` | 주사위 80장↑, 배경 15장↑ |
| 3 | 박스 그리기 | `python 02_label.py` | 모든 사진에 txt |
| 4 | 라벨 점검 | `python 02_label.py --check` | ERROR 0, 미리보기 24장 눈으로 확인 |
| 5 | 학습·변환 | `python 03_train_export.py` | `models/best.onnx` 생성 |
| 6 | 점수 확인 | 03 출력 ✅/❌ | 모두 ✅ |
| 7 | 복사 | `scp models/best.onnx pi@...:.../models/` | 라즈봇에 파일 |
| 8 | 주행 | `python3 04_drive_onnx.py` | 주사위 앞에서 정지·삐익 |

### 7-3. config.yaml 레시피 — 단일 클래스

```yaml
project_name: raspbot_dice

classes:
  - dice                    # 0 — 클래스 1개

split: {train: 0.7, val: 0.2, test: 0.1, seed: 42, group_by_prefix: false}

train:
  model: yolo11n.pt
  epochs: 80                # 사진 100장 내외 → 50~100
  imgsz: 320
  batch: 16
  device: auto
  workers: 4
  patience: 20
  seed: 42
  extra:
    fliplr: 0.5             # 주사위는 좌우 반전해도 주사위
    degrees: 10             # 기울어진 주사위도 주사위
    mosaic: 1.0
    close_mosaic: 8
    hsv_v: 0.5              # 조명 변화 대비

validate:
  imgsz: 320
  conf: 0.001
  iou: 0.6
  thresholds: {map50: 0.80, map50_95: 0.50, precision: 0.80, recall: 0.75, per_class_map50_min: 0.70}

test: {split: test, imgsz: 320, conf: 0.5, match_iou: 0.5, max_failure_images: 20}
predict: {imgsz: 320, conf: 0.5}
export: {formats: [onnx, ncnn], imgsz: 320, half: false}
```

> 단일 클래스는 "있다/없다"만 배우므로 기준을 **0.80 정도로 높게** 잡아도 대부분 통과합니다.
> 못 넘으면 하이퍼파라미터가 아니라 **사진·라벨 문제**일 가능성이 큽니다 (Part F).

### 7-4. 수집 계획표 (100장 기준)

| 구분 | 장수 | 찍는 방법 |
|---|---|---|
| 가까이 (화면의 1/3 이상) | 20 | 정면·45°·위에서 |
| 중간 거리 (화면의 1/8~1/3) | 35 | 바닥 위치를 좌·중·우로 바꿔 가며 |
| 멀리 (작게, 단 면적 150px² 이상) | 15 | 04 는 150px² 미만을 무시하므로 너무 멀면 의미 없음 |
| 일부 가림 / 화면 가장자리 | 10 | 박스는 **보이는 부분만** |
| 배경 (주사위 없음) | 20 | 트랙·벽·손·비슷한 흰 물체 |

### 7-5. 단일 클래스 알고리즘 — 정지 판단 (04)

```mermaid
flowchart TD
    A(["SINGLE_CLASS_STOP(frame)"]) --> B{"frame_count mod every = 0 ?"}
    B -- 아니오 --> REUSE["직전 결과 재사용"] --> K
    B -- 예 --> C["dets = DETECTOR.predict(frame, conf)"]
    C --> D["필터: name = dice<br/>AND 면적 ≥ 150"]
    D --> E{"dets 있음?"}
    E -- 예 --> H1["hits = min(hits + 1, 2)"]
    E -- 아니오 --> H0["hits = 0"]
    H1 & H0 --> F{"hits ≥ 2<br/>AND not no_stop<br/>AND not stopping<br/>AND now − last_seen > STOP_SEC + COOLDOWN"}
    F -- 예 --> S["stopping = True · last_seen = now<br/>car_stop · LED 빨강 · 삐익삐익"]
    F -- 아니오 --> K
    S --> K{"stopping AND<br/>now − last_seen ≥ STOP_SEC ?"}
    K -- 예 --> G["stopping = False → 다시 주행"]
    K -- 아니오 --> END(["다음 프레임"])
    G --> END
```

```mermaid
stateDiagram-v2
    [*] --> 주행
    주행 --> 확인중: dice 1회 검출
    확인중 --> 주행: 다음 검출 실패
    확인중 --> 정지: 연속 2회
    정지 --> 쿨다운: 2초 경과 → GO
    쿨다운 --> 주행: 3초 경과
    note right of 쿨다운: 같은 주사위로 또 서지 않게 무시
```

---

# Part E. 🚦 멀티 클래스 모델

## 8. 멀티 클래스 모델 만들기

### 8-1. 단일과 무엇이 다른가

| 항목 | 단일 클래스 | 멀티 클래스 |
|---|---|---|
| `classes` | 1개 | 2~10개 (02 숫자키 한계) |
| 모델 출력 | `1×5×2100` | `1×(4+nc)×2100` (예: 5클래스 → `1×9×2100`) |
| 수집량 | 100장 내외 | **클래스당 박스 100~200개 이상** |
| 라벨링 | 한 종류 | 숫자키로 클래스 바꿔 가며, **한 사진의 모든 대상**에 박스 |
| 어려움 | 배경과 구분 | 배경 + **클래스끼리 구분** (혼동 행렬 확인) |
| 증강 주의 | 거의 없음 | 좌우 의미·색 의미가 있으면 `fliplr`·`hsv_h` 끔 |
| 04 수정 | 필요 없음 | `"dice"` 필터를 클래스별 행동으로 바꿔야 함 |

### 8-2. 단계도

```mermaid
flowchart TD
    M0["STEP 0 · 클래스 설계<br/>이름 · 번호 · 구분 기준표"] --> M1["STEP 1 · config.yaml<br/>classes 목록 (순서 고정)"]
    M1 --> M2["STEP 2 · 01 수집 🚗<br/>클래스별 + 섞인 장면 + 배경"]
    M2 --> M3["STEP 3 · 02 라벨링 💻<br/>숫자키로 클래스 전환"]
    M3 --> M4["STEP 4 · 02 --check<br/>클래스별 박스 수 균형"]
    M4 --> M5["STEP 5 · 03 학습 💻"]
    M5 --> M6{"STEP 6 · 전체 + 클래스별<br/>mAP50 확인"}
    M6 -- "특정 클래스만 낮음" --> M7["그 클래스 사진 보강<br/>헷갈리는 쌍 비교 사진"]
    M7 --> M3
    M6 -- 통과 --> M8["STEP 7 · 04 행동 규칙 설계<br/>클래스 → 정지/감속/무시"]
    M8 --> M9["STEP 8 · 라즈봇 주행 테스트"]
```

### 8-3. STEP 0 — 클래스 설계표 (먼저 종이에)

| 번호 | 이름 | 무엇 | 헷갈리기 쉬운 상대 | 04 행동 (예) |
|---|---|---|---|---|
| 0 | `car` | 장난감 자동차 | — | 정지 |
| 1 | `green` | 초록 신호 | `red` (흑백이면 위치로만 구분!) | 주행 |
| 2 | `oo` | O 표지판 | `xx` | 주행 |
| 3 | `red` | 빨강 신호 | `green` | 정지 |
| 4 | `xx` | X 표지판 | `oo` | 정지 |

> 🎨 **색으로 구분하는 클래스가 있다면** 카메라 `Saturation` 을 0 이 아닌 값(예: 50)으로 바꾸고,
> **01 수집과 04 주행 모두 같은 값**으로 맞추세요. 흑백 사진으로는 빨강/초록 신호를 구분하기 어렵습니다.

### 8-4. config.yaml 레시피 — 멀티 클래스

```yaml
project_name: raspbot_multi

classes:                    # ⚠ 순서 = 번호. 추가는 맨 뒤에만
  - car                     # 0
  - green                   # 1
  - oo                      # 2
  - red                     # 3
  - xx                      # 4

split: {train: 0.7, val: 0.2, test: 0.1, seed: 42, group_by_prefix: false}

train:
  model: yolo11n.pt
  epochs: 150               # 클래스가 많을수록 오래
  imgsz: 320
  batch: 16
  device: auto
  workers: 4
  patience: 30
  seed: 42
  extra:
    fliplr: 0.0             # 좌/우 의미가 있는 표지판이 있으면 0 (oo/xx 만이면 0.5 도 가능)
    hsv_h: 0.0              # 빨강/초록 색 의미 보존
    hsv_s: 0.3
    hsv_v: 0.4
    degrees: 5
    scale: 0.5
    mosaic: 1.0
    mixup: 0.1              # 클래스 간 구분 강화
    close_mosaic: 15
    cls: 0.7                # 클래스 혼동이 많을 때 분류 손실 비중 ↑

validate:
  imgsz: 320
  conf: 0.001
  iou: 0.6
  thresholds: {map50: 0.70, map50_95: 0.40, precision: 0.70, recall: 0.65, per_class_map50_min: 0.60}

test: {split: test, imgsz: 320, conf: 0.5, match_iou: 0.5, max_failure_images: 20}
predict: {imgsz: 320, conf: 0.5}
export: {formats: [onnx, ncnn], imgsz: 320, half: false}
```

> 📌 현재 `config.yaml` 은 **이 5클래스 레시피가 적용된 상태**입니다 (`data/labeled/classes.txt` 와 순서 일치).
> 단일 클래스(dice)로 돌아가려면 7-3 레시피로 바꾸세요. 6-2 의 "현재 파일 전체" 는 단일 클래스 시절 원본입니다.
> (`reports/label_check.md` 기준 라벨 완료 31/100장, 클래스당 7~9개 → 학습 전에 클래스당 100개 이상으로 라벨링이 필요합니다.)

### 8-5. 수집·라벨링 알고리즘

```mermaid
flowchart TD
    A(["MULTI_CLASS_COLLECT(classes)"]) --> L{"다음 클래스 c ?"}
    L -- 있음 --> S1["c 만 놓고 거리·각도·위치 바꿔 60장"] --> L
    L -- 끝 --> S2["섞인 사진: 2~3개 클래스 함께 40장<br/>한 화면 여러 물체"]
    S2 --> S3["혼동 쌍 사진: red↔green · oo↔xx<br/>나란히 놓고 20장"]
    S3 --> S4["배경 사진: 대상 없는 트랙 10~20%"]
    S4 --> R(["모든 사진 → 02 라벨링"])
    R --> LB["MULTI_CLASS_LABEL(photo)"]
    LB --> Q{"사진 속 대상이<br/>남아 있나?"}
    Q -- 있음 --> K["숫자키(대상 번호) → 딱 맞는 박스"] --> Q
    Q -- "처음부터 없음" --> BG["박스 없이 d → 빈 txt (배경)"]
    Q -- "모두 그림" --> SV["d → 저장"]
    K -. "⚠ 하나라도 빼먹으면 그 물체를 배경으로 잘못 배움" .-> Q
```

```mermaid
flowchart TD
    A["사진 열기"] --> B{"화면에 대상이<br/>있나?"}
    B -- 없음 --> BG["d → 빈 txt (배경)"]
    B -- 있음 --> C["숫자키로 클래스 선택"]
    C --> D["박스 그리기 (물체에 딱 맞게)"]
    D --> E{"같은 사진에<br/>빠진 대상?"}
    E -- 있음 --> C
    E -- 없음 --> F["d → 저장 후 다음"]
```

### 8-6. 04 주행 코드에서 클래스별로 다르게 반응하기

현재 04 의 필터:

```python
dice_dets = [d for d in dice_dets
             if d[0].lower() == "dice"
             and (d[2][2] - d[2][0]) * (d[2][3] - d[2][1]) >= DICE_MIN_AREA]
```

→ 멀티 클래스 모델이면 `dice` 가 아닌 클래스는 **전부 걸러져** 화면에도 안 나오고 정지도 안 합니다.
클래스별 행동은 아래 **설계 의사코드**를 보고 학생 과제로 구현합니다 (강사 코드는 단일 클래스 기본판 유지).

#### ① 의사코드 (클래스별 연속 검출 + 우선순위)

```mermaid
flowchart TD
    A(["MULTI_CLASS_ACTION(dets)"]) --> T["ACTION 표<br/>car·red·xx = STOP · green·oo = GO<br/>RANK: STOP 3 › SLOW 2 › GO 1<br/>MIN_AREA = 150 · CONFIRM = 2"]
    T --> F1["① dets = 면적 ≥ MIN_AREA 인 것만"]
    F1 --> F2["② seen = 이번 프레임에 보인 클래스 이름 집합"]
    F2 --> LOOP{"③ ACTION 의 다음 클래스 name ?"}
    LOOP -- 있음 --> Q{"name ∈ seen ?"}
    Q -- 예 --> INC["hits[name] = min(hits[name] + 1, CONFIRM)"]
    Q -- 아니오 --> RST["hits[name] = 0"]
    INC & RST --> LOOP
    LOOP -- 끝 --> F4["④ confirmed = hits ≥ CONFIRM 인 클래스"]
    F4 --> E{"⑤ confirmed 비었나?"}
    E -- 예 --> GO(["return GO"])
    E -- 아니오 --> MX["⑥ confirmed 의 ACTION 중 RANK 최대"]
    MX --> RET(["return STOP / SLOW / GO"])
```

#### ② 단계도 — 한 프레임 안에서

```mermaid
flowchart TD
    IN["DETECTOR.predict(frame)<br/>[(name, score, box), ...]"] --> F1["① 면적 필터<br/>area ≥ 150 px²"]
    F1 --> F2["② seen = 이번 프레임 클래스 집합"]
    F2 --> F3["③ 클래스별 hits 갱신<br/>보임 +1 (최대 2) · 안 보임 0"]
    F3 --> F4["④ confirmed = hits ≥ 2 인 클래스"]
    F4 --> Q{"⑤ confirmed 비었나?"}
    Q -- 예 --> GO["GO · 차선 주행 (decide_direction)"]
    Q -- 아니오 --> F6["⑥ ACTION 표 조회 → RANK 최대"]
    F6 --> R{"결과"}
    R -- STOP --> S["car_stop · LED 빨강 · 삐익삐익"]
    R -- SLOW --> SL["motor 속도 ↓"]
    R -- GO --> GO
```

#### ③ 순서도 — 메인 루프 속 위치

```mermaid
sequenceDiagram
    participant LOOP as 메인 루프
    participant DET as OnnxDetector
    participant ACT as MULTI_CLASS_ACTION
    participant HIST as hits 표
    participant CAR as control_car
    LOOP->>DET: predict(frame, conf) (every 프레임마다)
    DET-->>LOOP: dets (모든 클래스)
    LOOP->>ACT: dets
    ACT->>ACT: 면적 필터 · seen 계산
    ACT->>HIST: 보인 클래스 +1 / 나머지 0
    HIST-->>ACT: confirmed
    ACT-->>LOOP: STOP / SLOW / GO
    alt STOP
        LOOP->>CAR: car_stop() (decide_direction 무시)
    else SLOW
        LOOP->>CAR: control_car(direction, 속도 ↓)
    else GO
        LOOP->>CAR: control_car(direction, 기본 속도)
    end
```

#### ④ 상태도 — 클래스 하나의 hits

```mermaid
stateDiagram-v2
    [*] --> 0회
    0회 --> 1회: 이번 프레임에 보임
    1회 --> 확정: 다음 프레임도 보임
    1회 --> 0회: 안 보임
    확정 --> 확정: 계속 보임 (최대 2 유지)
    확정 --> 0회: 안 보임 → 즉시 리셋
    note right of 확정: confirmed 에 포함 → ACTION 표로 행동 결정
```

#### ⑤ 우선순위 결정 — 여러 클래스가 동시에 확정될 때

```mermaid
flowchart LR
    C["confirmed<br/>{green, red}"] --> M1["green → GO (1)"]
    C --> M2["red → STOP (3)"]
    M1 & M2 --> MAX["RANK 최대 = 3"]
    MAX --> OUT["STOP"]
```

| confirmed | 각 행동 | 최종 | 이유 |
|---|---|---|---|
| `{}` | — | GO | 아무것도 없음 |
| `{green}` | GO | GO | 초록 신호 |
| `{oo, xx}` | GO, STOP | **STOP** | 안전 우선 |
| `{green, red}` | GO, STOP | **STOP** | 신호가 둘 다 보이면 정지 쪽 |
| `{car}` | STOP | STOP | 앞차 |

#### ⑥ 프레임별 추적 예시 (`--every 1`, CONFIRM = 2)

| 프레임 | 검출 (면적 필터 후) | hits car / green / red | confirmed | 행동 |
|---|---|---|---|---|
| 1 | green | 0 / 1 / 0 | {} | GO |
| 2 | green | 0 / 2 / 0 | {green} | GO |
| 3 | green, red | 0 / 2 / 1 | {green} | GO |
| 4 | red | 0 / 0 / 2 | {red} | **STOP** |
| 5 | (없음) | 0 / 0 / 0 | {} | GO ※ |
| 6 | car(면적 90) | 0 / 0 / 0 | {} | GO (작아서 무시) |

> ※ 실제 주행에서는 단일 클래스판처럼 **정지 유지 시간(`DICE_STOP_SEC`)과 쿨다운**을 함께 두어야
> 한 프레임 놓쳤다고 바로 출발하지 않습니다. 이것까지 넣으면 아래처럼 됩니다.

#### ⑦ 정지 유지·쿨다운까지 합친 전체 상태도

```mermaid
stateDiagram-v2
    [*] --> 주행
    주행 --> 정지: STOP 확정
    주행 --> 감속: SLOW 확정
    감속 --> 주행: SLOW 해제
    감속 --> 정지: STOP 확정 (우선)
    정지 --> 쿨다운: STOP_SEC 경과 AND STOP 클래스 안 보임
    정지 --> 정지: STOP 클래스 계속 보임 (red 신호 대기)
    쿨다운 --> 주행: COOLDOWN 경과
    note right of 쿨다운: 방금 지나친 표지판으로 다시 서지 않게 무시
```

```mermaid
flowchart TD
    A(["MULTI_CLASS_DRIVE(frame)"]) --> ACT["act = MULTI_CLASS_ACTION(DETECTOR.predict(frame))"]
    ACT --> SW{"현재 state ?"}
    SW -- 주행 --> D1{"act ?"}
    D1 -- STOP --> TS["state = 정지 · t0 = now<br/>car_stop · 삐익삐익"]
    D1 -- SLOW --> TSL["state = 감속"]
    D1 -- GO --> KEEP["그대로"]
    SW -- 감속 --> D2{"act ?"}
    D2 -- STOP --> TS2["state = 정지 · t0 = now"]
    D2 -- GO --> TD2["state = 주행"]
    D2 -- SLOW --> KEEP
    SW -- 정지 --> D3{"now − t0 ≥ STOP_SEC<br/>AND act ≠ STOP ?"}
    D3 -- 예 --> TC["state = 쿨다운 · t1 = now"]
    D3 -- 아니오 --> KEEP
    SW -- 쿨다운 --> D4{"now − t1 ≥ COOLDOWN ?<br/>(이 동안 STOP 무시)"}
    D4 -- 예 --> TD4["state = 주행"]
    D4 -- 아니오 --> KEEP
    TS & TSL & TS2 & TD2 & TC & TD4 & KEEP --> SPD["속도 결정<br/>주행 = 기본 · 감속 = 기본/2<br/>정지 = 0 · 쿨다운 = 기본"]
    SPD --> END(["control_car → 다음 프레임"])
```

| 함께 바꿀 곳 | 내용 |
|---|---|
| `draw_dice()` | 박스 색이 모두 빨강(`DICE_COLOR`) → 클래스별 색 표 |
| `FOUND:` 문구 | 첫 번째 결과 이름만 표시 → 클래스별 개수 |
| `DICE_CONFIRM` | 전체 1개 카운트 → 클래스별 dict |

---

# Part F. 🚀 모델 성능 높이기

## 9. 모델 성능 높이기 — 무엇을, 어떤 순서로

### 9-1. 원칙: 데이터 → 라벨 → 학습 설정 → 모델 크기 → 주행 설정

```mermaid
flowchart LR
    L1["Level 1<br/>📸 데이터"] --> L2["Level 2<br/>🏷️ 라벨 품질"]
    L2 --> L3["Level 3<br/>⚙️ 학습 설정<br/>(config.yaml)"]
    L3 --> L4["Level 4<br/>🧠 모델 크기·입력 크기"]
    L4 --> L5["Level 5<br/>🚗 04 주행 설정"]
    style L1 fill:#c8f7c5
    style L2 fill:#c8f7c5
```

> 💬 효과 크기는 대략 **데이터 ≫ 라벨 > 학습 설정 > 모델 크기**. 앞 단계를 건너뛰고 epochs 만 늘리는 것은 가장 흔한 실수입니다.
> **한 번에 하나만 바꾸고**, 바꾼 내용과 점수를 표에 기록하세요 (9-8).

### 9-2. 진단 알고리즘 — 무엇부터 고칠지 결정

```mermaid
flowchart TD
    A(["DIAGNOSE(val 결과, 학습 그래프, 현장 테스트)"]) --> C1{"라벨 ERROR 또는<br/>미라벨 있음?"}
    C1 -- 예 --> R1["Level 2 · 라벨 정리"]
    C1 -- 아니오 --> C2{"어떤 클래스<br/>박스 < 100 ?"}
    C2 -- 예 --> R2["Level 1 · 그 클래스 수집"]
    C2 -- 아니오 --> C3{"train 손실 ↓<br/>val 손실 ↑ ?"}
    C3 -- 예 --> R3["과적합 → Level 1 + Level 3 증강 ↑"]
    C3 -- 아니오 --> C4{"train·val 손실 둘 다<br/>높고 평평?"}
    C4 -- 예 --> R4["과소적합 → Level 3 epochs ↑ → Level 4"]
    C4 -- 아니오 --> C5{"Precision 만 낮음?"}
    C5 -- 예 --> R5["배경 사진 추가 + conf ↑"]
    C5 -- 아니오 --> C6{"Recall 만 낮음?"}
    C6 -- 예 --> R6["다양한 거리·각도 사진 + conf ↓"]
    C6 -- 아니오 --> C7{"mAP50 높고<br/>mAP50-95 낮음?"}
    C7 -- 예 --> R7["박스를 물체에 딱 맞게 재라벨링"]
    C7 -- 아니오 --> C8{"혼동행렬에서<br/>A↔B 혼동?"}
    C8 -- 예 --> R8["A·B 비교 사진 + hsv_h · fliplr 점검"]
    C8 -- 아니오 --> C9{"PC 좋음,<br/>라즈봇에서 안 잡힘?"}
    C9 -- 예 --> R9["카메라 설정·각도 일치 → Level 1 재수집"]
    C9 -- 아니오 --> C10{"라즈봇 FPS 낮음?"}
    C10 -- 예 --> R10["Level 5 · --every · ncnn"]
    C10 -- 아니오 --> OK(["✅ 개선할 곳 없음"])
```

```mermaid
flowchart TD
    A{"02 --check<br/>ERROR/미라벨?"} -- 있음 --> L2["Level 2"]
    A -- 없음 --> B{"클래스별<br/>박스 ≥ 100?"}
    B -- 아니오 --> L1["Level 1"]
    B -- 예 --> C{"results.png<br/>val 손실이 다시 오름?"}
    C -- 예 --> OF["과적합<br/>사진↑ · 증강↑"]
    C -- 아니오 --> D{"P vs R"}
    D -- "P 낮음" --> P["배경 사진↑<br/>conf↑"]
    D -- "R 낮음" --> R["다양한 사진↑<br/>conf↓"]
    D -- "둘 다 OK" --> E{"mAP50-95 낮음?"}
    E -- 예 --> BOX["박스 재라벨링"]
    E -- 아니오 --> F{"라즈봇 현장 OK?"}
    F -- 아니오 --> CAM["카메라 조건 일치<br/>현장 사진 재수집"]
    F -- 예 --> DONE["✅ 완료"]
```

### 9-3. Level 1 — 📸 데이터

| 할 일 | 기준 | 왜 |
|---|---|---|
| 클래스당 박스 수 늘리기 | 단일 100+, 멀티 클래스당 150+ | 가장 큰 효과 |
| **주행과 같은 조건**으로 찍기 | 01 사용, `capture_log.csv` 값 = 04 설정창 값 | 학습·추론 분포 일치 |
| 거리·각도·위치 다양화 | 화면 9칸(3×3) 모두 등장 | 위치 편향 제거 |
| 조명 다양화 | 형광등·창가·어두운 곳 | 밝기 변화에 강해짐 |
| 배경 사진 | 10~20% | 오검출(P) 감소 |
| **실패 사진 되먹임** | 04 에서 못 잡은 장면을 S(스냅샷) → 같은 장면 01 로 재수집 | 약점 직접 보강 |
| 클래스 균형 | 가장 많은 클래스 ÷ 가장 적은 클래스 ≤ 2 | 소수 클래스 무시 방지 |

### 9-4. Level 2 — 🏷️ 라벨 품질

| 체크 | 방법 |
|---|---|
| 박스가 물체에 **딱 맞나** (여백 2~3px 이내) | `reports/label_preview/` 24장 눈으로 확인 |
| 빠진 물체 없나 | 한 사진의 **모든** 대상에 박스 |
| 클래스 번호 맞나 | 미리보기의 이름 글자 확인 |
| 가려진 물체 | 보이는 부분만 박스 (보이는 면적 30% 미만이면 생략) |
| 정리 | `python 02_label.py --fix` |

### 9-5. Level 3 — ⚙️ 학습 설정 (config.yaml 단계별 레시피)

#### 레시피 ① 기본 (첫 학습)

```yaml
train:
  model: yolo11n.pt
  epochs: 50
  imgsz: 320
  batch: 16
  patience: 15
  extra: {fliplr: 0.5, mosaic: 1.0, close_mosaic: 5}
```

#### 레시피 ② 과소적합 (손실이 끝까지 높고 평평)

```yaml
train:
  epochs: 150               # 더 오래
  patience: 30              # 일찍 멈추지 않게
  extra:
    mosaic: 1.0
    close_mosaic: 15
    cos_lr: true            # 후반 학습률 부드럽게 감소
```

#### 레시피 ③ 과적합 (train 손실↓, val 손실↑ / 사진이 적음)

```yaml
train:
  epochs: 100
  patience: 20
  extra:
    fliplr: 0.5             # 의미가 바뀌지 않는 클래스만
    degrees: 10
    scale: 0.6
    translate: 0.15
    hsv_v: 0.5
    mosaic: 1.0
    mixup: 0.15
    close_mosaic: 10
```

#### 레시피 ④ 클래스 혼동 (멀티 클래스, 혼동행렬에서 A↔B)

```yaml
train:
  extra:
    hsv_h: 0.0              # 색 구분 클래스
    fliplr: 0.0             # 좌/우 구분 클래스
    cls: 1.0                # 분류 손실 비중 ↑ (기본 0.5)
    mixup: 0.1
```

#### 레시피 ⑤ 박스 위치가 대충 (mAP50 OK, mAP50-95 낮음)

```yaml
train:
  epochs: 120
  extra:
    box: 9.0                # 박스 손실 비중 ↑ (기본 7.5)
    close_mosaic: 15        # 마지막에 실제 사진처럼 정밀하게
```

> 레시피 ⑤ 전에 **Level 2 재라벨링**이 먼저입니다. 라벨이 대충이면 box 가중치를 올려도 대충을 더 열심히 배울 뿐입니다.

### 9-6. 학습 그래프 읽는 법 (`runs/train/results.png`)

```mermaid
flowchart TD
    A["train/box_loss · cls_loss"] --> B{"계속 내려가나?"}
    B -- 아니오 --> UF["과소적합 → 레시피 ②"]
    B -- 예 --> C["val/box_loss · cls_loss"]
    C --> D{"어느 순간부터<br/>다시 오르나?"}
    D -- 예 --> OF["과적합 → 레시피 ③ + 사진↑"]
    D -- 아니오 --> E["metrics/mAP50(B)"]
    E --> F{"마지막까지 오르는 중?"}
    F -- 예 --> MORE["epochs 더 늘리기"]
    F -- "평평" --> OK["수렴 → 데이터로 개선"]
```

| 파일 | 볼 것 |
|---|---|
| `results.png` | 위 순서도 |
| `confusion_matrix_normalized.png` | 대각선이 진할수록 좋음. 마지막 행/열 `background` = 놓침/헛검출 |
| `BoxPR_curve.png` | 곡선이 오른쪽 위로 꽉 찰수록 좋음. 클래스별 선으로 약한 클래스 찾기 |
| `BoxF1_curve.png` | F1 최고점의 conf → **04 `--conf` 의 좋은 출발값** |
| `labels.jpg` | 클래스 개수 막대 (불균형), 박스 크기 분포 (너무 작은 박스 몰림) |

### 9-7. Level 4 — 🧠 모델 크기 · 입력 크기

| 선택 | 정확도 | Pi 5 속도 (대략) | 언제 |
|---|---|---|---|
| `yolo11n` · 320 | 기준 | 빠름 | 기본 (실시간 주행) |
| `yolo11n` · 416 | ↑ (작은 물체) | 약 1.7배 느림 | 멀리 있는 작은 표지판 |
| `yolo11s` · 320 | ↑↑ | 약 3배 느림 | 정확도 우선, `--every 4~5` 와 함께 |

```yaml
train:   {model: yolo11s.pt, imgsz: 320}
validate: {imgsz: 320}
test:    {imgsz: 320}
export:  {imgsz: 320}       # 네 곳 모두 같은 값!
```

### 9-8. Level 5 — 🚗 04 주행 설정

| 손잡이 | 위치 | 효과 |
|---|---|---|
| `--conf` | 실행 옵션 | ↓ 놓침 감소 / ↑ 오검출 감소. F1 곡선 최고점 근처에서 시작 |
| `--every` | 실행 옵션 | ↑ 주행 부드러움, 반응 늦음. 추론 300ms 넘으면 4 |
| `DICE_CONFIRM` | 코드 상수 | ↑ 오검출 정지 감소, 반응 늦음 |
| `DICE_MIN_AREA` | 코드 상수 | ↑ 먼 잡음 무시, ↓ 먼 물체도 반응 |
| 카메라 설정창 | 트랙바 | **수집 때 값과 같게** (`capture_log.csv`) |
| ncnn 모델 | 형식 | CPU 추론 가장 빠름 (ultralytics/ncnn 설치 필요) |

### 9-9. 실험 기록표 (복사해서 사용)

| # | 바꾼 것 (하나만) | 사진/박스 수 | epochs | mAP50 | mAP50-95 | P | R | 현장 | 메모 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 기본 | 100 / 95 | 50 | | | | | | |
| 2 | 배경 +20장 | 120 / 95 | 50 | | | | | | |
| 3 | | | | | | | | | |

### 9-10. 성능 개선 루프 (전체 알고리즘)

```mermaid
flowchart TD
    A(["IMPROVE()"]) --> B["baseline = TRAIN(기본 레시피) → 기록"]
    B --> D["원인 = DIAGNOSE(baseline)"]
    D --> C["변경 = 원인에 맞는 Level 의 '한 가지'"]
    C --> Q{"변경 종류?"}
    Q -- 데이터 --> DT["01 수집 → 02 라벨 → 03 학습"]
    Q -- 설정 --> ST["config.yaml 수정 → 03 학습"]
    DT & ST --> REC["기록(변경, 새결과)"]
    REC --> CMP{"새결과 > baseline ?"}
    CMP -- 예 --> UP["baseline = 새결과"]
    CMP -- 아니오 --> RB["변경 되돌림"]
    UP & RB --> FIN{"검증 기준 통과<br/>AND 라즈봇 현장 통과?"}
    FIN -- 아니오 --> D
    FIN -- 예 --> END(["✅ 완료"])
```

---

# Part G. 🧠 원리·알고리즘

## 10. YOLO11 원리 한눈에

### 10-1. 학습(03)이 안에서 하는 일

```mermaid
flowchart TD
    S["사진 + 라벨 (train)"] --> AUG["증강<br/>mosaic · 좌우반전 · HSV"]
    AUG --> M["YOLO11n<br/>예측 박스 · 점수"]
    M --> LOSS["손실<br/>① 박스 (CIoU + DFL)<br/>② 클래스 (BCE)"]
    LOSS --> UPD["역전파 → 가중치 수정"]
    UPD --> M
    UPD -->|"1 epoch 끝"| VAL["val mAP 측정"]
    VAL -->|"최고 기록"| BEST["best.pt 저장"]
    VAL -->|"patience 동안 개선 없음"| STOP["조기 종료"]
```

### 10-2. 모델 내부 구조

```mermaid
flowchart LR
    IN["입력 1×3×320×320"] --> BB["Backbone<br/>선·모서리 → 무늬 → 모양"]
    BB --> NK["Neck<br/>큰/작은 특징 섞기"]
    NK --> P3["40×40 격자 · 작은 물체"]
    NK --> P4["20×20 격자 · 중간"]
    NK --> P5["10×10 격자 · 큰 물체"]
    P3 & P4 & P5 --> OUT["1×(4+nc)×2100<br/>1600+400+100 후보"]
```

- 각 격자 칸이 **동시에** "근처에 물체가 있나? 박스는 어디?"를 답합니다 → 한 번의 계산으로 2100개 후보.
- YOLO11 은 **앵커 프리**: 미리 정한 박스 틀 없이 각 칸이 박스 크기를 직접 예측합니다.

### 10-3. 알고리즘 ① 데이터 분할 (03 `split_dataset`)

```mermaid
flowchart TD
    A(["SPLIT(images, val=0.2, test=0.1, seed=42)"]) --> B["items = labels/이름.txt 가 있는 사진<br/>빈 txt(배경) 포함 · 미라벨 제외"]
    B --> C{"items 수 < 10 ?"}
    C -- 예 --> X(["중단 · 02 로 더 라벨링"])
    C -- 아니오 --> D["shuffle(items, seed)"]
    D --> E["n_val = max(1, round(n·val))<br/>n_test = test > 0 ? max(1, round(n·test)) : 0"]
    E --> F["val = 앞 n_val 장<br/>test = 다음 n_test 장<br/>train = 나머지"]
    F --> G["data/dataset 삭제 후 split 별 images·labels 복사"]
    G --> H(["data.yaml = path · train · val · test · nc · names"])
```

### 10-4. 알고리즘 ② 학습 루프

```mermaid
flowchart TD
    A(["TRAIN(yolo11n.pt, epochs, patience)"]) --> I["best = 0 · 개선없음 = 0"]
    I --> EP{"다음 epoch ≤ epochs ?"}
    EP -- 아니오 --> END(["return best.pt"])
    EP -- 예 --> MO{"epoch > epochs − close_mosaic ?"}
    MO -- 예 --> OFF["mosaic 끔"] --> BL
    MO -- 아니오 --> BL{"다음 batch ?"}
    BL -- 있음 --> AUG["imgs = 증강(batch)"]
    AUG --> PR["pred = model(imgs)"]
    PR --> AS["배정 = TaskAlignedAssigner(pred, 라벨)"]
    AS --> LS["loss = box·(CIoU + DFL) + cls·BCE"]
    LS --> BP["loss.backward · optimizer.step"]
    BP --> BL
    BL -- 끝 --> VAL["m = mAP(model, val)"]
    VAL --> Q{"m > best ?"}
    Q -- 예 --> SV["best = m · best.pt 저장 · 개선없음 = 0"]
    Q -- 아니오 --> NC["개선없음 + 1"]
    SV --> EP
    NC --> PT{"개선없음 ≥ patience ?"}
    PT -- 예 --> END
    PT -- 아니오 --> EP
```

### 10-5. 알고리즘 ③ 레터박스

```mermaid
flowchart TD
    A(["LETTERBOX(frame, S=320)"]) --> R["r = min(S/h, S/w)<br/>320×240 → r = 1.0"]
    R --> N["nw, nh = round(w·r), round(h·r)<br/>= 320, 240"]
    N --> P["px, py = (S − nw)/2, (S − nh)/2<br/>= 0, 40"]
    P --> IMG["resize 후 위아래 py · 좌우 px 를<br/>회색 114 로 채움 → 320×320"]
    IMG --> RET(["return img, r, px, py"])
    RET --> BACK["복원 (모델 출력 → 원본 좌표)<br/>x = (cx − w/2 − px) / r<br/>y = (cy − h/2 − py) / r"]
```

> 회색 114 = ultralytics 학습 때와 같은 값. 전처리가 다르면 성능이 떨어집니다.

### 10-6. 알고리즘 ④ IoU · NMS

```mermaid
flowchart TD
    subgraph IOUF["IOU(A, B)"]
        I1["xx1 = max(A.x1, B.x1) · yy1 = max(A.y1, B.y1)"] --> I2["xx2 = min(A.x2, B.x2) · yy2 = min(A.y2, B.y2)"]
        I2 --> I3["inter = max(0, xx2 − xx1) · max(0, yy2 − yy1)"]
        I3 --> I4(["return inter / (area A + area B − inter)"])
    end
    subgraph NMSF["NMS(boxes, scores, th=0.5)"]
        N1["order = scores 내림차순 · keep = 빈 목록"] --> N2{"order 비었나?"}
        N2 -- 아니오 --> N3["i = order 첫 번째 → keep 에 추가"]
        N3 --> N4["order = 나머지 중 IOU(i, j) ≤ th 인 것만"]
        N4 --> N2
        N2 -- 예 --> N5(["return keep"])
    end
    I4 -. "NMS 가 매번 호출" .-> N4
```

```mermaid
stateDiagram-v2
    [*] --> 정렬: 점수 내림차순
    정렬 --> 선택: 1등 keep
    선택 --> 제거: 1등과 IoU>th 삭제
    제거 --> 선택: 후보 남음
    제거 --> [*]: 후보 없음
```

> ⚠️ 04 의 NMS 는 **클래스 구분 없이** 수행합니다. 멀티 클래스에서 서로 다른 클래스 박스가 크게 겹치면 점수 낮은 쪽이 사라질 수 있습니다.

### 10-7. 알고리즘 ⑤ 후처리 전체 (`OnnxDetector.predict`)

```mermaid
flowchart TD
    A(["PREDICT(frame, conf, iou)"]) --> L["img, r, px, py = LETTERBOX(frame)"]
    L --> B["blob = RGB(img) → C,H,W → 1×3×320×320 ÷ 255"]
    B --> O["out = session.run(blob)[0][0].T<br/>(2100, 4 + nc)"]
    O --> S["scores = out[:, 4:]<br/>cls = argmax · sc = max"]
    S --> K{"sc ≥ conf 인 후보?"}
    K -- 없음 --> E(["return 빈 목록"])
    K -- 있음 --> BX["boxes = 레터박스 복원(out[:, :4], r, px, py)"]
    BX --> NM["idx = NMS(boxes, sc, iou)"]
    NM --> CL["boxes 를 0~w, 0~h 로 clip"]
    CL --> RET(["return (names[cls], sc, box) 목록"])
```

### 10-8. 채점 지표

```mermaid
flowchart TD
    P["예측 박스"] --> Q{"정답과 IoU ≥ 0.5<br/>AND 같은 클래스?"}
    Q -- 예 --> TP["TP"]
    Q -- 아니오 --> FP["FP 헛검출"]
    GT["예측 없는 정답"] --> FN["FN 놓침"]
    TP & FP --> PR["Precision = TP/(TP+FP)"]
    TP & FN --> RC["Recall = TP/(TP+FN)"]
    PR & RC --> AP["conf 를 바꿔 가며 P-R 곡선 아래 넓이 = AP"]
    AP --> M50["mAP50 = 클래스 평균 (IoU 0.5)"]
    AP --> M95["mAP50-95 = IoU 0.5~0.95 10단계 평균"]
```

| 지표 | 낮으면 | 대처 |
|---|---|---|
| Precision ↓ | 없는 걸 잡음 | 배경 사진↑, conf↑ |
| Recall ↓ | 있는 걸 놓침 | 다양한 사진↑, conf↓ |
| mAP50-95 ↓ | 박스가 대충 | 재라벨링 |
| 특정 클래스 AP ↓ | 그 클래스 약함 | 그 클래스 사진↑, 혼동 쌍 사진↑ |

### 10-9. 왜 실제 자율주행 소스로 찍고 테스트하나

YOLO 는 **학습 사진과 비슷한 사진**에서 가장 잘 동작합니다. 01 과 04 가 같은 코드를 쓰면 다음이 자동으로 같아집니다.

- 해상도 320×240, 카메라 밝기·대비·채도·게인 (설정창 값)
- 카메라 서보 각도 (Pan/Tilt) → 물체가 화면 어디에, 어떤 크기로 보이는지
- 주행 중 흔들림·조명 반사

---

# Part H. 🛠️ 문제 해결

## 11. 트러블슈팅

| 증상 | 원인 | 해결 |
|---|---|---|
| `No module named 'cv2'` (PC) | 가상환경 밖 파이썬 | `source .venv/bin/activate` 후 실행 |
| `pip install` 실패 (torch 등) | Python 3.13+ | Python 3.12 가상환경 |
| 01 `[ERROR] No display` | SSH 로 실행 | VNC/모니터에서 실행 |
| 01 `2_autoplot___rgb_filter.py 가 없습니다` | 자율주행 소스 사본 없음 | 03_self_driving 에서 복사 또는 `DRIVE_SRC=` 지정 |
| 01 `drive_hooks.py is an old version` | 옛 drive_hooks | 새 파일로 교체 |
| 02 클래스 숫자키가 안 먹음 | 클래스 수보다 큰 숫자 | config.yaml classes 확인 |
| 02 `클래스 ID 범위 밖` ERROR | classes 를 줄이거나 순서 변경 | 원래 순서 복구 또는 재라벨 |
| 03 `라벨 완료 사진이 N 장뿐` | 10장 미만 | 02 로 더 라벨링 |
| 03 Mac 에서 학습 중 강제 종료 | mps | `device: cpu` |
| 03 Windows 에서 멈춤 | DataLoader workers | `workers: 0` |
| 03 ncnn 변환 실패 | pnnx 미설치 등 | onnx 만 사용 (`formats: [onnx]`) |
| 04 `Model not found` | best.onnx 위치 | `models/best.onnx` 또는 `--model` |
| 04 `[WARN] 출력 클래스 수 ≠ 이름 수` | 다른 모델 | 03 에서 다시 export |
| 04 박스가 전혀 안 나옴 (멀티 클래스) | `"dice"` 이름 필터 | 8-6 참고 |
| 04 `NEAR MISS` | 점수가 conf 바로 아래 | `--conf` 를 제안값으로 |
| 04 `BLUR/FOCUS` | 흐림 | 렌즈 초점·청소 |
| 04 `TOO DARK / TOO BRIGHT` | 조명 | Brightness 조정 (수집 때와 같게) |
| 04 `SLOW 300ms` | 추론 느림 | `--every 4`, ncnn |
| PC 에선 잘 잡히는데 라즈봇에선 안 잡힘 | 카메라 조건 차이 | `capture_log.csv` 값으로 설정창 맞춤, 현장 재수집 |

```mermaid
flowchart TD
    A["안 된다"] --> B{"어느 단계?"}
    B -- "01 수집" --> C["화면? 소스 사본? drive_hooks 버전?"]
    B -- "02 라벨" --> D["가상환경? classes? --check"]
    B -- "03 학습" --> E["라벨 수? device? workers?"]
    B -- "04 주행" --> F{"화면 아래 YOLO 상태"}
    F -- ERROR --> G["모델 파일·onnxruntime"]
    F -- "NEAR MISS" --> H["--conf ↓"]
    F -- "NO DICE" --> I["거리·이름 필터·재수집"]
    F -- "SLOW" --> J["--every ↑"]
```

## 12. 체크리스트

### 수업 전

- [ ] PC: Python 3.12 가상환경 + `requirements.txt` 설치 확인
- [ ] 라즈봇: `python3 -c "import cv2, smbus, onnxruntime"` OK
- [ ] 라즈봇 폴더에 `Raspbot_Lib.py`, `2_autoplot___rgb_filter.py` (01 용) 있음
- [ ] `config.yaml` 의 `classes` 가 이번 실습 목표와 같음

### 수업 중

- [ ] 01: 대상 사진 + 배경 10~20%, 카메라 설정 기록 (`capture_log.csv`)
- [ ] 02: 미라벨 0, ERROR 0, 미리보기 확인
- [ ] 03: ✅ 개수, `results.png`, 혼동행렬 확인
- [ ] 04: 설정창 값 = 수집 때 값, `--conf` 조정

### 수업 후 (개선)

- [ ] 실험 기록표(9-9)에 결과 기록
- [ ] 못 잡은 장면 스냅샷 → 다음 수집 목록
- [ ] 멀티 클래스 확장 시 클래스 설계표(8-3) 작성

### 학생 과제 (코드는 직접 구현)

1. 04 를 멀티 클래스 행동 규칙(8-6)으로 확장하기
2. 클래스별 박스 색 표 만들기
3. 03 에 `per_class_map50_min` 검사 추가하기
4. 실험 기록표로 레시피 ①~⑤ 중 두 개를 비교하고 결론 쓰기
