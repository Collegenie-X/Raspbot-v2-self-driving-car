# 5차시 ② YOLO11 객체 인식 기반 자율주행 — 클래스 · 데이터 · 판단 · 이슈 토론

> Haar Cascade(1클래스, 초록불 30%) → **YOLO11n 다중 클래스** 전환.
> 주행 코드는 `5일차_①_실제주행_소스와_이슈토론.md`, 미션 판단은 `05_day5_basic.py` / `06_day5_thread.py` 의 `mission()` 함수 (FSM 없이 **"시각 + 깃발"**).

---

## 0. 전체 흐름

```mermaid
flowchart LR
    A["📷 수집<br/>../raspbot/00_capture_raspbot<br/>01_collect_drive"] --> B["🏷 라벨링<br/>02_label"]
    B --> C["🧠 학습<br/>03_train_export<br/>yolo11n imgsz=320"]
    C --> D["📦 ONNX 변환<br/>models/best.onnx"]
    D --> E["🚗 미션 주행 (day5_mission)<br/>04 원리 / 05 basic / 06 thread"]
    E -->|"오인식 장면 → 다시 수집"| A
```

- 수집 · 라벨 · 학습 · 변환은 별도 폴더(`../raspbot`, `../pc`)의 파이프라인이 담당하고, 그 결과물 `best.onnx` 를 `day5_mission/models/` 에 복사해 쓴다.
- 오인식 장면은 미션 코드에 스냅샷 기능이 없으므로, 수집 스크립트(`00_capture_raspbot.py` / `01_collect_drive.py`)로 다시 찍어 데이터에 보강한다.

### 소스 구성

```mermaid
flowchart TD
    subgraph MISSION["🎯 미션 소스 (YOLO11)"]
        F04["04_mission_basic.py<br/>수업용 · sleep 정지 · YOLO 매 프레임"]
        F05["05_day5_basic.py<br/>while 1개 · 시각+깃발 · YOLO_EVERY"]
        F06["06_day5_thread.py<br/>camera / yolo / beep 쓰레드"]
        ONX["onnx_detector.py<br/>OnnxDetector"]
        MDL[("models/best.onnx<br/>imgsz 320")]
        ONX --> MDL
    end
    subgraph DRIVE["🚗 주행 소스"]
        DRV["day5_drive.py<br/>모터 · 차선 · detect · 트랙바 · LED · 화면 · shutdown"]
        LIB["Raspbot_Lib.py"]
        SET["settings_panel.py"]
        DRV --> LIB
        DRV --> SET
    end
    CFG["⚙️ config.py"]
    F04 & F05 & F06 --> DRV
    DRV --> ONX
    F04 & F05 & F06 & DRV --> CFG
```

| 구분 | 파일 | 역할 |
|---|---|---|
| 🚗 주행 | `day5_drive.py` | 평범한 함수 모음: 모터(`drive_lane`, `car_run`, `car_stop`) · 차선(`process_lane`) · YOLO(`load_detector`, `detect`) · 트랙바 · LED · 대시보드 · `shutdown` |
| 🚗 주행 | `Raspbot_Lib.py`, `settings_panel.py` | I2C 하드웨어 · 트랙바 창 |
| 🎯 미션 | `04_mission_basic.py` | 미션 원리 (정지 = `time.sleep`, YOLO 매 프레임) |
| 🎯 미션 | `05_day5_basic.py` | while 루프 1개, 딕셔너리 `M` 으로 미션 기억, YOLO 는 `YOLO_EVERY` 프레임마다 |
| 🎯 미션 | `06_day5_thread.py` | `camera_worker` · `yolo_worker` · `beep_worker` + 메인 루프 (`Lock`, `beep_event`, `stop_event`) |
| 🎯 미션 | `onnx_detector.py`, `models/best.onnx` | onnxruntime 추론 (letterbox → ONNX → NMS) |
| ⚙️ 공용 | `config.py` | 모든 숫자 (`CONF`, `CAR_MIN_AREA`, `PARK_DONE_AREA` …) |

키: `SPACE` 출발/정지 토글 (**정지 상태로 시작**) · `L` LED ON/OFF · `ESC` 종료.

---

## 1. Haar Cascade → YOLO11 비교

```mermaid
flowchart TB
    subgraph HAAR["4차시: Haar Cascade + HSV"]
        h1[슬라이딩 윈도우] --> h2[신호등 1클래스] --> h3[ROI HSV 비율<br/>red / green 판단]
        h3 --> h4["초록불 30% → 85%<br/>(검정 배경 + 데이터 보강)"]
    end
    subgraph YOLO["5차시: YOLO11n"]
        y1[1회 CNN 순전파] --> y2["5 클래스 동시<br/>red green car oo xx"] --> y3[NMS] --> y4[색까지 클래스로 학습]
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
    주차
      oo : O 마크 → 주차 목표
      xx : X 마크 → 주차 금지
    장애물
      car : 자동차 모형
```

```python
# day5_drive.py
REQUIRED_CLASSES = ("red", "green", "car", "oo", "xx")
```

- 순서는 상관없고 **이름**만 맞으면 된다 (대소문자 무시). 학습할 때 `data.yaml` 의 `names` 와 같아야 한다.
- 시작할 때 `load_detector()` 가 모델 클래스를 검사한다. 모델 파일이 없거나 깨지면 종료, 클래스가 모자라면 `[WARN] Missing classes ...` 경고만 띄우고 그 미션은 동작하지 않는다.

### 인식했을 때 동작 (05 · 06 `mission()`, 값은 `config.py`)

| 클래스 | 조건 | 동작 | 알림 |
|---|---|---|---|
| `red` | 보이면 바로 | `RED_STOP_S`(3s) 정지 → green 대기 | 삐익 |
| `green` | 초록불 대기 중일 때 | 출발 | 삐익 |
| `car` | 면적 > `CAR_MIN_AREA`(3%) · `car_ignore` 지남 | `CAR_STOP_S`(3s) 정지 → 출발, 이후 `CAR_IGNORE_S`(2s) 무시 | 삐익 |
| `oo` | 보이면 | 중심x × `PARK_GAIN` 으로 휘어 접근 → 면적 ≥ `PARK_DONE_AREA`(18%) 면 주차 완료 | 처음 삐익 / 완료 삐익 |
| `xx` | `xx_ignore` 지남 | 삐익만 하고 계속 주행, 이후 `XX_IGNORE_S`(3s) 무시 | 삐익 |

> "N 프레임 연속 확인" 같은 확정 단계는 **없다**. 한 번 검출되면 바로 반응한다 (아래 이슈 B 참고).

---

## 3. 라벨링 규칙

```mermaid
flowchart TB
    subgraph TL["신호등"]
        a1["red / green<br/>켜진 원(램프)만 타이트하게"]
        a3["꺼진 램프는 라벨 X"]
        a4["화면 위가 잘린 램프도 라벨"]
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

### 수집 수량 (4차시 교훈: 학습 환경 = 운영 환경)

| 클래스 | 최소 장수 | 꼭 넣을 조건 |
|---|---|---|
| red / green | 클래스당 300 | 주행 tilt 각도, 5~50cm, 형광등 반사, **화면 위가 잘린 것** |
| oo / xx | 클래스당 200 | 각도, 둘이 같이, 바닥 반사 |
| car | 200 | 가까움 · 멀리 · 차선 위/옆 |
| 배경 | 100 | 빈 트랙 (오탐 방지) |

### 학습과 변환

```bash
yolo detect train model=yolo11n.pt data=data.yaml imgsz=320 epochs=100 hsv_h=0.0 hsv_v=0.4 fliplr=0.5
```

```bash
yolo export model=runs/detect/train/weights/best.pt format=onnx imgsz=320
# → best.onnx 를 day5_mission/models/best.onnx 로 복사
```

- `hsv_h=0.0`: **색이 곧 클래스**(red/green)이므로 색조 증강을 끈다
- `hsv_v=0.4`: 밝기 증강은 반사·조명 대응용으로 유지
- `fliplr=0.5`: O, X, 신호등은 좌우 대칭이라 괜찮다
- `../raspbot/03_train_export.py` 를 쓰면 분할 · 학습 · 변환을 한 번에 한다

---

## 4. 검출 → 판단 알고리즘

```mermaid
flowchart TD
    F[프레임] --> P["OnnxDetector.predict<br/>letterbox → ONNX → NMS<br/>conf = C.CONF"]
    P --> T["day5_drive.detect<br/>클래스별 가장 큰 박스만<br/>found = {클래스: (면적비, 중심x -1~1)}<br/>boxes = 화면용 목록"]
    T --> MI["mission(found, now)<br/>if 순서 = 우선순위<br/>parked → stop_until → wait_green → red → car → oo → xx"]
    MI --> ACT["act(action)<br/>GO = drive_lane · PARK = car_run(bias) · STOP = car_stop"]
    T --> DS["dashboard 박스 · DETECTED 표시"]
```

YOLO 를 언제 돌리나:

```mermaid
flowchart LR
    A04["04<br/>매 프레임 detect<br/>(루프가 YOLO 속도에 묶임)"]
    A05["05<br/>frame_no % YOLO_EVERY == 0 일 때만<br/>나머지 프레임은 이전 found 재사용"]
    A06["06<br/>yolo_worker 가 계속 detect<br/>Lock 으로 found 공유"]
    A04 --> A05 --> A06
```

> 면적 하한 필터, 오래된 검출 버리기, 연속 프레임 확정은 현재 코드에 없다. 05 는 `YOLO_EVERY` 프레임 동안, 06 은 다음 YOLO 결과가 나올 때까지 **마지막 found 를 그대로 쓴다.**

---

## 5. 핵심 이슈: 카메라가 바닥을 향해 있어 신호등 전체가 보이지 않는다

### 5-1. 왜 생기나

```mermaid
flowchart TB
    subgraph VIEW["SERVO_TILT=0 카메라 화면 (320×240)"]
        direction TB
        v1["위 10% : 신호등 기둥/하단만 ← 램프는 화면 밖"]
        v2["가운데 : 멀리 있는 O/X, car"]
        v3["ROI 695~812 : 차선 검출 영역"]
    end
    R1["차선은 아래를 봐야 하고"] --- VIEW
    R2["신호등은 위를 봐야 한다"] --- VIEW
```

- tilt 하나로 둘 다 만족하기 어렵다
- 현재 코드는 **주행 중 tilt 를 바꾸지 않는다.** tilt 는 `config.SERVO_TILT` 와 트랙바 `Cam Tilt` 로 정한 한 각도로 고정된다
- 주행 중에 고개를 들면 ROI 원근변환이 틀어져 차선을 잃으므로, 각도를 바꾸는 기능을 만든다면 **멈춘 상태**에서 해야 한다

### 5-2. 대응 전략

| 전략 | 방법 | 장점 | 단점 | 현재 코드 |
|---|---|---|---|---|
| A. 타협 각도 | 트랙바 Tilt 로 차선과 신호등이 다 보이는 각도 찾기 | 단순 | 가까워지면 잘림 | ✅ (학생 과제) |
| B. 하단 인식 → 고개 들기 | 잘림 감지 → 정지 → tilt↑ → 판단 → tilt↓ | 확실 | 약 1초 정지, 클래스·코드 추가 | ✗ 토론 |
| C. 잘린 램프 학습 | 반쪽 램프도 red/green 라벨 | 고개를 안 들어도 됨 | 데이터 많이 필요 | ✅ (데이터) |
| D. 정지선 인식 | 체커 무늬 정지선 클래스 추가 | 위치 정확 | 클래스 추가 | 토론 |
| E. 카메라 2대 / 광각 | 하드웨어 변경 | 근본 해결 | 비용 | ✗ |

### 5-3. (토론용) 고개 들기를 만든다면 — 순서도 초안

> 아래는 **현재 코드에 없는** 설계 초안이다. 05 의 "시각 + 깃발" 방식으로 만들려면 어떤 깃발이 더 필요할지 토론해 보자.

```mermaid
sequenceDiagram
    participant Y as detect
    participant MI as mission (05/06)
    participant S as 서보 tilt
    participant M as 모터
    Y->>MI: 잘린 red/green (박스 위쪽이 화면 끝)
    MI->>M: STOP
    MI->>S: tilt ↑ (init_servo)
    Note over MI: 흔들린 프레임 버릴 시간이 필요<br/>(stop_until 처럼 "언제까지" 기억)
    Y-->>MI: red / green 다시 판단
    alt red
        MI->>MI: wait_green = True
        Y->>MI: green
        MI->>S: tilt ↓
    else green 또는 없음
        MI->>S: tilt ↓
    end
    Note over MI: tilt 를 내린 뒤 GO (차선 ROI 복구)
```

### 5-4. 판단 알고리즘 — 현재 vs 확장안

```mermaid
flowchart TD
    D{"found"} -->|"red 있음"| R["현재: 바로 STOP<br/>+ 3초 후 wait_green"]
    D -->|"green 있음 (대기 중)"| G["현재: GO"]
    D -->|"신호등 없음"| N["현재: 차선 주행 (잘린 신호등은 그냥 지나침)"]
    R -.->|"확장안"| E{"박스 위쪽이 화면 끝?"}
    E -.->|예| L["고개 들기 (5-3)"]
```

---

## 6. 주차 (oo 접근 · xx 삐익) 알고리즘

```mermaid
flowchart TD
    A["GO 차선 주행"] -->|"oo 보임 (처음이면 삐익, parking=True)"| B["PARK"]
    B --> D["bias = oo 중심x × PARK_GAIN<br/>왼 = SPEED_UP + bias<br/>오 = SPEED_UP - bias"]
    D --> G{"oo 면적 ≥ PARK_DONE_AREA?"}
    G -->|예| H["삐익 · parked = True → 계속 STOP"]
    G -->|아니오| C{"다음 found 에 oo 있나?"}
    C -->|예| B
    C -->|"아니오 (한 프레임 놓침)"| A
    A -->|"xx 보임 · xx_ignore 지남"| X["삐익 · xx_ignore = now + 3s<br/>그대로 GO"]
    X --> A
```

- `xx` 는 **추적도 회피도 하지 않는다.** 알림(삐익)만 하고 차선 주행을 계속한다
- 주차 중 oo 를 한 번 놓치면 곧바로 GO 로 돌아간다. `parking` 깃발은 지금은 "첫 삐익" 용도로만 쓰인다 → 학생 과제

---

## 7. 장애물 (car)

```mermaid
stateDiagram-v2
    GO --> STOP: car 면적 > CAR_MIN_AREA<br/>그리고 now ≥ car_ignore<br/>삐익 · stop_until = now + 3s
    STOP --> GO: now ≥ stop_until<br/>(car 가 아직 있어도 출발)
    GO --> GO: now < car_ignore<br/>(정지 끝 + 2s 동안 car 무시)
```

- 정지 시간은 **car 가 사라졌는지와 상관없이** `CAR_STOP_S` 로 고정된다
- 04 는 `car_ignore` 가 없어서 같은 차가 계속 보이면 3초마다 다시 선다 (README 7 학생 과제)

---

## 8. 이슈 토론

### 이슈 A. 신호등이 잘려 보일 때, 고개를 드는 게 최선일까?

```mermaid
flowchart LR
    Q{잘린 신호등} --> A1["고개 들기<br/>+확실 / -1초 정지 · 코드 추가"]
    Q --> A2["잘린 램프 학습<br/>+멈춤 없음 / -데이터"]
    Q --> A3["멀리서 미리 판단 (타협 tilt)<br/>+자연스러움 / -작은 박스"]
    Q --> A4["정지선 기준 정지<br/>+위치 정확 / -클래스 추가"]
```

- 현재 코드는 A3 + A2 (고정 tilt + 데이터) 방식이다. 고개 들기는 구현되어 있지 않다
- 실제 대회 규칙에서 "신호등 앞 정지 위치"가 정해져 있다면 무엇이 유리할까?
- tilt 를 올리면 **차선 ROI 가 무효**가 된다. 고개를 든 채 green 을 보고 바로 출발해도 될까?
- 트랙바 Tilt 로 "차선과 신호등이 다 보이는 각도"를 찾아 `config.SERVO_TILT` 에 기록하자 (README 7 과제)

### 이슈 B. red / green 오인식 — 비용이 비대칭이다

| 오류 | 결과 | 심각도 |
|---|---|---|
| red 를 green 으로 | 신호 위반 | 🔴 큼 |
| green 을 red 로 | 3초 정지 + 초록불 대기 | 🟡 작음 |
| 배경을 red 로 (빨간 경계선!) | 엉뚱한 곳에서 정지 | 🟡 |

- 현재 코드는 red 를 **한 번만** 검출해도 바로 정지한다. 면적 하한이나 연속 프레임 확인이 없다
- 트랙 경계가 **빨간색**이다. red 오탐을 줄이려면? (`CONF` 올리기, 면적 필터, 위치 필터: 화면 아래쪽 red 는 무시, 배경 사진 추가)
- 초록불로 출발한 직후 red 가 한 번 잘못 잡히면 다시 선다 → "출발 후 잠깐 red 무시" (README 7 과제, `car_ignore` 와 같은 방식)
- red 와 green 에 서로 다른 확인 기준(예: red 는 1번, green 은 2번 연속)을 두는 게 맞을까?

### 이슈 C. O 와 X 혼동

- 비스듬히 보면 O 와 X 가 비슷해질까? → `CONF` 를 올리거나 각도 데이터를 보강
- 접근 중 O 를 한 프레임 놓치거나 X 로 바뀌어 보이면? (현재: 그 프레임은 바로 GO 로 차선 주행) → `parking` 깃발로 버티게 하기 (README 7 과제)
- 주차 완료 기준을 **면적비**(`PARK_DONE_AREA`)로 할지 **bbox 하단 위치**로 할지? 카메라 tilt 가 바뀌면 둘 중 무엇이 더 안정적일까? (현재 `detect` 는 면적과 중심x 만 넘긴다)

### 이슈 D. car 정지 후 언제 출발할까?

- "삐익 → 멈추고 → 출발" : 인식했다는 것을 알리는 것이 목적이라면 현재처럼 3초 정지 후 무조건 출발해도 된다
- car 가 차선 위에 **계속** 있다면? → 지금은 3초 뒤 출발하고 `CAR_IGNORE_S` 동안 무시하므로 충돌할 수 있다. 회피(메카넘 횡이동)가 필요할까?
- 출발 직후 같은 car 를 다시 보는 문제 → `car_ignore` (정지 끝 + `CAR_IGNORE_S`). 2초가 적당한지 직접 재보자

### 이슈 E. 속도와 정확도의 균형

```mermaid
flowchart LR
    S1["imgsz 320 → 256<br/>빨라짐 · 작은 신호등 놓침"]
    S2["ONNX → NCNN<br/>약 2배 빠름"]
    S3["05 YOLO_EVERY / 06 yolo_worker<br/>제어와 분리"]
    S4["yolo11n → yolo11s<br/>정확 · 3배 느림"]
```

- 정지 거리(cm) = 속도 × (추론 ms + `YOLO_EVERY` × 프레임 간격). 우리 차량 속도 15 에서 몇 cm 일까? 직접 재보자
- 05 → 06 에서 YOLO · 삐익 동안 차가 멈칫하는 것이 얼마나 줄었는지 FPS 로 측정 (README 7 과제)
- 06 은 화면 FPS 와 YOLO 속도가 다르다 → `yolo_worker` 에 별도 FPS 계산 (README 7 과제)

### 이슈 F. 도로가 하얗게 찍히는 반사 — YOLO 에도 영향이 있을까?

- 차선 쪽 대책은 ① 문서에서 다룬다 (RGB 가중 흑백)
- YOLO 쪽: 반사 장면을 데이터에 넣기, `hsv_v` 증강, 카메라 노출 고정
- 반사로 green 램프가 하얗게 날아가면? (4차시 초록 LED 약함 문제와 같은 원인)

---

## 9. 정리 — 학생 체크리스트

- [ ] `data.yaml` 클래스 이름 확인 (`red green car oo xx`)
- [ ] `models/best.onnx` 가 `imgsz=320` 으로 변환되었는가
- [ ] 수집 사진이 **라즈봇 카메라 + 주행 tilt** 로 찍혔는가
- [ ] 잘린 신호등 사진을 라벨했는가
- [ ] 실행 로그 `[MODEL]` 에 5 클래스가 보이고 `[WARN] Missing classes` 가 없음
- [ ] `SERVO_TILT`, `CAR_MIN_AREA`, `PARK_DONE_AREA` 실측값을 `config.py` 에 기록
