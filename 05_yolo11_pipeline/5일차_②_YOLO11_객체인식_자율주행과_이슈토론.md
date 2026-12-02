# 5일차 ② YOLO11 객체 인식 기반 자율주행 — 클래스 · 데이터 · 판단 · 이슈 토론

> Haar Cascade(1클래스, 초록불 30%) → **YOLO11n 다중 클래스** 전환.
> 주행 코드는 `5일차_①_실제주행_소스와_이슈토론.md`, 판단 로직은 `day5_common.py` 의 `MissionFSM`.

---

## 0. 전체 흐름

```mermaid
flowchart LR
    A["📷 수집<br/>00_capture / 01_collect_drive"] --> B["🏷 라벨링<br/>02_label"]
    B --> C["🧠 학습<br/>03_train_export<br/>yolo11n imgsz=320"]
    C --> D["📦 ONNX 변환<br/>day5.onnx"]
    D --> E["🚗 주행<br/>05 basic / 06 thread"]
    E -->|"오인식 장면 스냅샷(S키)"| A
```

---

## 1. Haar Cascade → YOLO11 비교

```mermaid
flowchart TB
    subgraph HAAR["4일차: Haar Cascade + HSV"]
        h1[슬라이딩 윈도우] --> h2[신호등 1클래스] --> h3[ROI HSV 비율<br/>red / green 판단]
        h3 --> h4["초록불 30% → 85%<br/>(검정 배경 + 데이터 보강)"]
    end
    subgraph YOLO["5일차: YOLO11n"]
        y1[1회 CNN 순전파] --> y2["5~6 클래스 동시<br/>car green oo red xx (tlight)"] --> y3[NMS] --> y4[색까지 클래스로 학습]
    end
```

| 항목 | Haar + HSV | YOLO11n |
|---|---|---|
| 클래스 | 1개 (+색은 HSV 로 별도 판단) | 여러 개를 동시에 |
| 조명 변화 | HSV 임계값 튜닝 필요 | 데이터로 학습 |
| 속도 (Pi 5, 320) | 약 40ms | ONNX 100~150ms, NCNN 50~80ms |
| 필요한 것 | xml 1개 | 라벨링 데이터 수백 장 |

---

## 2. 클래스 정의

```mermaid
mindmap
  root((YOLO11 클래스))
    신호등
      red : 켜진 빨간 램프
      green : 켜진 초록 램프
      tlight : 신호등 몸체·하단 (선택, 추천)
    주차
      oo : O 마크 → 목표
      xx : X 마크 → 회피
    장애물
      car : 자동차 모형
```

```yaml
# data.yaml
names:
  0: car
  1: green
  2: oo
  3: red
  4: xx
  5: tlight   # 선택
```

### 인식했을 때 동작

| 클래스 | 확정 조건 | 동작 | 알림 |
|---|---|---|---|
| `car` | 2프레임 · 면적 ≥ 3% | 정지 → 사라지고 1s 후 출발 (최대 10s) | 삐익(길게) |
| `red` | 2프레임 · 면적 ≥ 0.08% | 정지 → green 대기 (최대 30s) | 삐익(길게) |
| `green` | 2프레임 | 출발, 3s 동안 red 무시 | 삑 |
| `oo` | **3프레임** · 면적 ≥ 2% | 중심 추적 → 면적 ≥ 18% 면 주차 완료 | 삑 / 삑삑×2 |
| `xx` | 3프레임 | 추적 안 함, 반대로 회피 | — |
| `tlight` | 2프레임, 램프 없음 | 고개 들기 | — |

> 시작할 때 `check_model_classes()` 가 모델 클래스를 검사한다. 주사위(dice) 모델을 넣으면 경고가 뜬다.

---

## 3. 라벨링 규칙

```mermaid
flowchart TB
    subgraph TL["신호등"]
        a1["red / green<br/>켜진 원(램프)만 타이트하게"]
        a2["tlight<br/>하우징 전체<br/>화면에 잘린 하단도 라벨"]
        a3["꺼진 램프는 라벨 X"]
    end
    subgraph PK["주차"]
        b1["oo / xx 마크 전체"]
        b2["O, X 가 함께 나온 사진 필수"]
        b3["비스듬한 각도 · 반쯤 가려진 것"]
    end
    subgraph OB["장애물"]
        c1["car 차량 전체<br/>정면·측면·후면"]
        c2["가까이(화면 절반) 사진 필수"]
    end
```

### 수집 수량 (4일차 교훈: 학습 환경 = 운영 환경)

| 클래스 | 최소 장수 | 꼭 넣을 조건 |
|---|---|---|
| red / green | 클래스당 300 | 주행 tilt 각도, 5~50cm, 형광등 반사, **화면 위가 잘린 것** |
| tlight | 200 | 하단만 보이는 사진 |
| oo / xx | 클래스당 200 | 각도, 둘이 같이, 바닥 반사 |
| car | 200 | 가까움 · 멀리 · 차선 위/옆 |
| 배경 | 100 | 빈 트랙 (오탐 방지) |

### 학습과 변환

```bash
yolo detect train model=yolo11n.pt data=data.yaml imgsz=320 epochs=100 hsv_h=0.0 hsv_v=0.4 fliplr=0.5
```

```bash
yolo export model=runs/detect/train/weights/best.pt format=onnx imgsz=320
```

- `hsv_h=0.0`: **색이 곧 클래스**(red/green)이므로 색조 증강을 끈다
- `hsv_v=0.4`: 밝기 증강은 반사·조명 대응용으로 유지
- `fliplr=0.5`: O, X, 신호등은 좌우 대칭이라 괜찮다

---

## 4. 검출 → 판단 알고리즘

```mermaid
flowchart TD
    F[프레임] --> P["OnnxDetector.predict<br/>letterbox → ONNX → NMS"]
    P --> T["to_dets<br/>① 클래스별 가장 큰 박스<br/>② 면적비 < min_area 버림"]
    T --> CUT["is_traffic_light_cut<br/>red/green y1 ≤ 4px<br/>또는 tlight 만"]
    T --> PR[presence 딕셔너리]
    CUT --> PR
    PR --> CF["Confirmer<br/>연속 N 프레임 → 1회 발행<br/>release 2프레임 후 재무장"]
    CF --> EV["events<br/>(07 에서는 threading.Event)"]
    EV --> FSM[MissionFSM.step]
    T -->|"최신 dets (0.6s 이내)"| FSM
    FSM --> CMD[Command]
```

---

## 5. 핵심 이슈: 카메라가 바닥을 향해 있어 신호등 전체가 보이지 않는다

### 5-1. 왜 생기나

```mermaid
flowchart TB
    subgraph VIEW["tilt=0 카메라 화면 (320×240)"]
        direction TB
        v1["위 10% : 신호등 기둥/하단만 ← 램프는 화면 밖"]
        v2["가운데 : 멀리 있는 O/X, car"]
        v3["ROI 695~812 : 차선 검출 영역"]
    end
    R1["차선은 아래를 봐야 하고"] --- VIEW
    R2["신호등은 위를 봐야 한다"] --- VIEW
```

- tilt 하나로 둘 다 만족하기 어렵다
- **주행 중에 고개를 들면 ROI 원근변환이 틀어져 차선을 잃는다** → 고개는 반드시 **멈춘 상태**에서 든다

### 5-2. 대응 전략

| 전략 | 방법 | 장점 | 단점 | 채택 |
|---|---|---|---|---|
| A. 타협 각도 | tilt 를 살짝 올려 멀리 있는 신호등이 위쪽에 걸리게 | 단순 | 가까워지면 잘림 | ✅ |
| B. 하단 인식 → 고개 들기 | 잘림/tlight 감지 → 정지 → tilt↑ → 다수결 | 확실 | 약 1초 정지 | ✅ |
| C. 잘린 램프 학습 | 반쪽 램프도 red/green 라벨 | 고개를 안 들어도 됨 | 데이터 많이 필요 | ✅ |
| D. 정지선 인식 | 체커 무늬 정지선 클래스 추가 | 위치 정확 | 클래스 추가 | 토론 |
| E. 카메라 2대 / 광각 | 하드웨어 변경 | 근본 해결 | 비용 | ✗ |

### 5-3. 고개 들기 순서도

```mermaid
sequenceDiagram
    participant Y as YOLO
    participant F as FSM
    participant S as 서보 tilt
    participant M as 모터
    Y->>F: tl_cut 확정 (잘린 램프 or tlight)
    F->>M: 정지
    F->>S: 0 → 45
    Note over F: LOOK_UP_MOVE 0.4s<br/>흔들린 프레임 · 이전 각도 검출 버림
    loop 새 det_id 5개
        Y-->>F: red / green / none 1표
    end
    alt 다수결 red
        F->>F: RED_STOP (고개 든 채로 green 대기)
        Y->>F: green 확정
        F->>S: 45 → 0
    else green 또는 none
        F->>S: 45 → 0
    end
    Note over F: LOOK_DOWN 0.4s → LANE<br/>3s 동안 red 무시
```

### 5-4. 판단 알고리즘

```mermaid
flowchart TD
    D{검출 결과} -->|red/green 있음| E{"bbox 위쪽 y1 ≤ 4px ?"}
    E -->|예: 잘림| L[LOOK_UP]
    E -->|아니오: 온전함| R["red → RED_STOP<br/>green → 무시(이미 주행)"]
    D -->|tlight 만| L
    D -->|없음| N[차선 주행]
```

---

## 6. 주차 (oo 추적 · xx 회피) 알고리즘

```mermaid
flowchart TD
    A[LANE] -->|oo 3프레임| B[PARK_TRACK]
    B --> C{oo 보임?}
    C -->|아니오, 1s 이상| A
    C -->|잠깐 안 보임| SL[절반 속도 직진]
    SL --> C
    C -->|예| D["steer = 14 × oo.cx<br/>- 4 × xx.cx (xx 있으면)"]
    D --> E["speed = 12 × max(0.5, 1 - area/0.18)"]
    E --> G{"area ≥ 0.18<br/>또는 bottom ≥ 0.92"}
    G -->|아니오| C
    G -->|예| H[PARKED · 삑삑×2]
```

---

## 7. 장애물 (car)

```mermaid
stateDiagram-v2
    LANE --> CAR_STOP: car 2프레임, 면적 ≥ 3%<br/>삐익
    CAR_STOP --> CAR_STOP: car 보임 → last_seen 갱신
    CAR_STOP --> LANE: 정지 ≥ 1.5s 그리고 1s 동안 안 보임<br/>삑 · 4s 쿨다운
    CAR_STOP --> LANE: 10s 타임아웃
```

---

## 8. 이슈 토론

### 이슈 A. 신호등이 잘려 보일 때, 고개를 드는 게 최선일까?

```mermaid
flowchart LR
    Q{잘린 신호등} --> A1["고개 들기<br/>+확실 / -1초 정지"]
    Q --> A2["잘린 램프 학습<br/>+멈춤 없음 / -데이터"]
    Q --> A3["멀리서 미리 판단<br/>+자연스러움 / -작은 박스"]
    Q --> A4["정지선 기준 정지<br/>+위치 정확 / -클래스 추가"]
```

- 실제 대회 규칙에서 "신호등 앞 정지 위치"가 정해져 있다면 무엇이 유리할까?
- tilt 0 → 45 에서 **차선 ROI 가 무효**가 된다. 고개를 든 채 green 을 보고 바로 출발해도 될까? (현재: 반드시 고개를 내린 다음 출발)
- `top_edge_px=4` 가 너무 작거나 크면 각각 어떤 일이 생길까?

### 이슈 B. red / green 오인식 — 비용이 비대칭이다

| 오류 | 결과 | 심각도 |
|---|---|---|
| red 를 green 으로 | 신호 위반 | 🔴 큼 |
| green 을 red 로 | 잠깐 멈춤 | 🟡 작음 |
| 배경을 red 로 (빨간 경계선!) | 엉뚱한 곳에서 정지 | 🟡 |

- 트랙 경계가 **빨간색**이다. red 오탐을 줄이려면? (면적 필터, 위치 필터: 화면 아래쪽 red 는 무시, 배경 사진 추가)
- red 와 green 의 `confirm` 프레임 수를 다르게 하는 게 맞을까?

### 이슈 C. O 와 X 혼동

- 비스듬히 보면 O 와 X 가 비슷해질까? → `confirm=3` 으로 엄격하게
- 추적 중 O 가 X 로 바뀌어 보이면? (현재: oo 를 1s 놓치면 LANE 복귀)
- 주차 완료 기준을 **면적비**로 할지 **bbox 하단 위치**로 할지? 카메라 tilt 가 바뀌면 둘 중 무엇이 더 안정적일까?

### 이슈 D. car 정지 후 언제 출발할까?

- "삐익 → 멈추고 → 출발" : 인식했다는 것을 알리는 것이 목적이라면 1.5s 정지 후 무조건 출발해도 된다
- car 가 차선 위에 **계속** 있다면? → 10s 타임아웃 후 출발하면 충돌 → 회피(메카넘 횡이동)가 필요할까?
- 출발 직후 같은 car 를 다시 보는 문제 → `car_cooldown_s=4`

### 이슈 E. 속도와 정확도의 균형

```mermaid
flowchart LR
    S1["imgsz 320 → 256<br/>빨라짐 · 작은 신호등 놓침"]
    S2["ONNX → NCNN<br/>약 2배 빠름"]
    S3["every N / 스레드<br/>제어와 분리"]
    S4["yolo11n → yolo11s<br/>정확 · 3배 느림"]
```

- 정지 거리(cm) = 속도 × (추론 ms + confirm × 프레임 간격). 우리 차량 속도 15 에서 몇 cm 일까? 직접 재보자.

### 이슈 F. 도로가 하얗게 찍히는 반사 — YOLO 에도 영향이 있을까?

- 차선 쪽 대책은 ① 문서 이슈 2 에서 다룬다
- YOLO 쪽: 반사 장면을 데이터에 넣기, `hsv_v` 증강, 카메라 노출 고정
- 반사로 green 램프가 하얗게 날아가면? (4일차 초록 LED 약함 문제와 같은 원인)

---

## 9. 정리 — 학생 체크리스트

- [ ] `data.yaml` 클래스 순서와 이름 확인 (`car green oo red xx [tlight]`)
- [ ] 수집 사진이 **라즈봇 카메라 + 주행 tilt** 로 찍혔는가
- [ ] 잘린 신호등 사진을 라벨했는가
- [ ] `--selftest` ALL PASS
- [ ] 실행 로그에 `[WARN]` 없음
- [ ] tilt_look_up, park_done_area 실측값 기록
