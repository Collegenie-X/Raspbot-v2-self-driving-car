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

처음 한 번만 하면 됩니다 (Raspberry Pi OS **Bookworm** 64-bit 기준). 명령어 자세한 설명은 맨 아래 부록 [D. 라즈베리파이 설정](#d-라즈베리파이-설정-raspi-config) · [E. Wi-Fi 설정](#e-wi-fi-설정--toolswifi_setupsh) 을 참고하세요.

1) **인터페이스 켜기** — `sudo raspi-config` → `3 Interface Options` 에서 **SSH · VNC · I2C** 를 `Yes` → 재부팅
2) **인터넷 연결** (수업 핫스팟 EDU?? 에는 인터넷이 없음) — 휴대폰 핫스팟 등에 잠시 연결:

```bash
sudo bash ~/Raspbot-v2-self-driving-car/tools/wifi_setup.sh
```

3) **패키지 설치** (인터넷 연결된 상태에서):

```bash
sudo apt update && sudo apt install -y python3-opencv python3-smbus
```

```bash
cd ~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot && pip install --prefer-binary --break-system-packages -r requirements-pi.txt
```

4) **확인**:

```bash
python3 -c "import cv2, smbus, onnxruntime; print('OK', cv2.__version__)"
```

```bash
ls /dev/video* && sudo i2cdetect -y 1
```

`/dev/video0` 이 보이고, I2C 표에 `2b` (Raspbot 보드) 가 보이면 준비 완료입니다.

5) **수업 핫스팟으로 되돌리기** — `wifi_setup.sh` 메뉴 `3` 에서 `[핫스팟]` 표시가 있는 프로필 선택.

| 단계 | 어디서 | 파일 | 하는 일 | 결과 |
|---|---|---|---|---|
| 01 | 🚗 라즈봇 | `01_collect_drive.py` | 자율주행 카메라 화면 (**모터 OFF**) 에서 **SPACE(또는 C) 저장** (`--out` 으로 폴더 변경) | `data/raw/20261201-1201-22.jpg` + `capture_log.csv` |
| 02 | 💻 PC | `02_label.py` | 사진 복사 → 박스 라벨링 → 라벨 점검 | `data/labeled/` |
| 03 | 💻 PC | `03_train_export.py` | 분할 → 학습 → 검증 → 테스트 → **onnx/ncnn 변환 → zip** | `export/dice_model_20261201-1530.zip` |
| 04 | 🚗 라즈봇 | `04_drive_onnx.py` | best.onnx 로 자율주행 + dice 검출 (없는 pip 자동 설치) | 대시보드 |

`drive_hooks.py` 는 01 이 쓰는 도우미로 (04 는 자율주행 코드를 파일 안에 합친 완결판), **`03_self_driving/2_autoplot___rgb_filter.py` 를 수정 없이 실행**하면서 C 저장 / YOLO 표시만 끼워 넣습니다.

## 📐 YOLO11 한눈에 보기 — 어떻게 만들고, 어떻게 동작하나

> 📘 **더 깊게:** 파일별 단계도·순서도, 학습 원리, FSM, 트러블슈팅까지 담은 [YOLO11_끝판_가이드.md](YOLO11_끝판_가이드.md) (30개 Part · Mermaid 도식 약 100개)

### 1) 전체 제작 흐름 (라즈봇 ↔ PC 왕복)

```mermaid
flowchart LR
    subgraph PI1["🚗 라즈봇 · 01"]
        A["카메라 320×240<br/>(모터 OFF)"] --> B["SPACE/C 저장<br/>data/raw/*.jpg<br/>+ capture_log.csv"]
    end
    subgraph PC["💻 PC · 02 → 03"]
        C["02 라벨링<br/>박스 그리기 → .txt"] --> D["분할<br/>train / val / test"]
        D --> E["학습<br/>yolo11n.pt 에서 출발<br/>(전이학습)"]
        E --> F["검증·테스트<br/>mAP · P · R 기준 통과?"]
        F -- "미달" --> X["사진 보강"]
        F -- "통과" --> G["변환<br/>best.pt → best.onnx / ncnn<br/>→ zip"]
    end
    subgraph PI2["🚗 라즈봇 · 04"]
        H["models/best.onnx"] --> I["자율주행 + 검출<br/>보이면 정지"]
    end
    B -- scp --> C
    G -- 복사 --> H
    X -. 다시 수집 .-> A
    I -. "잘 안 잡힘" .-> A
```

### 2) 라벨 한 줄의 의미 (YOLO 형식)

라벨 파일 `20261201-1201-22.txt` 의 한 줄 = 박스 하나. 숫자는 모두 **사진 크기로 나눈 0~1 값**입니다.

```mermaid
flowchart LR
    L["0  0.512  0.430  0.180  0.240"] --> L0["0 = 클래스 번호<br/>(config.yaml classes 의 순서 → dice)"]
    L --> L1["0.512, 0.430 = 박스 중심 x, y"]
    L --> L2["0.180, 0.240 = 박스 너비 w, 높이 h"]
```

> 주사위가 없는 배경 사진은 **빈 .txt** 가 정답입니다. ("여긴 아무것도 없다"를 배우는 사진)

### 3) 학습(03)이 안에서 하는 일

```mermaid
flowchart TD
    S["사진 + 라벨 (train)"] --> AUG["증강<br/>mosaic 4장 합치기 · 좌우반전 · 색/밝기 흔들기"]
    AUG --> M["YOLO11n 모델<br/>예측 박스 · 점수"]
    M --> LOSS["손실 계산<br/>① 박스 위치 오차 (CIoU/DFL)<br/>② 클래스 점수 오차 (BCE)"]
    LOSS --> UPD["가중치 조금 수정<br/>(역전파)"]
    UPD --> M
    UPD -->|"1 epoch 끝"| VAL["val 로 mAP 측정"]
    VAL -->|"최고 기록 갱신"| BEST["best.pt 저장"]
    VAL -->|"15 epoch 동안 개선 없음<br/>(patience)"| STOP["조기 종료"]
```

| 설정 (`config.yaml`) | 값 | 의미 |
|---|---|---|
| `imgsz` | 320 | 라즈봇 카메라 크기에 맞춤 → 학습·추론 조건 일치 |
| `epochs` / `patience` | 최대 반복 / 15 | 좋아지지 않으면 일찍 멈춤 |
| `mosaic`, `fliplr` | 1.0, 0.5 | 사진이 적어도 다양하게 보이도록 |
| 검증 기준 | mAP50 ≥ 0.70, P·R ≥ 0.70 | 미달이면 01 로 돌아가 사진 보강 |

### 4) "한 번만 본다(You Only Look Once)" — 모델 내부 구조

```mermaid
flowchart LR
    IN["입력<br/>1×3×320×320"] --> BB["Backbone<br/>특징 뽑기<br/>(선·모서리 → 점 무늬 → 주사위 모양)"]
    BB --> NK["Neck<br/>큰/작은 특징 섞기"]
    NK --> P3["40×40 격자<br/>작은 물체 담당"]
    NK --> P4["20×20 격자<br/>중간 물체"]
    NK --> P5["10×10 격자<br/>큰 물체"]
    P3 & P4 & P5 --> OUT["출력 1×(4+클래스수)×2100<br/>dice 1개면 1×5×2100"]
```

- 사진을 격자로 나누고, **각 칸이 동시에** "내 근처에 물체가 있나? 박스는 어디?"를 답합니다 → 1600+400+100 = **2100개 후보**.
- 후보 하나 = `[cx, cy, w, h, 클래스별 점수…]`. 한 번의 계산(1 forward)으로 전부 나오므로 빠릅니다.
- YOLO11 은 앵커(미리 정한 박스 틀)가 없는 방식이라 각 칸이 박스 크기를 직접 예측합니다.

### 5) 라즈봇(04)에서 한 프레임이 처리되는 순서

`04_drive_onnx.py` 의 `OnnxDetector.predict()` 가 그대로 이 순서입니다.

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
    ORT->>POST: 2100개 후보 (5×2100 → 전치)
    POST->>POST: 점수 ≥ conf(0.5) 만 남김
    POST->>POST: 여백·배율 되돌려 원본 좌표로
    POST->>POST: 겹침 IoU > 0.5 인 중복 박스 제거
    POST->>DRV: [("dice", 0.87, [x1,y1,x2,y2]), ...]
    DRV->>DRV: 검출 있음 → 정지 / 없음 → 차선 주행
```

### 6) NMS 가 왜 필요한가

```mermaid
flowchart LR
    R["같은 주사위에<br/>후보 박스 5개<br/>0.91 · 0.88 · 0.80 · 0.62 · 0.55"] --> N1["점수 1등(0.91) 채택"]
    N1 --> N2["0.91 과 IoU>0.5 겹치는 박스 삭제"]
    N2 --> N3["남은 게 있으면 반복"]
    N3 --> RES["최종 박스 1개"]
```

### 7) 조정 손잡이 정리

| 증상 | 먼저 볼 것 | 손잡이 |
|---|---|---|
| 주사위가 있는데 못 잡음 | 점수가 낮게 나옴 | `--conf 0.3` → 그래도 안 되면 비슷한 조명/각도 사진 보강 |
| 없는데 잡음 (오검출) | 배경 오인 | `--conf` 올리기, **배경 사진(빈 라벨)** 추가 |
| 박스가 여러 개 겹침 | NMS | `iou` 낮추기 |
| 화면이 끊김 | 추론 시간(ms) | `--every 2` (2프레임마다 검출), ncnn 사용 |

### 8) 알고리즘 상세 ① — 레터박스 계산 (좌표를 어떻게 되돌리나)

카메라 320×240 을 모델 입력 320×320 에 **찌그러뜨리지 않고** 넣는 방법입니다.

```mermaid
flowchart TD
    A["원본 w=320, h=240"] --> B["배율 r = min(320/240, 320/320) = 1.0"]
    B --> C["새 크기 nw=320, nh=240"]
    C --> D["여백 px=(320-320)/2=0, py=(320-240)/2=40"]
    D --> E["위·아래 40px 회색(114) 채움 → 320×320"]
    E --> F["모델 출력 좌표 (cx, cy, w, h) 는 320×320 기준"]
    F --> G["원본 좌표 x = (cx - w/2 - px) / r<br/>y = (cy - h/2 - py) / r"]
```

```text
알고리즘 LETTERBOX(frame, S=320)
  r  ← min(S/h, S/w)                # 긴 쪽이 S 에 맞도록
  nw, nh ← round(w·r), round(h·r)
  px, py ← (S-nw)/2, (S-nh)/2       # 남는 칸의 절반씩
  img ← resize(frame, nw×nh) 후 사방에 px/py 만큼 (114,114,114) 패딩
  return img, r, px, py             # 나중에 좌표 복원에 사용
```

> 💡 **왜 회색 114?** 학습 때 ultralytics 가 같은 값으로 채웠기 때문입니다. 학습과 추론의 전처리가 다르면 성능이 떨어집니다.

### 9) 알고리즘 상세 ② — IoU (얼마나 겹치나)

```mermaid
flowchart LR
    A["박스 A"] --> I["교집합 넓이<br/>(겹친 부분)"]
    B["박스 B"] --> I
    A --> U["합집합 넓이<br/>= A + B − 교집합"]
    B --> U
    I --> R["IoU = 교집합 ÷ 합집합<br/>0 = 안 겹침, 1 = 완전 일치"]
    U --> R
```

```text
알고리즘 IOU(A, B)
  xx1 ← max(A.x1, B.x1);  yy1 ← max(A.y1, B.y1)
  xx2 ← min(A.x2, B.x2);  yy2 ← min(A.y2, B.y2)
  inter ← max(0, xx2-xx1) · max(0, yy2-yy1)
  return inter / (area(A) + area(B) − inter)
```

IoU 는 세 곳에서 쓰입니다: **NMS(중복 제거)**, **학습 손실(박스 위치)**, **mAP 채점(정답과 몇 % 겹쳐야 맞춘 걸로 볼지)**.

### 10) 알고리즘 상세 ③ — NMS 의사코드

```text
알고리즘 NMS(boxes, scores, iou_th=0.5)
  order ← scores 를 큰 순서로 정렬한 인덱스
  keep ← []
  while order 가 비어 있지 않음:
      i ← order[0]                      # 현재 1등
      keep.append(i)
      rest ← order[1:]
      order ← { j ∈ rest | IOU(i, j) ≤ iou_th }   # 1등과 많이 겹치는 것은 버림
  return keep
```

```mermaid
stateDiagram-v2
    [*] --> 정렬: 점수 내림차순
    정렬 --> 선택: 1등 박스 keep
    선택 --> 제거: 1등과 IoU>0.5 박스 삭제
    제거 --> 선택: 남은 후보 있음
    제거 --> [*]: 후보 없음
```

### 11) 알고리즘 상세 ④ — 학습 루프 의사코드

```text
알고리즘 TRAIN(model=yolo11n.pt, data, epochs=100, patience=15)
  best_map ← 0; 개선없음 ← 0
  for epoch = 1 .. epochs:
      if epoch > epochs − close_mosaic: mosaic 끔      # 마지막엔 실제 사진처럼
      for batch(16장) in train:
          imgs ← 증강(batch)                          # mosaic, 좌우반전, HSV
          pred ← model(imgs)                          # 2100 후보 × 16장
          정답배정 ← TaskAlignedAssigner(pred, 라벨)  # 어떤 후보가 어떤 정답을 맡을지
          loss ← 박스손실(CIoU+DFL) + 클래스손실(BCE)
          loss.backward(); optimizer.step()           # 가중치 조금 수정
      map ← 평가(model, val)
      if map > best_map: best_map ← map; best.pt 저장; 개선없음 ← 0
      else: 개선없음 += 1
      if 개선없음 ≥ patience: break                   # 조기 종료
  return best.pt
```

### 12) 채점 지표 쉽게 이해하기

```mermaid
flowchart TD
    P["모델 예측 박스"] --> Q{"정답 박스와<br/>IoU ≥ 0.5 ?"}
    Q -- 예 --> TP["TP 맞춤"]
    Q -- 아니오 --> FP["FP 헛검출"]
    GT["정답인데 예측 없음"] --> FN["FN 놓침"]
    TP & FP --> PR["Precision = TP/(TP+FP)<br/>잡은 것 중 진짜 비율"]
    TP & FN --> RC["Recall = TP/(TP+FN)<br/>진짜 중 잡은 비율"]
    PR & RC --> AP["conf 를 0→1 바꾸며 P-R 곡선 → 아래 넓이 = AP"]
    AP --> M50["mAP50: IoU 0.5 기준 평균"]
    AP --> M95["mAP50-95: IoU 0.5~0.95 10단계 평균 (더 엄격)"]
```

| 지표 | 낮으면 의미 | 대처 |
|---|---|---|
| Precision ↓ | 없는 걸 자꾸 잡음 | 배경 사진 추가, conf ↑ |
| Recall ↓ | 있는 걸 놓침 | 다양한 각도/거리 사진 추가, conf ↓ |
| mAP50-95 ↓ (mAP50 은 괜찮음) | 박스 위치가 대충 | 라벨 박스를 물체에 딱 맞게 다시 그리기 |

### 13) 전체 단계 요약 (단계도)

```mermaid
flowchart TD
    S1["① 수집<br/>01_collect_drive.py<br/>50~100장 + 배경 10~20%"] --> S2["② 라벨링<br/>02_label.py<br/>클래스 cx cy w h"]
    S2 --> S3["③ 분할<br/>train/val/test<br/>같은 영상 프레임은 같은 쪽"]
    S3 --> S4["④ 학습<br/>yolo11n 전이학습"]
    S4 --> S5{"⑤ 검증<br/>mAP50 ≥ 0.70?"}
    S5 -- 아니오 --> S1
    S5 -- 예 --> S6["⑥ 변환<br/>onnx / ncnn"]
    S6 --> S7["⑦ 배포<br/>라즈봇 models/"]
    S7 --> S8["⑧ 주행 테스트<br/>04_drive_onnx.py"]
    S8 --> S9{"현장에서<br/>잘 잡히나?"}
    S9 -- 아니오 --> S1
    S9 -- 예 --> DONE["완료 → 클래스 추가(멀티 클래스)"]
```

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
(5차시 미션 주행: `day5_mission/` 폴더 — `05_day5_basic.py` 기본판, `06_day5_thread.py` 쓰레드판, 자세한 내용은 `day5_mission/README.md`)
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

> 📗 **체계 정리판:** 파일별 역할·함수·변수, config.yaml 해설, 단일/멀티 클래스 제작, 성능 향상 레시피는 [new-Readme.md](new-Readme.md) 에 있습니다.

---

## 📷 OpenCV 이미지 읽기 · 저장 · 화면 표시 — `00` · `01` · `02` 기준

사진 수집(00 · 01)과 라벨링(02)에서 쓰는 OpenCV 함수는 거의 아래 네 가지입니다.

| 하는 일 | 함수 | 00 캡처 | 01 수집 | 02 라벨링 |
|---|---|---|---|---|
| 카메라에서 한 장 읽기 | `cap.read()` | ✅ | ✅ (`drive_hooks.py`) | — |
| 파일에서 사진 읽기 | `cv2.imread()` | — | — | ✅ |
| 사진 파일로 저장 | `cv2.imwrite()` | ✅ SPACE | ✅ SPACE / C | ✅ 미리보기 |
| 창에 띄우기 | `cv2.imshow()` + `cv2.waitKey()` | ✅ | ✅ (자율주행 소스가 띄움) | ✅ |

```mermaid
flowchart LR
    A["cap.read()<br/>카메라 → frame"] --> B["cv2.imwrite()<br/>data/raw/*.jpg 저장"]
    A --> C["frame.copy() 에 글자·플래시<br/>→ cv2.imshow()"]
    B -->|scp 로 PC 복사| D["cv2.imread()<br/>jpg → 이미지 배열"]
    D --> E["박스 그리기 → cv2.imshow()<br/>라벨링 창"]
    D --> F["박스 그리기 → cv2.imwrite()<br/>reports/label_preview/"]
```

### 1) `cap.read()` — 카메라에서 한 장 읽기

```python
# 00_capture_raspbot.py  (줄 139~177)
cap = cv2.VideoCapture(args.camera)              # 0 = 첫 번째 카메라
if not cap.isOpened():
    raise SystemExit("[ERROR] Cannot open the camera ...")
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)           # 320x240 요청
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
for _ in range(10):                              # 처음 몇 장은 노출이 불안정 → 버리기
    cap.read()

ok, frame = cap.read()                           # 매 프레임
if not ok:                                       # 실패해도 종료하지 않고 다시 시도
    time.sleep(0.1)
    continue
if frame.shape[1] != 320 or frame.shape[0] != 240:   # shape = (높이, 너비, 3)
    frame = cv2.resize(frame, (320, 240), interpolation=cv2.INTER_AREA)   # resize 는 (너비, 높이)
...
cap.release()                                    # finally 에서 반드시 해제
```

| 항목 | 내용 |
|---|---|
| 인풋 | 없음 |
| 아웃풋 | `(ok, frame)` — `ok` 는 `True`/`False`, `frame` 은 **BGR** `numpy` 배열 `(240, 320, 3)` `uint8` |
| 실패하면 | `ok=False`, `frame=None` → `frame.shape` 를 부르면 에러이므로 **`ok` 먼저 확인** |

**01 은 어떻게 원본을 얻나?** — `drive_hooks.py` 의 `RememberingCamera` (줄 30~45)

```python
class RememberingCamera:
    def read(self):
        ok, frame = self._cap.read()
        if ok:
            self.last_frame = frame.copy()       # ROI 선·글자가 그려지기 전 '원본'을 기억
        return ok, frame
```

자율주행 소스는 `frame` 위에 ROI 선과 글자를 그립니다. 그래서 01 은 `cap.read()` 를 감싸서 **그리기 전 원본**을 `last_frame` 에 복사해 두고, SPACE 를 누르면 그것을 저장합니다 (`01_collect_drive.py:106`).

### 2) `cv2.imwrite()` — 사진 저장

```python
# 00_capture_raspbot.py  (줄 191~193)
if key == KEY_SPACE:
    path = make_filename(out)                    # raspbot/20261201-1201-22.jpg
    cv2.imwrite(str(path), frame)                # ★ 원본 frame 저장 (화면용 view 가 아님)

# 01_collect_drive.py  (줄 106~114)
frame = g["cap"].last_frame                      # 그리기 전 원본
cv2.imwrite(str(path), frame)

# 02_label.py  (줄 398~404) — 박스를 그린 확인용 미리보기
im = cv2.imread(str(img))
draw_box(im, ...)
cv2.imwrite(str(prev / img.name), im)            # reports/label_preview/*.jpg
```

| 항목 | 내용 |
|---|---|
| 인풋 | `cv2.imwrite(경로, 이미지)` — 경로는 **문자열** (`Path` 는 `str(path)` 로 바꾸기) |
| 아웃풋 | `True` / `False` (폴더가 없으면 에러 없이 `False` → 그래서 `mkdir(parents=True, exist_ok=True)` 를 먼저 함) |
| 형식 | **확장자로 결정** — `.jpg`(작음, 이 폴더 기본) · `.png`(무손실, 큼) |
| 파일 이름 | `make_filename()` 이 `YYYYMMDD-HHMM-SS.jpg`, 같은 초면 `-2`, `-3` … 을 붙여 **덮어쓰기 방지** |

> ⚠ **화면용과 저장용을 나누는 이유:** 00 은 `view = frame.copy()` 에 플래시·글자를 그리고, 저장은 `frame` 으로 합니다.
> 글자나 선이 찍힌 사진으로 학습하면 YOLO 가 그 글자까지 배워 버립니다.

### 3) `cv2.imread()` — 파일에서 사진 읽기

```python
# 02_label.py  LabelTool.load()  (줄 152~161)
self.img = cv2.imread(str(self.images[self.idx]))
if self.img is None:                             # ★ 없는 파일 · 깨진 파일이면 에러가 아니라 None
    print(f"  [WARN] 읽을 수 없는 사진: ...")
    return False                                 # goto() 가 그 사진을 목록에서 빼고 넘어감
h, w = self.img.shape[:2]                        # 높이, 너비
```

| 항목 | 내용 |
|---|---|
| 인풋 | `cv2.imread(경로)` — 기본은 컬러(BGR 3채널). 흑백으로 읽으려면 `cv2.imread(경로, cv2.IMREAD_GRAYSCALE)` |
| 아웃풋 | 이미지 배열 `(H, W, 3)` 또는 **`None`** |
| 주의 | 실패해도 **예외가 안 남** → 반드시 `is None` 확인. 경로에 한글이 있으면 Windows 에서 `None` 이 나올 수 있음 |

`cap.read()` 와 `cv2.imread()` 는 같은 모양의 배열(BGR `(H, W, 3)`)을 돌려주므로, 그 다음 처리(그리기 · 저장 · YOLO)는 똑같이 쓸 수 있습니다.

### 4) `cv2.imshow()` + `cv2.waitKey()` — 창에 띄우고 키 읽기

```python
# 00_capture_raspbot.py  (줄 149, 183~201)
cv2.namedWindow(WIN, cv2.WINDOW_AUTOSIZE)                    # 창을 먼저 만들어야 트랙바를 붙일 수 있음
...
view = frame.copy()                                          # 원본은 저장용으로 남김
if time.time() < flash_until:                                # 저장 직후 0.15초 하얗게
    view = cv2.addWeighted(view, 0.5, view * 0 + 255, 0.5, 0)
cv2.imshow(WIN, np.vstack([view, info_panel(...)]))          # 영상 아래에 안내 패널 붙여서 한 창에

key = cv2.waitKey(1) & 0xFF                                  # ★ imshow 뒤에 꼭 — 화면 갱신 + 키 읽기
if key == 27:   break                                        # ESC
if key == 32:   ... imwrite ...                              # SPACE
if cv2.getWindowProperty(WIN, cv2.WND_PROP_VISIBLE) < 1:     # 창 X 버튼으로 닫았을 때
    break
...
cv2.destroyAllWindows()

# 02_label.py  run() · render()  (줄 213~218, 238~248)
canvas = np.full((PANEL_H + vh, max(vw, 720), 3), 25, np.uint8)   # 어두운 바탕
canvas[PANEL_H:, :vw] = vis                                       # 아래쪽에 사진 붙이기
cv2.imshow(WIN, canvas)
cv2.setMouseCallback(WIN, self.on_mouse)                          # 마우스 드래그 = 박스
key = cv2.waitKey(20) & 0xFF                                      # 20ms 대기 (CPU 덜 씀)
if key == 255:                                                    # 아무 키도 안 눌림
    ...
```

| 함수 | 인풋 | 뜻 · 주의 |
|---|---|---|
| `cv2.imshow(창이름, img)` | 창 이름, 이미지 | 같은 이름이면 **같은 창을 덮어씀**. 이미지 크기 그대로 표시 (`WINDOW_AUTOSIZE`) |
| `cv2.waitKey(ms)` | `1`(00 · 실시간), `20`(02 · 라벨링) | 눌린 키 코드. `& 0xFF` 후 **없으면 `255`**. **이게 불려야 창이 실제로 그려짐** |
| `cv2.namedWindow(창이름, flag)` | `WINDOW_AUTOSIZE` | 트랙바(00) · 마우스 콜백(02)을 붙이려면 먼저 만들어야 함 |
| `cv2.getWindowProperty(창, WND_PROP_VISIBLE)` | | `< 1` 이면 사용자가 창을 닫음 → 루프 종료 |
| `cv2.destroyAllWindows()` | | 모든 창 닫기 (`finally` 에서) |
| `np.vstack([a, b])` | 너비 · 채널 수가 같은 이미지 | 위아래로 붙여 한 창에 표시 (00 의 영상 + 안내 패널) |

> ⚠ **`imshow` 가 안 될 때**
> 1. `No display` 에러 → SSH 로만 접속한 상태. 00 · 01 은 **VNC 나 모니터**에서 실행 (`has_display()` 가 먼저 검사).
> 2. 라즈베리파이 OS(Wayland)에서 창이 안 뜸 → 00 · 01 맨 위의 `os.environ.setdefault("QT_QPA_PLATFORM", "xcb")` 가 해결.
> 3. 창이 회색으로 멈춤 → `waitKey` 를 안 불렀음.
> 4. 키가 안 먹음 → 창을 **한 번 클릭**해서 포커스를 준 뒤 누르기.

### 한눈에 정리

| | `cap.read()` | `cv2.imread()` | `cv2.imwrite()` | `cv2.imshow()` |
|---|---|---|---|---|
| 방향 | 카메라 → 배열 | 파일 → 배열 | 배열 → 파일 | 배열 → 화면 |
| 돌려주는 값 | `(ok, frame)` | 배열 또는 `None` | `True`/`False` | 없음 |
| 실패 확인 | `if not ok` | `if img is None` | 반환값 / 폴더 먼저 만들기 | `waitKey` 빠졌는지 |
| 이 폴더 | 00:170, `drive_hooks.py`:41 | 02:153, 02:398 | 00:193, 01:114, 02:404 | 00:186, 02:218 |

---

## 🧰 부록 — 이 폴더에서 쓰는 리눅스 · 파이썬 기본 명령어

> **어디서 치는 명령인지 먼저 확인하세요.**
> `pi@raspbot:~ $` = 🚗 라즈봇 터미널 (VNC 터미널 또는 `ssh` 접속 후) · `Mac ~ %` = 💻 Mac 터미널 · `PS C:\>` = 💻 Windows PowerShell
> 이 표에서 `<RASPBOT_IP>` 는 라즈봇 주소입니다 (수업 핫스팟 EDU?? 기본값 `192.168.1.11`, 라즈봇에서 `hostname -I` 로 확인).

```mermaid
flowchart LR
    A["🚗 라즈봇<br/>00 · 01 사진 수집<br/>data/raw/*.jpg"] -->|"scp (PC 에서 실행)"| B["💻 PC<br/>02 라벨링 · 03 학습<br/>models/best.onnx"]
    B -->|"scp (PC 에서 실행)"| C["🚗 라즈봇<br/>04 주행 테스트"]
```

### A. 리눅스 기본 명령어 (라즈봇 · Mac 공통)

**폴더 · 파일**

| 명령 | 뜻 | 이 폴더에서의 예 |
|---|---|---|
| `pwd` | 지금 있는 폴더 경로 | `/home/pi/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot` |
| `cd 폴더` | 폴더 이동 (`cd ..` 위로, `cd ~` 홈, `cd -` 방금 전) | `cd ~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot` |
| `ls` · `ls -l` · `ls -a` | 목록 · 자세히(크기·날짜) · 숨김 파일 포함 (`.venv` 는 `-a` 로만 보임) | `ls models` → `best.onnx` 있는지 |
| `ls 폴더 \| wc -l` | 파일 개수 세기 | `ls data/raw/*.jpg \| wc -l` → 찍은 사진 수 |
| `mkdir -p 폴더` | 폴더 만들기 (중간 폴더까지) | `mkdir -p models` |
| `cp` · `cp -r` | 파일 · 폴더 복사 | `cp config.yaml config_backup.yaml` |
| `mv` | 이동 · 이름 바꾸기 | `mv ~/best.onnx models/` |
| `rm` · `rm -r` | 파일 · 폴더 삭제 (**휴지통 없음!**) | `rm data/raw/20261201-1201-22.jpg` (흔들린 사진) |
| `du -sh 폴더` | 폴더 용량 | `du -sh data/raw` |
| `unzip 파일.zip -d 폴더` | 압축 풀기 | `unzip dice_model_20261203-1618.zip -d models/` |

**파일 내용 보기 · 고치기**

| 명령 | 뜻 | 예 |
|---|---|---|
| `cat 파일` | 내용 전체 출력 | `cat config.yaml` (클래스 이름 확인) |
| `head -n 5 파일` · `tail -n 5 파일` | 앞 · 뒤 5줄 | `tail -n 5 data/raw/capture_log.csv` (마지막 사진의 카메라 설정) |
| `less 파일` | 넘겨 보기 (`q` 종료, `/글자` 검색) | `less reports/label_check.md` |
| `nano 파일` | 터미널 편집기 — `Ctrl+O` → `Enter` 저장, `Ctrl+X` 종료 | `nano config.yaml` |
| `grep 글자 파일` | 글자가 들어 있는 줄 찾기 | `grep -n classes config.yaml` |

**프로그램 · 장치 · 상태 (주로 🚗 라즈봇)**

| 명령 | 뜻 | 언제 |
|---|---|---|
| `Ctrl+C` | 실행 중인 프로그램 멈추기 | 00 · 01 · 04 종료 (01 은 멈춰도 저장 개수 · scp 명령을 출력) |
| `ps aux \| grep python` | 실행 중인 파이썬 찾기 | "Cannot open the camera" → 이전 실행이 카메라를 잡고 있는지 |
| `kill PID` · `pkill -f 이름` | 프로그램 강제 종료 | `pkill -f 01_collect_drive.py` |
| `ls /dev/video*` | 카메라 장치 확인 | `/dev/video0` 이 있어야 함 |
| `sudo i2cdetect -y 1` | I2C 장치 확인 | 서보 · 부저가 안 움직일 때 (Raspbot 보드는 `2b`) |
| `df -h` · `free -h` | SD 카드 · 메모리 남은 양 | 사진이 안 저장될 때 (SD 카드 꽉 참) |
| `htop` (`q` 종료) | CPU · 메모리 실시간 | 04 에서 YOLO 가 CPU 를 얼마나 쓰나 |
| `vcgencmd measure_temp` | CPU 온도 | 80°C 넘으면 느려짐 → 04 에서 `--every 3` 이상 |
| `echo $DISPLAY` | 화면 연결 여부 | 비어 있으면 SSH 전용 → 00 · 01 의 "No display" 오류. **VNC 터미널에서 실행** |
| `sudo reboot` · `sudo poweroff` | 재부팅 · 끄기 | 전원 뽑기 전에 반드시 `poweroff` |

**편하게 쓰는 키**

| 키 | 뜻 |
|---|---|
| `Tab` | 파일 · 폴더 이름 자동 완성 (`cd ~/Ras` + `Tab`) — 긴 경로 오타 방지 |
| `↑` · `↓` | 이전에 친 명령 다시 불러오기 |
| `Ctrl+L` (또는 `clear`) | 화면 지우기 |
| `Ctrl+R` | 예전 명령 검색 (`Ctrl+R` → `scp` 입력) |

### B. 원격 접속 · 파일 옮기기 (💻 PC 에서 실행)

```bash
ssh pi@<RASPBOT_IP>
```

| 명령 (PC 에서) | 뜻 |
|---|---|
| `ssh pi@<RASPBOT_IP>` | 라즈봇에 원격 접속 (안 되면 `ssh pi@raspbot.local`). 끝낼 때 `exit` |
| `scp -r pi@<RASPBOT_IP>:~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot/data/raw ./data/` | 🚗 → 💻 **01 에서 찍은 사진 가져오기** (02 전에) |
| `scp -r pi@<RASPBOT_IP>:~/Desktop/raspbot/raspbot ./data/raw/` | 🚗 → 💻 00 으로 찍은 사진 가져오기 |
| `scp models/best.onnx pi@<RASPBOT_IP>:~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot/models/` | 💻 → 🚗 **학습한 모델 보내기** (04 전에) |
| `scp export/dice_model_*.zip pi@<RASPBOT_IP>:~/` | 💻 → 🚗 압축 파일 통째로 보내기 (라즈봇에서 `unzip`) |

> 💡 `scp` 규칙: `scp 보낼것 받을곳`. 앞쪽이 라즈봇(`pi@IP:경로`)이면 가져오기, 뒤쪽이 라즈봇이면 보내기. 폴더는 `-r`.
> Windows PowerShell 에서도 `ssh` · `scp` 명령이 똑같이 됩니다 (경로 구분자만 `\`).
> ⚠ `ssh` 로만 접속한 터미널에는 화면이 없어 00 · 01 · 02 의 창(`imshow`)이 뜨지 않습니다. 사진 수집은 **VNC 화면의 터미널**에서 하세요.

### C. 파이썬 · pip 기본 명령어

**실행 · 확인**

| 명령 | 뜻 | 예 |
|---|---|---|
| `python3 --version` | 파이썬 버전 (PC 는 **3.12** 권장) | Windows 는 `py -3.12 --version` |
| `python3 파일.py` | 실행 (🚗 라즈봇은 `python3`, 💻 PC 가상환경 안에서는 `python`) | `python3 01_collect_drive.py` |
| `python3 파일.py --help` | 그 파일의 옵션 목록 보기 (argparse) | `python 02_label.py --help` |
| `python3 -c "코드"` | 한 줄 실행 — 설치 확인용 | `python3 -c "import cv2; print(cv2.__version__)"` |
| `which python` (Win: `where python`) | 지금 어느 파이썬이 실행되나 | `.venv` 안의 파이썬인지 확인 |
| `python3` (아무것도 없이) | 대화형 모드 — `exit()` 또는 `Ctrl+D` 로 종료 | `import cv2` 를 직접 쳐 보기 |

**이 폴더 파일의 옵션 모음**

| 어디서 | 명령 | 뜻 |
|---|---|---|
| 🚗 | `python3 00_capture_raspbot.py --pan 95 --tilt 0` | 서보 시작 각도 지정 |
| 🚗 | `python3 00_capture_raspbot.py --out dice` | `./dice/` 에 저장 (`--camera 1` 로 카메라 번호 변경) |
| 🚗 | `python3 01_collect_drive.py --out dice` | `./dice/` 에 저장 (기본 `data/raw/`) |
| 💻 | `python 02_label.py` | 복사 + 라벨링 + 점검 |
| 💻 | `python 02_label.py --check` · `--fix` | 점검만 · 점검 + 잘못된 좌표 자동 정리 |
| 💻 | `python 03_train_export.py --epochs 50` | 학습 반복 수 지정 (기본은 `config.yaml`) |
| 💻 | `python 03_train_export.py --only-export` | 학습 없이 변환 · 압축만 |
| 🚗 | `python3 04_drive_onnx.py --conf 0.3 --every 2` | 검출 기준 점수 · YOLO 실행 간격 |
| 🚗 | `python3 04_drive_onnx.py --no-stop` | 주사위를 봐도 멈추지 않고 박스만 표시 |

**가상환경 (💻 PC)** — 자세한 설치는 위의 [0. Windows](#0--windows-pc-준비--python-312-가상환경--requirementstxt) · [0-1. Mac](#0-1--mac-pc-준비--python-312-가상환경--requirementstxt) 참고

| 명령 | 뜻 |
|---|---|
| `python3.12 -m venv .venv` (Win: `py -3.12 -m venv .venv`) | 가상환경 만들기 (처음 한 번) |
| `source .venv/bin/activate` (Win: `.\.venv\Scripts\Activate`) | 켜기 → 프롬프트 앞에 `(.venv)` 가 보이면 성공 |
| `deactivate` | 끄기 |
| 폴더째 지우고 다시 만들기 (`rm -rf .venv`) | 패키지가 꼬였을 때 |

**pip — 패키지 설치**

| 명령 | 뜻 |
|---|---|
| `pip install -r requirements.txt` | 💻 PC 용 목록 한 번에 설치 (ultralytics · opencv · onnx …) |
| `pip install --prefer-binary --break-system-packages -r requirements-pi.txt` | 🚗 라즈봇용 (Bookworm 시스템 파이썬은 이 플래그가 있어야 설치됨) |
| `sudo apt install -y python3-opencv python3-smbus` | 🚗 cv2 · I2C 는 apt 로 설치하는 것이 가장 안정적 |
| `pip list` · `pip show 패키지` | 설치된 목록 · 버전과 위치 |
| `pip install --upgrade 패키지` | 최신 버전으로 |
| `python -m pip install --upgrade pip` | pip 자체 업데이트 |

**자주 보는 오류**

| 오류 메시지 | 원인 → 해결 |
|---|---|
| `No module named 'cv2'` | 패키지가 없는 파이썬으로 실행 → 가상환경 켰는지(`(.venv)`), `which python` 확인 |
| `externally-managed-environment` | 🚗 라즈봇 시스템 파이썬 → `--break-system-packages` 붙이거나 apt 로 설치 |
| `[ERROR] No display` | SSH 터미널에서 실행 → VNC 화면의 터미널에서 실행 |
| `Cannot open the camera` | 다른 프로그램이 카메라 사용 중 → `ps aux \| grep python` → `kill PID` |
| `Permission denied` | 권한 없음 → 장치 접근은 `sudo`, 스크립트는 `chmod +x 파일` |
| `No such file or directory` | 경로 오타 · 다른 폴더에 있음 → `pwd` · `ls` 로 위치 확인, `Tab` 자동 완성 사용 |

### D. 라즈베리파이 설정 (raspi-config)

```bash
sudo raspi-config
```

방향키로 이동, `Enter` 선택, `Tab` 으로 `<Finish>` 이동. 메뉴 이름은 OS 버전에 따라 조금 다를 수 있습니다.

| 하고 싶은 것 | 메뉴 경로 | 이 폴더와의 관계 |
|---|---|---|
| **I2C 켜기** | `3 Interface Options` → `I2C` → `Yes` | **필수** — 서보(00) · 부저(01) · 모터(04) 가 I2C 로 동작 |
| **VNC 켜기** | `3 Interface Options` → `VNC` → `Yes` | **필수** — 00 · 01 의 카메라 창(`imshow`)을 PC 에서 보기 |
| SSH 켜기 | `3 Interface Options` → `SSH` → `Yes` | `ssh` · `scp` 로 사진 · 모델 주고받기 |
| 비밀번호 바꾸기 | `1 System Options` → `S3 Password` | 입력해도 화면에 안 보임. 명령으로는 `passwd` |
| hostname(기기 이름) | `1 System Options` → `S4 Hostname` | 영문 소문자 · 숫자 · `-` 만. 예) `raspbot-07` → `ssh pi@raspbot-07.local` |
| Wi-Fi 국가 | `5 Localisation Options` → `L4 WLAN Country` → `KR` | 비어 있으면 Wi-Fi 가 막힘 (`wifi_setup.sh` 가 자동으로 `KR` 설정) |
| 시간대 | `5 Localisation Options` → `L2 Timezone` → `Asia/Seoul` | 사진 파일 이름(`20261201-1201-22.jpg`)의 시각이 맞게 |
| SD 카드 전체 사용 | `6 Advanced Options` → `A1 Expand Filesystem` | 새로 구운 SD 카드 — 사진이 많으면 공간 부족 |
| 적용 | `<Finish>` → 재부팅 `Yes` (또는 `sudo reboot`) | I2C · hostname 은 재부팅 후 적용 |

**설정 확인 명령**

| 명령 | 정상일 때 |
|---|---|
| `ls /dev/i2c*` | `/dev/i2c-1` 이 보임 (I2C 켜짐) |
| `sudo i2cdetect -y 1` | 표에 `2b` (Raspbot 보드) |
| `ls /dev/video*` | `/dev/video0` (카메라) |
| `hostname` · `hostname -I` | 기기 이름 · IP 주소 |
| `cat /etc/os-release \| grep VERSION` | `12 (bookworm)` — `wifi_setup.sh` 는 Bookworm 이상 필요 |
| `timedatectl` | `Time zone: Asia/Seoul` |

> 💡 팀마다 hostname 을 다르게 (`raspbot-01`, `raspbot-02` …) 해 두면 같은 Wi-Fi 에 여러 대가 있어도 `ssh pi@raspbot-01.local` 로 구분해 접속할 수 있습니다.

### E. Wi-Fi 설정 — `tools/wifi_setup.sh`

Bookworm 부터는 Wi-Fi 를 **NetworkManager** 가 관리하므로, 예전 방식(`wpa_supplicant.conf` 수정 → `wpa_cli reconfigure`)은 `FAIL` 이 납니다.
저장소의 `tools/wifi_setup.sh` 는 `nmcli` 를 대신 쳐 주는 메뉴형 스크립트입니다.

```mermaid
flowchart LR
    A["평소<br/>Raspbot 핫스팟 EDU??<br/>(인터넷 없음)"] -->|"메뉴 1: 휴대폰 핫스팟 추가<br/>→ 지금 연결 y"| B["휴대폰 핫스팟<br/>(인터넷 됨)<br/>apt · pip 설치"]
    B -->|"메뉴 3: [핫스팟] 프로필 선택"| A
```

**스크립트 가져오기** — 저장소가 라즈봇에 이미 있으면 그대로 쓰고, 없으면 PC 에서 복사합니다.

```bash
sudo bash ~/Raspbot-v2-self-driving-car/tools/wifi_setup.sh
```

```bash
scp tools/wifi_setup.sh pi@<RASPBOT_IP>:~/
```

(위의 `scp` 는 💻 PC 의 저장소 폴더에서 실행 → 라즈봇에서 `sudo bash ~/wifi_setup.sh`)

**메뉴 (인자 없이 실행)** — 맨 위에 현재 상태(장치 · 연결 프로필 · IP · 인터넷 연결 여부)가 먼저 표시됩니다.

| 번호 | 하는 일 | 설명 |
|---|---|---|
| `1` | 주변 Wi-Fi 검색해서 추가 | **처음이면 이것.** 신호 센 순서로 목록 → 번호 선택 → 비밀번호 두 번 → 우선순위 → "지금 연결할까요?" (`h` = 숨김 SSID 직접 입력, `r` = 다시 검색) |
| `2` | 저장된 Wi-Fi 목록 | 프로필 이름 · SSID · 우선순위 · 자동연결 · `[핫스팟]` / `● 연결됨` 표시 |
| `3` | 저장된 Wi-Fi 로 지금 전환 | 번호 선택 → 최대 40초 연결 시도 |
| `4` | 우선순위 바꾸기 | **숫자가 클수록 먼저** 연결 (부팅할 때 · 지금 Wi-Fi 가 끊겼을 때) |
| `5` | 저장된 Wi-Fi 삭제 | 한 번 더 확인 후 삭제 |
| `6` | 예전 `wpa_supplicant.conf` 가져오기 | 옛 설정 파일의 `network={...}` 를 NetworkManager 프로필로 변환 |
| `7` | 핫스팟(AP) 자동 시작 켜기/끄기 | 부팅할 때 EDU?? 핫스팟을 켤지 말지 (다음 부팅부터 적용) |
| `q` | 종료 | |

**명령줄로 바로 실행 (메뉴 없이)**

| 명령 | 뜻 |
|---|---|
| `sudo bash wifi_setup.sh status` | 현재 연결 상태 · IP · 인터넷 확인 |
| `sudo bash wifi_setup.sh list` | 저장된 Wi-Fi 목록 |
| `sudo bash wifi_setup.sh add "SSID" "비밀번호" 20` | 저장만 (우선순위 20, 생략하면 10). **지금 연결은 끊지 않음** |
| `sudo bash wifi_setup.sh add "SSID"` | 비밀번호 없는(개방형) Wi-Fi 저장 |
| `sudo bash wifi_setup.sh connect "프로필이름"` | 저장된 Wi-Fi 로 지금 전환 (이름은 `list` 의 "프로필 이름") |
| `sudo bash wifi_setup.sh delete "프로필이름"` | 삭제 |
| `sudo bash wifi_setup.sh import` | 예전 `wpa_supplicant.conf` 가져오기 |
| `sudo bash wifi_setup.sh help` | 도움말 |
| `sudo WIFI_IFACE=wlan1 bash wifi_setup.sh` | USB 무선랜 등 다른 장치 사용 (기본 `wlan0`, 국가는 `WIFI_COUNTRY` 기본 `KR`) |

**스크립트가 알아서 해 주는 것**

- `sudo` 없이 실행해도 스스로 `sudo` 로 다시 실행합니다.
- Wi-Fi 국가 코드가 비어 있으면 `KR` 로 설정하고, Wi-Fi 가 꺼져(`rfkill`) 있으면 켭니다.
- 같은 SSID 가 이미 저장돼 있으면 새로 만들지 않고 **수정**합니다.
- 비밀번호는 **8~63자** 인지 검사하고, WPA3 전용 Wi-Fi 는 자동으로 맞춰 줍니다.

> ⚠ **Wi-Fi 를 바꾸면 지금 SSH 연결이 끊깁니다.**
> 스크립트가 "지금 Wi-Fi 로 SSH 접속 중" 이라고 경고하고 한 번 더 묻습니다. `y` 를 누르면 전환은 백그라운드에서 진행되고 결과는 `/var/log/wifi_setup_last.log` 에 남습니다.
> → 노트북도 **같은 Wi-Fi(휴대폰 핫스팟)** 에 연결한 뒤 `ssh pi@<hostname>.local` 로 다시 접속하세요. 연결에 실패하면 저장된 다른 Wi-Fi 로 자동으로 다시 붙습니다.
> 가장 안전한 방법은 **VNC 화면의 터미널이나 모니터 · 키보드**에서 실행하는 것입니다.

> ⚠ 메뉴 `7` 로 핫스팟 자동 시작을 끄면, 다음 부팅부터 EDU?? 가 켜지지 않습니다. 자동 연결되는 일반 Wi-Fi 가 하나도 없으면 **원격 접속할 방법이 없어지므로** 스크립트가 경고합니다 — 메뉴 `1` 로 Wi-Fi 를 먼저 추가하세요.

**잘 안 될 때**

| 증상 | 확인 |
|---|---|
| `NetworkManager 가 동작하지 않습니다` | Bookworm 인데 꺼져 있으면 `sudo systemctl enable --now NetworkManager`. Bullseye 이전 OS 는 이 스크립트 대신 예전 방식 |
| `무선 장치 'wlan0' 를 찾을 수 없습니다` | `nmcli device status` 로 장치 이름 확인 → `WIFI_IFACE=...` 로 지정 |
| 목록에 휴대폰 핫스팟이 안 보임 | 휴대폰 핫스팟을 **2.4GHz** (또는 "호환성 우선") 로 설정 → `r` 로 다시 검색 |
| `연결 실패` | 비밀번호 · SSID 대소문자 · 거리 확인 → `sudo bash wifi_setup.sh status` |
| 연결은 됐는데 `pip` 가 안 됨 | `ping -c 3 8.8.8.8` (인터넷) → `ping -c 3 google.com` (DNS) 순서로 확인 |
