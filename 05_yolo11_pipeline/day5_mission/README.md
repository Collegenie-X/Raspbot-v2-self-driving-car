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

### 3-6. speed_test.py — 속도 정밀 측정기 (보수적)

화면의 FPS 숫자 하나로는 **카메라 · 차선 · YOLO · 화면 그리기 중 어디가 느린지** 알 수 없습니다.
`speed_test.py` 는 각 단계를 따로 여러 번 재서, 한 프레임 전체 시간과 04~07 의 최대 FPS 를 계산합니다. **모터는 움직이지 않습니다.**

```bash
python3 speed_test.py               # 기본: 카메라 3초, 실제 동시 실행 6초
python3 speed_test.py --seconds 5   # 카메라 5초, 실제 동시 실행 10초
```

화면 설정(`SHOW_SCREEN` · `SCREEN_SCALE` · `SCREEN_PANELS`)과 `YOLO_EVERY` 는 `config.py` 를 그대로 따릅니다. 설정을 바꿔 가며 다시 재면 어떤 설정이 빠른지 비교할 수 있습니다.

#### 측정 단계

```mermaid
flowchart TD
    A["① 카메라<br/>cap.read 를 N초 동안 반복<br/>기본 설정 vs MJPG + 30fps 요청"] --> B["카메라 FPS<br/>(실제로 받은 새 프레임 수 / 초)"]
    B --> C["② 차선 process_lane × 100"]
    C --> D["③ YOLO detect × 30"]
    D --> E["④-1 dashboard 만들기 × 50<br/>④-2 imshow (D.show) × 50<br/>④-3 waitKey(1) × 50"]
    E --> F["한 프레임 전체 = ② + ④-1 + ④-2 + ④-3"]
    F --> G["이론상 최대 FPS<br/>04 · 05 · 06/07"]
    G --> H["⑤ 실제 동시 실행 (N×2 초)<br/>카메라 + YOLO 쓰레드 + 메인"]
    H --> I["실제 LOOP · CAM · YOLO<br/>단계별 · 한 프레임 전체 ms"]
```

| 단계 | 무엇을 하나 | 횟수 | 결과 |
|---|---|---|---|
| ① 카메라 | `cap.read()` 를 N초 반복. 기본 설정과 **MJPG + 30fps 요청** 을 비교 | N초 × 2 | FPS, 영상 형식(YUYV · MJPG), MJPG 가 15% 이상 빠르면 적용 안내, 20 미만이면 조명 · 밝기 안내 |
| ② 차선 | `D.process_lane(frame)` | 100 | ms 통계 |
| ③ YOLO | `D.detect(det, frame)` (모델 없으면 0) | 30 | ms 통계 |
| ④-1 | `D.dashboard(...)` 이미지 만들기 | 50 | ms 통계 |
| ④-2 | `D.show(win, img)` = **imshow** (+ `SCREEN_SCALE` 축소) | 50 | ms 통계 |
| ④-3 | `cv2.waitKey(1)` (창 다시 그리기 · 키 확인) | 50 | ms 통계 |
| 합계 | **한 프레임 전체 = 차선 + dashboard + imshow + waitKey** | – | ms, 최대 FPS |
| ⑤ 실제 | 06 · 07 처럼 쓰레드를 실제로 돌리며 새 프레임마다 ②·④ 를 끝까지 | N×2 초 | 실제 LOOP · CAM · YOLO, 단계별 · 전체 ms |

②~④ 는 측정 전에 3번 먼저 돌려서 버립니다 (첫 실행의 준비 시간이 섞이지 않게).

#### 왜 "보수적" 인가

| 보수적 장치 | 이유 |
|---|---|
| 평균이 아닌 **상위 95% 시간**으로 최대 FPS 계산 | 평균은 가끔 느린 프레임을 숨깁니다. 100번 중 느린 5번 수준을 기준으로 해야 실제 주행에서 그 FPS 가 나옵니다 |
| **imshow · waitKey 까지** 한 프레임에 포함 | 화면 표시는 생각보다 오래 걸릴 수 있고, 메인 루프가 이 시간 동안 다음 프레임을 처리하지 못합니다 |
| 카메라 FPS 는 **실제로 받은 프레임 수**로 계산 | `cap.get(CAP_PROP_FPS)` 가 알려 주는 값(예: 30)은 카메라가 "하겠다는" 값일 뿐, 어두우면 실제로는 15 가 나옵니다 |
| ⑤ **실제 동시 실행** | 카메라 · YOLO 쓰레드가 같은 CPU 를 나눠 쓰므로, 따로 잰 ②~④ 보다 실제로는 느려집니다. 그 영향까지 잽니다 |

#### 결과 읽는 법 (출력 예시 · 숫자는 예시)

```
■ ① 카메라 (cap.read 로 새 프레임이 1초에 몇 장 오나)
  기본 설정        :  15.0 FPS  (형식 YUYV, 카메라가 알려 준 FPS 30)
  MJPG + 30fps 요청:  29.8 FPS  (형식 MJPG)
  → MJPG 가 더 빠름: day5_drive.open_camera 에 같은 cap.set 2줄을 넣으면 카메라 FPS 가 올라갑니다.

■ ②~④ 단계별 시간 (같은 프레임으로 반복)
  ② 차선 process_lane    평균     4.1ms  중간     4.0  95%     5.2  최악     8.9   → 이것만 하면  192.3 FPS (95% 기준)
  ③ YOLO detect          평균   140.2ms  ...  95%   158.0 ...
  ④-1 dashboard 만들기    ...  95%     9.5
  ④-2 imshow (D.show)    ...  95%     6.8
  ④-3 waitKey(1)         ...  95%    11.2
  ④ 화면 합계             27.5ms (95% 기준, 그리기 + imshow + waitKey)

  ★ 한 프레임 전체 (차선 + 화면) = 5.2 + 27.5 = 32.7ms  → 최대 30.6 FPS

■ 이론상 최대 FPS — 보수적 (단계별 95% 시간 합, 화면 그리기 포함)
  04 (매 프레임 YOLO, 순서대로)       :   4.5 FPS
  05 (YOLO 3프레임마다, 순서대로)     : 평균 ... FPS, YOLO 바퀴는 ... FPS 로 멈칫
  06 · 07 (쓰레드)                   :  29.8 FPS  (카메라 29.8 와 처리 30.6 중 작은 값)

■ ⑤ 실제 동시 실행 6초 (카메라 + YOLO 쓰레드 + 메인, 그리기 포함)
  카메라  :  29.5 FPS
  LOOP    :  24.1 FPS  (새 프레임을 그리기까지 끝낸 횟수)
  ...
  ★ 한 프레임 전체 ... 95% 45.0 ...
  YOLO    :   5.8 번/초
```

| 이런 결과가 나오면 | 원인 | 해결 |
|---|---|---|
| ① 카메라 FPS < 20 | 어두운 조명(노출 시간 ↑) 또는 YUYV 형식 | 조명 밝게, `CAM_BRIGHTNESS` · `CAM_GAIN` ↑, MJPG 가 빠르면 `open_camera` 에 MJPG 설정 |
| ④-2 imshow 가 큼 | 화면 이미지가 큼 | `SCREEN_PANELS = (1, 4)`, `SCREEN_SCALE = 0.5`, 주행 땐 `SHOW_SCREEN = False` |
| ④-3 waitKey 가 큼 | 창 다시 그리기 (데스크톱 · VNC 부하) | 화면 칸 · 크기 줄이기, VNC 대신 모니터 직접 연결 |
| ③ YOLO 가 큼 | 모델 입력 크기 · CPU | `imgsz=256` 으로 다시 export (정확도와 비교), 05 는 `YOLO_EVERY` ↑ |
| ⑤ LOOP 가 이론값보다 많이 낮음 | YOLO 쓰레드가 CPU 를 많이 씀 | `onnx_detector.py` 의 `intra_op_num_threads` 를 줄여 메인에 코어 남기기 |
| ⑤ 값과 07 상태바가 다름 | 07 은 미션 · 모터 · LED 까지 포함 | 07 의 `max ms` 가 ⑤ 의 95% 근처면 정상 |

#### 이론상 최대 FPS 계산식

| 파일 | 계산 (모두 95% ms) | 설명 |
|---|---|---|
| 04 | `1000 / (카메라 1장 + 차선 + 화면 + YOLO)` | 모든 일을 한 줄로 순서대로 |
| 05 평균 | `1000 / (카메라 1장 + 차선 + 화면 + YOLO / YOLO_EVERY)` | YOLO 를 N 프레임에 한 번 |
| 05 멈칫 | `1000 / (카메라 1장 + 차선 + 화면 + YOLO)` | YOLO 를 돌리는 바퀴 |
| 06 · 07 | `min(카메라 FPS, 1000 / (차선 + 화면))` | YOLO 는 다른 쓰레드. 새 프레임 없이는 처리 안 함 |
| YOLO 갱신 | `1000 / YOLO` | `found` 가 1초에 몇 번 바뀌나 (06 · 07) |

> 07 상태바의 `LOOP (max ms)` 도 같은 기준(imshow · waitKey 까지 끝난 프레임만 셈)이라 ⑤ 결과와 바로 비교할 수 있습니다.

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

---

## 8. 부록 — 꼭 필요한 명령어 · 설정 모음

> 프롬프트 표시: `Mac ~ %` 는 노트북(PC) 터미널, `pi@pi:~ $` 는 라즈베리파이 터미널(SSH 접속 후)입니다.
> **어느 쪽에서 치는 명령인지** 먼저 확인하세요. (Mac 에서 `sudo` 를 치면 Mac 비밀번호를 묻습니다.)

### 8-1. 리눅스 기본 명령어

| 명령 | 뜻 | 예 |
|---|---|---|
| `pwd` | 지금 있는 폴더 경로 출력 | `pwd` → `/home/pi` |
| `ls` / `ls -l` / `ls -a` | 폴더 안 목록 / 자세히 / 숨김 파일 포함 | `ls -l day5_mission` |
| `cd 폴더` | 폴더 이동 (`cd ..` 위로, `cd ~` 홈, `cd -` 방금 전 폴더) | `cd ~/day5_mission` |
| `mkdir -p 폴더` | 폴더 만들기 (중간 폴더까지) | `mkdir -p ~/captures` |
| `cp` / `cp -r` | 파일 / 폴더 복사 | `cp config.py config_backup.py` |
| `mv` | 이동 · 이름 바꾸기 | `mv best.onnx models/` |
| `rm` / `rm -r` | 파일 / 폴더 삭제 (**휴지통 없음, 되돌릴 수 없음**) | `rm old.txt` |
| `cat` / `less` / `tail -f` | 파일 내용 보기 / 넘겨 보기 / 늘어나는 로그 계속 보기 | `tail -f logs/restart.log` |
| `nano 파일` | 터미널 편집기 (`Ctrl+O` 저장, `Enter`, `Ctrl+X` 종료) | `nano config.py` |
| `sudo 명령` | 관리자 권한으로 실행 | `sudo reboot` |
| `chmod +x 파일` | 실행 권한 주기 | `chmod +x run.sh` |
| `ps aux \| grep python` | 실행 중인 파이썬 찾기 | 카메라를 다른 프로그램이 잡고 있을 때 |
| `kill PID` / `pkill -f 이름` | 프로그램 강제 종료 | `pkill -f 06_day5_thread.py` |
| `df -h` / `free -h` | 디스크 · 메모리 남은 양 | SD 카드가 꽉 찼는지 확인 |
| `htop` / `top` | CPU · 메모리 사용률 실시간 (`q` 종료) | YOLO 가 CPU 를 얼마나 쓰나 |
| `vcgencmd measure_temp` | 라즈베리파이 CPU 온도 | 80°C 넘으면 속도가 떨어짐(스로틀링) |
| `ls /dev/video*` | 카메라 장치 확인 | `/dev/video0` 이 있어야 함 |
| `sudo i2cdetect -y 1` | I2C 장치 확인 | Raspbot 보드는 `2b` 가 보여야 함 |
| `history` | 지금까지 친 명령 목록 | ↑ 화살표로 이전 명령 다시 쓰기 |
| `Tab` 키 | 파일 · 폴더 이름 자동 완성 | 한글 · 띄어쓰기 경로 실수 방지 |
| `Ctrl+C` | 실행 중인 프로그램 멈춤 | 주행 프로그램도 안전하게 종료됨 |
| `sudo reboot` / `sudo poweroff` | 재부팅 / 끄기 | 전원 뽑기 전에 반드시 `poweroff` |

### 8-2. 파이썬 · pip

| 명령 | 뜻 |
|---|---|
| `python3 --version` | 파이썬 버전 확인 |
| `python3 파일.py` | 실행 (예: `python3 06_day5_thread.py`) |
| `python3 -c "import cv2; print(cv2.__version__)"` | 라이브러리가 설치됐는지 · 버전 확인 |
| `python3 -m venv venv` → `source venv/bin/activate` | 가상환경 만들기 → 켜기 (프롬프트 앞에 `(venv)`), `deactivate` 로 끄기 |
| `pip install 패키지` | 설치 (예: `pip install onnxruntime`) |
| `pip install -r requirements.txt` | 목록 파일로 한 번에 설치 (Pi 는 `requirements-pi.txt`) |
| `pip list` / `pip show 패키지` | 설치된 목록 / 버전 · 위치 |
| `pip install --upgrade 패키지` | 최신 버전으로 |

> Raspberry Pi OS(Bookworm)는 가상환경 밖에서 `pip install` 하면 `externally-managed-environment` 오류가 납니다.
> → 가상환경을 쓰거나 `sudo apt install python3-opencv` 처럼 apt 로 설치하세요. (`--break-system-packages` 는 시스템을 망가뜨릴 수 있어 권장하지 않음)

### 8-3. 네트워크 (라즈베리파이 원격 접속)

수업 기본 환경: Raspbot 이 직접 **EDU?? 핫스팟(SD 카드 번호, 비밀번호 `12345678`)** 을 켜고, 노트북을 그 Wi-Fi 에 연결합니다. 이때 Pi 주소는 **`192.168.1.11`** 입니다.

```mermaid
flowchart LR
    PC["노트북<br/>Wi-Fi: EDU??"] -->|"ssh pi@192.168.1.11"| PI["Raspbot (Pi 5)<br/>192.168.1.11<br/>핫스팟 EDU??"]
    PC -->|"scp 파일 pi@192.168.1.11:~/"| PI
    PC -->|"브라우저 192.168.1.11:8888<br/>(Jupyter, 비밀번호 yahboom)"| PI
```

| 명령 (어디서) | 뜻 |
|---|---|
| `ssh pi@192.168.1.11` (PC) | Pi 에 원격 접속 (안 되면 `ssh pi@pi.local`). 종료는 `exit` |
| `scp 파일 pi@192.168.1.11:~/` (PC) | PC → Pi 파일 복사 |
| `scp -r 폴더 pi@192.168.1.11:~/` (PC) | PC → Pi 폴더 복사 (예: `day5_mission` 통째로) |
| `scp -r pi@192.168.1.11:~/captures ./raw/` (PC) | Pi → PC 로 가져오기 (찍은 사진 등) |
| `hostname -I` (Pi) | Pi 의 IP 주소 |
| `ifconfig` / `ip a` (Pi) | 네트워크 장치(`wlan0`)와 IP 확인 (`ifconfig` 가 없으면 `ip a`) |
| `ping -c 3 8.8.8.8` (Pi) | 인터넷 연결 확인 (`google.com` 도 되면 DNS 까지 정상) |
| `nmcli dev wifi list` (Pi) | 주변 Wi-Fi 목록 |
| `nmcli con show` (Pi) | 저장된 연결 목록 (현재 연결은 초록 / 장치 표시) |
| `sudo nmcli con up "이름"` (Pi) | 저장된 Wi-Fi 로 전환 |
| `sudo nano /etc/NetworkManager/system-connections/Raspbot-....nmconnection` (Pi) | 핫스팟 프로필 직접 수정 (고정 IP 등) — 수정 후 `sudo nmcli con reload` |
| `sudo systemctl restart NetworkManager` (Pi) | 네트워크 다시 시작 |

**인터넷이 필요할 때 (pip 설치 등) — Wi-Fi 간편 설정 스크립트**

평소 Pi 는 EDU?? 핫스팟이라 인터넷이 없습니다. 휴대폰 핫스팟(2.4GHz)에 붙였다가, 끝나면 되돌립니다. 스크립트는 저장소의 `tools/wifi_setup.sh` 입니다.

```bash
# PC (Mac) — 노트북이 EDU?? 에 연결된 상태에서, 저장소 폴더에서
scp tools/wifi_setup.sh pi@192.168.1.11:~/
ssh pi@192.168.1.11
```

```bash
# Pi
sudo bash ~/wifi_setup.sh
```

| 메뉴 | 하는 일 |
|---|---|
| 1 | 주변 Wi-Fi 검색해서 추가 (처음이면 이것 → 번호 선택 → 비밀번호 → 우선순위) |
| 2 · 3 | 저장된 Wi-Fi 목록 보기 · 지금 전환 |
| 4 · 5 | 우선순위 바꾸기 · 삭제 |
| 6 | 예전 `wpa_supplicant.conf` 내용 가져오기 |
| 7 | 핫스팟(AP) 자동 시작 켜기/끄기 |

> ⚠ Wi-Fi 를 바꾸면 **지금 SSH 연결이 끊깁니다.** 노트북도 같은 휴대폰 핫스팟에 연결한 뒤 `ssh pi@pi.local` 로 다시 접속하세요.
> 수업이 끝나면 메뉴 3 으로 EDU?? (Raspbot 프로필)로 되돌립니다.

### 8-4. raspi-config — hostname · 비밀번호 · 인터페이스

```bash
sudo raspi-config
```

방향키로 이동, `Enter` 선택, `Tab` 으로 `<Finish>` 이동. 메뉴 이름은 OS 버전에 따라 조금 다를 수 있습니다.

| 하고 싶은 것 | 메뉴 경로 | 비고 |
|---|---|---|
| 비밀번호 바꾸기 | `1 System Options` → `S3 Password` | 새 비밀번호 두 번 입력 (화면에 안 보임). 명령으로는 `passwd` |
| hostname(기기 이름) 바꾸기 | `1 System Options` → `S4 Hostname` | 영문 소문자 · 숫자 · `-` 만. 예) `raspbot-07` → 재부팅 후 `ssh pi@raspbot-07.local` |
| Wi-Fi 국가 | `5 Localisation Options` → `L4 WLAN Country` → `KR` | 국가가 없으면 Wi-Fi 가 꺼져 있을 수 있음 |
| 시간대 | `5 Localisation Options` → `L2 Timezone` → `Asia/Seoul` | 로그 시각이 맞게 |
| SSH 켜기 | `3 Interface Options` → `SSH` → `Yes` | 원격 접속 |
| VNC 켜기 | `3 Interface Options` → `VNC` → `Yes` | 원격 화면 (imshow 창 보기) |
| I2C 켜기 | `3 Interface Options` → `I2C` → `Yes` | **Raspbot 모터 보드 필수** |
| SD 카드 전체 사용 | `6 Advanced Options` → `A1 Expand Filesystem` | 새 SD 카드에 이미지를 구웠을 때 |
| 적용 | `<Finish>` → 재부팅 묻으면 `Yes` (`sudo reboot`) | hostname 은 재부팅 후 적용 |

> 팀마다 hostname 을 다르게 (`raspbot-01`, `raspbot-02` …) 해 두면 여러 대가 같은 망에 있어도 `ssh pi@raspbot-01.local` 로 구분해 접속할 수 있습니다.

### 8-5. YOLO11 기본 함수 (Ultralytics)

PC(학습) 에서는 `ultralytics`, 라즈베리파이(주행) 에서는 `onnx_detector.py`(onnxruntime) 를 씁니다.

```mermaid
flowchart LR
    A["YOLO('yolo11n.pt')<br/>모델 불러오기"] --> B["model.train(data=data.yaml)<br/>학습 → runs/.../best.pt"]
    B --> C["model.val()<br/>mAP · P · R"]
    C --> D["model.predict(source)<br/>박스 · 클래스 · 점수"]
    D --> E["model.export(format='onnx', imgsz=320)<br/>best.onnx → Pi"]
```

```python
from ultralytics import YOLO

model = YOLO("yolo11n.pt")                 # 사전학습 모델 (n < s < m < l < x : 클수록 정확 · 느림)

# 학습 — data.yaml 의 train/val 경로와 클래스 이름을 읽음
model.train(data="datasets/raspbot/data.yaml", epochs=100, imgsz=640, batch=16,
            device="cpu", patience=30)     # 결과: runs/detect/train*/weights/best.pt

model = YOLO("runs/detect/train/weights/best.pt")
metrics = model.val(data="datasets/raspbot/data.yaml", imgsz=640)
print(metrics.box.map50, metrics.box.map)  # mAP50, mAP50-95

results = model.predict("test.jpg", imgsz=320, conf=0.5)    # source: 파일 · 폴더 · 0(카메라) · 동영상
for r in results:
    for b in r.boxes:
        print(r.names[int(b.cls)], float(b.conf), b.xyxy[0].tolist())   # 이름, 점수, [x1, y1, x2, y2]

model.export(format="onnx", imgsz=320)     # → best.onnx (day5_mission/models/ 에 복사)
```

| 함수 · 인자 | 뜻 |
|---|---|
| `YOLO(경로)` | `.pt` (학습 · 추론) 또는 `.onnx` (추론) 불러오기 |
| `train(data, epochs, imgsz, batch, device, patience, ...)` | 학습. `patience` = N epoch 개선 없으면 조기 종료. 증강 인자(`hsv_h`, `degrees`, `fliplr`, `mosaic` ...)도 그대로 전달 |
| `val(data, imgsz, conf, iou)` | 검증. mAP50 · mAP50-95 · Precision · Recall |
| `predict(source, imgsz, conf, iou, save=True)` | 추론. `conf` 이하 박스 버림, `save=True` 면 박스 그린 이미지 저장 |
| `export(format, imgsz, half)` | 변환. `onnx` (이 폴더에서 사용), `ncnn` (Pi CPU 에서 더 빠를 수 있음) |
| 명령줄 | `yolo detect train data=data.yaml model=yolo11n.pt epochs=100 imgsz=640` / `yolo predict model=best.pt source=0` / `yolo export model=best.pt format=onnx imgsz=320` |

> ⚠ **학습 `imgsz`(640) 와 Pi 추론 `imgsz`(320)** 가 다르면 작은 물체 성능이 떨어질 수 있습니다. 7단계 test 를 `imgsz: 320` 으로 해서 실제 조건으로 확인합니다.
> 이 폴더의 `onnx_detector.py` 는 `det.predict(frame, conf=0.45)` → `[(이름, 점수, [x1, y1, x2, y2]), ...]` 로 같은 모양을 돌려줍니다.

### 8-6. OpenCV 라벨링 도구 (`05_yolo11_pipeline/pc/scripts/01_label_tool.py`)

추가 설치 없이 OpenCV 창에서 박스를 그려 **YOLO 형식 txt** 로 저장합니다.

```bash
cd 05_yolo11_pipeline/pc                           # scripts/ 와 config*.yaml 이 있는 폴더에서
python scripts/01_label_tool.py                    # 처음부터
python scripts/01_label_tool.py --only-unlabeled   # 아직 라벨 없는 이미지만
python scripts/01_label_tool.py --config config.simple.yaml   # 다른 설정(클래스)으로
```

| 조작 | 동작 |
|---|---|
| 마우스 왼쪽 드래그 | 현재 클래스로 박스 그리기 |
| 마우스 오른쪽 클릭 | 커서 아래 박스 삭제 |
| `0`~`9` | 클래스 선택 (config 의 `classes` 순서 = 번호) |
| `d` / `Space` · `a` | 저장 후 다음 · 이전 이미지 |
| `f` | 아직 라벨 없는 다음 이미지로 |
| `u` · `c` · `ESC` | 마지막 박스 취소 · 모두 지우기 · 바로 이전 동작 취소 |
| `s` · `q` · `h` | 저장 · 저장 후 종료 · 도움말 |

**저장 형식** — 이미지마다 같은 이름의 `.txt`, 한 줄에 박스 하나 (좌표는 0~1 로 정규화):

```
<class_id> <x_center> <y_center> <width> <height>
3 0.512 0.304 0.081 0.150        ← 3 = red (classes 의 4번째)
```

- 박스 없이 저장하면 **빈 txt** = "검토 완료된 배경" 으로 학습에 쓰입니다 (오검출 줄이기).
- `labels/classes.txt` 도 함께 기록됩니다 (다른 라벨링 툴과 호환).

### 8-7. config.yaml — 멀티 설정 (학습 파이프라인)

`05_yolo11_pipeline/pc/` 에는 목적별 설정 파일이 여러 개 있고, **모든 스크립트에 `--config 파일` 을 붙여 골라 씁니다.** (안 붙이면 `config.yaml`)

| 파일 | 용도 | 클래스 | 데이터 폴더 |
|---|---|---|---|
| `config.yaml` | 실제 주행용 | `car, green, oo, red, xx` | `data/`, `datasets/raspbot`, `runs/` |
| `config.simple.yaml` | 입문 수업 (소품 3종) | `cube, cone, ball` | `simple/...` |
| `config.demo.yaml` | 가상 데이터로 전체 흐름 체험 (`run_pipeline.py --demo`) | `car, green, oo, red, xx` | `demo/...` |

```bash
cd 05_yolo11_pipeline/pc
python scripts/05_train.py --config config.simple.yaml -y # 한 단계만, 묻지 않고 기본값으로
python scripts/06_validate.py --config config.simple.yaml
python scripts/09_export.py --config config.simple.yaml

# 전체 실행기 (05_yolo11_pipeline/ 에서)
python run_pipeline.py                                    # config.yaml 로 3~9단계 전체
python run_pipeline.py --config config.simple.yaml        # 입문용 설정으로
python run_pipeline.py --from train --to validate         # 일부 단계만
python run_pipeline.py --demo                             # 가상 데이터 데모
```

> ⚠ 현재 `run_pipeline.py` 는 `05_yolo11_pipeline/scripts/` 를 찾는데, 스크립트는 `pc/scripts/` 에 있습니다. 전체 실행기가 안 되면 `pc/` 에서 단계별 스크립트를 직접 실행하세요.

**설정값 정의 (`config.yaml`)**

| 구역 | 키 | 기본값 | 뜻 |
|---|---|---|---|
| (맨 위) | `project_name` | `raspbot_yolo11` | 결과 폴더 이름 등에 쓰는 프로젝트 이름 |
| | `classes` | `car, green, oo, red, xx` | **순서 = class_id (0, 1, 2 …).** 학습 후에는 순서를 바꾸지 말 것. 주행 쪽 `day5_mission/config.py` 의 `CLASS_NAMES` 오른쪽 값과 같은 이름이어야 함 |
| `paths` | `raw` · `labeled` · `dataset` · `runs` · `reports` · `models` | `data/raw` … | 원본 → 라벨링 → 분할 데이터셋 → 학습 결과 → 리포트 → 최종 모델. **설정마다 폴더를 나눠** 데이터가 섞이지 않게 함 |
| `prepare` (1단계) | `video_every_n` | 10 | 동영상에서 N 프레임마다 1장 추출 |
| | `max_side` · `min_side` | 1280 · 160 | 너무 큰 이미지는 축소, 너무 작은 이미지는 제외 |
| | `dedupe_hamming` | 4 | 거의 같은 사진 제거 (dHash 거리, 0 = 끄기) |
| `split` (4단계) | `train` · `val` · `test` | 0.7 · 0.2 · 0.1 | 학습 · 검증 · 테스트 비율 |
| | `seed` | 42 | 같은 값이면 항상 같게 나눔 |
| | `group_by_prefix` | true | 같은 동영상 프레임은 같은 쪽으로 (데이터 누수 방지) |
| `train` (5단계) | `model` | `yolo11n.pt` | 시작 모델 (Pi 는 n 권장) |
| | `epochs` · `imgsz` · `batch` | 100 · 640 · 16 | 반복 횟수 · 입력 크기 · 한 번에 넣는 장수 (메모리 부족 → 8 또는 -1 자동) |
| | `device` | `auto` | `auto` / `cpu` / `mps`(Mac) / `0`(CUDA) |
| | `workers` · `patience` · `seed` | 4 · 30 · 42 | 데이터 로딩 프로세스 · 조기 종료 · 재현성 |
| | `extra` | `hsv_*`, `degrees`, `translate`, `scale`, `fliplr: 0.0`, `mosaic`, `close_mosaic` | `train()` 에 그대로 전달되는 증강 값. **신호등 · O/X 는 좌우 의미가 있어 `fliplr: 0`** |
| `validate` (6단계) | `imgsz` · `conf` · `iou` | 640 · 0.001 · 0.6 | mAP 계산 표준 (conf 를 낮게) |
| | `thresholds` | map50 0.80, map50_95 0.50, precision 0.80, recall 0.80, per_class_map50_min 0.60 | **합격 기준** — 하나라도 미달이면 FAIL |
| `test` (7단계) | `split` · `imgsz` · `conf` · `match_iou` | test · 320 · 0.5 · 0.5 | **라즈베리파이 운영 조건과 같게** 실사용 테스트 |
| | `max_failure_images` | 50 | 틀린 이미지 저장 개수 |
| `predict` (8단계) | `imgsz` · `conf` | 320 · 0.5 | 추론 설정 |
| `export` (9단계) | `formats` · `imgsz` · `half` | `[onnx, ncnn]` · 320 · false | 배포용 변환. `best.onnx` 를 `day5_mission/models/` 로 복사 |

```mermaid
flowchart LR
    CFG["--config 로 고른 yaml"] --> P1["1 prepare<br/>raw → labeled/images"]
    P1 --> P2["2 라벨링<br/>01_label_tool.py"]
    P2 --> P3["3 check<br/>라벨 점검"]
    P3 --> P4["4 split<br/>train · val · test + data.yaml"]
    P4 --> P5["5 train<br/>best.pt"]
    P5 --> P6["6 validate<br/>thresholds 합격?"]
    P6 --> P7["7 test<br/>imgsz 320 실사용"]
    P7 --> P9["9 export<br/>best.onnx → Raspbot"]
```

**새 설정 만들기 (예: 우리 팀 표지판)**
1. `config.simple.yaml` 을 복사해 `config.myteam.yaml` 로 저장
2. `project_name`, `classes`(영문 소문자, 순서 확정), `paths`(모두 `myteam/...` 로) 수정
3. `python run_pipeline.py --config config.myteam.yaml`
4. 주행할 때는 `day5_mission/config.py` 의 `CLASS_NAMES` 오른쪽 값을 새 클래스 이름으로 맞추기

### 8-8. OpenCV 이미지 · 카메라 주요 함수 (`import cv2`)

이 폴더의 주행 코드(`day5_drive.py` 등)에서 실제로 쓰는 함수 위주로 정리했습니다. **★ = 이 폴더 코드에서 사용.**

```mermaid
flowchart LR
    A["cv2.VideoCapture(0)<br/>카메라 열기"] --> B["cap.read()<br/>frame (BGR)"]
    B --> C["resize · cvtColor<br/>크기 · 색 공간"]
    C --> D["inRange · threshold<br/>흰 차선 마스크"]
    D --> E["morphologyEx<br/>잡음 제거"]
    E --> F["warpPerspective<br/>버드아이 뷰"]
    F --> G["putText · rectangle<br/>대시보드 그리기"]
    G --> H["imshow + waitKey(1)<br/>화면 표시 · 키 입력"]
```

#### ① 카메라 (`VideoCapture`)

```python
import cv2

cap = cv2.VideoCapture(0)                          # 0 = 첫 번째 카메라 (/dev/video0). 동영상 파일 경로도 가능
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)             # 요청한 값 — 카메라가 지원하지 않으면 무시될 수 있음
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)                # 버퍼 1장 → 지연(lag) 줄이기
cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))   # USB 카메라 FPS 올리기

if not cap.isOpened():
    print("카메라를 열 수 없음")

ok, frame = cap.read()                             # ok=False 면 프레임 없음 (끊김 · 파일 끝)
print(frame.shape)                                 # (높이, 너비, 3)  ← 순서 주의: H, W
print(cap.get(cv2.CAP_PROP_FPS))                   # 실제 적용된 값 확인은 get 으로

cap.release()                                      # 끝낼 때 반드시 해제 (안 하면 다음 실행에서 카메라 busy)
```

| 함수 · 속성 | 인풋 | 아웃풋 · 뜻 |
|---|---|---|
| ★ `cv2.VideoCapture(src)` | 카메라 번호 `0` · 파일 경로 · URL | 캡처 객체 `cap` |
| `cap.isOpened()` | — | `True` / `False` (열렸는지) |
| ★ `cap.read()` | — | `(ok, frame)` — `frame` 은 BGR `numpy` 배열 `(H, W, 3)` |
| ★ `cap.set(속성, 값)` | `CAP_PROP_*`, 값 | 성공 여부 (`True` 여도 실제 적용은 `get` 으로 확인) |
| `cap.get(속성)` | `CAP_PROP_*` | 현재 값 (float) |
| `cap.grab()` · `cap.retrieve()` | — | `read()` 를 둘로 나눈 것 (버퍼 비우기용으로 `grab()` 만 여러 번) |
| `cap.release()` | — | 카메라 해제 |
| ★ `CAP_PROP_FRAME_WIDTH` · `HEIGHT` | | 해상도 |
| ★ `CAP_PROP_FPS` | | 초당 프레임 |
| ★ `CAP_PROP_BUFFERSIZE` | | 내부 버퍼 장수 (1 = 최신 프레임 위주) |
| ★ `CAP_PROP_FOURCC` | | 압축 형식 (`MJPG` / `YUYV`) |
| ★ `CAP_PROP_BRIGHTNESS` · `CONTRAST` · `SATURATION` · `GAIN` | | 밝기 · 대비 · 채도 · 게인 (값 범위는 카메라마다 다름) |
| `CAP_PROP_AUTO_EXPOSURE` · `EXPOSURE` | | 자동 노출 끄고 노출 고정 (조명 바뀌는 교실에서 차선 안정) |
| `cv2.VideoWriter(파일, fourcc, fps, (W, H))` | | 동영상 저장. `writer.write(frame)` → `writer.release()` |

> ⚠ 카메라가 안 열리면: ① 다른 프로그램(이전 실행)이 잡고 있는지 `ps aux | grep python` ② 번호 바꿔보기 `VideoCapture(1)` ③ `ls /dev/video*` 로 장치 확인.

#### ② 이미지 파일 · 화면 창

```python
img = cv2.imread("test.jpg")                       # 없는 파일이면 None (에러 아님!) → 꼭 확인
if img is None:
    raise FileNotFoundError("test.jpg")
cv2.imwrite("out.jpg", img)                        # 확장자로 형식 결정 (.jpg · .png)

cv2.namedWindow("view", cv2.WINDOW_NORMAL)         # 크기 조절 가능한 창
cv2.resizeWindow("view", 640, 480)
cv2.moveWindow("view", 0, 0)
cv2.imshow("view", img)
key = cv2.waitKey(1) & 0xFF                        # 1ms 기다리며 창 다시 그리기 + 키 읽기
if key == ord("q"):
    pass
cv2.destroyAllWindows()
```

| 함수 | 인풋 | 아웃풋 · 뜻 |
|---|---|---|
| `cv2.imread(경로, flag)` | 경로, `IMREAD_COLOR` / `IMREAD_GRAYSCALE` | 이미지 배열 또는 **`None`** |
| `cv2.imwrite(경로, img)` | 경로, 이미지 | `True` / `False` |
| ★ `cv2.namedWindow(이름, flag)` | `WINDOW_NORMAL` · `WINDOW_AUTOSIZE` · `WINDOW_GUI_NORMAL` | 창 만들기 |
| ★ `cv2.resizeWindow` · `cv2.moveWindow` | 이름, 크기 / 위치 | 창 크기 · 위치 |
| ★ `cv2.imshow(이름, img)` | | 창에 표시 (**`waitKey` 없으면 화면이 안 바뀜**) |
| ★ `cv2.waitKey(ms)` | 0 = 무한 대기, 1 = 1ms | 눌린 키 코드 (`-1` = 없음). `& 0xFF` 후 `ord('q')` 와 비교 |
| ★ `cv2.destroyAllWindows()` | | 모든 창 닫기 |
| ★ `cv2.createTrackbar` · `getTrackbarPos` · `setTrackbarPos` | 이름, 창, 초기값, 최대값, 콜백 | 슬라이더로 임계값 실시간 조절 |

> 💡 SSH 로 접속해 화면이 없는 Pi 에서 `imshow` 를 부르면 에러가 납니다 → `config.py` 의 `SHOW_SCREEN = False` 로 끄거나, VNC / 모니터 연결 상태에서 실행하세요.

#### ③ 이미지 변환 · 차선 처리

```python
small = cv2.resize(frame, (320, 240), interpolation=cv2.INTER_AREA)   # (W, H) 순서! 줄일 때 INTER_AREA
gray  = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
hsv   = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)

_, binary = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY)          # 밝기 180 이상 = 흰색
white = cv2.inRange(hsv, (0, 0, 180), (180, 40, 255))                 # HSV 범위 안 = 255
mask  = cv2.bitwise_or(binary, white)

kernel = np.ones((3, 3), np.uint8)
mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN,  kernel)                # 작은 점 잡음 제거
mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)                # 끊긴 차선 메우기

src = np.float32([[60, 140], [260, 140], [320, 240], [0, 240]])       # 사다리꼴 (원본)
dst = np.float32([[0, 0], [320, 0], [320, 240], [0, 240]])            # 직사각형 (위에서 본 모습)
M = cv2.getPerspectiveTransform(src, dst)
bird = cv2.warpPerspective(mask, M, (320, 240))                       # 버드아이 뷰
```

| 함수 | 인풋 | 아웃풋 · 뜻 |
|---|---|---|
| ★ `cv2.resize(img, (W, H), interpolation)` | **`(너비, 높이)`** — `shape` 의 `(H, W)` 와 반대 | 크기 바뀐 이미지. 축소 `INTER_AREA`, 확대 `INTER_LINEAR` |
| ★ `cv2.cvtColor(img, code)` | `COLOR_BGR2GRAY` · `COLOR_BGR2HSV` · `COLOR_GRAY2BGR` · `COLOR_BGR2RGB` | 색 공간 변환 (OpenCV 기본은 **BGR**) |
| ★ `cv2.threshold(gray, 기준, 최대, type)` | `THRESH_BINARY` · `THRESH_OTSU` | `(사용된 기준값, 이진 이미지)` |
| ★ `cv2.inRange(img, 하한, 상한)` | HSV 는 H 0~179, S · V 0~255 | 범위 안 = 255, 밖 = 0 인 마스크 |
| ★ `cv2.bitwise_or` · `bitwise_and` · `bitwise_not` | 두 마스크 | 합치기 · 겹치는 부분 · 반전 |
| ★ `cv2.morphologyEx(mask, op, kernel)` | `MORPH_OPEN`(잡음 제거) · `MORPH_CLOSE`(구멍 메우기) | 정리된 마스크 |
| `cv2.erode` · `cv2.dilate` | 마스크, 커널 | 깎기 · 부풀리기 (OPEN = erode→dilate) |
| `cv2.GaussianBlur(img, (5, 5), 0)` | 커널 크기(홀수) | 흐리게 (잡음 줄이기) |
| `cv2.Canny(gray, 50, 150)` | 낮은 · 높은 임계값 | 경계선(엣지) 이미지 |
| ★ `cv2.getPerspectiveTransform(src, dst)` | 점 4개씩 (`float32`) | 3×3 변환 행렬 `M` |
| ★ `cv2.warpPerspective(img, M, (W, H))` | 이미지, 행렬, 출력 크기 | 원근 변환된 이미지 (버드아이 뷰) |
| ★ `cv2.addWeighted(a, α, b, β, γ)` | 같은 크기 이미지 2장 | `a·α + b·β + γ` — 반투명 겹치기 |
| ★ `cv2.copyMakeBorder(img, 위, 아래, 왼, 오, BORDER_CONSTANT, value)` | 여백 크기 · 색 | 테두리 붙인 이미지 (대시보드 칸 맞추기) |
| `cv2.findContours(mask, RETR_EXTERNAL, CHAIN_APPROX_SIMPLE)` | 이진 마스크 | 윤곽선 목록 → `cv2.contourArea`, `cv2.boundingRect` |
| `cv2.countNonZero(mask)` · `cv2.moments(mask)` | 마스크 | 흰 픽셀 수 · 무게중심 (`m10/m00`, `m01/m00`) |
| `img[y1:y2, x1:x2]` | numpy 슬라이싱 | ROI 자르기 (**행 = y 먼저**) |

#### ④ 그리기 (대시보드 · 박스 표시)

```python
cv2.rectangle(img, (x1, y1), (x2, y2), (0, 255, 0), 2)                # 색은 (B, G, R), 두께 -1 = 채우기
cv2.putText(img, "STOP 0.92", (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX,
            0.5, (0, 0, 255), 1, cv2.LINE_AA)                         # 위치 = 글자 왼쪽 아래
(tw, th), base = cv2.getTextSize("STOP", cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
cv2.line(img, (160, 0), (160, 240), (255, 0, 0), 1)
cv2.circle(img, (cx, cy), 4, (0, 255, 255), -1)
cv2.arrowedLine(img, (160, 230), (cx, 150), (0, 255, 0), 2)
cv2.polylines(img, [pts], True, (255, 255, 0), 1)
cv2.fillPoly(mask, [pts], 255)
```

| 함수 | 인풋 | 뜻 |
|---|---|---|
| ★ `cv2.rectangle` | 왼쪽 위 · 오른쪽 아래 점, 색, 두께 | 사각형 (YOLO 박스) |
| ★ `cv2.putText` | 글자, 왼쪽 아래 점, 글꼴, 크기, 색, 두께, `LINE_AA` | 글자 (**한글은 안 나옴** → 영문 사용) |
| ★ `cv2.getTextSize` | 글자, 글꼴, 크기, 두께 | `((너비, 높이), baseline)` — 글자 배경 상자 크기 계산 |
| ★ `cv2.line` · `cv2.circle` · `cv2.arrowedLine` | 점, 색, 두께 | 선 · 원 · 화살표 (조향 방향 표시) |
| ★ `cv2.polylines` · `cv2.fillPoly` | 점 배열 목록 `[pts]` (`int32`) | 다각형 선 · 채운 다각형 (ROI 표시 · 마스크) |

> ⚠ **자주 하는 실수 3가지**
> 1. 색 순서는 **BGR** — `(0, 0, 255)` 가 빨강. `matplotlib` 으로 볼 때는 `COLOR_BGR2RGB` 로 바꾸기.
> 2. 좌표 `(x, y)` · 크기 `(W, H)` 와 배열 `img[y, x]` · `shape = (H, W, C)` 의 순서가 **반대**.
> 3. 그리기 함수는 **원본을 직접 바꿈** — 원본을 남기려면 `img.copy()` 에 그리기.

### 8-9. OpenCV 심화 — `imshow` · 글꼴(font) · 사각형(rect)

8-8 의 기본 함수를 **대시보드 · YOLO 박스 그리기** 에서 바로 쓸 수 있게 더 자세히 정리했습니다.
`day5_drive.py` 의 `dashboard()` · `_panel()` 이 모두 이 세 가지(`rectangle` → `putText` → `imshow`)로 만들어집니다.

```mermaid
flowchart LR
    A["frame (BGR)"] --> B["img = frame.copy()<br/>원본 보존"]
    B --> C["cv2.rectangle<br/>박스 · 배경 상자"]
    C --> D["cv2.getTextSize<br/>글자 크기 계산"]
    D --> E["cv2.putText<br/>라벨 · 수치"]
    E --> F["np.hstack / vstack<br/>여러 화면 합치기"]
    F --> G["cv2.imshow + waitKey(1)"]
```

#### ① `cv2.imshow` — 화면에 띄우기

```python
import cv2, time
import numpy as np

cap = cv2.VideoCapture(0)
cv2.namedWindow("cam", cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)   # 창 크기 조절 + 비율 유지
prev = time.time()

while True:
    ok, frame = cap.read()
    if not ok:
        break

    now = time.time()
    fps = 1.0 / max(now - prev, 1e-6)
    prev = now

    img = frame.copy()                                            # 원본은 계산용으로 남김
    cv2.putText(img, f"FPS {fps:.1f}", (5, 20), cv2.FONT_HERSHEY_SIMPLEX,
                0.5, (0, 255, 0), 1, cv2.LINE_AA)

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    gray3 = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)                # 1채널 → 3채널 (hstack 하려면 채널 수가 같아야 함)
    cv2.imshow("cam", np.hstack([img, gray3]))                    # 두 화면을 한 창에 나란히

    key = cv2.waitKey(1) & 0xFF                                   # ★ imshow 뒤에 반드시
    if key in (ord("q"), 27):                                     # q 또는 ESC
        break
    if cv2.getWindowProperty("cam", cv2.WND_PROP_VISIBLE) < 1:    # 창의 X 버튼으로 닫았을 때
        break

cap.release()
cv2.destroyAllWindows()
```

| 함수 · 옵션 | 인풋 | 뜻 · 주의 |
|---|---|---|
| ★ `cv2.imshow(이름, img)` | 창 이름(문자열), 이미지 | 같은 이름이면 **같은 창을 덮어씀** · 이름이 다르면 새 창 |
| ★ `cv2.waitKey(ms)` | `1` = 실시간 루프, `0` = 키 누를 때까지 정지 | **이게 불려야 화면이 실제로 그려짐** (화면 갱신 + 키 입력) |
| `cv2.namedWindow(이름, flag)` | `WINDOW_AUTOSIZE`(기본, 이미지 크기 고정) · `WINDOW_NORMAL`(크기 조절) · `WINDOW_KEEPRATIO` | `imshow` 전에 한 번만 |
| `cv2.setWindowProperty(이름, WND_PROP_FULLSCREEN, WINDOW_FULLSCREEN)` | | 전체 화면 (모니터 연결 시연용) |
| `cv2.getWindowProperty(이름, WND_PROP_VISIBLE)` | | `< 1` 이면 사용자가 창을 닫은 것 |
| `cv2.destroyWindow(이름)` · `destroyAllWindows()` | | 창 하나 · 모두 닫기 |
| `np.hstack([a, b])` · `np.vstack([a, b])` | 높이(가로 붙이기) · 너비(세로 붙이기)와 **채널 수**가 같아야 함 | 여러 화면을 한 창에 (대시보드 방식) |

**`imshow` 가 이미지 자료형(dtype)에 따라 다르게 보이는 이유**

| 이미지 | 보이는 방식 | 예 |
|---|---|---|
| `uint8` (0~255) | 그대로 | 카메라 `frame`, `mask` |
| `float32` / `float64` | **0.0~1.0** 을 검정~흰색으로 → 255 같은 값은 전부 흰색 | `img.astype(np.float32)` 를 그대로 띄우면 하얗게 나옴 → `img / 255.0` 또는 `uint8` 로 바꾸기 |
| 1채널 (H, W) | 흑백 | `gray`, 이진 `mask` |
| 3채널 (H, W, 3) | **BGR** 로 해석 | RGB 이미지를 띄우면 빨강·파랑이 바뀜 |

> ⚠ **`imshow` 가 안 될 때**
> 1. 창이 회색/검정 → `waitKey` 를 안 불렀음.
> 2. `cannot connect to X server` / `could not connect to display` → SSH 접속이라 화면이 없음 → `SHOW_SCREEN = False` 또는 VNC.
> 3. 06(쓰레드) 에서 창이 멈춤 → `imshow` · `waitKey` · 트랙바는 **메인 쓰레드에서만**.
> 4. 너무 느림 → 큰 이미지를 띄우는 중. `cv2.resize` 로 줄이거나(`SCREEN_SCALE`) 창 개수를 줄이기 (`speed_test.py` 의 ④-2 참고).

#### ② 글꼴(font) — `cv2.putText` · `cv2.getTextSize`

```python
cv2.putText(img, text, org, fontFace, fontScale, color, thickness=1, lineType=cv2.LINE_8, bottomLeftOrigin=False)
#               글자  (x, y)  글꼴      크기배율    (B,G,R)   두께            선 종류
#                     ↑ 글자의 "왼쪽 아래" (기준선) 위치 — 사각형과 달리 왼쪽 위가 아님!
```

**OpenCV 내장 글꼴 (Hershey) — 영문 · 숫자 · 기호만 지원**

| 상수 | 모양 | 추천 용도 |
|---|---|---|
| ★ `FONT_HERSHEY_SIMPLEX` | 기본 고딕체 | 라벨 · 수치 (이 폴더 `_FONT`) |
| `FONT_HERSHEY_PLAIN` | 작고 가는 글씨 | 아주 작은 글자 (같은 scale 에서 SIMPLEX 의 약 절반 크기) |
| `FONT_HERSHEY_DUPLEX` | SIMPLEX 보다 굵고 매끈 | 제목 |
| `FONT_HERSHEY_COMPLEX` | 세리프(명조 느낌) | |
| `FONT_HERSHEY_TRIPLEX` | 굵은 세리프 | |
| `FONT_HERSHEY_COMPLEX_SMALL` | 작은 세리프 | |
| `FONT_HERSHEY_SCRIPT_SIMPLEX` · `SCRIPT_COMPLEX` | 필기체 | 장식용 (읽기 어려움) |
| `FONT_ITALIC` | 다른 글꼴에 `\|` 로 더함 | `cv2.FONT_HERSHEY_SIMPLEX \| cv2.FONT_ITALIC` |

**크기 · 두께 · 선 종류 고르는 법**

| 인자 | 값 | 팁 |
|---|---|---|
| `fontScale` | `0.35 ~ 0.5` (320×240 화면), `0.6 ~ 1.0` (640×480) | SIMPLEX 기준 scale 1.0 ≈ 글자 높이 약 22px. **화면 크기에 비례해서** 정하기 |
| `thickness` | `1` (작은 글씨) · `2` (강조) | 작은 scale 에 두께 2 이상이면 글자가 뭉개짐 |
| `lineType` | `cv2.LINE_AA` (부드럽게) · `cv2.LINE_8` (기본, 빠름) | 글자는 `LINE_AA` 추천. 아주 많은 글자를 매 프레임 그리면 `LINE_8` 이 약간 빠름 |
| `org` | `(x, y)` **정수** | y 는 글자 **아래쪽** 기준 → 맨 위에 쓰려면 y ≥ 글자 높이 (예: `(5, 20)`) |

**자주 쓰는 패턴**

```python
FONT = cv2.FONT_HERSHEY_SIMPLEX

# (1) 글자 크기 알아내기 → 가운데 정렬 (day5_drive.py 의 방향 라벨과 같은 방식)
(tw, th), base = cv2.getTextSize("LEFT", FONT, 0.5, 2)   # tw=너비, th=기준선 위 높이, base=기준선 아래(g, y 꼬리)
cx = img.shape[1] // 2
cv2.putText(img, "LEFT", (cx - tw // 2, 40), FONT, 0.5, (0, 255, 255), 2, cv2.LINE_AA)

# (2) 외곽선 글씨 — 어떤 배경에서도 잘 보임 (검정 굵게 → 색 얇게, 같은 위치)
def put_outline(img, text, org, scale=0.5, color=(255, 255, 255)):
    cv2.putText(img, text, org, FONT, scale, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(img, text, org, FONT, scale, color, 1, cv2.LINE_AA)

# (3) 여러 줄 — putText 는 "\n" 을 줄바꿈하지 않음 → 줄마다 y 를 내려서
lines = ["STATE: GO", "SPEED: 30", "DIFF : +1,200"]
for i, line in enumerate(lines):
    cv2.putText(img, line, (5, 18 + i * 16), FONT, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
```

**한글 쓰기 (`putText` 는 한글이 `???` 로 나옴) → Pillow 사용**

```python
from PIL import ImageFont, ImageDraw, Image
import numpy as np

# Pi:  sudo apt install fonts-nanum  →  /usr/share/fonts/truetype/nanum/NanumGothic.ttf
# Mac: /System/Library/Fonts/AppleSDGothicNeo.ttc
KFONT = ImageFont.truetype("/usr/share/fonts/truetype/nanum/NanumGothic.ttf", 18)   # ★ 루프 밖에서 한 번만 로드

def put_korean(img, text, xy, color=(255, 255, 255)):
    pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))   # BGR → RGB
    ImageDraw.Draw(pil).text(xy, text, font=KFONT, fill=color[::-1])  # (B,G,R) → (R,G,B)
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)         # 다시 BGR
    # xy 는 글자의 "왼쪽 위" (putText 와 다름)

img = put_korean(img, "정지 표지판", (10, 10))
```

> 💡 한글 변환은 매 프레임 이미지 전체를 복사하므로 **느립니다** (Pi 에서 수 ms). 주행 화면은 영문, 한글은 캡처 · 발표용 화면에만 쓰는 것을 추천.

#### ③ 사각형(rect) — `cv2.rectangle`

```python
cv2.rectangle(img, pt1, pt2, color, thickness=1, lineType=cv2.LINE_8)
#                  (x1,y1) 왼쪽 위   (x2,y2) 오른쪽 아래    두께 -1 (= cv2.FILLED) → 속 채우기
cv2.rectangle(img, (x, y, w, h), color, thickness)   # 두 번째 방식: (x, y, 너비, 높이) 튜플 하나
```

| 인자 | 값 | 주의 |
|---|---|---|
| `pt1`, `pt2` | `(x, y)` **정수 튜플** | `float` · `numpy.float32` 이면 에러 → `int()` 로 변환 |
| `color` | `(B, G, R)` / 흑백 이미지는 `255` | `(0, 0, 255)` = 빨강 |
| `thickness` | `1`, `2` … / `-1` · `cv2.FILLED` | `-1` 이면 꽉 채움 (배경 상자) |
| 좌표 범위 | 이미지 밖이어도 에러 없음 (잘려서 그려짐) | 하지만 **ROI 자르기** `img[y1:y2, x1:x2]` 에 쓰려면 범위 안으로 맞춰야 함 |

**사각형 좌표 형식 3가지 — YOLO · OpenCV 사이 변환**

| 형식 | 뜻 | 나오는 곳 | `rectangle` 에 넣기 |
|---|---|---|---|
| `xyxy` | 왼쪽 위 `(x1, y1)`, 오른쪽 아래 `(x2, y2)` | YOLO `box.xyxy[0]` | `(x1, y1), (x2, y2)` 그대로 (int 변환) |
| `xywh` (OpenCV) | 왼쪽 위 `(x, y)` + 너비 · 높이 | `cv2.boundingRect(contour)` | `(x, y), (x + w, y + h)` |
| `xywh` (YOLO 중심) | **중심** `(cx, cy)` + 너비 · 높이 | YOLO `box.xywh[0]`, 라벨 `.txt` (0~1 비율) | `(cx - w/2, cy - h/2), (cx + w/2, cy + h/2)` (라벨 txt 는 × 이미지 W, H) |

**자주 쓰는 패턴 — YOLO 박스 + 글자 배경 상자 + 반투명**

```python
FONT = cv2.FONT_HERSHEY_SIMPLEX

def draw_box(img, xyxy, label, color=(0, 255, 0)):
    h, w = img.shape[:2]
    x1, y1, x2, y2 = map(int, xyxy)                               # ★ float → int
    x1, y1 = max(0, x1), max(0, y1)                               # 이미지 안으로 자르기 (clamp)
    x2, y2 = min(w - 1, x2), min(h - 1, y2)

    cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)              # (1) 박스 테두리

    (tw, th), base = cv2.getTextSize(label, FONT, 0.45, 1)       # (2) 글자 크기 → 배경 상자 크기
    ty = y1 - 4 if y1 - th - 6 > 0 else y1 + th + 4               #     위쪽에 공간 없으면 박스 안쪽에
    cv2.rectangle(img, (x1, ty - th - 2), (x1 + tw + 4, ty + base), color, -1)   # 채운 상자
    cv2.putText(img, label, (x1 + 2, ty), FONT, 0.45, (0, 0, 0), 1, cv2.LINE_AA)  # 그 위에 글자

# YOLO 결과에 적용
for box in results[0].boxes:
    name = model.names[int(box.cls[0])]
    draw_box(img, box.xyxy[0].tolist(), f"{name} {float(box.conf[0]):.2f}")

# 반투명 사각형 (대시보드 패널 · 경고 영역) — rectangle 은 투명도가 없으므로 addWeighted 로 섞기
overlay = img.copy()
cv2.rectangle(overlay, (0, 200), (320, 240), (0, 0, 0), -1)
img = cv2.addWeighted(overlay, 0.5, img, 0.5, 0)                  # 0.5 = 50% 투명

# 사각형 영역만 잘라서 따로 보기 (ROI)
roi = img[y1:y2, x1:x2]                                           # ★ 행(y) 먼저, 열(x) 나중
cv2.imshow("roi", roi)
```

| 관련 함수 | 인풋 | 아웃풋 · 뜻 |
|---|---|---|
| `cv2.boundingRect(contour)` | 윤곽선 · 점 배열 | `(x, y, w, h)` — 감싸는 직사각형 |
| `cv2.minAreaRect(contour)` | 윤곽선 | `((cx, cy), (w, h), 각도)` — 회전된 사각형 (차선 기울기) |
| `cv2.boxPoints(rect)` | `minAreaRect` 결과 | 꼭짓점 4개 → `np.int32` 로 바꿔 `polylines` 로 그리기 |
| `cv2.selectROI(창, img)` | 창 이름, 이미지 | 마우스로 드래그한 `(x, y, w, h)` (ROI 좌표 정할 때 편함, ENTER 로 확정) |
| `cv2.addWeighted(a, α, b, β, γ)` | 같은 크기 이미지 2장 | 반투명 상자 · 마스크 겹쳐 보기 |

> ⚠ **그리기 3원칙 (font · rect 공통)**
> 1. **좌표는 정수, 순서는 `(x, y)`** — 배열 인덱스 `img[y, x]` 와 반대.
> 2. **그리는 순서 = 쌓이는 순서** — 배경 상자(`-1`) 먼저, 글자 나중. 거꾸로 하면 글자가 가려짐.
> 3. **그리기는 원본을 바꿈** — 차선 · YOLO 계산에 쓸 `frame` 에는 그리지 말고 `img = frame.copy()` 에 그리기 (박스 선이 차선 마스크에 흰색으로 잡히는 버그 예방).
