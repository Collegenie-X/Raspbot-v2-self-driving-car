# 5차시 미션 주행 (Raspbot V2 전용)

YOLO11로 **신호등 · 장애물 차 · 주차 표지(OO / XX)** 를 인식하고, RGB 필터 차선 주행과 합쳐 미션을 수행합니다.
이 폴더만 라즈베리파이에 복사해도 실행됩니다 (독립 폴더).

| 미션 | 클래스 | 동작 |
|---|---|---|
| 빨간불 | `red` | 삐익 → 3초 정지 → 초록불 대기 |
| 초록불 | `green` | 삐익 → 출발 |
| 장애물 차 | `car` | (가까우면) 삐익 → 3초 정지 → 출발 |
| 주차 가능 | `oo` | 삐익 → OO 쪽으로 접근 → 충분히 가까우면 정지 (주차 완료) |
| 주차 금지 | `xx` | 삐익만 하고 계속 주행 |

---

## 1. 파일 구성과 역할

파일은 크게 **주행 소스**(차선 따라 달리기 · 하드웨어)와 **미션 소스**(YOLO11 인식 → 미션 판단)로 나뉩니다.
`config.py` 는 양쪽이 함께 쓰는 숫자 모음입니다.

### 1-1. 🚗 주행 소스 — 차선 주행 · 하드웨어

| 파일 | 역할 | 왜 이렇게 만들었나 |
|---|---|---|
| `day5_drive.py` | 차선 처리 · 모터 · 화면 · LED · 종료 공용 부품 | 같은 코드를 세 번 쓰지 않도록. 미션 파일에는 **미션과 루프만** 남겨 차이가 잘 보이게 |
| `Raspbot_Lib.py` | 모터 · 서보 · 부저 · LED (I2C) | 제조사 라이브러리 복사본 (독립 폴더용) |
| `settings_panel.py` | 트랙바 창 | 04_drive_onnx 와 같은 파일 복사본 |

### 1-2. 🎯 미션 소스 — YOLO11

| 파일 | 역할 | 왜 이렇게 만들었나 |
|---|---|---|
| `04_mission_basic.py` | ⓪ 미션 원리만 보여 주는 수업용 | 예외 처리 · 쓰레드 없이 **"보면 → 삐익 → 멈춤/출발"** 이 if 문 그대로 읽히게. 정지는 `time.sleep` |
| `05_day5_basic.py` | ① 기본판 (while 루프 1개) | 실제 주행용. sleep 대신 **"시각 + 깃발"** 로 정지를 기억해서 루프가 계속 돎 |
| `06_day5_thread.py` | ② 쓰레드 · 이벤트판 | 05 와 미션 로직은 **한 글자도 같고**, 느린 일(카메라 · YOLO · 부저)만 쓰레드로 분리 |
| `onnx_detector.py` | YOLO11 ONNX 추론기 | 04_drive_onnx 와 같은 코드를 떼어 냄 (ultralytics 없이 onnxruntime 만 사용) |
| `models/best.onnx` | YOLO11 모델 | PC 에서 `yolo export ... format=onnx imgsz=320` 한 결과 |

### 1-3. ⚙️ 공용 설정

| 파일 | 역할 | 왜 이렇게 만들었나 |
|---|---|---|
| `config.py` | 모든 숫자 (차선 · 속도 · YOLO · 미션) | 코드를 뒤지지 않고 숫자만 바꾸게. 트랙바의 처음 값이 됨 |

### 파일 의존 관계

```mermaid
flowchart TD
    subgraph MISSION["🎯 미션 소스 (YOLO11)"]
        F04["04_mission_basic.py<br/>미션 원리"]
        F05["05_day5_basic.py<br/>while 루프 1개"]
        F06["06_day5_thread.py<br/>쓰레드 + 이벤트"]
        ONX["onnx_detector.py<br/>YOLO11 추론"]
        MDL[("models/best.onnx")]
        ONX --> MDL
    end
    subgraph DRIVE["🚗 주행 소스"]
        DRV["day5_drive.py<br/>차선 · 모터 · 화면"]
        LIB["Raspbot_Lib.py<br/>I2C 모터 · 서보 · 부저 · LED"]
        SET["settings_panel.py<br/>트랙바"]
        DRV --> LIB
        DRV --> SET
    end
    CFG["⚙️ config.py<br/>숫자"]
    F04 --> DRV
    F05 --> DRV
    F06 --> DRV
    F04 --> ONX
    DRV --> ONX
    F04 & F05 & F06 --> CFG
    DRV --> CFG
```

### 04 → 05 → 06 단계도 (무엇이 좋아지나)

```mermaid
flowchart LR
    S04["⓪ 04 미션 원리<br/>sleep 으로 정지<br/>YOLO 매 프레임<br/>예외 처리 없음"]
    S05["① 05 기본판<br/>시각 + 깃발로 정지 기억<br/>YOLO N프레임마다<br/>예외 처리 · LED"]
    S06["② 06 쓰레드판<br/>카메라 · YOLO · 부저 분리<br/>Event · Lock<br/>메인이 멈추지 않음"]
    S04 -->|"정지 중 화면 멈춤<br/>같은 차에 계속 정지"| S05
    S05 -->|"YOLO · 삐익 동안<br/>루프 전체가 멈칫"| S06
```

---

## 2. 실행

```bash
cd day5_mission
python3 04_mission_basic.py    # 미션 원리 (수업 설명용)
python3 05_day5_basic.py       # 기본판
python3 06_day5_thread.py      # 쓰레드판
```

| 키 | 동작 |
|---|---|
| `SPACE` | 출발 ↔ 정지 토글 (**정지 상태로 시작**) |
| `L` | LED 바 ON/OFF (05 · 06) — GO 초록 · STOP 빨강 · PARK 파랑 · PAUSE 노랑 |
| `ESC` | 종료 (`Ctrl+C` 도 안전하게 종료, 05 · 06) |

정지(PAUSE) 중에는 미션 판단도 멈춥니다. 화면은 계속 나오므로 세워 둔 채로 트랙바 튜닝을 할 수 있습니다.

---

## 3. 파일별 동작 순서도

### 3-1. 04_mission_basic.py — 미션 원리

```mermaid
flowchart TD
    A["준비: OnnxDetector · VideoCapture<br/>init_servo · open_window · open_settings"] --> B["cap.read 카메라 한 장"]
    B --> C["D.apply_settings 트랙바 반영"]
    C --> D["D.detect YOLO"]
    D --> E["show: process_lane → dashboard → imshow"]
    E --> K{키}
    K -->|ESC| Z["car_stop · 정리 · 종료"]
    K -->|SPACE| T["running 토글"] --> R0
    K -->|없음| R0{running?}
    R0 -->|아니오| P["car_stop"] --> B
    R0 -->|예| M1{red?}
    M1 -->|예| R1["car_stop · beep · sleep 3초"] --> WG["wait_green: green 볼 때까지<br/>read → detect → show 반복"] --> R2["beep"] --> B
    M1 -->|아니오| M2{"가까운 car?"}
    M2 -->|예| C1["car_stop · beep · sleep 3초"] --> B
    M2 -->|아니오| M3{oo?}
    M3 -->|가까움| O2["car_stop · beep ×2"] --> Z
    M3 -->|멀음| O1["car_run 느리게 직진"] --> B
    M3 -->|아니오| M4{xx?}
    M4 -->|예| X1["beep"] --> L
    M4 -->|아니오| L["drive_lane 차선 주행"]
    L --> B
```

### 3-2. 05_day5_basic.py — while 루프 1개

```mermaid
flowchart TD
    A["준비: load_detector · open_camera<br/>init_servo · open_window · open_settings"] --> B["cap.read"]
    B -->|실패| F["car_stop · 실패 횟수 +1"] --> F2{"MAX_READ_FAIL?"}
    F2 -->|예| Z
    F2 -->|아니오| B
    B -->|성공| C["apply_settings"]
    C --> D["process_lane → direction"]
    D --> Y{"frame_no % YOLO_EVERY == 0?"}
    Y -->|예| Y1["detect → found · boxes 갱신"] --> M
    Y -->|아니오| M{motor_on?}
    M -->|예| MI["action = mission(found, now)"] --> AC["act(action) → 모터"]
    M -->|아니오| PA["action = PAUSE · car_stop"]
    AC --> LED["set_led(action)"]
    PA --> LED
    LED --> DS["dashboard → imshow → waitKey"]
    DS --> K{키}
    K -->|ESC| Z["finally: shutdown<br/>모터 → 부저 → LED → 카메라 → 창"]
    K -->|"SPACE / L / 없음"| B
```

### 3-3. 06_day5_thread.py — 쓰레드 + 이벤트

```mermaid
flowchart TD
    A["준비: load_detector · open_camera<br/>init_servo · open_window · open_settings"] --> TS["쓰레드 3개 시작"]
    TS --> CW & YW & BW & MB
    subgraph CAM["camera_worker"]
        CW0["apply_camera<br/>트랙바 영상 값"] --> CW["cap.read"] --> CW2["lock: shared frame 덮어쓰기"] --> CW0
    end
    subgraph YOLO["yolo_worker"]
        YW["lock: frame 복사"] --> YW2["detect (lock 없이)"] --> YW3["lock: shared found · boxes 덮어쓰기"] --> YW
    end
    subgraph BEEP["beep_worker"]
        BW["beep_event.wait"] --> BW2["부저 ON → sleep → OFF → clear"] --> BW
    end
    subgraph MAIN["메인 루프"]
        MB["lock: frame · found · boxes 복사"] --> M2["apply_settings → process_lane"]
        M2 --> M3["mission → act 또는 PAUSE"]
        M3 --> M4["set_led → dashboard → imshow → waitKey"]
        M4 --> MB
    end
    M3 -.->|"beep() = beep_event.set()"| BW
    M4 -->|ESC| ST["stop_event.set → join → shutdown"]
```

### 3-4. 06 쓰레드 사이의 시간 흐름 (시퀀스)

```mermaid
sequenceDiagram
    participant Cam as camera_worker
    participant SH as shared (lock)
    participant Yolo as yolo_worker
    participant Main as 메인 루프
    participant Bz as beep_worker
    loop 계속
        Cam->>SH: frame 덮어쓰기
    end
    Yolo->>SH: frame 복사
    Note over Yolo: detect 0.1~0.2초 (lock 안 잡음)
    Main->>SH: frame · found 복사
    Main->>Main: 차선 · mission · act · 화면
    Main->>SH: frame · found 복사
    Main->>Main: mission 에서 red 발견
    Main-->>Bz: beep_event.set()
    Note over Main: 바로 다음 루프로 (멈추지 않음)
    Bz->>Bz: 부저 ON → 0.3초 → OFF
    Yolo->>SH: found · boxes 덮어쓰기
    Main->>SH: 새 found 복사
```

---

## 4. 함수 호출 흐름도

### 4-1. 04 / 05 / 06 → day5_drive 호출 관계

```mermaid
flowchart LR
    subgraph F04["04_mission_basic"]
        m04[main] --> show04[show]
        m04 --> wg[wait_green]
        m04 --> bp04[beep]
        wg --> show04
    end
    subgraph F05["05_day5_basic"]
        m05[main] --> mi05[mission]
        m05 --> ac05[act]
        mi05 --> bp05[beep]
    end
    subgraph F06["06_day5_thread"]
        m06[main] --> mi06[mission]
        m06 --> ac06[act]
        mi06 --> bp06["beep = event.set"]
        m06 -.->|Thread| cw[camera_worker]
        m06 -.->|Thread| yw[yolo_worker]
        m06 -.->|Thread| bw[beep_worker]
    end
    subgraph DRV["day5_drive"]
        prep["load_detector · open_camera<br/>init_servo · open_window · open_settings"]
        loop["apply_settings · process_lane · detect"]
        mot["drive_lane · car_run · car_stop"]
        out["set_led · dashboard · shutdown"]
    end
    m04 --> prep & loop & mot
    show04 --> loop & out
    m05 --> prep & loop & out
    ac05 --> mot
    m06 --> prep & loop & out
    ac06 --> mot
    yw --> loop
```

### 4-2. day5_drive.py 내부 호출 관계

```mermaid
flowchart TD
    subgraph SG_M["모터"]
        set_wheels
        car_stop --> set_wheels
        car_run --> set_wheels
        drive_lane --> set_wheels
        drive_lane --> car_run
        init_servo
    end
    subgraph SG_L["차선"]
        process_lane --> roi_points
        process_lane --> weighted_gray
        process_lane --> line_mask
        process_lane --> decide_direction
    end
    subgraph SG_Y["YOLO"]
        detect --> pred["det.predict<br/>onnx_detector"]
        load_detector --> onnx["OnnxDetector"]
    end
    subgraph SG_T["트랙바"]
        open_settings --> sp["SettingsPanel"]
        apply_settings --> init_servo
        apply_settings -->|"04 · 05: cap 전달"| apply_camera["apply_camera<br/>밝기 · 명암 · 채도 · 감도"]
    end
    subgraph SG_D["화면"]
        dashboard --> _panel
        dashboard --> analysis_panel
        analysis_panel --> _ratio_color
        analysis_panel --> _draw_arrow
        analysis_panel --> _yolo_rows
        open_window
    end
    shutdown --> car_stop
    shutdown --> set_led
    set_led --> led["bot.Ctrl_WQ2812_ALL"]
```

### 4-3. 주요 함수 요약

| 함수 | 파일 | 입력 → 출력 | 하는 일 |
|---|---|---|---|
| `main` | 04 · 05 · 06 | – | 준비 → 반복 → 종료 (위 순서도) |
| `mission` | 05 · 06 | `found, now` → `"GO"/"STOP"/"PARK"` | 미션 판단 (if 순서 = 우선순위) |
| `act` | 05 · 06 | `action, direction, found` | 판단 결과대로 모터 |
| `show` / `wait_green` | 04 | – | 대시보드 그리기 / 초록불까지 대기 |
| `camera_worker` · `yolo_worker` · `beep_worker` | 06 | – | 느린 일을 따로 도는 쓰레드 |
| `process_lane` | day5_drive | `frame` → `direction, views, sums` | 차선 파이프라인 전체 |
| `decide_direction` | day5_drive | `mask` → `direction, (L, C, R)` | 3칸 히스토그램 판단 |
| `detect` | day5_drive | `det, frame` → `found, boxes` | YOLO 결과를 `{클래스: (면적, 중심x)}` 로 정리 |
| `apply_settings` | day5_drive | `cap`(선택) | 트랙바 → `config` 값 덮어쓰기, `cap` 을 주면 카메라 영상 값도 적용 |
| `apply_camera` | day5_drive | `cap` | 밝기 · 명암 · 채도 · 감도를 `cap.set` (바뀔 때만). 06 은 카메라 쓰레드가 직접 호출 |
| `dashboard` | day5_drive | 여러 값 → 이미지 | 2x2 대시보드 + 상태바 |
| `shutdown` | day5_drive | `cap` | 모터 → 부저 → LED → 카메라 → 창 정리 |

---

## 5. 알고리즘

### 🚗 주행 알고리즘 (`day5_drive.py`)

#### 5-1. 차선 처리 파이프라인 (`process_lane`)

```mermaid
flowchart LR
    A["카메라 프레임"] --> B["roi_points<br/>ROI 사다리꼴"]
    B --> C["warpPerspective<br/>위에서 본 화면 320x240"]
    C --> D["weighted_gray<br/>R·G·B 가중 흑백<br/>반사 줄이기"]
    C --> E["HSV 빨강 범위"]
    D --> F["threshold<br/>밝은 선"]
    E --> G["line_mask<br/>빨강 OR 밝은 선<br/>CLOSE · OPEN"]
    F --> G
    G --> H["decide_direction<br/>3칸 히스토그램"]
    H --> I["LEFT / RIGHT / UP"]
```

**왜 RGB 가중 흑백?** 바닥의 조명 반사는 R 채널에서 밝게 나오는 경우가 많아서, R 을 줄이고 B 를 늘리면 반사가 선으로 덜 잡힙니다.
**왜 위에서 본 화면?** 비스듬히 보면 먼 선은 작고 가까운 선은 커서 좌우 비교가 틀어집니다. 원근 변환으로 펴면 같은 크기로 비교할 수 있습니다.

#### 5-2. 방향 결정 (`decide_direction`)

```mermaid
flowchart TD
    A["선 마스크 → 열 히스토그램"] --> B["왼 L · 가운데 C · 오른 R 3칸 합"]
    B --> C{"R - L 의 크기 > DIRECTION_THRESHOLD?"}
    C -->|예| D{"R > L?"}
    D -->|예| L1["LEFT<br/>오른쪽 선에 붙음"]
    D -->|아니오| R1["RIGHT"]
    C -->|아니오| E{"가운데 비율 < CENTER_CLEAR?"}
    E -->|예| U["UP 직진"]
    E -->|아니오| F{"L < R?"}
    F -->|예| L2["LEFT 덜 막힌 쪽"]
    F -->|아니오| R2["RIGHT 덜 막힌 쪽"]
```

원리: **선이 적은 쪽 = 도로가 있는 쪽** 으로 갑니다.

### 🎯 미션 알고리즘 (YOLO11, 05 · 06)

#### 5-3. 미션 판단 (`mission`, 05 · 06)

```mermaid
flowchart TD
    A["found, now"] --> P{parked?}
    P -->|예| S["STOP"]
    P -->|아니오| T{"now < stop_until?"}
    T -->|예| S
    T -->|아니오| W{wait_green?}
    W -->|"green 보임"| G1["beep · wait_green 해제 → GO"]
    W -->|아직| S
    W -->|"대기 아님"| R{red?}
    R -->|예| R1["beep · stop_until = now + 3초<br/>wait_green = True → STOP"]
    R -->|아니오| C{"car 면적 > CAR_MIN_AREA<br/>그리고 car_ignore 지남?"}
    C -->|예| C1["beep · stop_until = now + 3초<br/>car_ignore = 정지 끝 + 2초 → STOP"]
    C -->|아니오| O{oo?}
    O -->|"면적 ≥ PARK_DONE_AREA"| O2["beep · parked = True → STOP"]
    O -->|멀음| O1["처음이면 beep → PARK"]
    O -->|아니오| X{"xx 그리고 xx_ignore 지남?"}
    X -->|예| X1["beep · xx_ignore = now + 3초"] --> GO
    X -->|아니오| GO["GO 차선 주행"]
```

**왜 상태 머신(FSM)이 아니라 "시각 + 깃발"인가?** 상태 이름과 전이를 따로 관리하지 않아도 `stop_until`(언제까지 정지), `wait_green`(초록불 대기 중) 같은 값 몇 개만으로 미션을 표현할 수 있어서, 처음 배우는 학생이 읽기 쉽습니다.
**왜 무시 시간(`car_ignore`, `xx_ignore`)?** 3초 뒤에도 같은 차가 보이면 또 서고, XX 가 보이는 내내 삐익이 울리는 반복을 막기 위해서입니다.

#### 5-4. 주차 접근 (`act` 의 PARK)

```mermaid
flowchart LR
    A["OO 중심x<br/>-1 왼끝 ~ +1 오른끝"] --> B["bias = 중심x × PARK_GAIN"]
    B --> C["왼쪽 = SPEED_UP + bias<br/>오른쪽 = SPEED_UP - bias"]
    C --> D["OO 가 오른쪽이면 오른쪽으로 휘어 접근"]
    D --> E{"면적 ≥ PARK_DONE_AREA?"}
    E -->|예| F["주차 완료 STOP"]
    E -->|아니오| A
```

---

## 6. 대시보드 화면

```mermaid
flowchart TB
    subgraph ROW1[" "]
        direction LR
        P1["1. Camera + ROI + YOLO<br/>원본 · 초록 ROI · 클래스별 박스"]
        P2["2. Bird's-eye view<br/>ROI 를 위에서 본 화면"]
    end
    subgraph ROW2[" "]
        direction LR
        P3["3. RGB weighted gray<br/>가중 흑백 (반사 확인)"]
        P4["4. Lane % + YOLO detect<br/>히스토그램 · L/C/R % · 방향<br/>좌우 균형 · 클래스별 DETECTED"]
    end
    BAR["상태바: GO / STOP / PARK / PAUSE · MOTOR · LED · FPS · 키 안내"]
    ROW1 --> ROW2 --> BAR
```

트랙바 창(Settings)은 대시보드 오른쪽에 뜹니다: 서보 · ROI · 선 밝기 · RGB 가중치 · 회전 기준 · 직진 기준 · 속도 · **카메라 영상(밝기 · 명암 · 채도 · 감도)** · YOLO 신뢰도.

카메라 영상 값은 `cap.set` 으로 카메라에 직접 보냅니다 (바뀔 때만). 06 에서는 `VideoCapture` 를 두 쓰레드가 동시에 만지지 않도록 **카메라 쓰레드가 읽기 직전에** 적용합니다. 카메라가 지원하지 않는 속성은 무시될 수 있습니다.
트랙바 값은 끄면 사라지므로, 맞춘 값은 `config.py` 에 옮겨 적으세요.

---

## 7. 학생 과제 (직접 찾고 해결해 보기)

| 단계 | 과제 | 힌트 |
|---|---|---|
| 04 | 3초 뒤에도 같은 차가 보이면 계속 멈춘다 | 05 의 `car_ignore` |
| 04 | XX 가 보이는 내내 삐익이 울린다 | 05 의 `xx_ignore` |
| 04 | 정지 중 화면과 키가 멈춘다 | `sleep` 대신 "언제까지" 시각 기억 |
| 05 | 초록불로 출발한 직후 빨간 박스가 한 번 잘못 잡히면 다시 선다 | 출발 후 잠깐 red 무시 |
| 05 · 06 | 주차 중 OO 를 한 프레임 놓치면 GO 로 돌아간다 | `parking` 깃발 활용 |
| 05 · 06 | 카메라 각도 0 이면 신호등이 안 보인다 | 트랙바 Tilt, 차선과 신호등이 다 보이는 각도 |
| 05 → 06 | YOLO · 삐익 동안 차가 멈칫하는 것을 직접 측정 | FPS, 주행 영상 비교 |
| 06 | 화면 FPS 와 YOLO 속도가 다르다 | `yolo_worker` 에 별도 FPS 계산 |
