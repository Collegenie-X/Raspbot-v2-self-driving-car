# 🏁 YOLO11 끝판 가이드 — 원리부터 라즈봇 자율주행까지

> 이 문서는 [README.md](README.md) 의 01→02→03→04 실습을 **"왜 그렇게 하는지"** 까지 끝까지 파고드는 심화 교재입니다.
> 마인드맵 · 단계도 · 순서도 · 시퀀스도 · 상태도 · 알고리즘 의사코드 · 표 로 구성했습니다.
> 대상 코드: `01_collect_drive.py`, `02_label.py`, `03_train_export.py`, `04_drive_onnx.py`, `day5_common.py`, `05_day5_basic.py`, `06_day5_thread.py`, `config.yaml`

---

## 📚 목차

| Part | 제목 | 핵심 질문 |
|---|---|---|
| 0 | 전체 마인드맵 | YOLO 를 이루는 모든 것은? |
| 1 | 컴퓨터 비전 지도 | 분류·검출·분할은 어떻게 다른가? |
| 2 | 객체 인식의 역사 | Haar → R-CNN → YOLO 로 왜 넘어왔나? |
| 3 | YOLO 핵심 아이디어 | "한 번만 본다"는 정확히 무슨 뜻인가? |
| 4 | YOLO11 아키텍처 해부 | Backbone·Neck·Head 안에는 무엇이 있나? |
| 5 | 텐서 모양 추적 | 320×320 사진이 어떻게 2100개 후보가 되나? |
| 6 | 데이터 수집 전략 | 어떤 사진을 몇 장 찍어야 하나? |
| 7 | 라벨링 완전정복 | 박스는 어떻게 그려야 정답인가? |
| 8 | 데이터셋 구조와 분할 | train/val/test 는 왜 나누나? |
| 9 | 데이터 증강 | mosaic 는 왜 쓰나? |
| 10 | 학습의 원리 | 손실·정답배정·최적화는 어떻게 돌아가나? |
| 11 | 학습 하이퍼파라미터 | 어떤 값을 바꾸면 무엇이 달라지나? |
| 12 | 평가 지표 | mAP·P·R·혼동행렬은 어떻게 읽나? |
| 13 | 학습 결과 그래프 읽기 | results.png 로 과적합을 어떻게 알아보나? |
| 14 | 모델 변환 (Export) | .pt → .onnx / ncnn 에서 무슨 일이 일어나나? |
| 15 | 라즈봇 추론 파이프라인 | 한 프레임은 어떤 순서로 처리되나? |
| 16 | 후처리 알고리즘 | 레터박스·IoU·NMS 는 어떻게 계산하나? |
| 17 | 자율주행과 결합 | 검출 결과를 주행 판단에 어떻게 연결하나? |
| 18 | 5차시 미션 FSM | 신호등·장애물·주차를 어떻게 처리하나? |
| 19 | 단일 루프 vs 스레드 | 05 와 06 은 무엇이 다른가? |
| 20 | 속도 최적화 | 라즈베리파이 5 에서 FPS 를 올리려면? |
| 21 | 트러블슈팅 결정 트리 | 안 될 때 어디부터 보나? |
| 22 | 학생 과제 | 스스로 확장해 볼 것들 |
| 23 | 용어집 | 헷갈리는 단어 총정리 |
| 24 | FAQ | 자주 묻는 질문 |
| 25 | 최종 체크리스트 | 수업 전·중·후 점검표 |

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
