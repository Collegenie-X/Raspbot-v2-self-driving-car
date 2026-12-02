# 🏁 YOLO11 끝판 가이드 — 원리부터 라즈봇 자율주행까지

> 이 문서는 [README.md](README.md) 의 01→02→03→04 실습을 **"왜 그렇게 하는지"** 까지 끝까지 파고드는 심화 교재입니다.
> 마인드맵 · 단계도 · 순서도 · 시퀀스도 · 상태도 · 알고리즘 의사코드 · 표 로 구성했습니다.
> 대상 코드: `01_collect_drive.py`, `02_label.py`, `03_train_export.py`, `04_drive_onnx.py`, `day5_common.py`, `05_day5_basic.py`, `06_day5_thread.py`, `config.yaml`

---

## 📚 목차

| Part | 제목 | 핵심 질문 |
|---|---|---|
| 0 | 전체 마인드맵 | YOLO 와 raspbot 폴더를 이루는 모든 것은? |
| 1 | 컴퓨터 비전 지도 | 분류·검출·분할은 어떻게 다른가? |
| 2 | 객체 인식의 역사 | Haar → R-CNN → YOLO 로 왜 넘어왔나? |
| 3 | YOLO 핵심 아이디어 | "한 번만 본다"는 정확히 무슨 뜻인가? |
| 4 | YOLO11 아키텍처 해부 | Backbone·Neck·Head 안에는 무엇이 있나? |
| 5 | 텐서 모양 추적 | 320×240 사진이 어떻게 2100개 후보가 되나? |
| 6 | 📂 raspbot 폴더 전체 지도 | 어떤 파일이 무엇을 부르나? |
| 7 | 📂 `00_capture_raspbot.py` | 단독 캡처 도구는 어떻게 도나? |
| 8 | 📂 `01_collect_drive.py` + `drive_hooks.py` | 원본 주행 코드를 고치지 않고 어떻게 끼워 넣나? |
| 9 | 데이터 수집 전략 | 어떤 사진을 몇 장 찍어야 하나? |
| 10 | 📂 `02_label.py` | 박스는 어떻게 그려야 정답인가? |
| 11 | 데이터셋 구조와 분할 | train/val/test 는 왜, 어떻게 나누나? |
| 12 | 데이터 증강 | mosaic 는 왜 쓰고, 무엇을 조심하나? |
| 13 | 📂 `03_train_export.py` · `config.yaml` | 6단계는 어떤 순서로 도나? |
| 14 | 학습의 원리 | 손실·정답배정·학습률은 어떻게 돌아가나? |
| 15 | 하이퍼파라미터 | 어떤 값을 바꾸면 무엇이 달라지나? |
| 16 | 평가 지표 | mAP·P·R·혼동행렬은 어떻게 읽나? |
| 17 | 학습 그래프 읽기 | 과적합을 어떻게 알아보나? |
| 18 | 모델 변환 | .pt → .onnx / ncnn 에서 무슨 일이? |
| 19 | 📂 `04_drive_onnx.py` | 메인 루프 한 바퀴는 어떤 순서인가? |
| 20 | 후처리 알고리즘 심화 | 숫자로 따라가는 좌표 복원·NMS |
| 21 | 📂 `day5_common.py` | 검출 → 이벤트 → 명령은 어떻게 이어지나? |
| 22 | 📂 MissionFSM | 신호등·장애물·주차 상태는 어떻게 바뀌나? |
| 23 | 📂 `05_day5_basic.py` vs `06_day5_thread.py` | 단일 루프와 스레드는 무엇이 다른가? |
| 24 | 속도 최적화 | 라즈베리파이 5 에서 FPS 를 올리려면? |
| 25 | 트러블슈팅 결정 트리 | 안 될 때 어디부터 보나? |
| 26 | 학생 과제 | 스스로 확장해 볼 것들 |
| 27 | 용어집 | 헷갈리는 단어 총정리 |
| 28 | FAQ | 자주 묻는 질문 |
| 29 | 최종 체크리스트 | 수업 전·중·후 점검표 |

> 📂 표시 = raspbot 폴더의 실제 파일을 해부하는 Part

---

# Part 0. 전체 마인드맵

## 0-1. YOLO11 큰 그림 마인드맵

```mermaid
mindmap
  root((YOLO11<br/>끝판))
    원리
      한 번만 본다
        격자 Grid
        동시 예측
        One-stage
      앵커 프리
        칸이 박스 크기 직접 예측
        DFL 분포 회귀
      다중 스케일
        P3 40x40 작은 물체
        P4 20x20 중간
        P5 10x10 큰 물체
    구조
      Backbone
        Conv
        C3k2
        SPPF
        C2PSA 어텐션
      Neck
        FPN 위에서 아래
        PAN 아래에서 위
        Concat
      Head
        박스 가지
        클래스 가지
        Decoupled
    데이터
      수집
        01_collect_drive.py
        320x240
        배경 10~20%
      라벨링
        02_label.py
        cls cx cy w h
        0~1 정규화
      분할
        train 70
        val 20
        test 10
        누수 방지
      증강
        mosaic
        fliplr
        HSV
        scale translate
    학습
      03_train_export.py
      전이학습 yolo11n.pt
      손실
        CIoU
        DFL
        BCE
      정답배정 TAL
      최적화
        SGD AdamW
        warmup
        cosine lr
        EMA
      조기종료 patience
    평가
      Precision
      Recall
      mAP50
      mAP50-95
      혼동행렬
      PR 곡선
    변환
      ONNX
        onnxruntime
        CPU 범용
      NCNN
        ARM 최적화
        Pi 최고속
      메타데이터 names
    추론
      04_drive_onnx.py
      레터박스
      blob CHW
      점수 필터 conf
      좌표 복원
      NMS iou
    주행
      차선 히스토그램
      검출 시 정지
      5차시 FSM
        red 정지
        green 출발
        car 장애물
        oo 주차
        xx 회피
      Confirmer N프레임
      면적 필터
    최적화
      imgsz 320
      every N
      스레드 분리
      ncnn
      INT8 양자화
```

## 0-2. 파일 ↔ 개념 연결 마인드맵

```mermaid
mindmap
  root((raspbot 폴더))
    01_collect_drive.py
      카메라 캡처
      모터 OFF
      capture_log.csv
      drive_hooks.py
    02_label.py
      박스 그리기
      숫자키 클래스
      라벨 점검
    03_train_export.py
      분할
      학습
      검증 테스트
      onnx ncnn zip
    04_drive_onnx.py
      OnnxDetector
        predict
        nms
      차선 주행
      검출 시 정지
    day5_common.py
      OnnxDetector
      Confirmer
      lane 함수
      MissionFSM
      Command
    05_day5_basic.py
      단일 루프
    06_day5_thread.py
      카메라 스레드
      YOLO 스레드
      제어 스레드
    config.yaml
      classes
      train
      validate
      export
```

## 0-3. 학습자 여정 단계도

```mermaid
flowchart LR
    L1["🟢 1단계<br/>YOLO 가 뭔지 안다"] --> L2["🟢 2단계<br/>사진 찍고 라벨링 한다"]
    L2 --> L3["🟡 3단계<br/>학습 돌리고 지표를 읽는다"]
    L3 --> L4["🟡 4단계<br/>onnx 로 라즈봇에서 돌린다"]
    L4 --> L5["🟠 5단계<br/>검출 결과로 주행을 바꾼다"]
    L5 --> L6["🔴 6단계<br/>멀티 클래스 미션 FSM"]
    L6 --> L7["🏁 끝판<br/>원인 분석·튜닝·최적화"]
```

| 단계 | 할 수 있어야 하는 것 | 관련 Part |
|---|---|---|
| 1 | 분류·검출 차이, 격자 개념 설명 | 1, 2, 3 |
| 2 | 좋은 사진·나쁜 사진 구분, 박스 정확히 그리기 | 6, 7 |
| 3 | mAP50 이 뭔지, 과적합 판단 | 10, 11, 12, 13 |
| 4 | best.onnx 복사·실행, conf 조정 | 14, 15 |
| 5 | 검출 → 정지 로직 이해 | 16, 17 |
| 6 | 클래스별 다른 행동 | 18, 19 |
| 7 | 안 될 때 원인을 데이터/모델/코드로 나눠 찾기 | 20, 21 |

---

# Part 1. 컴퓨터 비전 지도

## 1-1. 비전 문제의 종류

```mermaid
flowchart TD
    IMG["📷 사진 한 장"] --> Q1{"무엇을 알고 싶나?"}
    Q1 -->|"사진 전체가 무엇?"| CLS["분류 Classification<br/>→ 'dice'"]
    Q1 -->|"무엇이 어디에?"| DET["검출 Detection<br/>→ dice, 박스 [x1,y1,x2,y2]"]
    Q1 -->|"픽셀 단위 모양?"| SEG["분할 Segmentation<br/>→ 픽셀 마스크"]
    Q1 -->|"관절 위치?"| POSE["자세 Pose<br/>→ 키포인트"]
    Q1 -->|"기울어진 박스?"| OBB["회전 박스 OBB"]
    DET --> OUR["✅ 우리 실습<br/>yolo11n.pt (detect)"]
```

| 작업 | YOLO11 모델 이름 | 출력 | 라즈봇 실습 |
|---|---|---|---|
| 분류 | `yolo11n-cls.pt` | 클래스 1개 + 점수 | ✗ |
| **검출** | **`yolo11n.pt`** | **박스 + 클래스 + 점수** | **✅ 사용** |
| 분할 | `yolo11n-seg.pt` | 박스 + 마스크 | 확장 과제 |
| 자세 | `yolo11n-pose.pt` | 박스 + 17 키포인트 | ✗ |
| 회전 박스 | `yolo11n-obb.pt` | 회전된 박스 | ✗ |

## 1-2. 차선 인식(OpenCV) vs 객체 인식(YOLO)

```mermaid
flowchart LR
    subgraph RULE["규칙 기반 (03_self_driving)"]
        R1["사람이 규칙 작성<br/>RGB 가중치·임계값"] --> R2["원근 변환"] --> R3["히스토그램"] --> R4["좌/우/직진"]
    end
    subgraph LEARN["학습 기반 (05_yolo11)"]
        D1["사진 + 정답 박스"] --> D2["모델이 규칙을 스스로 학습"] --> D3["가중치 파일 best.onnx"] --> D4["박스·클래스·점수"]
    end
```

| 비교 | 규칙 기반 차선 | 학습 기반 YOLO |
|---|---|---|
| 규칙 | 사람이 직접 | 데이터에서 자동 |
| 준비물 | 코드 + 트랙바 | 사진 수백 장 + 라벨 |
| 조명 변화 | 약함 (임계값 재조정) | 학습 사진에 있으면 강함 |
| 속도 (Pi5) | 매우 빠름 (~2ms) | 느림 (~30~80ms) |
| 설명 가능성 | 높음 | 낮음 (블랙박스) |
| 잘 맞는 곳 | 흰 선처럼 단순한 패턴 | 주사위·신호등·차처럼 복잡한 모양 |

> 💡 **실제 자율주행차도 둘을 섞어 씁니다.** 단순하고 빠른 일은 규칙, 복잡한 인식은 딥러닝.

---

# Part 2. 객체 인식의 역사

## 2-1. 타임라인

```mermaid
timeline
    title 객체 인식 발전사
    2001 : Viola-Jones Haar Cascade
         : 얼굴 검출 · 손으로 만든 특징
    2005 : HOG + SVM
         : 보행자 검출
    2012 : AlexNet
         : 딥러닝 분류 혁명
    2014 : R-CNN
         : 후보 2000개를 하나씩 CNN
    2015 : Fast/Faster R-CNN
         : RPN 으로 후보 생성 · Two-stage
    2016 : YOLO v1
         : 한 번만 본다 · One-stage
         : SSD
    2017-2018 : YOLO v2 v3
              : 앵커 · 다중 스케일
    2020 : YOLO v4 v5
         : Mosaic · PyTorch 대중화
    2023 : YOLOv8
         : 앵커 프리 · Decoupled Head
    2024 : YOLO11
         : C3k2 · C2PSA · 더 적은 파라미터
```

## 2-2. Two-stage vs One-stage

```mermaid
flowchart TD
    subgraph TWO["Two-stage (Faster R-CNN)"]
        T1["사진"] --> T2["1단계: 물체 있을 법한 곳<br/>후보 수백~수천 개 제안"]
        T2 --> T3["2단계: 후보마다<br/>잘라서 분류 + 박스 보정"]
        T3 --> T4["결과 — 정확하지만 느림"]
    end
    subgraph ONE["One-stage (YOLO)"]
        O1["사진"] --> O2["한 번의 계산으로<br/>모든 칸이 동시에 박스+클래스 예측"]
        O2 --> O4["결과 — 빠름, 실시간"]
    end
```

## 2-3. Haar Cascade vs YOLO (수업 영상 ep2 연계)

| 항목 | Haar Cascade | YOLO11 |
|---|---|---|
| 특징 | 흑백 사각형 패턴 (사람이 설계) | 합성곱 필터 (자동 학습) |
| 탐색 방식 | 슬라이딩 윈도우 × 여러 크기 | 격자 한 번 |
| 여러 클래스 | 클래스마다 모델 따로 | 한 모델에 여러 클래스 |
| 회전·조명 | 약함 | 강함 |
| 학습 데이터 | 수천 장 + 음성 샘플 | 수백 장도 전이학습으로 가능 |
| Pi 속도 | 매우 빠름 | 보통 |

```mermaid
flowchart LR
    subgraph HAAR["Haar: 슬라이딩 윈도우"]
        H1["창 24×24"] --> H2["오른쪽으로 한 칸"] --> H3["…수만 번"] --> H4["크기 키워서 다시"]
    end
    subgraph YOLO["YOLO: 격자 동시 예측"]
        Y1["사진 전체 1회 통과"] --> Y2["2100칸이 동시에 답함"]
    end
```

---

# Part 3. YOLO 핵심 아이디어

## 3-1. "한 번만 본다"의 의미 — 단계도

```mermaid
flowchart TD
    A["① 사진을 격자로 나눈다<br/>(예: 10×10)"] --> B["② 물체의 '중심'이 들어 있는 칸이<br/>그 물체 담당"]
    B --> C["③ 모든 칸이 동시에 답한다<br/>· 박스 위치 (중심에서 상하좌우 거리)<br/>· 클래스별 점수"]
    C --> D["④ 점수 낮은 칸은 버린다 (conf)"]
    D --> E["⑤ 겹친 박스는 하나로 (NMS)"]
    E --> F["⑥ 최종 결과"]
```

## 3-2. 격자 예시 그림 (텍스트)

```text
  10×10 격자 (P5, 한 칸 = 32픽셀)               한 칸이 내놓는 답 (YOLO11, dice 1클래스)
  ┌──┬──┬──┬──┬──┬──┬──┬──┬──┬──┐
  │  │  │  │  │  │  │  │  │  │  │              ┌─────────────────────────────┐
  ├──┼──┼──┼──┼──┼──┼──┼──┼──┼──┤              │ l : 칸 중심 → 왼쪽 경계 거리 │
  │  │  │  │┌─┼──┼─┐│  │  │  │  │              │ t : 칸 중심 → 위 경계 거리   │
  ├──┼──┼──┼┼─┼──┼─┼┼──┼──┼──┼──┤              │ r : 칸 중심 → 오른쪽 경계    │
  │  │  │  ││ │●─┼─┼┼── 이 칸이 주사위 담당     │ b : 칸 중심 → 아래 경계      │
  ├──┼──┼──┼┼─┼──┼─┼┼──┼──┼──┼──┤              │ dice 점수 : 0.0 ~ 1.0        │
  │  │  │  │└─┼──┼─┘│  │  │  │  │              └─────────────────────────────┘
  ├──┼──┼──┼──┼──┼──┼──┼──┼──┼──┤              → 디코딩 후 (cx, cy, w, h, score)
  │  │  │  │  │  │  │  │  │  │  │
  └──┴──┴──┴──┴──┴──┴──┴──┴──┴──┘
```

## 3-3. 앵커 기반 vs 앵커 프리

```mermaid
flowchart LR
    subgraph ANC["앵커 기반 (v2~v5)"]
        A1["칸마다 미리 정한 틀 3개<br/>(가로형·세로형·정사각형)"] --> A2["틀을 얼마나 늘리고 옮길지 예측"]
        A2 --> A3["❗ 데이터마다 틀 크기 조정 필요"]
    end
    subgraph FREE["앵커 프리 (v8, YOLO11)"]
        F1["칸 중심점 하나"] --> F2["중심 → 네 변까지 거리 l,t,r,b 직접 예측"]
        F2 --> F3["✅ 틀 설정 불필요, 후보 수 1/3"]
    end
```

## 3-4. 다중 스케일 — 왜 격자가 3개인가

```mermaid
flowchart TD
    IN["입력 320×320"] --> S8["stride 8 → 40×40 = 1600칸<br/>한 칸 8px · 멀리 있는 작은 주사위"]
    IN --> S16["stride 16 → 20×20 = 400칸<br/>한 칸 16px · 중간 거리"]
    IN --> S32["stride 32 → 10×10 = 100칸<br/>한 칸 32px · 코앞의 큰 물체"]
    S8 & S16 & S32 --> SUM["합계 2100 후보"]
```

| 입력 크기 | P3 (s8) | P4 (s16) | P5 (s32) | 후보 합 |
|---|---|---|---|---|
| 320 | 40×40=1600 | 20×20=400 | 10×10=100 | **2100** |
| 416 | 52×52=2704 | 26×26=676 | 13×13=169 | 3549 |
| 640 | 80×80=6400 | 40×40=1600 | 20×20=400 | 8400 |

> 💡 640 → 320 으로 줄이면 후보 수와 계산량이 약 **1/4** 로 줄어듭니다. 라즈봇이 320 을 쓰는 이유입니다.
> ⚠️ 대신 작은 물체(멀리 있는 신호등)는 놓치기 쉬워집니다. → Part 20 참고.

---

# Part 4. YOLO11 아키텍처 해부

## 4-1. 전체 구조도

```mermaid
flowchart TD
    IN["입력 3×320×320"] --> C0["Conv 3×3 s2 → 16ch · 160×160 (P1)"]
    C0 --> C1["Conv 3×3 s2 → 32ch · 80×80 (P2)"]
    C1 --> B2["C3k2 → 64ch · 80×80"]
    B2 --> C3["Conv s2 → 64ch · 40×40 (P3)"]
    C3 --> B4["C3k2 → 128ch · 40×40"]
    B4 --> C5["Conv s2 → 128ch · 20×20 (P4)"]
    C5 --> B6["C3k2 → 128ch · 20×20"]
    B6 --> C7["Conv s2 → 256ch · 10×10 (P5)"]
    C7 --> B8["C3k2 → 256ch"]
    B8 --> SPPF["SPPF (다양한 크기 풀링)"]
    SPPF --> PSA["C2PSA (어텐션)"]

    PSA --> UP1["Upsample ×2 → 20×20"]
    UP1 --> CAT1["Concat ⊕ B6"]
    B6 -.-> CAT1
    CAT1 --> N1["C3k2 → 128ch · 20×20"]
    N1 --> UP2["Upsample ×2 → 40×40"]
    UP2 --> CAT2["Concat ⊕ B4"]
    B4 -.-> CAT2
    CAT2 --> OUT3["C3k2 → 64ch · 40×40 ★P3 출력"]

    OUT3 --> D1["Conv s2 → 20×20"]
    D1 --> CAT3["Concat ⊕ N1"]
    N1 -.-> CAT3
    CAT3 --> OUT4["C3k2 → 128ch · 20×20 ★P4 출력"]
    OUT4 --> D2["Conv s2 → 10×10"]
    D2 --> CAT4["Concat ⊕ PSA"]
    PSA -.-> CAT4
    CAT4 --> OUT5["C3k2 → 256ch · 10×10 ★P5 출력"]

    OUT3 & OUT4 & OUT5 --> HEAD["Detect Head"]
```

> 채널 수는 `n`(nano) 기준 근사값입니다. `s/m/l/x` 로 갈수록 채널·반복 수가 늘어납니다.

## 4-2. 세 부분의 역할 비유

```mermaid
flowchart LR
    BB["🦴 Backbone<br/>'눈'<br/>무엇이 보이는지 특징을 뽑음"] --> NK["🔗 Neck<br/>'뇌의 연결'<br/>큰 그림과 세부를 섞음"] --> HD["🎯 Head<br/>'입'<br/>박스와 이름을 말함"]
```

| 부분 | 비유 | 하는 일 | 대표 블록 |
|---|---|---|---|
| Backbone | 눈 | 사진을 점점 작게, 의미는 점점 깊게 | Conv, C3k2, SPPF, C2PSA |
| Neck | 신경 연결 | 깊은 의미 ↔ 세밀한 위치 정보 결합 | Upsample, Concat, C3k2 |
| Head | 입 | 칸마다 박스·클래스 출력 | Conv, DFL |

## 4-3. 층이 깊어질수록 보는 것

```mermaid
flowchart LR
    F1["얕은 층<br/>가장자리·선·색"] --> F2["중간 층<br/>모서리·점 무늬·질감"] --> F3["깊은 층<br/>주사위 면·정육면체 모양"] --> F4["가장 깊은 층<br/>'이건 주사위다' 라는 의미"]
```

## 4-4. 블록별 상세

### Conv 블록

```mermaid
flowchart LR
    X["입력"] --> CV["Conv2d<br/>k×k 필터"] --> BN["BatchNorm<br/>값 분포 정리"] --> ACT["SiLU 활성화<br/>x·sigmoid(x)"] --> Y["출력"]
```

- stride 2 Conv 는 **가로·세로를 절반**으로 줄여 "더 넓은 범위"를 보게 합니다.
- SiLU 는 ReLU 보다 부드러워 학습이 안정적입니다.

### C3k2 블록 (YOLO11 신규)

```mermaid
flowchart TD
    X["입력"] --> CV1["Conv 1×1 → 둘로 나눔"]
    CV1 --> A["반쪽 A (그대로 통과)"]
    CV1 --> B["반쪽 B"]
    B --> BK1["Bottleneck / C3k (k=3 커널 2개)"]
    BK1 --> BK2["Bottleneck / C3k"]
    A --> CAT["Concat (A + 중간결과들)"]
    BK1 --> CAT
    BK2 --> CAT
    CAT --> CV2["Conv 1×1"] --> Y["출력"]
```

- **CSP(Cross Stage Partial)** 아이디어: 절반만 무거운 계산을 하고 절반은 지름길로 보내 계산량을 줄입니다.
- v8 의 C2f 를 더 가볍게 바꾼 것이 C3k2 → **YOLO11n 이 v8n 보다 파라미터가 적고 mAP 는 높음**.

### SPPF (Spatial Pyramid Pooling - Fast)

```mermaid
flowchart LR
    X["입력"] --> CV["Conv 1×1"] --> M1["MaxPool 5×5"] --> M2["MaxPool 5×5"] --> M3["MaxPool 5×5"]
    CV --> CAT["Concat"]
    M1 --> CAT
    M2 --> CAT
    M3 --> CAT
    CAT --> OUT["Conv 1×1"]
```

- MaxPool 을 연달아 쓰면 5×5, 9×9, 13×13 크기로 본 효과 → **여러 크기의 물체 정보를 한 번에** 모읍니다.

### C2PSA (Position-Sensitive Attention, YOLO11 신규)

```mermaid
flowchart LR
    X["입력 특징맵"] --> SPLIT["둘로 나눔"]
    SPLIT --> P1["그대로"]
    SPLIT --> ATT["Self-Attention<br/>'어느 위치가 중요한가?'"]
    ATT --> FFN["Feed Forward"]
    P1 --> CAT["Concat → Conv"]
    FFN --> CAT
```

- 사진의 **중요한 부분에 집중**하도록 돕습니다. 배경이 복잡한 트랙에서 도움이 됩니다.

### Detect Head (Decoupled)

```mermaid
flowchart TD
    P["P3/P4/P5 특징맵"] --> BR["박스 가지<br/>Conv→Conv→Conv<br/>4×16 = 64ch"]
    P --> CR["클래스 가지<br/>DWConv→Conv→Conv<br/>nc ch"]
    BR --> DFL["DFL<br/>16칸 확률분포 → 기대값<br/>= l, t, r, b 거리"]
    DFL --> DEC["디코딩<br/>(칸 중심 ± 거리) × stride<br/>→ cx, cy, w, h"]
    CR --> SIG["sigmoid → 클래스 점수"]
    DEC --> OUT["(4 + nc) × 2100"]
    SIG --> OUT
```

## 4-5. DFL (Distribution Focal Loss) 쉽게 이해하기

거리를 숫자 하나로 바로 맞히지 않고, **0~15 칸 중 어디쯤인지 확률로** 예측합니다.

```text
예) 왼쪽 경계까지 거리 l 예측 (단위: stride 칸)

 칸 번호:   0    1    2    3    4    5    6   ...  15
 확률   :  0.00 0.00 0.05 0.60 0.30 0.05 0.00 ... 0.00

 기대값 = 2×0.05 + 3×0.60 + 4×0.30 + 5×0.05 = 3.35 칸
 P4 (stride 16) 라면 → 3.35 × 16 = 53.6 픽셀
```

- 경계가 흐릿한 물체(그림자, 흔들림)에서 "3칸 아니면 4칸쯤"이라는 **불확실성을 표현**할 수 있어 박스가 더 정확해집니다.
- ONNX 로 변환하면 DFL 계산이 **모델 안에 포함**되어 `04_drive_onnx.py` 는 `cx, cy, w, h` 를 바로 받습니다.

## 4-6. YOLO11 크기별 비교

| 모델 | 파라미터 | 연산량 (640) | COCO mAP50-95 | Pi5 CPU 체감 (320) | 추천 |
|---|---|---|---|---|---|
| **yolo11n** | **약 2.6M** | **약 6.5 GFLOPs** | **약 39.5** | **빠름** | **✅ 라즈봇 기본** |
| yolo11s | 약 9.4M | 약 21.5 | 약 47.0 | 보통 | 정확도 필요 시 |
| yolo11m | 약 20.1M | 약 68.0 | 약 51.5 | 느림 | PC 전용 |
| yolo11l | 약 25.3M | 약 86.9 | 약 53.4 | 매우 느림 | ✗ |
| yolo11x | 약 56.9M | 약 194.9 | 약 54.7 | 실시간 불가 | ✗ |

> 수치는 Ultralytics 공개값 기준 근사치이며, 라즈봇 체감 속도는 `04_drive_onnx.py` 화면의 ms 로 직접 측정하세요.

```mermaid
quadrantChart
    title 모델 선택 — 속도 vs 정확도
    x-axis 느림 --> 빠름
    y-axis 낮은 정확도 --> 높은 정확도
    quadrant-1 이상적
    quadrant-2 PC 전용
    quadrant-3 쓸 이유 없음
    quadrant-4 라즈봇 실시간
    yolo11x: [0.05, 0.95]
    yolo11l: [0.15, 0.88]
    yolo11m: [0.25, 0.82]
    yolo11s: [0.55, 0.65]
    yolo11n: [0.85, 0.45]
```

---

# Part 5. 텐서 모양 추적 (320 입력, dice 1클래스)

## 5-1. 단계별 모양 표

| 단계 | 위치 | 모양 | 설명 |
|---|---|---|---|
| 카메라 | `cap.read()` | 240×320×3 (H,W,C) uint8 BGR | OpenCV 기본 |
| 레터박스 | `predict ①` | 320×320×3 | 위아래 40px 회색 |
| 색 순서 | `[:, :, ::-1]` | 320×320×3 RGB | 학습은 RGB |
| 축 순서 | `.transpose(2,0,1)` | 3×320×320 (C,H,W) | PyTorch 규칙 |
| 배치 | `[None]` | 1×3×320×320 | 배치 1장 |
| 정규화 | `/255.0` float32 | 1×3×320×320 (0~1) | |
| P1 | Conv s2 | 1×16×160×160 | |
| P2 | Conv s2 | 1×32×80×80 | |
| P3 | Conv s2 | 1×64×40×40 | |
| P4 | Conv s2 | 1×128×20×20 | |
| P5 | Conv s2 | 1×256×10×10 | |
| Head 원시 | 각 스케일 | 1×(64+1)×H×W | 박스 64 + 클래스 1 |
| 펼치기·합치기 | Concat | 1×65×2100 | |
| DFL·디코딩 | 모델 내부 | **1×5×2100** | ONNX 최종 출력 |
| 전치 | `[0].T` | 2100×5 | 행 = 후보 |
| 점수 필터 | `sc >= conf` | k×5 (k 개) | 보통 수~수십 개 |
| NMS | `nms()` | m 개 (m ≤ k) | 보통 0~3 개 |

## 5-2. 모양 변화 순서도

```mermaid
flowchart TD
    A["240×320×3 BGR uint8"] -->|레터박스| B["320×320×3"]
    B -->|"BGR→RGB"| C["320×320×3 RGB"]
    C -->|"HWC→CHW"| D["3×320×320"]
    D -->|"배치 추가, /255"| E["1×3×320×320 float32"]
    E -->|"onnxruntime"| F["1×5×2100"]
    F -->|"[0].T"| G["2100×5"]
    G -->|"conf 필터"| H["k×5"]
    H -->|"좌표 복원 + NMS"| I["m 개 박스"]
```

## 5-3. 클래스 수에 따른 출력 모양

| 클래스 | 예 | ONNX 출력 |
|---|---|---|
| 1 | dice | 1×5×2100 |
| 3 | dice, cone, person | 1×7×2100 |
| 5 | car, green, oo, red, xx | 1×9×2100 |
| 6 | + tlight | 1×10×2100 |
| 80 | COCO | 1×84×2100 |

> 공식: **출력 채널 = 4 (박스) + 클래스 수**. YOLO11 은 v5 와 달리 별도의 objectness 점수가 없습니다.

---

# Part 6. raspbot 폴더 완전 해부 — 전체 지도

> 이 Part 부터는 **raspbot 폴더의 파일 하나하나**를 단계도·순서도로 뜯어봅니다.
> 각 파일마다 ① 한 줄 역할 ② 어디서 실행 ③ 입력/출력 ④ 단계도 ⑤ 내부 순서도 ⑥ 함수표 ⑦ 옵션표 ⑧ 주의점 순서로 정리합니다.

## 6-1. 폴더 트리와 역할

```text
05_yolo11_pipeline/
├── raspbot/                         ← ★ 이 문서의 주인공
│   ├── 00_capture_raspbot.py   (213줄) 🚗 단독 캡처 도구 (설정창·서보 트랙바 내장, config 불필요)
│   ├── 01_collect_drive.py     (158줄) 🚗 실제 자율주행 화면으로 사진 수집 (모터 OFF)
│   ├── drive_hooks.py          (140줄) 🚗 자율주행 원본 소스를 '수정 없이' 실행 + 기능 끼워넣기
│   ├── 02_label.py              (74줄) 💻 사진 복사 → 라벨링 도구 → 라벨 점검
│   ├── 03_train_export.py       (99줄) 💻 분할 → 학습 → 검증 → 테스트 → 변환 → zip
│   ├── 04_drive_onnx.py       (1443줄) 🚗 자율주행 전체 + onnx 검출기 (파일 하나로 완결)
│   ├── day5_common.py          (616줄) 🚗 5차시 공통 부품 (검출기·확인기·차선·FSM)
│   ├── 05_day5_basic.py        (192줄) 🚗 5차시 미션 주행 — 단일 while 루프
│   ├── 06_day5_thread.py       (303줄) 🚗 5차시 미션 주행 — 스레드 + Event
│   ├── config.yaml                     💻 클래스·학습·검증·변환 설정
│   ├── requirements.txt                💻 PC 패키지
│   ├── requirements-pi.txt             🚗 라즈봇 패키지
│   ├── yolo11n.pt                      💻 사전학습 가중치 (전이학습 출발점)
│   ├── data/
│   │   ├── raw/                        01 이 저장 (jpg + capture_log.csv)
│   │   └── labeled/images, labels/     02 가 만듦
│   ├── models/                         03 결과 (best.pt, best.onnx, best_ncnn_model/)
│   ├── export/                         03 이 만든 zip
│   ├── runs/, reports/                 학습 로그·그래프·검증 리포트
│   └── snapshots/                      04~06 에서 S 키
└── pc/scripts/                         02·03 이 내부에서 호출하는 실제 작업 스크립트
    ├── 01_label_tool.py   03_check_labels.py
    ├── 04_split_dataset.py  05_train.py  06_validate.py  07_test.py  09_export.py
```

## 6-2. 파일 간 호출 관계도

```mermaid
flowchart TD
    subgraph PI["🚗 라즈봇"]
        F00["00_capture_raspbot.py<br/>(단독)"]
        F01["01_collect_drive.py"] --> DH["drive_hooks.py"]
        DH -->|"exec 로 실행"| SRC["03_self_driving/<br/>2_autoplot___rgb_filter.py"]
        F04["04_drive_onnx.py<br/>(자율주행 + 검출기 내장)"]
        F05["05_day5_basic.py"] --> DC["day5_common.py"]
        F06["06_day5_thread.py"] --> DC
    end
    subgraph PC["💻 PC"]
        F02["02_label.py"] --> S01["pc/scripts/01_label_tool.py"]
        F02 --> S03["pc/scripts/03_check_labels.py"]
        F03["03_train_export.py"] --> S04["04_split_dataset.py"]
        F03 --> S05["05_train.py"]
        F03 --> S06["06_validate.py"]
        F03 --> S07["07_test.py"]
        F03 --> S09["09_export.py"]
        CFG["config.yaml"] -.읽음.-> S01 & S03 & S04 & S05 & S06 & S07 & S09
    end
    F00 -. "jpg" .-> F02
    F01 -. "jpg + csv" .-> F02
    S09 -. "best.onnx" .-> F04
    S09 -. "day5.onnx (5클래스)" .-> F05 & F06
```

> ⚠️ README 표에는 "drive_hooks.py 는 01·04 가 함께 쓴다"고 되어 있지만, **현재 04_drive_onnx.py 는 자율주행 코드를 파일 안에 모두 합친 완결판**이라 drive_hooks.py 를 쓰지 않습니다. drive_hooks.py 를 쓰는 것은 01 입니다.

## 6-3. 데이터가 흘러가는 길 (파일 단위 단계도)

```mermaid
flowchart LR
    CAM(["📷 카메라"]) --> RAW["data/raw/<br/>20261201-1201-22.jpg<br/>capture_log.csv"]
    RAW -->|"scp"| IMG["data/labeled/images/*.jpg"]
    IMG -->|"라벨링"| LBL["data/labeled/labels/*.txt"]
    IMG & LBL -->|"분할"| DS["datasets/<br/>train · val · test"]
    DS -->|"학습"| PT["models/best.pt"]
    PT -->|"변환"| ONNX["models/best.onnx"]
    PT -->|"변환"| NCNN["models/best_ncnn_model/"]
    ONNX & NCNN & PT --> ZIP["export/dice_model_*.zip"]
    ZIP -->|"scp + 압축해제"| PIM["라즈봇 models/best.onnx"]
    PIM --> RUN(["04 주행"])
```

## 6-4. 언제 어떤 파일을 쓰나 — 선택 순서도

```mermaid
flowchart TD
    Q0{"지금 무엇을 하나?"} -->|"사진 찍기"| Q1{"자율주행 코드<br/>(03_self_driving) 가<br/>라즈봇에 있나?"}
    Q1 -->|"예"| A01["01_collect_drive.py ✅ 권장<br/>주행과 같은 카메라 조건"]
    Q1 -->|"아니오 / 서보를 직접 조정"| A00["00_capture_raspbot.py<br/>단독 실행"]
    Q0 -->|"라벨링"| A02["02_label.py (PC)"]
    Q0 -->|"학습·변환"| A03["03_train_export.py (PC)"]
    Q0 -->|"주행 테스트"| Q2{"클래스 구성은?"}
    Q2 -->|"dice 1개 / 보이면 정지"| A04["04_drive_onnx.py"]
    Q2 -->|"car·green·oo·red·xx 미션"| Q3{"구조 학습 단계?"}
    Q3 -->|"처음 / 이해 위주"| A05["05_day5_basic.py"]
    Q3 -->|"부드러운 제어 / 심화"| A06["06_day5_thread.py"]
    Q0 -->|"하드웨어 없이 로직 점검"| A07["05/06 --selftest<br/>또는 --mock"]
```

---

# Part 7. `00_capture_raspbot.py` — 단독 캡처 도구

## 7-1. 요약 카드

| 항목 | 내용 |
|---|---|
| 역할 | 라즈봇 카메라로 학습 사진을 한 장씩 저장 (설정창·서보 트랙바 내장) |
| 실행 위치 | 🚗 라즈봇 VNC/모니터 |
| 입력 | 카메라, 트랙바 (Pan, Tilt, Brightness, Contrast, Saturation, Gain) |
| 출력 | `./raspbot/YYYYMMDD-HHMM-SS.jpg` (320×240), 같은 초는 `-2`, `-3` |
| 특징 | config.yaml 을 읽지 않음 → **파일 하나만 복사해도 동작** |
| 키 | SPACE 저장(화면 흰색 깜빡), ESC 종료 |

## 7-2. 실행 단계도

```mermaid
flowchart TD
    S1["① 인자 해석<br/>--out --pan --tilt --camera"] --> S2{"② 화면(DISPLAY) 있나?"}
    S2 -- 없음 --> E1["오류 종료<br/>(키로 찍는 도구라 화면 필수)"]
    S2 -- 있음 --> S3["③ 카메라 열기 320×240"]
    S3 --> S4["④ Servo 객체 준비<br/>시작 각도 적용"]
    S4 --> S5["⑤ 창 + 트랙바 생성"]
    S5 --> S6["⑥ 메인 루프"]
    S6 --> S7["⑦ ESC → 저장 장수·scp 명령 출력"]
```

## 7-3. 메인 루프 순서도

```mermaid
flowchart TD
    L0(["루프 시작"]) --> L1["cap.read()"]
    L1 --> L2["트랙바 값 읽기"]
    L2 --> L3{"Pan/Tilt 바뀜?"}
    L3 -- 예 --> L4["Servo.set(pan, tilt)"]
    L3 -- 아니오 --> L5
    L4 --> L5{"카메라 설정 바뀜?"}
    L5 -- 예 --> L6["cap.set(밝기·대비·채도·게인)"]
    L5 -- 아니오 --> L7
    L6 --> L7["info_panel 그리기<br/>저장 수 · 각도 · 마지막 파일"]
    L7 --> L8["waitKey"]
    L8 --> L9{"키?"}
    L9 -- SPACE --> L10["make_filename()<br/>→ imwrite (원본 프레임)<br/>→ 흰색 깜빡"]
    L9 -- ESC --> END(["종료"])
    L9 -- 기타 --> L0
    L10 --> L0
```

## 7-4. 함수표

| 함수/클래스 | 하는 일 |
|---|---|
| `Servo.__init__` | Raspbot_Lib 연결 (없으면 서보 없이 동작) |
| `Servo.set(pan, tilt)` | 바뀐 경우에만 서보 1(좌우)·2(상하) 명령 |
| `info_panel(...)` | 창 아래 정보 패널 이미지 생성 |
| `make_filename(out)` | 시각 기반 파일명, 중복이면 `-2`, `-3` |
| `has_display()` | `DISPLAY` 환경변수 확인 |
| `main()` | 인자 → 카메라 → 루프 |

## 7-5. 00 vs 01 비교

| 비교 | 00_capture_raspbot.py | 01_collect_drive.py |
|---|---|---|
| 카메라 코드 | 자체 코드 | 자율주행 원본 코드 그대로 |
| 설정창 | 자체 트랙바 | 자율주행 설정창 (settings_panel) |
| 기본 서보 | pan 90 / tilt 25 | 자율주행 설정값 (pan 95 / tilt 0 등) |
| 저장 위치 | `./raspbot/` | `raspbot/data/raw/` |
| 설정 기록 | ✗ | ✅ capture_log.csv |
| 필요 파일 | 이 파일 하나 | + drive_hooks.py + 03_self_driving/ |
| 추천 | 빠른 테스트 | ✅ 실제 수업 |

---

# Part 8. `01_collect_drive.py` + `drive_hooks.py` — 실제 주행 화면으로 수집

## 8-1. 요약 카드

| 항목 | 내용 |
|---|---|
| 역할 | 자율주행 원본 화면을 그대로 띄우고, **모터는 항상 OFF**, SPACE/C 로 원본 프레임 저장 |
| 실행 | `python3 01_collect_drive.py` / `--out dice` |
| 출력 | `data/raw/*.jpg` (320×240, ROI 선·글자 없음) + `capture_log.csv` |
| 핵심 아이디어 | 수집과 주행의 카메라 조건을 **자동으로 동일**하게 |
| 피드백 | 저장 시 흰색 깜빡 + 삐익삐익 + `CAPTURE n (total m)` |

## 8-2. 왜 원본 자율주행 코드를 '그대로' 쓰나 — 문제 상황 순서도

```mermaid
flowchart TD
    P1["별도 카메라 코드로 사진 수집"] --> P2["밝기·채도·서보 각도가<br/>주행 코드와 미묘하게 다름"]
    P2 --> P3["PC 검증 mAP 0.9 🎉"]
    P3 --> P4["라즈봇 주행 시 검출 안 됨 😱"]
    P4 --> P5["원인: 학습 사진 ≠ 실제 화면<br/>(도메인 차이)"]
    P5 --> SOL["해결: 주행 코드로 직접 찍는다<br/>= 01_collect_drive.py"]
```

## 8-3. drive_hooks.run_drive() 의 3단계 (핵심!)

```mermaid
flowchart TD
    R0["원본 2_autoplot___rgb_filter.py 텍스트 읽기"] --> R1["'# 8단계: 메인 루프 실행' 표시를 찾아<br/>head (초기화+함수) / tail (메인 루프) 로 자름"]
    R1 --> R2["① exec(head)<br/>카메라·로봇·설정창 준비, 함수 정의"]
    R2 --> R3["② 바꿔치기 (몽키패치)"]
    R3 --> R3a["cap → RememberingCamera<br/>(마지막 원본 프레임 기억)"]
    R3 --> R3b["no_motor=True →<br/>bot.Ctrl_Muto 가 항상 속도 0"]
    R3 --> R3c["handle_keyboard_input →<br/>on_key 먼저 호출"]
    R3 --> R3d["build_dashboard →<br/>on_dashboard 먼저 호출"]
    R3a & R3b & R3c & R3d --> R4["③ exec(tail)<br/>원본 메인 루프 그대로 실행"]
```

> 💡 **원본 파일은 한 글자도 바뀌지 않습니다.** 자율주행 코드를 고쳐도 01 은 자동으로 새 코드를 따라갑니다.

## 8-4. 키 입력 처리 시퀀스

```mermaid
sequenceDiagram
    participant U as 사용자
    participant LOOP as 원본 메인 루프
    participant HK as 감싼 handle_keyboard_input
    participant OK as on_key (01)
    participant CAM as RememberingCamera
    participant BOT as 부저
    U->>LOOP: SPACE 누름
    LOOP->>HK: 키 처리 요청
    HK->>HK: key = cv2.waitKey(1)
    HK->>OK: on_key(key, g)
    OK->>CAM: last_frame (원본)
    OK->>OK: 320×240 아니면 resize
    OK->>OK: imwrite + capture_log.csv 기록
    OK->>BOT: 삐익 ×2
    OK-->>HK: True (처리 완료)
    HK-->>LOOP: "CONTINUE" (원래 SPACE=모터 토글은 건너뜀)
    Note over LOOP: 다른 키(P, L, B, H, ESC)는 False → 원래 함수로 전달
```

## 8-5. 화면에 그리기 vs 저장 사진 분리

```mermaid
flowchart LR
    F["카메라 원본 프레임"] --> RC["RememberingCamera.last_frame"]
    F --> PROC["원본 코드의 process_frame<br/>ROI 선·글자 그림"]
    PROC --> DASH["대시보드"]
    DASH --> OD["on_dashboard<br/>흰 깜빡 + CAPTURE n"]
    RC --> SAVE["💾 저장 (깨끗한 원본)"]
```

> ⚠️ 대시보드 화면을 저장하면 ROI 선·글자가 사진에 박혀 **모델이 선을 주사위 특징으로 배울 수 있습니다.** 그래서 반드시 `last_frame` 을 저장합니다.

## 8-6. capture_log.csv 예시와 활용

```text
file,saved_at,servo_1_angle,servo_2_angle,brightness,contrast,saturation,gain,...
20261201-1201-22.jpg,2026-12-01 12:01:22,95,0,32,0,0,0,...
20261201-1201-25.jpg,2026-12-01 12:01:25,95,0,32,0,0,0,...
```

```mermaid
flowchart LR
    LOG["capture_log.csv"] --> USE1["04 테스트 때 같은 설정 맞추기"]
    LOG --> USE2["검출 실패 사진의 설정 추적"]
    LOG --> USE3["조명/각도별 사진 수 통계"]
```

## 8-7. 함수표

| 파일 | 함수 | 하는 일 |
|---|---|---|
| 01 | `make_filename()` | 시각 기반 파일명 |
| 01 | `write_log(name, params)` | csv 한 줄 추가 (헤더 자동) |
| 01 | `has_display()` | VNC/모니터 확인 |
| 01 | `on_key(key, g)` | SPACE/C → 저장·삐익 / 나머지 키는 원래대로 |
| 01 | `on_dashboard(views, g)` | 화면에만 깜빡·카운터 |
| hooks | `RememberingCamera` | `read()` 할 때마다 원본 복사 보관, 나머지 속성은 원래 cap 으로 |
| hooks | `find_drive_src()` | `03_self_driving/2_autoplot___rgb_filter.py` 위치 탐색 |
| hooks | `run_drive(on_key, on_dashboard, no_motor)` | head/tail 분할 실행 + 끼워넣기 |
| hooks | `is_stopped(g)` | 모터 OFF/일시정지 여부 |
| hooks | `camera_params(g)` | 현재 설정값 dict |

## 8-8. 좋은 수집 세션 단계도

```mermaid
flowchart TD
    C1["① 트랙 위 실제 위치에 주사위"] --> C2["② SPACE 5~10장<br/>손으로 위치 옮기며"]
    C2 --> C3["③ 거리 바꾸기<br/>가까이 · 중간 · 멀리"]
    C3 --> C4["④ 각도 바꾸기<br/>면 · 모서리 · 꼭짓점"]
    C4 --> C5["⑤ 화면 위치 바꾸기<br/>왼쪽 · 가운데 · 오른쪽 · 가장자리 걸침"]
    C5 --> C6["⑥ 조명 바꾸기<br/>창가 · 형광등 · 그림자"]
    C6 --> C7["⑦ 주사위 치우고 배경 10~20%"]
    C7 --> C8{"총 100장 이상?"}
    C8 -- 아니오 --> C1
    C8 -- 예 --> C9["ESC → scp 명령 복사"]
```

---

# Part 9. 데이터 수집 전략 (이론)

## 9-1. 다양성 마인드맵

```mermaid
mindmap
  root((좋은 데이터))
    거리
      가까이 화면 30%
      중간 10%
      멀리 2% 이하
    위치
      중앙
      좌우 가장자리
      화면 밖 걸침
    각도
      정면
      모서리
      위에서
    조명
      밝음
      어두움
      역광
      그림자
    배경
      트랙 흰 선
      바닥 무늬
      다른 물체
    상태
      정지
      흔들림 블러
      일부 가려짐
    음성 샘플
      물체 없음
      비슷한 물체
```

## 9-2. 몇 장이 필요한가

| 상황 | 클래스당 권장 | 배경 사진 |
|---|---|---|
| 첫 실습 (dice 1개) | 50~100 | 10~20% |
| 수업 미션 (5~6 클래스) | 100~200 | 10% |
| 대회 수준 | 300~1000 | 10% |

```mermaid
xychart-beta
    title "사진 수 vs mAP50 (전이학습 일반적 경향, 예시)"
    x-axis "클래스당 사진 수" [25, 50, 100, 200, 400, 800]
    y-axis "mAP50" 0 --> 1
    line [0.45, 0.65, 0.80, 0.88, 0.92, 0.94]
```

> 예시 곡선입니다. 처음 100장까지는 효과가 크고, 그 뒤로는 **장수보다 다양성**이 중요합니다.

## 9-3. 나쁜 데이터 유형

| 유형 | 증상 | 해결 |
|---|---|---|
| 같은 장면 연속 촬영 | val 점수만 높고 실전 약함 | 한 장 찍고 위치 바꾸기 |
| 너무 가까운 사진만 | 멀리 있으면 못 잡음 | 거리 다양화 |
| 배경 사진 없음 | 흰 선·그림자를 주사위로 오인 | 배경 10~20% |
| 다른 카메라 설정 | 라즈봇에서만 안 됨 | 01 로 수집 |
| 흐린 사진 과다 | 박스 위치 부정확 | 일부만 포함 |

---

# Part 10. `02_label.py` — 라벨링

## 10-1. 요약 카드

| 항목 | 내용 |
|---|---|
| 역할 | ① raw → labeled/images 복사 ② 라벨링 도구 실행 ③ 라벨 점검 |
| 실행 위치 | 💻 PC (`05_yolo11_pipeline/raspbot`) |
| 내부 호출 | `pc/scripts/01_label_tool.py --only-unlabeled`, `pc/scripts/03_check_labels.py` |
| 옵션 | `--check` : 점검만 |
| 출력 | `data/labeled/images/*.jpg`, `data/labeled/labels/*.txt` |

## 10-2. 실행 단계도

```mermaid
flowchart TD
    A["python 02_label.py"] --> B{"--check ?"}
    B -- 아니오 --> C["① copy_new_images()<br/>raw/*.jpg → labeled/images/<br/>이미 있으면 건너뜀"]
    C --> D{"전체 0장?"}
    D -- 예 --> E["오류: 01 로 먼저 수집"]
    D -- 아니오 --> F["② 01_label_tool.py --only-unlabeled<br/>라벨 없는 사진부터"]
    F --> G{"정상 종료?"}
    G -- 아니오 --> X["종료 코드 그대로 종료"]
    G -- 예 --> H
    B -- 예 --> H["③ 03_check_labels.py<br/>라벨 점검"]
    H --> I["다음 → 03_train_export.py"]
```

## 10-3. 라벨링 도구 조작 순서도

```mermaid
flowchart TD
    O(["사진 열림"]) --> Q{"주사위가 있나?"}
    Q -- 없음 --> BG["박스 없이 d/space<br/>→ 빈 라벨 = 배경 사진"]
    Q -- 있음 --> K["숫자키로 클래스 선택<br/>(0 = dice)"]
    K --> DR["마우스 드래그로 박스"]
    DR --> CK{"박스가 물체에 딱 맞나?"}
    CK -- 아니오 --> RC["오른쪽 클릭으로 삭제 후 다시"]
    RC --> DR
    CK -- 예 --> MORE{"물체가 더 있나?"}
    MORE -- 예 --> K
    MORE -- 아니오 --> NX["d/space 다음 사진"]
    BG --> NX
    NX --> END{"끝?"}
    END -- 아니오 --> O
    END -- 예 --> SV["q 저장 후 종료"]
```

| 키 | 동작 |
|---|---|
| 마우스 드래그 | 박스 그리기 |
| 오른쪽 클릭 | 박스 삭제 |
| d / space | 다음 |
| a | 이전 |
| f | 라벨 없는 다음 사진 |
| 0~9 | 현재 클래스 변경 |
| q | 저장 후 종료 |

## 10-4. 픽셀 박스 → YOLO 라벨 변환 알고리즘

```text
알고리즘 TO_YOLO(x1, y1, x2, y2, W=320, H=240, cls)
  cx ← (x1 + x2) / 2 / W
  cy ← (y1 + y2) / 2 / H
  w  ← (x2 - x1) / W
  h  ← (y2 - y1) / H
  return f"{cls} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}"

예) 박스 (130, 80) ~ (188, 138), 320×240
   cx = 159/320 = 0.496875   cy = 109/240 = 0.454167
   w  =  58/320 = 0.181250   h  =  58/240 = 0.241667
   → "0 0.496875 0.454167 0.181250 0.241667"
```

## 10-5. 박스 그리기 규칙

```mermaid
flowchart LR
    R1["✅ 물체 가장자리에 딱 맞게"] --> R2["✅ 일부가 가려져도 보이는 부분 기준으로"]
    R2 --> R3["✅ 화면 밖으로 잘리면 화면 안까지만"]
    R3 --> R4["✅ 같은 물체 여러 개면 각각 박스"]
    R4 --> R5["❌ 그림자 포함 금지"]
    R5 --> R6["❌ 너무 작아 사람도 못 알아보면 생략"]
```

| 실수 | 결과 | 지표에서 보이는 증상 |
|---|---|---|
| 박스가 크게 그려짐 | 박스 위치 부정확 | mAP50 은 괜찮고 mAP50-95 낮음 |
| 일부 사진 라벨 누락 | "그건 배경" 이라 잘못 학습 | Recall 낮음 |
| 클래스 번호 잘못 | 다른 물체로 학습 | 혼동행렬 대각선 밖 |
| 배경 사진 없음 | 오검출 | Precision 낮음 |

## 10-6. 라벨 점검(03_check_labels.py)이 보는 것

```mermaid
flowchart TD
    C0["모든 이미지·라벨 쌍"] --> C1{"라벨 파일 있나?"}
    C1 -- 없음 --> W1["경고: 라벨 누락 (배경으로 쓸 건지 확인)"]
    C1 -- 있음 --> C2{"각 줄 5개 숫자?"}
    C2 -- 아니오 --> W2["오류: 형식"]
    C2 -- 예 --> C3{"클래스 번호 < 클래스 수?"}
    C3 -- 아니오 --> W3["오류: 없는 클래스"]
    C3 -- 예 --> C4{"좌표 0~1 범위?"}
    C4 -- 아니오 --> W4["오류: 범위"]
    C4 -- 예 --> C5["클래스별 박스 수 · 배경 사진 비율 요약"]
```

---

# Part 11. 데이터셋 구조와 분할

## 11-1. 분할의 의미

```mermaid
flowchart LR
    ALL["라벨된 사진 전체"] --> TR["train 70%<br/>📖 공부하는 교과서"]
    ALL --> VA["val 20%<br/>📝 매 epoch 쪽지시험<br/>best.pt 고르기"]
    ALL --> TE["test 10%<br/>🎓 마지막 수능<br/>한 번만 사용"]
```

## 11-2. 분할 후 폴더 구조

```text
datasets/dice/
├── data.yaml          # path, train, val, test, names
├── images/
│   ├── train/  *.jpg
│   ├── val/    *.jpg
│   └── test/   *.jpg
└── labels/
    ├── train/  *.txt  (이미지와 같은 이름)
    ├── val/    *.txt
    └── test/   *.txt
```

```yaml
# data.yaml 예시 (04_split_dataset.py 가 자동 생성)
path: datasets/dice
train: images/train
val: images/val
test: images/test
names:
  0: dice
```

## 11-3. 데이터 누수(leakage) 방지 — group_by_prefix

```mermaid
flowchart TD
    subgraph BAD["❌ 무작위 분할"]
        B1["연속 촬영 사진 A1, A2, A3"] --> B2["A1 → train<br/>A2 → val<br/>A3 → test"]
        B2 --> B3["거의 같은 사진으로 시험<br/>→ 점수 부풀려짐"]
    end
    subgraph GOOD["✅ 그룹 분할 (config: group_by_prefix: true)"]
        G1["같은 접두어(같은 영상·세션) 묶음"] --> G2["묶음 통째로 한 쪽에"]
        G2 --> G3["처음 보는 장면으로 시험<br/>→ 정직한 점수"]
    end
```

## 11-4. 분할 알고리즘

```text
알고리즘 SPLIT(images, ratio=(0.7,0.2,0.1), seed=42, group_by_prefix=true)
  groups ← group_by_prefix ? 파일명 접두어로 묶기 : 사진 하나씩
  shuffle(groups, seed)                  # seed 고정 → 다시 돌려도 같은 분할
  n ← 전체 사진 수
  for g in groups:
      train 이 0.7n 미만이면 train 에, 아니면 val 이 0.2n 미만이면 val 에, 아니면 test
  각 사진과 같은 이름의 .txt 를 같은 split 의 labels/ 로 복사
  data.yaml 작성
```

---

# Part 12. 데이터 증강

## 12-1. 증강 종류 마인드맵

```mermaid
mindmap
  root((증강))
    기하
      좌우 반전 fliplr 0.5
      이동 translate 0.1
      크기 scale 0.5
      회전 degrees 0
    색
      색상 hsv_h 0.015
      채도 hsv_s 0.7
      밝기 hsv_v 0.4
    합성
      mosaic 4장
      mixup
      copy_paste
    마지막 단계
      close_mosaic 5
```

## 12-2. Mosaic 동작 단계도

```mermaid
flowchart TD
    M1["사진 4장 무작위 선택"] --> M2["640×640 캔버스에<br/>임의 중심점 기준 4분할"]
    M2 --> M3["각 사진을 한 칸에 배치<br/>(잘리거나 축소)"]
    M3 --> M4["라벨 박스도 같이 이동·자르기"]
    M4 --> M5["너무 작게 잘린 박스 제거"]
    M5 --> M6["최종 imgsz 로 리사이즈"]
```

```text
   ┌──────────┬──────┐
   │ 사진1    │ 사진2│      효과
   │   🎲     │      │      · 한 장에 여러 배경·크기 → 사진 수 뻥튀기
   ├──────────┼──────┤      · 화면 가장자리에 잘린 물체 학습
   │ 사진3    │사진4 │      · 작은 물체 학습
   │          │  🎲  │
   └──────────┴──────┘
```

## 12-3. close_mosaic 이 필요한 이유

```mermaid
flowchart LR
    E1["epoch 1 ~ N-5<br/>mosaic ON<br/>다양성 ↑"] --> E2["마지막 5 epoch<br/>mosaic OFF<br/>실제 사진 모양에 적응"]
```

## 12-4. 이 실습에서 조심할 증강

| 증강 | dice | 신호등 red/green | 주차 oo/xx | 이유 |
|---|---|---|---|---|
| 좌우 반전 | ✅ | ✅ | ✅ | 모양 대칭 |
| 상하 반전 | ⚠️ | ❌ | ❌ | 신호등은 위아래 순서가 의미 |
| 색상 hsv_h 크게 | ✅ | ❌ | ✅ | **빨강↔초록이 바뀌면 재앙** |
| 회전 큰 각도 | ✅ | ❌ | ⚠️ | 카메라는 거의 수평 |

> 💡 5차시 신호등 모델에서 `hsv_h` 를 크게 올리면 빨간불을 초록불로 배울 수 있습니다. 기본값 0.015 를 유지하세요.

---

# Part 13. `03_train_export.py` — 학습·검증·변환·압축

## 13-1. 요약 카드

| 항목 | 내용 |
|---|---|
| 역할 | 분할 → 학습 → 검증 → 테스트 → onnx/ncnn 변환 → zip |
| 실행 위치 | 💻 PC (`05_yolo11_pipeline/raspbot`, 가상환경 켠 상태) |
| 옵션 | `--epochs 20` (빠르게), `--only-export` (학습 생략, 변환·압축만) |
| 출력 | `models/best.pt`, `models/best.onnx`, `models/best_ncnn_model/`, `export/dice_model_YYYYMMDD-HHMM.zip` |
| 실패 허용 | 검증·테스트는 기준 미달이어도 계속 진행 (`allow_fail=True`) → 변환까지 끝냄 |

## 13-2. 6단계 단계도

```mermaid
flowchart TD
    A(["python 03_train_export.py"]) --> B{"--only-export ?"}
    B -- 아니오 --> S1["① 분할<br/>04_split_dataset.py<br/>train 70 / val 20 / test 10"]
    S1 --> S2["② 학습<br/>05_train.py -y [--epochs N]<br/>yolo11n.pt → best.pt"]
    S2 --> S3["③ 검증<br/>06_validate.py --split val<br/>mAP·P·R 합격 판정"]
    S3 --> S4["④ 테스트<br/>07_test.py<br/>conf 0.5 · 320px 실사용 조건"]
    S4 --> C{"models/best.pt 있나?"}
    B -- 예 --> C
    C -- 없음 --> E["❌ 먼저 학습하세요"]
    C -- 있음 --> S5["⑤ 변환<br/>09_export.py<br/>best.onnx + best_ncnn_model/"]
    S5 --> S6["⑥ 압축 make_zip()<br/>pt + onnx + ncnn + model_info.txt"]
    S6 --> F["scp 명령 출력"]
```

## 13-3. run() 공통 실행기 순서도

```mermaid
flowchart LR
    R1["run(title, script, *args, allow_fail)"] --> R2["명령 조립<br/>python pc/scripts/script --config config.yaml ..."]
    R2 --> R3["subprocess.run"]
    R3 --> R4{"returncode == 0?"}
    R4 -- 예 --> OK["계속"]
    R4 -- 아니오 --> R5{"allow_fail?"}
    R5 -- 예 --> WARN["⚠️ 경고만 출력 후 계속"]
    R5 -- 아니오 --> STOP["sys.exit"]
```

## 13-4. make_zip() 순서도

```mermaid
flowchart TD
    Z1["config.yaml 읽기 (classes, imgsz)"] --> Z2["export/dice_model_시각.zip 생성"]
    Z2 --> Z3["best.pt, best.onnx 있으면 넣기"]
    Z3 --> Z4{"best_ncnn_model/model.ncnn.param 있나?<br/>(변환 완성본 확인)"}
    Z4 -- 예 --> Z5["ncnn 폴더 통째로 넣기"]
    Z4 -- 아니오 --> Z6["※ ncnn 없이 onnx/pt 만"]
    Z5 & Z6 --> Z7["model_info.txt<br/>classes · imgsz · 생성 시각 · 사용 순서"]
    Z7 --> Z8["파일 목록·크기 출력"]
```

> ⚠️ 03 의 안내 문구와 drive_hooks.py 주석에는 예전 파일명 `04_drive_yolo_test.py` 가 남아 있습니다. 현재 라즈봇 실행 파일은 **`04_drive_onnx.py`** 입니다.

## 13-5. config.yaml 구조도

```mermaid
flowchart TD
    CFG["config.yaml"] --> CL["classes<br/>[dice] — 순서 = 번호"]
    CFG --> SP["split<br/>ratio · seed · group_by_prefix"]
    CFG --> TR["train<br/>model yolo11n.pt · epochs 100 · imgsz 320<br/>batch 16 · patience 15 · device auto<br/>extra: fliplr 0.5 · mosaic 1.0 · close_mosaic 5"]
    CFG --> VA["validate<br/>imgsz 320 · conf 0.001 · iou 0.6<br/>thresholds: map50 0.70 · map50_95 0.40 · P/R 0.70"]
    CFG --> TE["test<br/>split test · conf 0.5 · match_iou 0.5"]
    CFG --> PR["predict<br/>imgsz 320 · conf 0.5"]
    CFG --> EX["export<br/>formats [onnx, ncnn] · imgsz 320 · half false"]
```

> 💡 **validate 의 conf 0.001 vs test 의 conf 0.5** — 검증은 mAP 계산을 위해 거의 모든 후보를 보고(곡선 전체), 테스트는 실제 주행처럼 0.5 이상만 봅니다.

---

# Part 14. 학습의 원리

## 14-1. 한 번의 학습 스텝 순서도

```mermaid
flowchart TD
    B["배치 16장 + 라벨"] --> AUG["증강"]
    AUG --> FWD["순전파 forward<br/>2100 후보 × 16장"]
    FWD --> ASG["정답 배정 TAL<br/>어떤 후보가 어떤 정답 담당?"]
    ASG --> LOSS["손실 = 7.5·box + 0.5·cls + 1.5·dfl"]
    LOSS --> BWD["역전파 backward<br/>각 가중치의 기울기"]
    BWD --> OPT["optimizer.step()<br/>가중치 = 가중치 − lr × 기울기"]
    OPT --> EMA["EMA 가중치 갱신<br/>(평균 낸 안정된 사본)"]
```

## 14-2. 전이학습 (Transfer Learning)

```mermaid
flowchart LR
    COCO["COCO 데이터 12만 장<br/>80 클래스로 사전학습"] --> PRE["yolo11n.pt<br/>선·모서리·모양 이미 앎"]
    PRE --> KEEP["Backbone·Neck 지식 유지"]
    PRE --> NEWH["Head 클래스 부분만 새로<br/>(80 → 1)"]
    KEEP & NEWH --> FT["우리 주사위 100장으로 미세조정"]
    FT --> BEST["best.pt"]
```

| 비교 | 처음부터 학습 | 전이학습 ✅ |
|---|---|---|
| 필요한 사진 | 수천~수만 | 수십~수백 |
| 학습 시간 | 수 시간~수일 | 수 분~수십 분 |
| 초기 성능 | 0 | 이미 모양 인식 가능 |

## 14-3. 손실 함수 3종

```mermaid
flowchart TD
    L["총 손실"] --> LB["박스 손실 CIoU (×7.5)<br/>겹침 + 중심 거리 + 가로세로비"]
    L --> LD["DFL 손실 (×1.5)<br/>경계 거리 분포가 정답 근처로 모이게"]
    L --> LC["클래스 손실 BCE (×0.5)<br/>정답 클래스 점수 ↑ 나머지 ↓"]
```

### CIoU 직관

```text
CIoU = IoU − (중심 거리² / 둘을 감싸는 박스 대각선²) − α·v
         │            │                                  └ 가로세로 비율 차이 벌점
         │            └ 겹치지 않아도 "얼마나 가까운지" 알려줌
         └ 겹친 정도
박스 손실 = 1 − CIoU   (완벽하면 0)
```

### BCE 직관

```text
정답 = 1 (주사위), 예측 점수 p
  p = 0.9 → 손실 = −log(0.9) = 0.105  (작음, 잘함)
  p = 0.5 → 손실 = −log(0.5) = 0.693
  p = 0.1 → 손실 = −log(0.1) = 2.303  (큼, 크게 혼남)
```

## 14-4. 정답 배정 TAL (Task-Aligned Assigner)

```mermaid
flowchart TD
    T1["정답 박스 하나"] --> T2["정답 박스 안에 중심이 있는 후보들만"]
    T2 --> T3["정렬 점수 = 클래스점수^0.5 × IoU^6"]
    T3 --> T4["상위 10개 (topk=10) 를 '양성' 으로"]
    T4 --> T5["한 후보가 여러 정답에 걸리면<br/>IoU 큰 쪽 하나만"]
    T5 --> T6["나머지 후보 = 음성 (배경)"]
```

> 💡 "점수도 높고 위치도 정확한" 후보에게 정답을 맡깁니다. 분류와 위치를 **같이 잘하는 후보**가 살아남도록 훈련됩니다.

## 14-5. 학습률 스케줄

```mermaid
xychart-beta
    title "학습률 변화 (warmup 3 epoch → 서서히 감소, 예시)"
    x-axis "epoch" [0, 1, 2, 3, 10, 20, 40, 60, 80, 100]
    y-axis "lr" 0 --> 0.011
    line [0.0, 0.0033, 0.0067, 0.01, 0.0094, 0.0085, 0.0065, 0.0045, 0.0025, 0.0001]
```

```mermaid
flowchart LR
    W["Warmup<br/>처음 3 epoch 천천히 올림<br/>사전학습 지식 보호"] --> M["본 학습<br/>큰 보폭"] --> D["감쇠<br/>lrf 0.01 까지 줄임<br/>미세 조정"]
```

## 14-6. 학습 전체 루프 알고리즘

```text
알고리즘 TRAIN(config)
  model ← load("yolo11n.pt"); Head 의 클래스 수 ← len(classes)
  data  ← data.yaml
  best_fitness ← 0;  stale ← 0
  for epoch in 1..epochs:
      if epoch == epochs − close_mosaic + 1: mosaic ← off
      lr ← schedule(epoch)                       # warmup → decay
      for batch in train_loader(batch=16, augment=True):
          pred   ← model(batch.images)
          target ← TAL(pred, batch.labels)
          loss   ← 7.5·CIoU + 1.5·DFL + 0.5·BCE
          loss.backward(); optimizer.step(); optimizer.zero_grad()
          ema.update(model)
      metrics ← validate(ema, val)               # P, R, mAP50, mAP50-95
      fitness ← 0.1·mAP50 + 0.9·mAP50-95
      save last.pt
      if fitness > best_fitness: best_fitness ← fitness; save best.pt; stale ← 0
      else stale += 1
      if stale ≥ patience(15): break
  return best.pt
```

---

# Part 15. 학습 하이퍼파라미터 표

| 파라미터 | 이 프로젝트 | 올리면 | 내리면 | 언제 바꾸나 |
|---|---|---|---|---|
| `epochs` | 100 | 더 오래 학습 (과적합 위험) | 빨리 끝남 (덜 학습) | 손실이 아직 떨어지는 중이면 ↑ |
| `patience` | 15 | 오래 기다림 | 일찍 멈춤 | 수업 시간 부족 시 ↓ |
| `imgsz` | 320 | 작은 물체 ↑, 느려짐 | 빨라짐, 작은 물체 ↓ | Pi 속도와 맞춤 |
| `batch` | 16 | 안정적, 메모리 ↑ | 메모리 ↓ | GPU 메모리 부족 시 8 |
| `lr0` | 0.01 (기본) | 빠르지만 불안정 | 느리지만 안정 | 보통 건드리지 않음 |
| `mosaic` | 1.0 | 다양성 ↑ | 실제 사진에 가까움 | 사진이 매우 많으면 ↓ |
| `fliplr` | 0.5 | 좌우 다양성 | | 비대칭 물체면 0 |
| `close_mosaic` | 5 | 마지막 적응 길게 | | |
| `seed` | 42 | — | — | 재현성 |
| `device` | auto | — | — | Mac 은 `mps` 가능 |

## 15-1. 시간이 부족할 때 결정 순서도

```mermaid
flowchart TD
    T0{"수업 남은 시간?"} -->|"30분 이상"| T1["기본 100 epoch (patience 로 일찍 끝날 수 있음)"]
    T0 -->|"10~30분"| T2["--epochs 30"]
    T0 -->|"10분 미만"| T3["--epochs 10 시연용<br/>(점수 낮을 수 있음 안내)"]
    T1 & T2 & T3 --> T4["GPU 없으면 시간 ×3~5 예상"]
```

---

# Part 16. 평가 지표

## 16-1. TP · FP · FN 판정 순서도

```mermaid
flowchart TD
    A["예측 박스들 (점수 높은 순)"] --> B{"같은 클래스 정답 중<br/>IoU ≥ 기준(0.5) 인 것?"}
    B -- 없음 --> FP["FP 헛검출"]
    B -- 있음 --> C{"그 정답이 이미<br/>다른 예측과 짝지어졌나?"}
    C -- 예 --> FP2["FP 중복"]
    C -- 아니오 --> TP["TP 맞춤 (짝 짓기)"]
    D["끝까지 짝 없는 정답"] --> FN["FN 놓침"]
```

## 16-2. 지표 정의표

| 지표 | 식 | 의미 | 우리 합격선 |
|---|---|---|---|
| Precision | TP / (TP+FP) | 잡은 것 중 진짜 | ≥ 0.70 |
| Recall | TP / (TP+FN) | 진짜 중 잡은 것 | ≥ 0.70 |
| AP | P-R 곡선 아래 넓이 | 한 클래스 종합 | |
| mAP50 | IoU 0.5 기준 AP 의 클래스 평균 | 대충 맞으면 인정 | ≥ 0.70 |
| mAP50-95 | IoU 0.50, 0.55 … 0.95 10단계 평균 | 박스 정밀도까지 | ≥ 0.40 |
| per_class_map50_min | 가장 약한 클래스 | 한 클래스만 망가짐 방지 | ≥ 0.60 |

## 16-3. conf 에 따른 P·R 줄다리기

```mermaid
flowchart LR
    LOW["conf 낮게 0.2<br/>많이 잡음"] --> LR["Recall ↑ Precision ↓<br/>놓치진 않지만 헛검출"]
    HIGH["conf 높게 0.8<br/>확실한 것만"] --> HR["Precision ↑ Recall ↓<br/>헛검출 없지만 놓침"]
```

```mermaid
xychart-beta
    title "conf 에 따른 Precision / Recall (예시)"
    x-axis "conf" [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
    y-axis "값" 0 --> 1
    line [0.55, 0.68, 0.78, 0.84, 0.89, 0.92, 0.95, 0.97, 0.99]
    line [0.97, 0.95, 0.93, 0.90, 0.86, 0.80, 0.71, 0.58, 0.35]
```

> 위 선 = Precision, 아래로 떨어지는 선 = Recall. **자율주행 정지 용도**는 놓치면 위험하므로 Recall 을 조금 더 챙기는 쪽(conf 0.4~0.5)이 보통입니다.

## 16-4. 혼동행렬 읽기 (5차시 예시)

```text
             예측 →  car  green  oo   red   xx   background
 정답 ↓ car         [45    0     0    0     0     5 ]
        green       [ 0   38     0    4     0     3 ]   ← green 을 red 로 4번 착각
        oo          [ 0    0    40    0     6     2 ]   ← oo 를 xx 로 6번 (모양 비슷)
        red         [ 0    2     0   41     0     2 ]
        xx          [ 0    0     3    0    39     3 ]
        background  [ 3    1     0    2     1     - ]   ← 배경을 car 로 3번 (FP)
```

```mermaid
flowchart TD
    CM["혼동행렬 칸"] --> D1["대각선 = 맞춤"]
    CM --> D2["클래스끼리 칸 = 혼동<br/>→ 두 클래스 사진 더 / 라벨 확인"]
    CM --> D3["background 열 = 놓침 FN<br/>→ 그 클래스 다양한 사진"]
    CM --> D4["background 행 = 헛검출 FP<br/>→ 배경 사진 추가"]
```

---

# Part 17. 학습 결과 그래프 읽기 (runs/…/results.png)

## 17-1. 그래프 판정 순서도

```mermaid
flowchart TD
    G0["results.png 열기"] --> G1{"train loss 가 내려가나?"}
    G1 -- 아니오 --> X1["학습 안 됨<br/>라벨 형식·클래스 수·lr 확인"]
    G1 -- 예 --> G2{"val loss 도 같이 내려가나?"}
    G2 -- "예" --> G3{"mAP50 이 아직 오르는 중?"}
    G3 -- 예 --> X2["덜 학습 → epochs ↑"]
    G3 -- 아니오 --> X3["✅ 수렴, 정상"]
    G2 -- "아니오, 어느 순간부터 올라감" --> X4["과적합<br/>사진 다양성 ↑, 증강 유지, epochs ↓"]
```

## 17-2. 정상 vs 과적합 예시

```mermaid
xychart-beta
    title "정상 학습 (예시) — train/val 손실이 같이 감소"
    x-axis "epoch" [1, 10, 20, 30, 40, 50, 60]
    y-axis "box loss" 0 --> 2.5
    line [2.2, 1.5, 1.2, 1.0, 0.9, 0.85, 0.82]
    line [2.0, 1.6, 1.3, 1.15, 1.05, 1.0, 0.98]
```

```mermaid
xychart-beta
    title "과적합 (예시) — val 손실이 다시 올라감"
    x-axis "epoch" [1, 10, 20, 30, 40, 50, 60]
    y-axis "box loss" 0 --> 2.5
    line [2.2, 1.3, 0.9, 0.6, 0.45, 0.35, 0.28]
    line [2.0, 1.5, 1.3, 1.35, 1.5, 1.65, 1.8]
```

## 17-3. runs 폴더 산출물

| 파일 | 내용 | 보는 법 |
|---|---|---|
| `results.png` / `results.csv` | epoch 별 손실·지표 | 17-1 순서도 |
| `confusion_matrix.png` | 혼동행렬 | 16-4 |
| `PR_curve.png` | P-R 곡선 | 오른쪽 위로 볼록할수록 좋음 |
| `F1_curve.png` | conf 별 F1 | **꼭짓점의 conf** 가 추천 conf |
| `labels.jpg` | 박스 크기·위치 분포 | 한쪽에 몰렸으면 수집 편향 |
| `val_batch*_pred.jpg` | 예측 시각화 | 눈으로 실패 확인 |
| `weights/best.pt`, `last.pt` | 가중치 | best 를 사용 |

---

# Part 18. 모델 변환 (Export)

## 18-1. 왜 변환하나

```mermaid
flowchart LR
    PT["best.pt<br/>PyTorch 전용<br/>torch 수백 MB 필요"] -->|"09_export.py"| ONNX["best.onnx<br/>표준 계산 그래프<br/>onnxruntime 만 있으면 됨"]
    PT -->|"09_export.py"| NCNN["best_ncnn_model/<br/>ARM CPU 최적화<br/>Pi 에서 가장 빠름"]
```

| 형식 | 라즈봇 필요 패키지 | 속도 | 사용 파일 |
|---|---|---|---|
| `.pt` | torch + ultralytics (무거움) | 느림 | — |
| `.onnx` | onnxruntime, numpy, opencv | 보통 | ✅ 04, 05, 06 |
| ncnn | ncnn 또는 ultralytics | 빠름 | 확장 과제 |

## 18-2. ONNX 변환 단계도

```mermaid
flowchart TD
    E1["best.pt 로드"] --> E2["더미 입력 1×3×320×320 생성"]
    E2 --> E3["모델에 한 번 통과시키며<br/>연산 그래프 기록 (trace)"]
    E3 --> E4["DFL·디코딩까지 그래프에 포함<br/>출력 1×(4+nc)×2100"]
    E4 --> E5["메타데이터 저장<br/>names · imgsz · stride"]
    E5 --> E6["best.onnx"]
```

> 💡 `04_drive_onnx.py` 가 클래스 이름을 아는 방법: `sess.get_modelmeta().custom_metadata_map["names"]` → `{0: 'dice'}`. 그래서 클래스가 바뀌어도 코드 수정 없이 이름이 표시됩니다.

## 18-3. 고정 입력 크기 주의

```mermaid
flowchart TD
    Q{"export imgsz 와<br/>코드 입력 크기가 같나?"} -- 예 --> OK["정상"]
    Q -- 아니오 --> NG["ONNX 실행 오류 (shape mismatch)"]
    NOTE["04 는 inp.shape[2] 를 읽어<br/>자동으로 크기를 맞춤 ✅"] -.-> OK
```

## 18-4. 양자화 (확장)

| 방식 | 크기 | 속도 | 정확도 | 비고 |
|---|---|---|---|---|
| FP32 (현재, `half: false`) | 100% | 기준 | 기준 | 가장 안전 |
| FP16 | 50% | CPU 에선 이득 적음 | 거의 동일 | GPU 용 |
| INT8 | 25% | 1.5~2배 | 약간 하락 | 보정용 사진 필요 |

---

# Part 19. `04_drive_onnx.py` — 자율주행 + 검출 (파일 하나 완결판)

## 19-1. 요약 카드

| 항목 | 내용 |
|---|---|
| 역할 | 자율주행 원본(2_autoplot) + 설정창 + onnxruntime 검출기를 **한 파일에** 합침 |
| 실행 위치 | 🚗 라즈봇 VNC |
| 필요 | `models/best.onnx`, Raspbot_Lib, (없으면 자동 pip) opencv-python·numpy·onnxruntime |
| 동작 | 주사위가 보이면 정지 + 삐익 → 사라지고 `resume_delay`(3초) 뒤 다시 주행 |
| 찾기 표시 | `[05]` = YOLO 추가 부분, `[FIX-1~9]` = 주행 버그 수정 |

## 19-2. 명령행 옵션표

| 옵션 | 기본 | 의미 |
|---|---|---|
| `--model` | `models/best.onnx` | 모델 경로 |
| `--conf` | 0.5 | 검출 기준 점수 (낮을수록 많이 잡음) |
| `--every` | 3 | N 프레임마다 YOLO (주행을 부드럽게) |
| `--no-stop` | 꺼짐 | 정지 없이 박스만 표시 |
| `--resume-delay` | 3 | 사라진 뒤 출발까지 초 |
| `--beep` | — | 정지 시 삐익 길이 |

## 19-3. 파일 구성 단계도 (위에서 아래로)

```mermaid
flowchart TD
    P0["[05] 0단계: 인자 해석 · ensure_packages()<br/>없는 pip 자동 설치"] --> P1["[05] OnnxDetector 정의 + 모델 로드<br/>모델 없으면 바로 종료 (하드웨어 켜기 전)"]
    P1 --> P2["1단계: Raspbot · 카메라 초기화<br/>320×240 · 버퍼 1 (FIX-8)"]
    P2 --> P3["2단계: 설정창 (트랙바)<br/>밝기·대비·채도·게인·서보·ROI·RGB 가중치"]
    P3 --> P4["3단계: 영상 처리 함수<br/>ROI · 원근변환 · 가중 그레이 · 선 검출"]
    P4 --> P5["4단계: 대시보드 그리기"]
    P5 --> P6["5단계: 모터 제어 함수"]
    P6 --> P7["6단계: 방향 결정<br/>analyze_histogram · decide_direction (FIX-1~4)"]
    P7 --> P8["7단계: 키보드 · 정리 함수"]
    P8 --> P9["8단계: 메인 루프"]
```

## 19-4. 메인 루프 한 바퀴 순서도 (가장 중요!)

```mermaid
flowchart TD
    A(["while True"]) --> B["cap.read()"]
    B --> C{"성공?"}
    C -- 아니오 --> C1["FIX-9: 정지 → 0.03초 후 재시도<br/>연속 실패 많으면 종료"]
    C1 --> A
    C -- 예 --> D["FIX-5: 부저 끌 시각 지났으면 OFF"]
    D --> E{"frame_count % every == 0 ?"}
    E -- 아니오 --> I
    E -- 예 --> F["⭐ DETECTOR.predict(원본 frame, conf)"]
    F --> G{"--no-stop ?"}
    G -- 예 --> I
    G -- 아니오 --> H{"검출 있음?"}
    H -- "있음 & 아직 정지 아님" --> H1["dice_stop=True · car_stop()<br/>모터 ON 이면 삐익 (논블로킹)"]
    H -- "있음" --> H2["dice_last_seen = 지금"]
    H -- "없음 & 정지 중" --> H3{"사라진 지 resume_delay 초 지남?"}
    H3 -- 예 --> H4["dice_stop=False → GO"]
    H3 -- 아니오 --> H5["Clear: GO in Ns"]
    H1 & H2 & H4 & H5 --> I["서보 각도 바뀌었으면 rotate_servo"]
    I --> J["process_frame<br/>ROI → 원근변환 → RGB 가중 → 이진화"]
    J --> K["히스토그램 → decide_direction"]
    K --> L{"모터 ON & 일시정지 아님 & dice_stop 아님?"}
    L -- 예 --> M["control_car(direction)"]
    L -- 아니오 --> N["정지 유지"]
    M & N --> O["대시보드 + 박스 그리기 (draw_dice)"]
    O --> P["handle_keyboard_input"]
    P --> Q{"ESC?"}
    Q -- 예 --> R(["cleanup_and_exit"])
    Q -- 아니오 --> A
```

## 19-5. 정지/재출발 상태도

```mermaid
stateDiagram-v2
    [*] --> 주행
    주행 --> 정지: 주사위 검출 (삐익)
    정지 --> 정지: 계속 보임 (last_seen 갱신)
    정지 --> 대기: 안 보임
    대기 --> 정지: 다시 보임
    대기 --> 주행: resume_delay 초 경과
```

## 19-6. OnnxDetector 클래스 해부

```mermaid
classDiagram
    class OnnxDetector {
        +sess : InferenceSession
        +input_name : str
        +size : int  (모델 입력, 보통 320)
        +names : dict  (메타데이터의 클래스 이름)
        +__init__(path)
        +predict(frame, conf=0.5, iou=0.5) list
        +nms(boxes, scores, iou)$ list
    }
```

```mermaid
sequenceDiagram
    participant MAIN as 메인 루프
    participant DET as OnnxDetector
    participant ORT as onnxruntime
    MAIN->>DET: predict(frame 240×320×3)
    DET->>DET: ① 레터박스 r, px, py
    DET->>DET: ② RGB · CHW · /255 → 1×3×320×320
    DET->>ORT: sess.run
    ORT-->>DET: 1×(4+nc)×2100
    DET->>DET: ③ [0].T → 2100×(4+nc)
    DET->>DET: ④ argmax 클래스 · 점수 ≥ conf
    DET->>DET: ⑤ (cx,cy,w,h) → (x1,y1,x2,y2) 원본 좌표
    DET->>DET: ⑥ nms → clip
    DET-->>MAIN: [(name, score, [x1,y1,x2,y2]), ...]
```

## 19-7. predict() 코드 줄별 설명

| 코드 | 설명 |
|---|---|
| `r = min(self.size / h, self.size / w)` | 비율 유지 배율 (320×240 → 1.0) |
| `px, py = (size-nw)/2, (size-nh)/2` | 좌우·상하 여백 (0, 40) |
| `cv2.copyMakeBorder(..., 114)` | 회색 패딩 — 학습과 동일 |
| `img[:, :, ::-1]` | BGR → RGB |
| `.transpose(2, 0, 1)[None]` | HWC → 1×C×H×W |
| `/ 255.0` | 0~1 정규화 |
| `[0][0].T` | 배치 제거 후 전치 → 행=후보 |
| `scores.argmax(1)` | 후보별 최고 클래스 |
| `keep = sc >= conf` | 점수 필터 |
| `(cx - bw/2 - px) / r` | 여백 빼고 배율 나눠 원본 좌표 |
| `self.nms(...)` | 중복 제거 |
| `.clip(0, w)` | 화면 밖 좌표 자르기 |

## 19-8. FIX 목록 단계도

```mermaid
flowchart LR
    F1["FIX-1<br/>히스토그램 비율<br/>행 수까지 나눔"] --> F2["FIX-2<br/>정면 벽 회피<br/>방향 고정"]
    F2 --> F3["FIX-3<br/>회전 유지<br/>지그재그 방지"]
    F3 --> F4["FIX-4<br/>막다른 길 랜덤 1회"]
    F4 --> F5["FIX-5<br/>논블로킹 부저"]
    F5 --> F6["FIX-6<br/>LED 바뀔 때만 I2C"]
    F6 --> F7["FIX-7<br/>print 10프레임마다"]
    F7 --> F8["FIX-8<br/>카메라 버퍼 1"]
    F8 --> F9["FIX-9<br/>프레임 실패 재시도"]
```

| FIX | 문제 | 해결 | YOLO 와의 관계 |
|---|---|---|---|
| 1 | center 20% 규칙 미동작 | 비율 정규화 | — |
| 2 | 정면 벽에 돌진 | 회피 방향 래치 | — |
| 3 | 좌우 떨림 | turn hold | — |
| 4 | 매 프레임 랜덤 | 한 번 정한 방향 유지 | — |
| 5 | sleep 부저로 화면 멈춤 | 끌 시각만 기록 | 정지 판단 지연 제거 |
| 6 | 매 프레임 I2C | 변경 시만 | CPU 여유 → 추론 시간 확보 |
| 7 | 매 프레임 print | 10프레임마다 | 동일 |
| 8 | 카메라 버퍼에 옛 프레임 | 버퍼 1 | **검출이 '지금' 화면을 봄** |
| 9 | 1회 실패로 종료 | 정지 후 재시도 | 안전 |

## 19-9. 결정 방향 알고리즘 (decide_direction) 순서도

```mermaid
flowchart TD
    D0["히스토그램 → L, C, R 합과 비율"] --> D1{"벽 회피 중이고<br/>중앙 아직 막힘?"}
    D1 -- 예 --> W["wall_dir 유지"]
    D1 -- 아니오 --> D2{"|R − L| > direction_threshold?"}
    D2 -- 예 --> T["선이 적은 쪽으로 회전<br/>(R>L → LEFT)"]
    D2 -- 아니오 --> D3{"회전 유지 hold > 0<br/>& 중앙 막힘?"}
    D3 -- 예 --> H["직전 회전 유지"]
    D3 -- 아니오 --> D4{"center_ratio < 0.2?"}
    D4 -- 예 --> U["UP 직진"]
    D4 -- 아니오 --> D5{"(L+R)/2 > up_threshold<br/>또는 L == R?"}
    D5 -- 예 --> WL["정면 벽!<br/>직전 방향 또는 랜덤 1회 → 래치"]
    D5 -- 아니오 --> FR["선이 조금 적은 쪽"]
```

---

# Part 20. 후처리 알고리즘 심화

## 20-1. 후처리 전체 단계도

```mermaid
flowchart LR
    R["원시 출력<br/>2100 후보"] --> S1["① 클래스 argmax"] --> S2["② conf 필터"] --> S3["③ 좌표 변환<br/>cxcywh → xyxy"] --> S4["④ 레터박스 역변환"] --> S5["⑤ NMS"] --> S6["⑥ clip"] --> OUT["최종 박스"]
```

## 20-2. 숫자로 따라가기 (예제)

```text
카메라 320×240, 모델 320. r=1.0, px=0, py=40

후보 #1234 : cx=160, cy=150, w=60, h=60, dice=0.91
  ① 클래스 = dice(0), 점수 0.91
  ② 0.91 ≥ 0.5 → 통과
  ③ x1 = 160−30 = 130, y1 = 150−30 = 120, x2 = 190, y2 = 180   (320×320 기준)
  ④ 역변환: x = (x − 0)/1.0,  y = (y − 40)/1.0
       → (130, 80) ~ (190, 140)                               (320×240 원본 기준)
  ⑤ NMS: 옆 칸 후보 #1235 (131,81)~(189,141) 0.88 → IoU≈0.94 > 0.5 → 삭제
  ⑥ 화면 안 → 그대로
결과: ("dice", 0.91, [130, 80, 190, 140])
```

## 20-3. 클래스별 NMS vs 전체 NMS

| 방식 | 설명 | 04 / day5 |
|---|---|---|
| 전체 NMS (class-agnostic) | 클래스 상관없이 겹치면 하나 | 현재 코드 방식 |
| 클래스별 NMS | 같은 클래스끼리만 비교 | ultralytics 기본 |

> 💡 red 와 green 박스가 같은 신호등에 겹쳐 나오면 전체 NMS 는 점수 높은 하나만 남깁니다. 신호등에는 오히려 유리합니다. 반면 주차칸 oo 위에 car 가 겹쳐 있으면 하나가 사라질 수 있으니 확장 과제로 실험해 보세요.

## 20-4. 시간 복잡도

| 단계 | 연산량 | Pi5 체감 |
|---|---|---|
| 전처리 | 320×320×3 | ~1ms |
| onnxruntime | 모델 전체 | **대부분 (수십 ms)** |
| conf 필터 | 2100 | <0.1ms |
| NMS | k² (k=남은 후보) | <0.5ms |

---

# Part 21. `day5_common.py` — 5차시 공통 부품

## 21-1. 모듈 구성도

```mermaid
flowchart TD
    subgraph DC["day5_common.py"]
        CFG["0. Day5Config<br/>모든 조정값"]
        DET["1. Det · to_dets · is_traffic_light_cut"]
        OD["2. OnnxDetector (04 와 동일)"]
        CF["3. Confirmer · presence"]
        LN["4. lane_binary · LaneDecider · direction_to_wheels"]
        FSM["5. Command · MissionFSM"]
        DR["6. draw (화면)"]
        MK["7. MockBot · open_bot · selftest"]
    end
    OD --> DET --> CF --> FSM
    LN --> FSM
    CFG -.-> DET & CF & FSM
```

## 21-2. 클래스 의미 (5차시)

| 클래스 | 의미 | 행동 |
|---|---|---|
| `car` | 장애물 | 긴 삐익 + 정지 → 사라지고 1초 뒤 출발 |
| `red` | 빨간불 | 긴 삐익 + 정지 → green 대기 |
| `green` | 초록불 | 출발 |
| `oo` | 주차 가능 | 짧은 삐익 → 추적 → 가까우면 주차 완료 |
| `xx` | 주차 금지 | 따라가지 않고 반대쪽으로 피함 |
| `tlight` | (선택) 신호등 몸체 | 고개 들기 트리거 |

## 21-3. 검출 → 이벤트 → 명령 파이프라인 단계도

```mermaid
flowchart LR
    RAW["predict()<br/>[(name, conf, box)]"] --> TD["to_dets()<br/>· 면적 필터 min_area<br/>· 클래스별 가장 큰 1개<br/>· area, cx(-1~1), bottom(0~1)"]
    TD --> PR["presence()<br/>클래스별 보임/안보임<br/>+ tl_cut 판정"]
    PR --> CF["Confirmer.update()<br/>N 프레임 연속 → 1회 이벤트"]
    CF --> EV["events = {'red'}"]
    EV --> FSM["MissionFSM.step(events, dets, now)"]
    TD --> FSM
    FSM --> CMD["Command<br/>wheels · tilt · beep · use_lane"]
```

## 21-4. Det 필드 그림

```text
   화면 320×240
   x: 0 ───────────────── 320
      cx = −1        0        +1          area   = 박스넓이 / 화면넓이 (0~1)
   ┌───────────────────────────┐          cx     = 박스 중심의 좌우 위치 (−1 왼쪽, +1 오른쪽)
   │                           │          bottom = 박스 아랫변 / 화면높이 (1 이면 화면 맨 아래 = 매우 가까움)
   │         ┌─────┐           │
   │         │ oo  │           │
   │         └─────┘ ← bottom  │
   └───────────────────────────┘
```

## 21-5. min_area 필터 표 (멀리 있는 것 무시)

| 클래스 | min_area | 의미 |
|---|---|---|
| red / green | 0.0008 | 아주 작아도 인정 (신호등 램프는 작음) |
| tlight | 0.004 | |
| xx | 0.015 | |
| oo | 0.02 | |
| car | 0.03 | 화면 3% 이상일 때만 = 가까운 장애물만 |

## 21-6. Confirmer 알고리즘 (깜빡임 방지)

```text
알고리즘 CONFIRMER.update(present)
  for 각 클래스 name:
      if present[name]: hit[name] += 1; miss[name] = 0
      else:             hit[name] = 0;  miss[name] += 1
                        if miss[name] ≥ release(2): armed[name] = True     # 재무장
      if present[name] and armed[name] and hit[name] ≥ confirm[name]:
          armed[name] = False                                             # 한 번만 발사
          fired.append(name)
  return fired
```

```mermaid
stateDiagram-v2
    [*] --> 무장
    무장 --> 카운트: 보임 (hit=1)
    카운트 --> 카운트: 계속 보임 (hit+1)
    카운트 --> 무장: 안 보임 (hit=0)
    카운트 --> 발사: hit ≥ confirm (이벤트 1회)
    발사 --> 해제: 계속 보여도 다시 안 쏨
    해제 --> 해제: 보임
    해제 --> 무장: release 프레임 연속 안 보임
```

```text
프레임 :  1   2   3   4   5   6   7   8   9
red 보임:  ●   ●   ●   ●   ○   ○   ●   ●   ●
hit    :  1   2   3   4   0   0   1   2   3
miss   :  0   0   0   0   1   2   0   0   0
이벤트 :      🔔                      🔔         (confirm=2, release=2)
                          ↑ 2프레임 안 보여 재무장
```

## 21-7. 신호등 잘림(tl_cut) 판정 순서도

```mermaid
flowchart TD
    A["dets"] --> B{"red 또는 green 박스의<br/>윗변 y1 ≤ 4px ?"}
    B -- 예 --> CUT["tl_cut = True<br/>카메라가 너무 아래를 봄"]
    B -- 아니오 --> C{"tlight 만 보이고<br/>red·green 없음?"}
    C -- 예 --> CUT
    C -- 아니오 --> NO["tl_cut = False"]
```

## 21-8. 차선 이진화 lane_binary 단계도

```mermaid
flowchart TD
    L1["frame 320×240"] --> L2["ROI 사다리꼴<br/>roi_top 695‰ ~ roi_bottom 812‰"]
    L2 --> L3["원근 변환 → 위에서 본 320×240"]
    L3 --> L4["RGB 가중 그레이<br/>R 0.30 · G 0.40 · B 0.60"]
    L3 --> L5["HSV 빨강 마스크"]
    L4 --> L6["이중 임계값<br/>gray > max(detect−30, 80) AND gray > 50"]
    L5 & L6 --> L7["OR 합치기"]
    L7 --> L8["모폴로지 CLOSE → OPEN (3×3)"]
    L8 --> L9["binary mask"]
```

## 21-9. 바퀴 배치 (direction_to_wheels)

| 방향 | FL | RL | FR | RR | 동작 |
|---|---|---|---|---|---|
| UP | up | up | up | up | 직진 |
| LEFT | −down | −down | up | up | 제자리 좌회전 |
| RIGHT | up | up | −down | −down | 제자리 우회전 |
| None | 0 | 0 | 0 | 0 | 정지 |

---

# Part 22. MissionFSM — 5차시 미션 상태 기계

## 22-1. 전체 상태도

```mermaid
stateDiagram-v2
    [*] --> LANE
    LANE --> CAR_STOP: car 이벤트 (쿨다운 지남)
    PARK_TRACK --> CAR_STOP: car 이벤트
    LANE --> LOOK_UP_MOVE: tl_cut (신호등 잘림)
    LANE --> RED_STOP: red 이벤트
    LANE --> PARK_TRACK: oo 이벤트

    LOOK_UP_MOVE --> LOOK_UP_VOTE: 서보 안정 0.4초
    LOOK_UP_VOTE --> RED_STOP: 투표 결과 red
    LOOK_UP_VOTE --> LOOK_DOWN: green / none / 3초 타임아웃
    RED_STOP --> LOOK_DOWN: green 이벤트 또는 30초 타임아웃
    LOOK_DOWN --> LANE: 서보 안정 + red 3초 무시

    CAR_STOP --> LANE: 1.5초 이상 정지 & 사라진 지 1초<br/>또는 10초 타임아웃

    PARK_TRACK --> LANE: oo 1초 이상 놓침
    PARK_TRACK --> PARKED: area ≥ 0.18 또는 bottom ≥ 0.92
    PARKED --> [*]
```

## 22-2. 우선순위 단계도

```mermaid
flowchart TD
    P0["FSM.step()"] --> P1{"① 최우선: 상태가 LANE/PARK_TRACK<br/>& car 이벤트 & 쿨다운 지남?"}
    P1 -- 예 --> CS["CAR_STOP + 긴 삐익"]
    P1 -- 아니오 --> P2{"상태별 처리"}
    P2 -->|LANE| LA["② tl_cut → 고개 들기<br/>③ red → 정지<br/>④ oo → 주차 추적<br/>⑤ xx 가까우면 회피 바이어스<br/>⑥ 아니면 차선 주행"]
    P2 -->|LOOK_UP_*| LU["서보 안정 → 투표"]
    P2 -->|RED_STOP| RS["green 기다림"]
    P2 -->|CAR_STOP| CA["사라짐 확인"]
    P2 -->|PARK_TRACK| PK["oo 따라가기"]
```

## 22-3. LANE 상태 상세 순서도

```mermaid
flowchart TD
    A["LANE"] --> B{"tl_cut 이벤트 &<br/>red 무시 시간 지남?"}
    B -- 예 --> B1["→ LOOK_UP_MOVE<br/>tilt = 45"]
    B -- 아니오 --> C{"red 이벤트 &<br/>red 무시 시간 지남?"}
    C -- 예 --> C1["→ RED_STOP 긴 삐익"]
    C -- 아니오 --> D{"oo 이벤트?"}
    D -- 예 --> D1["→ PARK_TRACK 짧은 삐익"]
    D -- 아니오 --> E{"xx 보이고 area > 0.03?"}
    E -- 예 --> E1["바퀴 직접 지정<br/>xx 반대쪽으로 bias = 8"]
    E -- 아니오 --> F["use_lane=True<br/>차선 주행 (15, 8)"]
```

## 22-4. 신호등 고개 들기 시퀀스

```mermaid
sequenceDiagram
    participant Y as YOLO
    participant F as FSM
    participant S as 서보(tilt)
    participant M as 모터
    Y->>F: tl_cut (신호등 위가 잘림)
    F->>S: tilt 0 → 45
    F->>M: 정지
    Note over F: LOOK_UP_MOVE — 0.4초 흔들린 프레임 버림
    F->>F: LOOK_UP_VOTE 시작
    loop 새 YOLO 결과마다 1표 (최대 5표 / 3초)
        Y->>F: red / green / none
    end
    alt 다수결 red
        F->>F: RED_STOP (고개 든 채 green 대기)
        Y->>F: green 이벤트
        F->>S: tilt 45 → 0
    else green / none
        F->>S: tilt 45 → 0
    end
    F->>F: LOOK_DOWN 0.4초 → red 3초 무시 → LANE
```

## 22-5. 주차 추적 알고리즘

```text
알고리즘 PARK_TRACK
  oo ← dets["oo"]
  if oo 없음:
      if 놓친 지 > 1.0초: → LANE ("O lost")
      else: 반 속도로 직진 (잠깐 가려졌을 수 있음)
  if oo.area ≥ 0.18 or oo.bottom ≥ 0.92: → PARKED (삐삐 삐삐)
  steer ← 14 × oo.cx                            # 오른쪽에 있으면 +, 오른쪽으로 꺾음
  if xx 보임: steer −= 0.5 × 8 × xx.cx            # xx 반대쪽으로
  speed ← 12 × max(0.5, 1 − oo.area / 0.18)     # 가까울수록 감속
  L, R ← speed + steer, speed − steer
  wheels ← (L, L, R, R)
```

```mermaid
flowchart LR
    O1["oo 멀리<br/>area 0.03"] -->|"speed 10"| O2["oo 중간<br/>area 0.09"] -->|"speed 6"| O3["oo 가까이<br/>area 0.18"] --> P["PARKED 🅿️"]
```

## 22-6. Day5Config 조정값 총정리

| 그룹 | 이름 | 값 | 의미 |
|---|---|---|---|
| YOLO | conf / iou | 0.45 / 0.5 | |
| YOLO | confirm | red2 green2 car2 oo3 xx3 | 연속 프레임 |
| YOLO | release | 2 | 재무장 |
| YOLO | max_det_age_s | 0.6 | 오래된 검출 무시 |
| 서보 | pan / tilt_drive / tilt_look_up | 95 / 0 / 45 | |
| 서보 | servo_settle_s | 0.4 | 흔들림 대기 |
| 서보 | look_up_votes / timeout | 5 / 3.0 | |
| 주행 | speed_up / speed_down | 15 / 8 | |
| 주행 | park_speed / park_gain | 12 / 14.0 | |
| 주행 | xx_avoid_gain | 8.0 | |
| 미션 | red_timeout_s | 30 | green 못 봐도 출발 |
| 미션 | green_ignore_red_s | 3 | 출발 직후 red 무시 |
| 미션 | car_min_stop / resume / timeout / cooldown | 1.5 / 1.0 / 10 / 4 | |
| 미션 | park_done_area / bottom / lost | 0.18 / 0.92 / 1.0 | |

## 22-7. selftest — 하드웨어 없이 FSM 점검

```mermaid
flowchart LR
    S1["가짜 검출 시퀀스<br/>_det('red', box)"] --> S2["Confirmer → FSM 를 시간 0.1초씩 진행"]
    S2 --> S3["상태 전이 기대값과 비교 check()"]
    S3 --> S4{"모두 통과?"}
    S4 -- 예 --> OK["exit 0"]
    S4 -- 아니오 --> NG["exit 1 + 실패 항목"]
```

```bash
python3 05_day5_basic.py --selftest
```

---

# Part 23. `05_day5_basic.py` vs `06_day5_thread.py`

## 23-1. 05 단일 루프 순서도

```mermaid
flowchart TD
    A(["while True"]) --> B["① cap.read() — 카메라 기다림"]
    B --> C["beeper.tick() 부저 패턴 진행"]
    C --> D{"frame_count % every(2) == 0?"}
    D -- 예 --> E["② YOLO predict<br/>⏳ 이 동안 모터 명령 못 바꿈 (한계 1)"]
    E --> F["to_dets → presence → Confirmer → events"]
    D -- 아니오 --> G
    F --> G["신선도 체크 (0.6초)"]
    G --> H["③ FSM.step → Command"]
    H --> I["④ tilt · beep 실행"]
    I --> J{"use_lane?"}
    J -- 예 --> K["⑤ lane_binary → LaneDecider → 바퀴"]
    J -- 아니오 --> L["lane.reset · cmd.wheels"]
    K & L --> M["화면 · 키"]
    M --> A
```

## 23-2. 05 타이밍 다이어그램

```mermaid
gantt
    title 05 단일 루프 (YOLO 2프레임마다, 예시 ms)
    dateFormat x
    axisFormat %L
    section 프레임1
    카메라      :0, 33
    차선+모터   :33, 38
    section 프레임2
    카메라      :38, 71
    YOLO (제어 멈춤) :crit, 71, 151
    FSM+모터    :151, 156
    section 프레임3
    카메라      :156, 189
    차선+모터   :189, 194
```

## 23-3. 06 스레드 구조도

```mermaid
flowchart LR
    subgraph T1["CameraThread"]
        C1["cap.read() 반복"] --> C2["sh.frame (최신 1장) + frame_id"]
    end
    subgraph T2["YoloThread"]
        Y1["최신 프레임 (같은 id 면 건너뜀)"] --> Y2["predict"] --> Y3["sh.dets 갱신"]
        Y2 --> Y4["Confirmer → ev[name].set() ★"]
    end
    subgraph T3["BeepThread"]
        B1["beep_q.get()"] --> B2["패턴 재생 (hw_lock)"]
    end
    subgraph MAIN["Main 제어 40Hz"]
        M1["collect_events()<br/>is_set → clear"] --> M2["FSM.step"] --> M3["모터·서보 (hw_lock)"]
    end
    C2 --> Y1
    C2 --> MAIN
    Y3 --> MAIN
    Y4 --> M1
    M2 -->|"beep_q.put"| B1
```

## 23-4. 06 이벤트 시퀀스

```mermaid
sequenceDiagram
    participant CAM as CameraThread
    participant Y as YoloThread
    participant M as Main(40Hz)
    participant B as BeepThread
    CAM->>CAM: frame_id=101 저장
    Y->>Y: frame 101 추론 (80ms)
    M->>M: 제어 25ms 마다 계속 (차선 주행)
    M->>M: 제어
    M->>M: 제어
    Y->>Y: red 2연속 확인
    Y->>M: ev["red"].set()
    M->>M: collect_events → {'red'} → clear()
    M->>M: FSM → RED_STOP, 바퀴 정지
    M->>B: beep_q.put(BEEP_LONG)
    B->>B: 0.6초 삐익 (제어 안 막힘)
```

## 23-5. 동기화 규칙

| 규칙 | 이유 |
|---|---|
| `Event.set()` 은 YoloThread 만 | 생산자 1명 |
| `Event.clear()` 는 Main 만 | 소비자 1명 → 경쟁 없음 |
| frame / dets 는 각자 lock 안에서 읽고 쓰기 | 반쯤 바뀐 데이터 방지 |
| 모터·서보·부저는 `hw_lock` 안에서 | I2C 버스 충돌 방지 |
| 카메라 0.3초 이상 새 프레임 없으면 정지 | 옛 화면으로 달리지 않기 |
| 검출이 0.6초보다 오래되면 무시 | 지연된 판단 방지 |

## 23-6. 비교표

| 항목 | 05 basic | 06 thread |
|---|---|---|
| 구조 | while 하나 | 스레드 4개 |
| YOLO 동안 제어 | ❌ 멈춤 | ✅ 계속 |
| 제어 주기 | 카메라 FPS 에 묶임 | `--hz 40` |
| 코드 난이도 | 쉬움 | 어려움 (lock, Event) |
| 디버깅 | 쉬움 | 어려움 |
| 추천 | 처음 이해 | 실제 대회 |

---

# Part 24. 속도 최적화 (라즈베리파이 5)

## 24-1. 한 프레임 시간 예산

```mermaid
pie title 04 한 프레임 시간 비중 (YOLO 실행 프레임, 예시)
    "YOLO 추론" : 70
    "카메라 대기" : 15
    "차선 처리" : 5
    "대시보드 그리기" : 8
    "기타" : 2
```

## 24-2. 최적화 결정 순서도

```mermaid
flowchart TD
    S0{"FPS 가 낮다"} --> S1["화면의 YOLO ms 확인"]
    S1 --> S2{"YOLO > 100ms?"}
    S2 -- 예 --> A1["① --every 2~3"]
    A1 --> A2["② imgsz 320 확인 (640 이면 4배 느림)"]
    A2 --> A3["③ yolo11n 사용 확인 (s 이상 금지)"]
    A3 --> A4["④ ncnn 변환 사용 (확장)"]
    A4 --> A5["⑤ 06 스레드 구조"]
    S2 -- 아니오 --> B1{"카메라 대기 큼?"}
    B1 -- 예 --> B2["버퍼 1 (FIX-8) · 해상도 320×240"]
    B1 -- 아니오 --> B3["대시보드 축소 · print 줄이기 · VNC 끄고 실행"]
```

## 24-3. 팁 표

| 방법 | 효과 | 단점 |
|---|---|---|
| `--every N` | YOLO 부담 1/N | 반응 늦음 (N×33ms) |
| imgsz 256 | 약 1.5배 빠름 | 작은 물체 ↓ (재학습 필요) |
| ncnn | 1.3~2배 | 설치 필요 |
| INT8 양자화 | 1.5~2배 | 정확도 ↓ |
| 스레드 분리 | 제어 부드러움 | 복잡 |
| onnxruntime 스레드 수 지정 | 다른 작업과 CPU 분배 | 실험 필요 |
| 방열판·팬 | 열 스로틀링 방지 | — |

---

# Part 25. 트러블슈팅 결정 트리

## 25-1. 큰 갈래

```mermaid
flowchart TD
    P{"무엇이 문제?"} -->|"실행 자체가 안 됨"| E["25-2 실행 오류"]
    P -->|"검출이 안 됨"| D["25-3 미검출"]
    P -->|"엉뚱한 걸 잡음"| F["25-4 오검출"]
    P -->|"검출은 되는데 차가 이상"| C["25-5 주행"]
    P -->|"학습이 이상"| T["25-6 학습"]
```

## 25-2. 실행 오류

| 메시지/증상 | 원인 | 해결 |
|---|---|---|
| `No display` | SSH 로 실행 | VNC 터미널에서 실행 |
| `best.onnx 없음` | 모델 복사 안 함 | `models/best.onnx` 확인 |
| `No module named onnxruntime` | 미설치 | `pip install --no-cache-dir onnxruntime numpy` |
| `drive_hooks.py is an old version` | 구버전 | 새 drive_hooks.py 복사 |
| `Drive source 찾을 수 없음` | 03_self_driving 없음 | 저장소 전체 복사 또는 00 사용 |
| pip 설치 실패 (PC) | Python 3.13+ | Python 3.12 가상환경 |
| 카메라 검은 화면 | 다른 프로그램이 카메라 사용 | 다른 창 종료, 재부팅 |

## 25-3. 미검출 순서도

```mermaid
flowchart TD
    A["주사위가 있는데 박스 없음"] --> B{"--conf 0.3 이면 잡히나?"}
    B -- 예 --> B1["점수가 낮음 = 학습 사진과 다름<br/>→ 그 상황 사진 추가 수집"]
    B -- 아니오 --> C{"PC 에서 같은 사진으로<br/>predict 하면 잡히나?"}
    C -- 예 --> C1["라즈봇 전처리/모델 파일 문제<br/>→ 최신 best.onnx 인지, imgsz 확인"]
    C -- 아니오 --> D{"val mAP50 ≥ 0.7?"}
    D -- 아니오 --> D1["모델 자체가 약함 → 사진·라벨 보강"]
    D -- 예 --> D2["val 과 실제 환경이 다름<br/>→ 01 로 실제 위치·조명에서 수집"]
```

## 25-4. 오검출 순서도

```mermaid
flowchart TD
    A["없는데 박스"] --> B{"무엇을 잡았나?"}
    B -->|"흰 선·반사"| B1["그 장면 배경 사진 추가 (빈 라벨)"]
    B -->|"비슷한 물체"| B2["그 물체 사진을 배경으로 추가<br/>또는 새 클래스로"]
    B -->|"한 순간 깜빡"| B3["Confirmer confirm ↑ / conf ↑"]
    B -->|"멀리 작은 것"| B4["min_area ↑"]
```

## 25-5. 주행 문제

| 증상 | 원인 | 해결 |
|---|---|---|
| 정지했다 바로 출발 반복 | 검출 깜빡임 | `--resume-delay` ↑, every ↓ |
| 너무 늦게 정지 | every 큼, 추론 느림 | every 1~2, 06 구조 |
| 신호등 앞에서 계속 고개 들기 | tl_cut 오판 | `top_edge_px` 조정, tlight 라벨 확인 |
| 주차칸에서 멈추지 않음 | park_done 값 | 실측 area 출력 보고 조정 |
| 좌우로 흔들림 | 차선 임계값 | turn_hold ↑, direction_threshold 조정 |

## 25-6. 학습 문제

| 증상 | 원인 | 해결 |
|---|---|---|
| mAP 0 | 라벨 경로·클래스 번호 오류 | 03_check_labels, data.yaml |
| 첫 epoch 부터 매우 높음 | 데이터 누수 | group_by_prefix |
| val loss 상승 | 과적합 | 다양성 ↑, epochs ↓ |
| 너무 느림 | CPU 학습 | epochs ↓, GPU/Colab |

---

# Part 26. 학생 과제 (코드는 직접 작성)

> 강사 코드는 기본만 제공합니다. 아래는 학생이 스스로 구현해 보는 확장 과제입니다.

```mermaid
flowchart LR
    L1["⭐ 기초"] --> L2["⭐⭐ 응용"] --> L3["⭐⭐⭐ 심화"]
```

| 난이도 | 과제 | 힌트 위치 | 확인 방법 |
|---|---|---|---|
| ⭐ | conf 0.3 / 0.5 / 0.7 에서 정지 횟수 비교표 작성 | `--conf` | 같은 코스 3회 주행 |
| ⭐ | 배경 사진 0% vs 20% 학습 후 오검출 비교 | 01, 03 | 혼동행렬 background 행 |
| ⭐ | 화면에 YOLO ms 와 FPS 그래프 기록 | 04 대시보드 | csv 저장 |
| ⭐⭐ | 클래스별 박스 색 다르게 | `draw_dice` | 화면 |
| ⭐⭐ | "cone 이면 감속, person 이면 정지" | 04 의 `DETECTOR.predict` 다음 | 실제 주행 |
| ⭐⭐ | 박스 면적으로 거리 추정 → 가까울 때만 정지 | `Det.area` 참고 | 거리별 실험 |
| ⭐⭐ | Confirmer 를 04 에 붙여 깜빡임 정지 제거 | day5_common | 정지 횟수 |
| ⭐⭐⭐ | 클래스별 NMS 로 바꾸고 차이 분석 | `nms()` | car+oo 겹침 장면 |
| ⭐⭐⭐ | ncnn 모델로 추론 속도 비교 | `best_ncnn_model/` | ms 비교표 |
| ⭐⭐⭐ | imgsz 256 / 320 / 416 학습 후 속도·mAP 그래프 | config.yaml | 표·그래프 |
| ⭐⭐⭐ | 05 와 06 의 정지 반응 시간 측정 | 로그 시각 | 평균·최대 ms |
| ⭐⭐⭐ | FSM 에 '횡단보도' 상태 추가 설계 (상태도 먼저) | MissionFSM | selftest 시나리오 추가 |

## 26-1. 과제 보고서 단계도

```mermaid
flowchart TD
    R1["① 가설<br/>'배경 사진을 넣으면 오검출이 준다'"] --> R2["② 변수 하나만 바꾸기"]
    R2 --> R3["③ 같은 조건으로 3회 이상 측정"]
    R3 --> R4["④ 표·그래프"]
    R4 --> R5["⑤ 결론 + 다음 실험"]
```

---

# Part 27. 용어집

| 용어 | 뜻 | 이 프로젝트에서 |
|---|---|---|
| YOLO | You Only Look Once, 한 번에 검출 | YOLO11n |
| 객체 검출 | 물체 종류 + 위치 박스 | dice, car, red… |
| 클래스 | 물체 종류 | config.yaml `classes` |
| 바운딩 박스 | 물체를 감싸는 사각형 | x1,y1,x2,y2 |
| 라벨 | 정답 박스 파일 | `cls cx cy w h` |
| 정규화 좌표 | 사진 크기로 나눈 0~1 값 | 라벨 형식 |
| 데이터셋 분할 | train/val/test 로 나눔 | 70/20/10 |
| 데이터 누수 | 비슷한 사진이 train·val 양쪽에 | group_by_prefix |
| 증강 | 사진 변형으로 다양성 ↑ | mosaic, fliplr |
| 전이학습 | 사전학습 모델에서 출발 | yolo11n.pt |
| epoch | 전체 train 을 한 번 다 봄 | 100 |
| batch | 한 번에 넣는 사진 수 | 16 |
| 학습률 lr | 가중치를 고치는 보폭 | 0.01 |
| 손실 loss | 틀린 정도 | box, cls, dfl |
| 과적합 | train 만 잘하고 새 사진은 못함 | val loss 상승 |
| patience | 개선 없으면 기다리는 epoch | 15 |
| Backbone | 특징 추출부 | C3k2, SPPF, C2PSA |
| Neck | 다중 스케일 결합 | FPN+PAN |
| Head | 박스·클래스 출력 | Detect |
| stride | 격자 한 칸의 픽셀 크기 | 8, 16, 32 |
| 앵커 프리 | 미리 정한 틀 없이 예측 | YOLO11 |
| DFL | 경계 거리를 분포로 예측 | reg_max 16 |
| IoU | 겹친 정도 | NMS·채점 |
| NMS | 중복 박스 제거 | iou 0.5 |
| conf | 점수 기준 | 0.45~0.5 |
| Precision | 잡은 것 중 진짜 | ≥0.7 |
| Recall | 진짜 중 잡은 것 | ≥0.7 |
| mAP50 | IoU 0.5 기준 평균 정밀도 | ≥0.7 |
| mAP50-95 | 엄격 기준 평균 | ≥0.4 |
| 혼동행렬 | 정답 vs 예측 표 | confusion_matrix.png |
| ONNX | 표준 모델 형식 | best.onnx |
| onnxruntime | ONNX 실행 엔진 | 04~06 |
| NCNN | 모바일/ARM 추론 엔진 | best_ncnn_model |
| 레터박스 | 비율 유지 + 패딩 | 114 회색 |
| blob | 모델 입력 텐서 | 1×3×320×320 |
| FSM | 유한 상태 기계 | MissionFSM |
| Confirmer | N 프레임 확인기 | confirm, release |
| Event | 스레드 간 신호 | 06 |
| Lock | 동시 접근 방지 | hw_lock |
| 몽키패치 | 실행 중 함수 바꿔치기 | drive_hooks |

---

# Part 28. FAQ

**Q1. 왜 YOLO11n 인가요? 더 큰 모델이 정확하지 않나요?**
A. 라즈베리파이 CPU 에서 실시간(초당 10회 이상 검출)이 되는 것은 n 크기입니다. 정확도가 부족하면 모델을 키우기보다 **사진을 실제 환경에서 더 찍는 것**이 효과가 큽니다.

**Q2. 학습은 640 이 기본인데 왜 320 인가요?**
A. 라즈봇 카메라가 320×240 이고, 추론도 320 으로 합니다. 학습·추론 크기를 같게 해야 성능이 그대로 나오고, 640 보다 계산량이 약 1/4 입니다.

**Q3. PC 에서는 잘 잡히는데 라즈봇에서는 안 돼요.**
A. 대부분 카메라 조건 차이입니다. 01_collect_drive.py 로 **실제 주행 화면**에서 다시 찍고, capture_log.csv 의 설정과 주행 설정을 맞추세요.

**Q4. 배경 사진은 왜 필요한가요?**
A. "여기엔 아무것도 없다"를 배워야 흰 선·반사를 주사위로 착각하지 않습니다. 박스 없이 넘기면 빈 라벨이 됩니다.

**Q5. 클래스 순서를 바꾸면 안 되는 이유는?**
A. 라벨 파일에는 이름이 아닌 번호만 저장됩니다. 순서가 바뀌면 0번이 다른 물체를 가리킵니다.

**Q6. conf 는 얼마가 좋나요?**
A. `runs/.../F1_curve.png` 의 꼭짓점 conf 가 출발점입니다. 정지용이면 놓치지 않도록 조금 낮게(0.4~0.5).

**Q7. --every 3 이면 무엇이 달라지나요?**
A. 3 프레임에 한 번만 YOLO 를 돌려 차선 주행이 부드러워집니다. 대신 검출 반응이 최대 3 프레임(약 0.1초) 늦습니다.

**Q8. 05 와 06 중 무엇을 써야 하나요?**
A. 이해는 05, 실제 성능은 06. 같은 FSM 을 쓰므로 결과 차이는 "언제 판단하느냐"뿐입니다.

**Q9. ultralytics 를 라즈봇에 설치해야 하나요?**
A. 04~06 은 onnxruntime 만 있으면 됩니다. torch 설치는 무겁고 오래 걸립니다.

**Q10. mAP 가 0.95 인데 실전에서 별로예요.**
A. 데이터 누수나 val 이 너무 쉬운 경우입니다. test 를 **다른 날·다른 조명**에서 찍은 사진으로 만들어 보세요.

**Q11. 신호등 빨강을 초록으로 헷갈려요.**
A. ① 증강 hsv_h 를 올리지 않았는지 ② 카메라 채도(Saturation)가 0 이면 색 구분이 어려우니 수집·주행 모두 같은 채도로 올려서 다시 수집 ③ 혼동행렬 확인.

**Q12. 학습이 너무 오래 걸려요.**
A. `python 03_train_export.py --epochs 20`, GPU 가 있는지 확인(device auto), 수업에서는 미리 학습한 모델을 백업으로 준비.

---

# Part 29. 최종 체크리스트

## 29-1. 수업 전 (강사)

```mermaid
flowchart LR
    B1["☐ PC 가상환경 3.12"] --> B2["☐ 라즈봇 onnxruntime"] --> B3["☐ 03_self_driving 복사"] --> B4["☐ 백업 best.onnx"] --> B5["☐ 주사위·트랙·조명"]
```

| ☐ | 항목 |
|---|---|
| ☐ | PC: `python -c "import ultralytics, cv2, onnxruntime"` OK |
| ☐ | 라즈봇: `python3 -c "import onnxruntime, cv2, numpy"` OK |
| ☐ | 라즈봇: `03_self_driving/2_autoplot___rgb_filter.py` 존재 |
| ☐ | 백업용 `models/best.onnx` (학습 실패 대비) |
| ☐ | `05_day5_basic.py --selftest` 통과 |

## 29-2. 수업 중 (학생) 단계 체크

| 단계 | ☐ | 확인 |
|---|---|---|
| 01 | ☐ | 100장 이상, 배경 10~20%, 거리·각도·조명 다양 |
| 02 | ☐ | 모든 사진 라벨, 점검 오류 0 |
| 03 | ☐ | mAP50 ≥ 0.70, results.png 과적합 없음 |
| 03 | ☐ | zip 안에 best.onnx 존재 |
| 04 | ☐ | 주사위 앞에서 정지, 치우면 3초 뒤 출발 |
| 04 | ☐ | YOLO ms 기록, 오검출 장면 스냅샷(S) |

## 29-3. 수업 후 회고

```mermaid
flowchart TD
    Q1["무엇이 잘 잡혔나?"] --> Q2["무엇을 놓쳤나? (스냅샷)"]
    Q2 --> Q3["원인: 데이터 / 모델 / 코드 / 설정?"]
    Q3 --> Q4["다음에 바꿀 변수 하나"]
    Q4 --> Q5["01 로 돌아가 반복 🔁"]
```

---

## 🏁 마지막 한 장 요약

```mermaid
flowchart LR
    A["📷 찍고<br/>01"] --> B["✏️ 그리고<br/>02"] --> C["🧠 배우고<br/>03"] --> D["📦 바꾸고<br/>03"] --> E["🚗 달리고<br/>04~06"] --> F["🔍 고치고"] --> A
```

> **YOLO 끝판의 핵심 한 줄:** 모델은 *본 것만 안다*. 라즈봇이 실제로 볼 화면을, 실제 조건으로, 다양하게 보여 주는 것이 정확도의 90% 입니다.
