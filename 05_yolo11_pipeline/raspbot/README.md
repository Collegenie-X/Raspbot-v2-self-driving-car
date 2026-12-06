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
