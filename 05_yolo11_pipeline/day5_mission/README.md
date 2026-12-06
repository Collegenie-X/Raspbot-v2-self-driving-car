# 5차시 미션 주행 (Raspbot V2 전용)

YOLO11로 **신호등 · 장애물 차 · 주차 표지(OO / XX)** 를 인식하고, RGB 필터 차선 주행과 합쳐 미션을 수행합니다.
이 폴더만 라즈베리파이에 복사해도 실행됩니다 (독립 폴더).

> 파일별 역할 · 함수 · 단계도 · 순서도 · 알고리즘 전체 그림: [Docs/5차시_③_파일별_구조와_알고리즘.md](Docs/5차시_③_파일별_구조와_알고리즘.md)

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
| `07_day5_custom.py` | ③ 해부용 설명판 | 06 과 같은 동작에 **인풋 · 아웃풋 주석**을 단 코드 설명용. `--test` 로 미션 판단을 미리 예측 · 검증 ([3-5](#3-5-07_day5_custompy--해부용-코드-설명판--예측-테스트)) |
| `speed_test.py` | 속도 정밀 측정기 (모터 안 움직임) | 카메라 · 차선 · YOLO · dashboard · **imshow** · waitKey 를 따로 재고(95% 기준, 보수적), 한 프레임 전체 시간 · 04~07 최대 FPS · 실제 쓰레드 동시 실행 결과를 출력 |
| `onnx_detector.py` | YOLO11 ONNX 추론기 | 04_drive_onnx 와 같은 코드를 떼어 냄 (ultralytics 없이 onnxruntime 만 사용) |
| `models/best.onnx` | YOLO11 모델 | PC 에서 `yolo export ... format=onnx imgsz=320` 한 결과 |

### 1-3. ⚙️ 공용 설정

| 파일 | 역할 | 왜 이렇게 만들었나 |
|---|---|---|
| `config.py` | 모든 숫자 (차선 · 속도 · YOLO · 미션) + **클래스 이름 · 화면 · 트랙바 ON/OFF** | 코드를 뒤지지 않고 이 파일만 바꾸게. 트랙바의 처음 값 = 트랙바를 끄면 고정값. 04~07 모두 적용 |

### 1-4. ★ config.py 로 스타일 바꾸기 (04 · 05 · 06 · 07 모두 적용)

`config.py` 맨 아래만 고치면 됩니다. 처리는 `day5_drive.py` 가 하므로 04~07 코드는 고칠 필요가 없습니다.

```python
USE_TRACKBAR = True       # False = Settings 창 없이 config.py 의 숫자로 고정 (실제 주행 테스트용)
SHOW_SCREEN = True        # False = 화면 안 띄움 (키는 터미널에서 SPACE / L / ESC)
SCREEN_SCALE = 1.0        # 0.5 = 화면 절반 크기
SCREEN_PANELS = (1, 4)    # 보여 줄 화면 칸. (1, 2, 3, 4) = 4칸 전부 (튜닝할 때)
CLASS_NAMES = {           # 왼쪽 = 역할(그대로), 오른쪽 = 내 모델이 학습한 클래스 이름
    "red": "red", "green": "green", "car": "car", "oo": "oo", "xx": "xx",
}
CLASS_COLORS = {...}      # 박스 색 (B, G, R), 역할 이름 기준
```

| 설정 | 하는 일 | 처리하는 곳 |
|---|---|---|
| `USE_TRACKBAR` | `False` 면 트랙바 창 없음 → 위쪽 숫자(`SPEED_UP`, `ROI_TOP` …)가 그대로 고정 기본값 | `D.open_settings` · `D.apply_settings` |
| `SHOW_SCREEN` · `SCREEN_SCALE` | 화면 끄기 · 크기 줄이기 (`cv2.resize`) | `D.open_window` · `D.show` · `E.message_screen` |
| `SCREEN_PANELS` | 4칸 중 고른 칸만 표시. 1~3칸은 한 줄, 4칸은 2x2 | `D.dashboard` |
| `CLASS_NAMES` | 모델 이름 → 역할 이름으로 번역. 미션 코드는 역할 이름만 씀 | `D.detect` (`ROLE_OF`) |

```mermaid
flowchart LR
    Y["YOLO 결과<br/>stop_light 0.91"] -->|"D.detect<br/>CLASS_NAMES 로 번역"| F["found<br/>red: (면적, 중심x)"]
    F --> M["mission()<br/>역할 이름만 사용"]
    Y -->|"박스 · 4번 화면"| S["화면에는 모델 이름<br/>stop_light 표시"]
```

> 대시보드 창 이름 = **실행한 파일 이름** (예: `06_day5_thread.py`). 여러 파일을 번갈아 실행해도 어떤 파일 화면인지 바로 알 수 있습니다.

### 파일 의존 관계

```mermaid
flowchart TD
    subgraph MISSION["🎯 미션 소스 (YOLO11)"]
        F04["04_mission_basic.py<br/>미션 원리"]
        F05["05_day5_basic.py<br/>while 루프 1개"]
        F06["06_day5_thread.py<br/>쓰레드 + 이벤트"]
        F07["07_day5_custom.py<br/>나만의 스타일"]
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
    F07 --> DRV
    F04 --> ONX
    DRV --> ONX
    F04 & F05 & F06 & F07 --> CFG
    DRV --> CFG
```

### 04 → 05 → 06 단계도 (무엇이 좋아지나)

```mermaid
flowchart LR
    S04["⓪ 04 미션 원리<br/>sleep 으로 정지<br/>YOLO 매 프레임<br/>예외 처리 없음"]
    S05["① 05 기본판<br/>시각 + 깃발로 정지 기억<br/>YOLO N프레임마다<br/>예외 처리 · LED"]
    S06["② 06 쓰레드판<br/>카메라 · YOLO · 부저 분리<br/>Event · Lock<br/>메인이 멈추지 않음"]
    S04 -->|"정지 중 화면 멈춤<br/>같은 차에 계속 정지"| S05
    S07["③ 07 스타일판<br/>06 구조 그대로<br/>나만의 미션 규칙"]
    S05 -->|"YOLO · 삐익 동안<br/>루프 전체가 멈칫"| S06
    S06 -->|"mission · act 를<br/>내 방식으로"| S07
```

---

## 2. 실행

```bash
cd day5_mission
python3 04_mission_basic.py    # 미션 원리 (수업 설명용)
python3 05_day5_basic.py       # 기본판
python3 06_day5_thread.py      # 쓰레드판
python3 07_day5_custom.py      # 해부용 설명판 (06 과 동일 동작)
python3 07_day5_custom.py --test   # 예측 테스트 (카메라 · 모터 없이)
python3 speed_test.py              # 속도 정밀 측정 (단계별 ms · 최대 FPS, 모터 안 움직임)
```

| 키 | 동작 |
|---|---|
| `SPACE` | 출발 ↔ 정지 토글 (**정지 상태로 시작**) |
| `L` | LED 바 ON/OFF (05 · 06) — GO 초록 · STOP 빨강 · PARK 파랑 · PAUSE 노랑 |
| `ESC` | 종료 (`Ctrl+C` 도 안전하게 종료, 05 · 06) |

`L` · `Ctrl+C` 설명의 05 · 06 은 07 에도 해당합니다. 키는 화면 창 또는 터미널 어느 쪽에서 눌러도 됩니다.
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

### 3-5. 07_day5_custom.py — 해부용 코드 설명판 + 예측 테스트

07 은 **06 과 똑같이 동작**하지만, 모든 함수 · 줄에 "무엇을 받아(인풋) 무엇을 내놓는지(아웃풋)" 주석을 단 **코드 설명용** 파일입니다.
실제 주행 없이도 `--test` 로 미션 판단을 미리 예측 · 검증할 수 있습니다.

```bash
python3 07_day5_custom.py          # 실제 주행 (06 과 동일)
python3 07_day5_custom.py --test   # 예측 테스트만 (카메라 · 모터 · 화면 없이)
```

#### 07 의 정확한 속도 표시 (06 과 다른 점)

06 의 `FPS` 는 메인 루프 한 바퀴 시간으로 계산해서, **같은 카메라 프레임을 여러 번 처리해도 올라가고** 값이 출렁입니다.
07 은 세 가지 속도를 각각 **1초 평균**으로 재서 상태바에 `LOOP 14.2 (max 71ms)  CAM 15.0  YOLO 6.1 (152ms)` 처럼 보여 줍니다.
한 프레임 시간은 **차선 → 미션 → 모터 → LED → dashboard → imshow → waitKey** 가 모두 끝난 시점까지 잽니다 (보수적).

| 표시 | 무엇을 세나 | 의미 |
|---|---|---|
| `LOOP` (max ms) | 메인이 새 프레임을 **imshow · waitKey 까지 끝낸** 횟수 · 지난 1초 중 가장 느린 한 프레임 | 차선 판단 · 모터 명령이 1초에 몇 번 바뀌나 (보수적, CAM 보다 클 수 없음) |
| `CAM` | camera_worker 가 받은 새 프레임 수 | 카메라가 실제로 주는 속도 |
| `YOLO` (ms) | yolo_worker 가 끝낸 추론 횟수 · 1회 시간 | `found` 가 1초에 몇 번 바뀌나 |

메인은 새 프레임이 없으면 같은 화면을 다시 처리하지 않고 키만 받습니다 (`tick()` · `fps_text()`, `--test` 10번 시나리오로 검증).

#### 07 단계도 — 프로그램 생애 (인풋 → 아웃풋)

```mermaid
flowchart LR
    S0["0 import<br/>IN: config.py<br/>OUT: C · D(보드 연결) · E(로그)"]
    S1["1 준비<br/>IN: MODEL_PATH · CAM_W/H · SERVO<br/>OUT: det · cap · 창 · 트랙바"]
    S2["2 쓰레드 시작<br/>IN: cap · det<br/>OUT: camera · yolo · beep 쓰레드"]
    S3["3 메인 루프<br/>IN: shared · key<br/>OUT: 모터 · LED · 화면"]
    S4["4 종료<br/>IN: ESC / Ctrl+C<br/>OUT: join → 모터 0 · LED OFF · 창 닫기"]
    S0 --> S1 --> S2 --> S3 --> S4
```

#### 07 동작도 — 메인 루프 한 바퀴의 값 흐름

```mermaid
flowchart TD
    SH[("shared<br/>frame · found · boxes")] -->|"lock 복사"| FR["frame<br/>(240, 320, 3) BGR"]
    SH -->|"lock 복사"| FO["found<br/>{'red': (0.02, -0.3)}"]
    FR --> AS["② D.apply_settings()<br/>트랙바 → C.값"]
    AS --> PL["③ D.process_lane(frame)"]
    PL --> DIR["direction<br/>LEFT · RIGHT · UP"]
    PL --> VW["views · sums (L, C, R)"]
    FO --> MI["④ mission(found, now)"]
    MI --> AC["action<br/>GO · STOP · PARK"]
    MI -.->|"beep()"| BZ["beep_event 깃발"]
    AC & DIR --> ACT["act(action, direction, found)"]
    ACT --> MOT["바퀴 4개 속도<br/>예) GO+UP → 15,15,15,15"]
    AC --> LED["⑤ D.set_led → LED 색"]
    AC & VW --> DB["⑥ D.dashboard → 이미지<br/>D.show → 창"]
    DB --> KEY["⑦ E.read_key(1) → key<br/>27 · 32 · 108 · 255"]
    KEY --> HK["⑧ handle_key(key, S)<br/>motor_on · led_on · M · stop_event"]
    HK -->|"다음 바퀴"| SH
```

#### 07 주요 함수 — 인풋 / 아웃풋

| 함수 | 인풋 | 아웃풋 · 하는 일 |
|---|---|---|
| `reset_mission()` | 없음 | 미션 기억값 `M` 초기화 |
| `beep()` | 없음 | `beep_event` 깃발만 올리고 바로 리턴 (0초) |
| `camera_worker(cap)` | 카메라 객체 | `shared["frame"]`, `["frame_t"]` 를 계속 덮어씀. 연속 실패 시 카메라 재오픈 |
| `yolo_worker(det)` | 검출기 또는 `None` | `D.detect` 결과로 `shared["found"]`, `["boxes"]` 를 덮어씀 |
| `beep_worker()` | 없음 | 깃발이 오르면 부저 `BEEP_S` 초 |
| `mission(found, now)` | `{역할: (면적, 중심x)}`, 시각 | `"GO"` / `"STOP"` / `"PARK"` (+ `M` 변경, 필요하면 `beep()`) |
| `why(now)` | 시각 | 상태바 설명 글자 (예: `MISSION STOP 2.4s left`) |
| `act(action, direction, found)` | 행동 · 차선 방향 · YOLO 결과 | 모터 명령 (`drive_lane` / `car_run` / `car_stop`) |
| `handle_key(key, S)` | 키 코드 · 상태 사전 | `S["motor_on"]`, `S["led_on"]`, `M`, `stop_event` 변경 |
| `self_test()` | 없음 | `True` (모든 예측 일치) / `False` |

#### 07 에서 쓰는 외부 함수 — 인풋 / 아웃풋

| 외부 함수 | 인풋 | 아웃풋 |
|---|---|---|
| `D.load_detector()` | `C.MODEL_PATH` | `OnnxDetector` 또는 `None` (모델 없음 → 차선만 주행) |
| `D.open_camera()` | `C.CAM_W`, `C.CAM_H` | `cv2.VideoCapture` (열리지 않아도 돌려줌) |
| `cap.read()` | 없음 | `(ok, frame)` 예) `(True, (240,320,3) 배열)` / `(False, None)` |
| `D.detect(det, frame)` | 검출기 · 프레임 | `found = {역할: (면적, 중심x)}`, `boxes = [(모델 이름, 점수, 좌표)]` |
| `D.process_lane(frame)` | 프레임 | `direction`, `views = {roi, bird, gray, mask}`, `sums = (L, C, R)` |
| `D.drive_lane(d)` | `"UP"` / `"LEFT"` / `"RIGHT"` | UP: 4바퀴 `+SPEED_UP` / LEFT: 왼쪽 `-SPEED_DOWN` · 오른쪽 `+SPEED_UP` / RIGHT: 반대 |
| `D.car_run(l, r)` | 왼쪽 · 오른쪽 속도 | 왼쪽 두 바퀴 = l, 오른쪽 두 바퀴 = r |
| `D.set_led(action, on)` | 행동 · ON/OFF | LED 색 (색이 바뀔 때만 전송) |
| `D.dashboard(...)` → `D.show(win, img)` | 프레임 · views · boxes · 상태 | 대시보드 이미지 → 창 (`SCREEN_SCALE`, `SCREEN_PANELS` 적용) |
| `E.read_key(ms)` | 기다릴 ms | 키 코드 (창 → 없으면 터미널, `q` = ESC, 없으면 255) |
| `E.step(name)` / `E.report(where, e)` | 단계 이름 / 오류 | `[HANG]` 감시용 기록 / `[ERROR #n]` 출력 + 로그 |

#### `--test` 예측 테스트

시간은 `time.time()` 대신 `t = 100.0` 같은 숫자를 직접 넣고, 모터 함수는 **받은 명령을 기록만 하는 가짜**로 바꿔서 결과가 항상 같게 만듭니다.
각 줄은 `[OK ] 이름: 예측 값 / 실제 값` 형식으로 나오고, 마지막에 `결과: 41/41 예측 일치` 가 출력됩니다. (모두 맞으면 종료 코드 0, 하나라도 틀리면 1)

```mermaid
flowchart LR
    IN["가짜 인풋<br/>found · now · key"] --> FN["mission / act / handle_key"]
    FN --> OUT["실제 아웃풋<br/>action · 모터 기록 · M · S"]
    EXP["예측 값<br/>(코드에 적어 둔 정답)"] --> CMP{"같은가?"}
    OUT --> CMP
    CMP -->|예| OK["[OK ]"]
    CMP -->|아니오| BAD["[BAD]"]
```

| # | 시나리오 | 인풋 (예) | 예측 아웃풋 |
|---|---|---|---|
| 1 | 아무것도 없음 | `found={}`, t=100 | `GO` |
| 2 | 빨간불 → 초록불 | t=100 red → t=102 · 104 없음 → t=105 green | `STOP` → `STOP` → `STOP` → `GO`, `stop_until=103` |
| 3 | 초록불 타임아웃 | red 후 t=117 · 118.5 | `STOP` → `GO` (103 + 15 = 118 이후) |
| 4 | 차 | 면적 0.01 / 0.08, t=104 · 105 | `GO` / `STOP`, 무시 중 `GO`, 무시 끝 `STOP` |
| 5 | red + car 동시 | 둘 다 보임 | red 만 처리 (`wait_green=True`, `car_ignore=0`) |
| 6 | 주차 | oo 0.05 → 0.20 → 없음 | `PARK` → `STOP` → `STOP` (완료 유지) |
| 7 | xx | t=100 · 101 | `GO` + 삐익 깃발 / 무시 중 깃발 없음 |
| 8 | act | `PARK`, oo 중심x 0.4 / -2.0 | `car_run(19, 11)` / `car_run(5, 25)` (-1 로 자름) |
| 9 | handle_key | SPACE · STOP 중 SPACE · L · ESC | 출발 · 강제 출발(red 무시) · LED OFF · 종료 신호 |
| 10 | tick (FPS) | 1초에 15번 / 0.4초마다 1번 | `15.0` / `2.5` |
| 11 | cycle_done | 1초 동안 50 · 150 · 50 · 750ms 바퀴 | `LOOP 4.0`, `max 750ms` |

**수업 활용**
1. 학생이 위 표의 "예측 아웃풋"을 가리고 종이에 먼저 예측해 적기 → `--test` 로 확인
2. `config.py` 의 값(예: `PARK_GAIN = 5`, `CAR_MIN_AREA = 0.1`)을 바꾸면 어느 줄이 `[BAD]` 로 바뀌는지 찾기 → 그 값이 무엇을 결정하는지 이해
3. `mission()` 의 if 순서를 바꾸고(예: car 를 red 보다 위로) 5번 시나리오 결과가 어떻게 달라지는지 예측하기

> 라즈베리파이가 아닌 PC 에서 실행할 때도 `numpy` · `cv2` 가 설치돼 있어야 `--test` 가 import 단계를 통과합니다 (`pip install numpy opencv-python`).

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
| `mission` | 05 · 06 · 07 | `found, now` → `"GO"/"STOP"/"PARK"` | 미션 판단 (if 순서 = 우선순위) |
| `act` | 05 · 06 · 07 | `action, direction, found` | 판단 결과대로 모터 |
| `show` / `wait_green` | 04 | – | 대시보드 그리기 / 초록불까지 대기 |
| `camera_worker` · `yolo_worker` · `beep_worker` | 06 · 07 | – | 느린 일을 따로 도는 쓰레드 |
| `process_lane` | day5_drive | `frame` → `direction, views, sums` | 차선 파이프라인 전체 |
| `decide_direction` | day5_drive | `mask` → `direction, (L, C, R)` | 3칸 히스토그램 판단 |
| `detect` | day5_drive | `det, frame` → `found, boxes` | YOLO 결과를 `{역할: (면적, 중심x)}` 로 정리 (`CLASS_NAMES` 로 번역) |
| `apply_settings` | day5_drive | `cap`(선택) | 트랙바 → `config` 값 덮어쓰기, `cap` 을 주면 카메라 영상 값도 적용 |
| `apply_camera` | day5_drive | `cap` | 밝기 · 명암 · 채도 · 감도를 `cap.set` (바뀔 때만). 06 은 카메라 쓰레드가 직접 호출 |
| `dashboard` | day5_drive | 여러 값 → 이미지 | `SCREEN_PANELS` 의 칸 + 상태바 |
| `show` | day5_drive | `win, img` | `cv2.imshow` 대신. `SHOW_SCREEN` · `SCREEN_SCALE` 적용 |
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

창 제목은 실행한 파일 이름입니다. 기본(`SCREEN_PANELS = (1, 4)`)은 주행 테스트에 필요한 **1번 · 4번** 칸만 한 줄로 보여 주고, `(1, 2, 3, 4)` 로 바꾸면 아래처럼 4칸을 모두 보여 줍니다.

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

트랙바 창(Settings)은 `USE_TRACKBAR = True` 일 때만 대시보드 오른쪽에 뜹니다: 서보 · ROI · 선 밝기 · RGB 가중치 · 회전 기준 · 직진 기준 · 속도 · **카메라 영상(밝기 · 명암 · 채도 · 감도)** · YOLO 신뢰도.

카메라 영상 값은 `cap.set` 으로 카메라에 직접 보냅니다 (바뀔 때만). 06 에서는 `VideoCapture` 를 두 쓰레드가 동시에 만지지 않도록 **카메라 쓰레드가 읽기 직전에** 적용합니다. 카메라가 지원하지 않는 속성은 무시될 수 있습니다.
트랙바 값은 프로그램을 끄면 사라지므로, 맞춘 값은 `config.py` 에 옮겨 적은 뒤 `USE_TRACKBAR = False` 로 고정해서 주행하세요.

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

### 7-1. 속도 측정 · 최적화 과제 (04 · 05 · 06)

> 먼저 `python3 speed_test.py` 로 단계별 시간과 카메라 FPS(기본 / MJPG + 30fps)를 재 두면, 과제에서 잰 값이 맞는지 비교할 수 있습니다.
> 06 · 07 의 차선 판단 FPS 는 **카메라 FPS 를 넘을 수 없으므로**, 20 FPS 이상을 원하면 카메라 FPS 부터 확인하세요.

07 에는 정확한 속도 표시(`LOOP` · `CAM` · `YOLO`)가 들어 있고, **04 · 05 · 06 은 일부러 넣지 않았습니다.**
07 의 `tick()` · `fps_text()` 를 참고해서 학생이 직접 넣고 재 보는 과제입니다.

| # | 단계 | 과제 | 힌트 | 확인 방법 |
|---|---|---|---|---|
| S1 | 04 · 05 · 06 | 지금 화면의 `FPS` 가 무엇을 재는지 코드에서 찾고, 왜 실제보다 높거나 출렁이는지 설명하기 | `fps = 1.0 / (now - t_prev)` 한 줄 | 말로 설명 (한 바퀴 시간 · 1초 평균의 차이) |
| S2 | 04 · 05 · 06 | 1초 평균 FPS 로 바꾸기 | 07 의 `tick("loop")` | 값이 출렁이지 않고 소수 첫째 자리까지 안정 |
| S3 | 05 | YOLO 를 돌린 바퀴와 안 돌린 바퀴의 시간을 따로 재기 | `time.time()` 을 `D.detect` 앞뒤에 | "YOLO 바퀴 ○○ms / 일반 바퀴 ○○ms" 출력 |
| S4 | 06 | 카메라 FPS · YOLO FPS · YOLO ms 를 따로 재서 상태바에 표시 | `camera_worker` · `yolo_worker` 에 `tick`, `D.dashboard(..., fps_text=...)` | 07 과 같은 형식으로 표시 |
| S5 | 06 | 같은 프레임을 두 번 처리하지 않게 하기 | `shared["frame_t"]` 가 지난 값과 같으면 건너뜀 | 고친 뒤 `LOOP ≤ CAM` |
| S6 | 04 · 05 · 06 | 같은 트랙에서 세 파일의 속도를 재서 표로 비교 | 아래 기록표 | 표 완성 + "왜 이 순서인가" 설명 |
| S7 | 05 | `YOLO_EVERY` 를 1 · 3 · 5 로 바꿔 차선 속도와 신호등 반응 시간 비교 | `config.py` | 빨간불을 보고 멈추기까지 걸린 시간 (영상) |
| S8 | 04 · 05 · 06 | 화면 설정에 따라 속도가 얼마나 달라지는지 재기 | `SCREEN_PANELS = (1, 2, 3, 4)` / `(1, 4)` / `SHOW_SCREEN = False` | 각 설정의 LOOP FPS |
| S9 | 05 · 06 | 트랙바 ON/OFF 에 따른 속도 차이 | `USE_TRACKBAR` | 각 설정의 LOOP FPS |
| S10 | 공통 | (도전) YOLO 입력 크기를 줄여 속도 · 정확도 비교 | PC 에서 `yolo export ... imgsz=256` | YOLO ms 와 놓친 표지 수 |

**속도 기록표 (S6 · S8 · S9 에 사용)**

| 파일 | 화면 칸 | 트랙바 | LOOP FPS | CAM FPS | YOLO FPS | YOLO ms | 느낀 점 (멈칫 · 반응) |
|---|---|---|---|---|---|---|---|
| 04 | (1, 4) | OFF | | | | | |
| 05 | (1, 4) | OFF | | | | | |
| 06 | (1, 4) | OFF | | | | | |
| 06 | (1, 2, 3, 4) | ON | | | | | |
| 06 | 화면 OFF | OFF | | | | | |

**생각해 볼 질문**
1. 04 의 LOOP FPS 가 YOLO FPS 와 거의 같은 이유는?
2. 05 의 평균 FPS 가 높아도 차가 "멈칫" 하는 이유는? (평균과 최악의 한 바퀴 시간)
3. 06 에서 LOOP 가 CAM 보다 빠를 수 없는 이유는? 빨라 보였다면 무엇을 세고 있었나?
4. YOLO FPS 가 5 일 때, 빨간불이 화면에 들어온 뒤 멈추기까지 최대 몇 초 늦을 수 있나?
5. 실제 주행에서는 어떤 설정(화면 · 트랙바 · YOLO 빈도)이 가장 좋을까? 근거는 기록표로.
