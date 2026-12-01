# 🚗 Raspbot v2 자율주행 실습 가이드 (v4 · 2026-11-30)

> `03_self_driving/` 폴더의 **0 → 1 → 2 → 3** 번 파일을 순서대로 실습하는 가이드입니다.
> 각 파일마다 **구조도 → 실행 단계 → 알고리즘 → 화면 구성 → 조작 키** 순서로 정리했습니다.

## 📋 목차

1. [전체 개요](#-전체-개요)
2. [공통 모듈: settings_panel.py](#-공통-모듈-settings_panelpy)
3. [준비: camera_test.py](#-준비-camera_testpy)
4. [0번: 0_manual_drive.py — 수동 조종 + 하드웨어 점검](#0번-0_manual_drivepy--수동-조종--하드웨어-점검)
5. [1번: 1_autoplot___test.py — 기본 자율주행 (교육용 대시보드)](#1번-1_autoplot___testpy--기본-자율주행-교육용-대시보드)
6. [2번: 2_autoplot___rgb_filter.py — RGB 필터 (단계별 스크립트형)](#2번-2_autoplot___rgb_filterpy--rgb-필터-단계별-스크립트형) — 도로 상처 반사와 RGB 필터
7. [3번: 3_autoplot_ rgb_filter_setting.py — RGB 필터 + 함수화 최종본](#3번-3_autoplot_-rgb_filter_settingpy--rgb-필터--함수화-최종본)
8. [공통 알고리즘 상세](#-공통-알고리즘-상세)
9. [자율주행 알고리즘 심화](#-자율주행-알고리즘-심화) — 320×240 · ROI · 서보 각도 · 히스토그램 숫자 · 하드웨어별 보정
10. [도식으로 보는 자율주행](#-도식으로-보는-자율주행) — 개념 지도 · 상태도 · 코드 구조 · 상황별 시나리오 · 보정 흐름
11. [실습 진행 가이드](#-실습-진행-가이드--전체-알고리즘을-보여주고-하나씩-테스트하며-설명하기) — 레이싱 경기장 · 파일별 실행 방법 · 중점 관찰 포인트 · 테스트 순서
12. [파라미터 튜닝 가이드](#-파라미터-튜닝-가이드)
13. [트러블슈팅](#-트러블슈팅)

---

## 🧭 전체 개요

### 실습 순서

```mermaid
flowchart LR
    T["camera_test.py<br/>카메라 동작 확인"] --> Z["0️⃣ 0_manual_drive.py<br/>수동 조종 · 서보 · 카메라 화질"]
    Z --> A["1️⃣ 1_autoplot___test.py<br/>기본 자율주행<br/>(표준 그레이)"]
    A --> B["2️⃣ 2_autoplot___rgb_filter.py<br/>RGB 가중 그레이<br/>(스크립트형 구조)"]
    B --> C["3️⃣ 3_autoplot_ rgb_filter_setting.py<br/>RGB 필터 + 함수화<br/>(최종본)"]
    style Z fill:#fff3cd,color:#111
    style C fill:#d1e7dd,color:#111
```

### 파일별 비교

| 항목 | 0번 manual_drive | 1번 test | 2번 rgb_filter | 3번 rgb_filter_setting |
|------|------------------|----------|----------------|------------------------|
| **목적** | 하드웨어 점검·수동 주행 | 기본 자율주행 | RGB 필터 자율주행 | RGB 필터 자율주행 (최종) |
| **주행 방식** | 키보드 W A S D | 자동 (라인 트레이싱) | 자동 | 자동 |
| **그레이 변환** | — | `cvtColor` 표준 | `weighted_gray` (addWeighted) | `weighted_gray` (float + clip) |
| **코드 구조** | 함수 + `main()` | `Config` / `RobotState` / `main()` | 모듈 최상단 순차 실행 + 전역 변수 | `Config` / `RobotState` / `main()` |
| **대시보드** | 카메라 + HUD + 상태바 | 2×2 + 히스토그램 + 상태바 | 2×2 + 히스토그램 + 상태바 | 2×2 + 히스토그램 + 상태바 |
| **설정 트랙바** | 같은 창 (8개) | 별도 창 (13개) | 별도 창 (16개) | 별도 창 (16개) |
| **SPACE 키** | **모두 정지** | 모터 ON/OFF | 모터 ON/OFF | 모터 ON/OFF |
| **RGB 프리셋** | — | — | — | `1` 밝은 / `2` 어두운 |

### 도로 환경과 판단 원리

| 요소 | 색상 | 의미 | 마스크 값 | 히스토그램 합 |
|------|------|------|-----------|---------------|
| 도로 바닥 | 검정 | 주행 가능 | 0 | 낮음 → 좋음 |
| 직선 경계 | 회색/흰색 | 경계선 | 255 | 높음 → 막힘 |
| 곡선 구간 | 빨강 | 회전 구간 | 255 | 높음 → 막힘 |

> **핵심:** 마스크에서 **흰 픽셀(도로선)이 적은 쪽이 주행 가능한 쪽**입니다.

### 하드웨어 구조

```mermaid
flowchart LR
    subgraph PI["🍓 Raspberry Pi 5"]
        I2C["I2C Bus"]
        USB["USB"]
    end
    subgraph PCB["🤖 Raspbot PCB (MCU 0x2B)"]
        MCU["Raspbot_Lib"]
    end
    I2C <--> MCU
    USB --> CAM["🎥 USB 카메라 /dev/video0"]
    MCU --> M["모터 M0 왼앞 · M1 왼뒤 · M2 오앞 · M3 오뒤<br/>Ctrl_Muto(i, speed)"]
    MCU --> S["서보 S1 좌우 0~180° · S2 상하 0~110°<br/>Ctrl_Servo(id, angle)"]
    MCU --> L["LED Ctrl_WQ2812_ALL"]
    MCU --> BZ["부저 Ctrl_BEEP_Switch"]
```

---

## 🧩 공통 모듈: settings_panel.py

0~3번 파일 모두 이 모듈 하나로 설정 트랙바를 만듭니다. **설정 UI를 바꾸려면 이 파일만 수정**하면 됩니다.

- **0번**: 트랙바를 `Manual Drive` 창 자체에 붙임 (한 창에서 조종 + 설정)
- **1·2·3번**: 트랙바는 별도 `Camera Settings` 창, 영상은 `Raspbot Dashboard` 창 (화면과 설정을 나눠 배치)
  - 시작 시 한 화면에 **왼쪽 = 대시보드, 오른쪽 = 설정 창**으로 자동 배치 (`cv2.moveWindow`)
  - 대시보드는 `WINDOW_AUTOSIZE`로 **원래 크기**(패널 1칸 320×240, 전체 약 640×620) 그대로, 여백 없이 표시

```mermaid
flowchart LR
    ITEMS["설정 목록<br/>[ '그룹 제목', (키, 이름, 기본값, 최대값), ... ]"] --> P["SettingsPanel(창이름, items)"]
    P -->|"createTrackbar"| W["지정한 창의 트랙바<br/>(0번: Manual Drive / 1~3번: Camera Settings)"]
    W -->|"all()"| PARAMS["params 딕셔너리<br/>params['detect_value'] ..."]
    KEY["키보드 (예: RGB 프리셋, 서보 키)"] -->|"set(key, value)"| W
```

| 메서드 | 역할 |
|--------|------|
| `SettingsPanel(window, items)` | 지정한 창에 OpenCV 기본 트랙바를 목록 순서대로 생성 |
| `get(key)` / `set(key, v)` | 트랙바 값 읽기 / 쓰기 (`getTrackbarPos` / `setTrackbarPos`) |
| `all()` | 모든 값을 `{키: 값}` 딕셔너리로 반환 |
| `compose(image)` | 트랙바가 창에 붙어 있으므로 이미지를 그대로 반환 (호환용) |

> 창 이름만 바꾸면 "같은 창" / "별도 창" 배치를 선택할 수 있습니다.

**그룹 제목 문자열** (`"Camera direction (servo)"` 등)은 **코드 정리용**이며 화면에는 표시하지 않습니다.
OpenCV 트랙바에는 그룹 기능이 없고, 제목 줄을 트랙바로 넣으면 의미 없는 슬라이더(`0/1`)가 생기기 때문입니다.
대신 트랙바가 목록 순서대로 만들어지므로 **같은 그룹끼리 모여서** 보입니다.

```
┌──────── Camera Settings (1~3번) ────────┐
│ Cam Pan  L<->R deg       ━━━━━●━━━━     │ ┐ 카메라 방향 (서보)
│ Cam Tilt Dn<->Up deg     ●━━━━━━━━━     │ ┘
│ Look Area Top            ━━━━━━●━━━     │ ┐ ROI
│ Look Area Bottom         ━━━━━━━━●━     │ ┘
│ Line Brightness Cut      ━━━━━━━━●━     │ ─ 라인 검출
│ RGB Filter  R/G/B weight ━━━●━━━━━━     │ ─ RGB 필터 (2·3번)
│ Turn if L-R diff >       ━●━━━━━━━━     │ ┐ 판단 임계값
│ Dead End if avg <        ━━━━●━━━━━     │ ┘
│ Speed Fast / Slow        ━●━━━━━━━━     │ ─ 모터 속도
│ Cam Brightness ... Gain  ━━━●━━━━━━     │ ─ 카메라 화질
└─────────────────────────────────────────┘
```

---

## 🔌 준비: camera_test.py

카메라가 `/dev/video0` 에서 정상 동작하는지만 확인합니다.

```mermaid
flowchart LR
    A["VideoCapture(0)<br/>640x480"] --> B{"Jupyter?"}
    B -->|예| C["ipywidgets Image 로 표시"]
    B -->|아니오| D["cv2.imshow('Camera Test')"]
    D --> E["q / ESC 종료"]
```

---

## 0번: 0_manual_drive.py — 수동 조종 + 하드웨어 점검

### 목적
자율주행 전에 **카메라 화질·서보 방향·모터 방향**을 직접 확인합니다.
> ⚠️ 첫 테스트는 바퀴를 바닥에서 띄우고 하세요.

### 구조도

```mermaid
flowchart TB
    subgraph IN["입력"]
        CAM["카메라 프레임"]
        TBAR["트랙바<br/>속도 · 회전속도 · 서보 · 화질"]
        KEY["키보드<br/>W A S D · SPACE · I J K L ..."]
    end
    subgraph ST["DriveState"]
        MO["motion<br/>STOP/FORWARD/BACKWARD/LEFT/RIGHT"]
    end
    subgraph OUT["출력"]
        MOT["apply_motion() → 모터 4개"]
        SV["apply_servo_params() → 서보 (값 바뀔 때만)"]
        CP["apply_camera_params() → 카메라 (값 바뀔 때만)"]
        VIEW["build_view() + status_bar()<br/>→ 'Manual Drive' 창"]
    end
    KEY --> MO --> MOT
    KEY -->|"I/J/K/L/C, +/-"| TBAR
    TBAR --> SV & CP & MOT
    CAM --> VIEW
    MO --> VIEW
```

### 실행 단계

| 단계 | 함수 | 내용 |
|------|------|------|
| STEP 1 | `init_robot()`, `init_camera()` | Raspbot I2C 연결, 카메라 320×240 |
| STEP 1 | `set_motors(0,0,0,0)` 등 | 모터 정지 · LED/부저 OFF |
| STEP 2 | `SettingsPanel(VIEW_WIN, SETTINGS_ITEMS)` | 같은 창에 트랙바 8개 생성 |
| STEP 3 루프 ① | `panel.all()` | 트랙바 값 읽기 |
| STEP 3 루프 ② | `apply_camera_params()` / `apply_servo_params()` | **값이 바뀐 경우에만** 하드웨어 전송 |
| STEP 3 루프 ③ | `cap.read()` | 프레임 읽기 |
| STEP 3 루프 ④ | `apply_motion()` | 현재 motion 상태대로 모터 구동 |
| STEP 3 루프 ⑤ | `build_view()` + `status_bar()` | 화면 합성 → `imshow` |
| STEP 3 루프 ⑥ | `handle_key()` | `waitKeyEx` 로 키 처리 (방향키 코드 포함) |
| 종료 | `cleanup()` | 모터 정지, LED/부저 OFF, 서보 (90, 25) 복귀 |

### 모터 제어 알고리즘

```mermaid
flowchart LR
    K{"키 입력"} -->|W / ↑| F["FORWARD<br/>(+s, +s, +s, +s)"]
    K -->|S / ↓| B["BACKWARD<br/>(-s, -s, -s, -s)"]
    K -->|A / ←| L["LEFT 제자리<br/>(-t, -t, +t, +t)"]
    K -->|D / →| R["RIGHT 제자리<br/>(+t, +t, -t, -t)"]
    K -->|SPACE| X["STOP<br/>모터 0 + 부저 OFF"]
    style X fill:#f8d7da,color:#111
```
- `s` = Drive speed, `t` = Turn speed (트랙바 또는 `+`/`-` 키로 조절)
- 한 번 누르면 **SPACE 를 누를 때까지 그 동작을 유지**합니다.

### 화면 구성

```
┌──────────────────── Manual Drive ────────────────────┐
│ [트랙바: Drive speed / Turn speed / Pan / Tilt / ...] │
├───────────────────────────────────────────────────────┤
│ 0. Manual drive + hardware check          [ FORWARD ] │
│ ┌Servo──────┐                                          │
│ │Pan ●──  │ │        (3등분 그리드 + 중앙 십자)          │
│ └──────────┘                                           │
│                                    DRIVE KEYS (arrows OK)
│                                          [ W↑ ]        │
│                                    [ A← ][ S↓ ][ D→ ]  │
│                                    [  SPACE = STOP  ]  │
├───────────────────────────────────────────────────────┤
│ Speed 30 | Turn 25 | LED OFF | Beep OFF | FPS | Key    │
│ [W A S D] drive [SPACE] STOP [I/K/J/L] servo ...       │
└───────────────────────────────────────────────────────┘
```
- 동작 중인 키는 색으로 강조 (전진 초록 / 후진 주황 / 회전 노랑)
- 정지 상태면 **SPACE = STOP** 바가 빨간색

### 조작 키

| 키 | 동작 |
|----|------|
| **W / S / A / D** (방향키도 가능) | 전진 / 후진 / 좌회전 / 우회전 |
| **SPACE** | **모두 정지** (모터 + 부저) |
| I / K | 카메라 위 / 아래 (서보 2, 5°씩) |
| J / L | 카메라 왼쪽 / 오른쪽 (서보 1, 5°씩) |
| C | 카메라 정면 (95°, 0°) |
| + / - | 속도 ±5 |
| E / B | LED / 부저 토글 |
| G | 그리드 토글 |
| P | 스냅샷 `snapshots/manual_*.png` |
| ESC / Q | 종료 |

---

## 1번: 1_autoplot___test.py — 기본 자율주행 (교육용 대시보드)

### 구조도

```mermaid
flowchart TB
    subgraph CFG["설정"]
        C1["Config<br/>속도·임계값·ROI·서보 기본값"]
        C2["TRACKBARS<br/>(키, 이름, 기본값, 최대)"]
        C3["RobotState<br/>motor_enabled · paused · fps ..."]
    end
    subgraph PIPE["Vision Pipeline (process_one_frame)"]
        P1["① compute_roi()"] --> P2["② warp_to_birdseye()"]
        P2 --> P3["③ detect_road_lines()<br/>빨강(HSV) + 밝은 회색(cvtColor)"]
        P3 --> P4["④ analyze_zones()<br/>3등분 sum / ratio"]
        P4 --> P5["⑤ decide_direction()<br/>(direction, reason)"]
        P5 --> P6["⑥ drive()<br/>모터 + LED"]
        P5 --> P7["⑦ build_dashboard()"]
    end
    C2 --> PIPE
    C3 --> P6
    P7 --> WIN["'Raspbot Dashboard' 창"]
```

### 실행 단계

| 단계 | 함수 | 내용 |
|------|------|------|
| STEP 1 | `init_robot()` · `init_camera()` · `reset_hardware()` | 하드웨어 초기화, 시작 부저 |
| STEP 2 | `setup_windows()` | `Camera Settings` 창(트랙바 13개) + `Raspbot Dashboard` 창(원래 크기, 왼쪽/오른쪽 나란히 배치) |
| STEP 3 | `main()` 루프 → `process_one_frame()` | ①~⑦ 파이프라인 |
| | `handle_key()` | 키 처리 |
| | FPS | 10프레임마다 계산 |
| 종료 | `cleanup()` | 정리 |

### 화면 구성 (2×2 + 하단)

```
┌──────────────────────┬──────────────────────┐
│ 1. Camera + ROI      │ 2. Bird's-eye view   │
├──────────────────────┼──────────────────────┤
│ 3. Road-line mask    │ 4. Zone analysis     │
│   (구역 % 표시)        │   막대·방향·게이지·규칙 │
├──────────────────────┴──────────────────────┤
│ 5. Column histogram (구역별 색)              │
├─────────────────────────────────────────────┤
│ MOTOR ON | LED | Speed | FPS | Frame + 단축키 │
└─────────────────────────────────────────────┘
```
- **4번 패널**: L/C/R 비율 막대(초록<20%<노랑<50%<빨강), 결정 화살표, 좌우 균형 게이지(R−L vs DirTh), 적용된 규칙 1~4 강조

### 조작 키

| 키 | 동작 |
|----|------|
| ESC / q | 종료 |
| SPACE | 모터 ON/OFF |
| p | 주행 일시정지 (화면은 계속) |
| s | 대시보드 스냅샷 |
| l / b | LED / 부저 |
| d | 터미널 디버그 로그 |
| h | 도움말 오버레이 |

---

## 2번: 2_autoplot___rgb_filter.py — RGB 필터 (단계별 스크립트형)

### 특징
- 1번과 같은 판단 로직에 **RGB 가중 그레이**를 추가
- 코드가 위에서 아래로 **순차 실행**되는 스크립트형 (STEP 1~10 출력) → 흐름을 그대로 읽기 좋음
- 대시보드 3번 패널이 **RGB weighted gray**, 4번이 **마스크 + 판단 텍스트**

### 왜 RGB 필터가 필요한가 — 도로 표면의 상처와 빛 반사

실습 트랙의 **검정 도로 바닥은 완전한 검정이 아닙니다.** 오래 사용한 매트나 코팅 바닥에는 바퀴 자국, 긁힌 상처, 먼지, 광택 코팅이 있습니다.
이 상처들이 천장 조명이나 창문 빛을 **반사**하면, 카메라에는 작은 **밝은 점 · 밝은 줄**로 찍힙니다.
1번 파일은 "밝은 것 = 도로선"으로 판단하므로, 이 반사를 **흰색 도로선으로 잘못 감지**할 수 있습니다.

```mermaid
flowchart LR
    subgraph ROAD["실제 도로 바닥"]
        A1["검정 바닥<br/>(완전 검정 아님)"]
        A2["상처 · 긁힘 · 광택"]
    end
    subgraph LIGHT["조명"]
        L1["천장 형광등 / LED"]
        L2["창문 햇빛"]
    end
    L1 & L2 -->|"빛"| A2
    A2 -->|"반사"| CAM["🎥 카메라"]
    A1 --> CAM
    CAM --> G["그레이 변환"]
    G --> T{"밝기 > 기준값?"}
    T -->|"예"| W["흰색 = 도로선으로 판단 ❌<br/>(실제로는 반사)"]
    T -->|"아니오"| B["검정 = 도로 ✅"]
    style W fill:#f8d7da,color:#111
    style B fill:#d1e7dd,color:#111
```

**오검출이 주행에 미치는 영향**

```mermaid
flowchart TB
    R["한쪽 바닥에 반사 얼룩"] --> M["마스크에 흰 점 · 흰 줄 생김"]
    M --> H["그쪽 구역 히스토그램 합 증가"]
    H --> D{"|R − L| > Direction_Threshold ?"}
    D -->|"예"| WRONG["직선인데 반대쪽으로 회전 ❌"]
    D -->|"아니오"| C{"중앙 비율 < 20% ?"}
    C -->|"중앙에 반사"| DEAD["중앙이 막힌 것으로 판단<br/>→ 막다른 길 / 불필요한 회전 ❌"]
    C -->|"반사 없음"| OK["정상 직진 ✅"]
    style WRONG fill:#f8d7da,color:#111
    style DEAD fill:#f8d7da,color:#111
    style OK fill:#d1e7dd,color:#111
```

#### RGB 필터의 원리

카메라 픽셀은 R(빨강) · G(초록) · B(파랑) 세 값으로 되어 있습니다.
1번의 표준 그레이는 **사람 눈 기준 공식**(`0.299R + 0.587G + 0.114B`)이라 G·R 비중이 크고 B 는 거의 무시합니다.
2번은 이 비율을 **트랙바로 직접 정해서**, 도로선은 밝게 남기고 반사는 어둡게 만드는 비율을 찾습니다.

```mermaid
flowchart LR
    subgraph STD["1번: 표준 그레이"]
        S1["R × 0.299"] --> SUM1(("+"))
        S2["G × 0.587"] --> SUM1
        S3["B × 0.114"] --> SUM1
        SUM1 --> Y1["Y (고정 비율)"]
    end
    subgraph RGB["2번: RGB 가중 그레이"]
        R1["R × r_weight/100"] --> SUM2(("+"))
        R2["G × g_weight/100"] --> SUM2
        R3["B × b_weight/100"] --> SUM2
        SUM2 --> Y2["Y (트랙바로 조절)"]
    end
    TBAR["트랙바<br/>R / G / B weight"] --> R1 & R2 & R3
```

**왜 R 을 낮추고 B 를 높이는가**

| 구분 | 특징 | 색 성분 |
|------|------|---------|
| 회색/흰색 도로선 | 페인트 · 테이프라 **모든 채널이 고르게 밝음** | R ≈ G ≈ B (높음) |
| 상처의 반사 (따뜻한 실내 조명) | 조명 색을 그대로 반사 → **노랑 · 주황 기운** | R > G > B (B 가 낮음) |
| 검정 바닥 | 모든 채널이 낮음 | R ≈ G ≈ B (낮음) |

- 도로선은 B 도 밝으므로 **B 를 강조해도 여전히 밝게** 남습니다.
- 따뜻한 조명의 반사는 B 가 낮으므로 **B 를 강조하고 R 을 낮추면 상대적으로 어두워집니다.**
- 그 결과 **도로선과 반사의 밝기 차이(간격)가 벌어지고**, 기준값(Line Brightness Cut)으로 둘을 나누기 쉬워집니다.

#### 숫자 예시 (예시 값, Line Brightness Cut = 150 → 기준 120)

| 픽셀 | (R, G, B) | 1번 표준 그레이 | 2번 가중 그레이 (R20 · G30 · B70) |
|------|-----------|-----------------|-----------------------------------|
| 회색 도로선 | (200, 200, 200) | **200** → 선 ✅ | 40 + 60 + 140 = **240** → 선 ✅ |
| 상처 반사 | (150, 120, 70) | 44.9 + 70.4 + 8.0 ≈ **123** → 선 ❌ (오검출) | 30 + 36 + 49 = **115** → 도로 ✅ |
| 검정 바닥 | (40, 40, 40) | **40** → 도로 ✅ | 8 + 12 + 28 = **48** → 도로 ✅ |

```mermaid
flowchart LR
    subgraph BEFORE["1번 표준"]
        direction TB
        b1["도로선 200"]
        b2["반사 123"]
        b3["── 기준 120 ──"]
        b4["바닥 40"]
    end
    subgraph AFTER["2번 RGB (R20 G30 B70)"]
        direction TB
        a1["도로선 240"]
        a3["── 기준 120 ──"]
        a2["반사 115"]
        a4["바닥 48"]
    end
    BEFORE -->|"가중치 조정"| AFTER
    style b2 fill:#f8d7da,color:#111
    style a2 fill:#d1e7dd,color:#111
```

> 반사가 기준선 **위**에서 **아래**로 내려가고, 도로선은 오히려 더 밝아졌습니다. 이것이 RGB 필터의 목적입니다.

#### RGB 필터만으로 부족한 경우와 함께 쓰는 방법

RGB 필터는 **반사의 색이 도로선과 다를 때** 효과가 큽니다. 아주 강한 반사(거의 순백색)는 R·G·B 가 모두 높아서 색으로는 구분이 어렵습니다. 이때는 아래 방법을 함께 씁니다.

```mermaid
flowchart TB
    P["반사 오검출"] --> Q1{"반사 색이<br/>노랑/주황 기운?"}
    Q1 -->|"예"| F1["RGB: B weight ↑ (70~80)<br/>R weight ↓ (20~30)"]
    Q1 -->|"아니오 (순백색)"| Q2{"반사가<br/>작은 점 · 가는 줄?"}
    Q2 -->|"예"| F2["모폴로지 열기(OPEN)가 제거<br/>→ 이미 적용됨, 커널 3×3 → 5×5 실험"]
    Q2 -->|"아니오 (넓은 얼룩)"| Q3{"얼룩이 화면 위쪽(먼 곳)?"}
    Q3 -->|"예"| F3["Look Area Top ↑ (가까이만 보기)<br/>서보 Tilt 를 더 낮게"]
    Q3 -->|"아니오"| F4["Line Brightness Cut ↑ (기준값 올리기)<br/>Cam Brightness ↓<br/>조명 위치 · 각도 변경"]
    F1 & F2 & F3 & F4 --> CHK["대시보드 3번 패널(그레이)에서<br/>반사가 어두워졌는지 확인"]
```

| 방법 | 위치 | 효과 | 부작용 |
|------|------|------|--------|
| B weight ↑, R weight ↓ | RGB Filter 트랙바 | 따뜻한 반사 억제 | 빨간 커브선이 그레이에서 어두워짐 (단, 빨강은 HSV 마스크가 따로 잡으므로 영향 적음) |
| 가중치 합 ↓ (100 미만) | RGB Filter 트랙바 | 전체를 어둡게 → 약한 반사 제거 | 흐린 회색 선도 함께 사라질 수 있음 |
| Line Brightness Cut ↑ | Line detection | 기준값 상승 | 흐린 선 놓침 |
| Cam Brightness ↓ / Gain ↓ | Camera image | 반사가 포화(255)되는 것을 막음 | 전체 영상이 어두워짐 |
| Tilt 낮게 · ROI 가깝게 | 서보 / ROI | 반사각이 큰 먼 바닥 제외 | 앞을 덜 봄 → 속도 ↓ 필요 |
| 모폴로지 열기 | 코드 (`MORPH_OPEN`) | 작은 점 제거 | 커널을 키우면 가는 선도 사라짐 |

> **빨간 커브선은 RGB 필터의 영향을 거의 받지 않습니다.** 빨강은 HSV 색상 범위(`H 0~10, 170~180`)로 **따로** 검출해 OR 로 합치기 때문입니다. RGB 가중치는 "회색/흰색 선"을 찾는 그레이 경로에만 적용됩니다.

```mermaid
flowchart LR
    C["Bird's-eye 컬러"] --> HSV["HSV 빨강 검출<br/>(RGB 필터 영향 없음)"]
    C --> WG["RGB 가중 그레이<br/>(여기에만 R/G/B weight 적용)"]
    WG --> TH["밝기 기준값"]
    HSV --> OR(("OR"))
    TH --> OR
    OR --> MORPH["닫기 → 열기"]
    MORPH --> MASK["최종 마스크"]
    style WG fill:#fff3cd,color:#111
```

#### 현장 튜닝 순서 (2번 파일)

```mermaid
flowchart TB
    S0["1. 모터 OFF (SPACE) 상태로 시작"] --> S1["2. 반사가 잘 생기는 위치에 차를 놓음"]
    S1 --> S2["3. 대시보드 3번 패널(RGB weighted gray) 관찰"]
    S2 --> S3{"반사가 도로선만큼 밝은가?"}
    S3 -->|"예"| S4["4. B weight 를 10씩 ↑, R weight 를 10씩 ↓"]
    S4 --> S2
    S3 -->|"아니오"| S5["5. 4번 패널(마스크)에서 흰 점이 사라졌는지 확인"]
    S5 --> S6{"도로선은 여전히 흰색?"}
    S6 -->|"아니오 (선도 사라짐)"| S7["Line Brightness Cut ↓ 또는 G weight ↑"]
    S7 --> S5
    S6 -->|"예"| S8["6. 값 기록 → Config / DEFAULT_*_WEIGHT 에 반영"]
    S8 --> S9["7. SPACE 로 모터 ON, 저속 주행 확인"]
```

### 구조도 (실행 순서)

```mermaid
flowchart TB
    S1["STEP 1 라이브러리 import"] --> S2["STEP 2 DEFAULT_* 설정값"]
    S2 --> S3["STEP 3 Raspbot · 카메라 · 초기 상태"]
    S3 --> S4["STEP 4 Camera Settings 창(트랙바 16개) + 대시보드 창"]
    S4 --> S5["STEP 5 영상 처리 함수 정의<br/>weighted_gray · detect_road_lines · process_frame · build_dashboard"]
    S5 --> S6["STEP 6 차량 제어 함수<br/>car_run / car_left / car_right / control_car"]
    S6 --> S7["STEP 7 서보 rotate_servo"]
    S7 --> S8["STEP 8 analyze_histogram · decide_direction"]
    S8 --> S9["STEP 9 메인 루프"]
    S9 --> S10["STEP 10 cleanup_and_exit"]
```

### 메인 루프 단계

```mermaid
sequenceDiagram
    participant L as 메인 루프
    participant P as process_frame
    participant D as decide_direction
    participant C as control_car
    L->>L: read_trackbar_values()
    L->>L: 카메라/서보 설정 (변경 시에만)
    L->>P: frame + detect_value + ROI + RGB 가중치
    P->>P: ROI → 원근 변환 → weighted_gray → 마스크
    P-->>L: binary_frame, views(frame/transformed/gray)
    L->>D: histogram = sum(binary, axis=0)
    D-->>L: direction, L/C/R sum
    L->>C: paused 아니면 모터 + LED
    L->>L: build_dashboard → imshow
    L->>L: handle_keyboard_input (p/h/s/ESC/SPACE/l/b)
```

### 화면 구성

| 위치 | 패널 |
|------|------|
| 좌상 | 1. Camera + ROI |
| 우상 | 2. Bird's-eye view |
| 좌하 | 3. RGB weighted gray |
| 우하 | 4. Line mask + decision (DIR, L/C/R 합, 비율, RGB 값) |
| 하단 | Column histogram + 상태바 (방향 화살표, MOTOR/PAUSED, FPS, RGB) |

### 조작 키
ESC 종료 · SPACE 모터 ON/OFF · P 일시정지 · S 스냅샷 · L LED · B 부저 · H 도움말

---

## 3번: 3_autoplot_ rgb_filter_setting.py — RGB 필터 + 함수화 최종본

### 특징
- 1번의 **함수화 구조**(`Config` / `RobotState` / `main()`) + 2번의 **RGB 필터**
- `weighted_gray()` 를 **float 계산 후 0~255 clip** → 가중치 합이 100%를 넘어도 값이 넘치지 않음
- **RGB 프리셋 키** `1`(밝은 환경) / `2`(어두운 환경)
- 화면: Bird's-eye 패널을 빼고 **RGB 그레이를 2번 패널**로 배치 (2×2)

### 구조도

```mermaid
flowchart TB
    subgraph CFG["Config"]
        RGB["R/G/B_WEIGHT · RGB_PRESETS"]
        TH["DIRECTION/UP_THRESHOLD · CENTER_CLEAR_RATIO"]
        ETC["ROI · 서보 · 속도 · DARK_CUT"]
    end
    subgraph PIPE["process_one_frame()"]
        A["① compute_roi"] --> B["② warp_to_birdseye"]
        B --> G["③ weighted_gray (float, clip)"]
        G --> M["④ detect_road_lines(color, gray)"]
        B --> M
        M --> Z["⑤ analyze_zones"]
        Z --> D["⑥ decide_direction → drive"]
        D --> V["⑦ build_dashboard"]
    end
    KEY["handle_key<br/>1/2 프리셋 → SETTINGS_PANEL.set()"] --> RGB
    CFG --> PIPE
```

### 실행 단계

| 단계 | 함수 | 내용 |
|------|------|------|
| STEP 1 | `init_robot` · `init_camera` · `reset_hardware` | 채도 50 포함 카메라 초기화 |
| STEP 2 | `setup_windows()` | `Camera Settings` 창 트랙바 16개 (RGB 3개 포함) + 대시보드 창 |
| STEP 3 | `process_one_frame()` | ①~⑦ |
| | `handle_key()` | 프리셋 포함 키 처리 |
| 종료 | `cleanup()` | 정리 |

### 화면 구성

```
┌──────────────────────┬──────────────────────┐
│ 1. Camera + ROI      │ 2. RGB weighted gray │
│                      │  (주황 = 선 후보 영역)  │
├──────────────────────┼──────────────────────┤
│ 3. Road-line mask    │ 4. Zone analysis     │
├──────────────────────┴──────────────────────┤
│ 5. Column histogram                         │
├─────────────────────────────────────────────┤
│ MOTOR | LED | Speed | RGB r/g/b | FPS        │
└─────────────────────────────────────────────┘
```

### 조작 키

| 키 | 동작 |
|----|------|
| ESC / q | 종료 |
| SPACE | 모터 ON/OFF |
| p / s / h / d | 일시정지 / 스냅샷 / 도움말 / 디버그 로그 |
| l / b | LED / 부저 |
| **1** | RGB 프리셋 Bright (30 / 40 / 70) |
| **2** | RGB 프리셋 Dark (60 / 40 / 30) |

---

## 🧮 공통 알고리즘 상세

1·2·3번 자율주행 파일은 아래 알고리즘을 공유합니다.

### ① ROI 계산

트랙바 값(0~1000, 화면 높이의 1/1000 단위)을 픽셀로 바꿉니다.

```
top_y    = roi_top    × H / 1000     (기본 695 → 240px 기준 166px)
bottom_y = roi_bottom × H / 1000     (기본 812 → 194px)
top_y ≥ bottom_y 이면 top_y = bottom_y − 50
좌우 여백 margin = 10px
```

### ② 원근 변환 (Bird's-eye)

```mermaid
flowchart LR
    A["ROI 사각형<br/>[좌하, 우하, 우상, 좌상]"] -->|"getPerspectiveTransform<br/>warpPerspective"| B["320×240 평면 이미지"]
```

### ③ 그레이 변환

| 파일 | 방식 | 공식 |
|------|------|------|
| 1번 | 표준 | `Y = 0.299R + 0.587G + 0.114B` (`cvtColor`) |
| 2번 | RGB 가중 | `Y = R·r + G·g + B·b` (`addWeighted`, uint8) |
| 3번 | RGB 가중 | `Y = clip(R·r + G·g + B·b, 0, 255)` (float32) |

> 가중치는 0~100 → 0~1 로 나눠 사용. **합이 100%를 넘으면 전체가 밝아집니다** (기본 30+40+60 = 130%).

### ④ 도로선 마스크

```mermaid
flowchart TB
    C["컬러(Bird's-eye)"] --> H["HSV"]
    H --> R1["빨강1 H 0~10, S≥70, V≥50"]
    H --> R2["빨강2 H 170~180"]
    R1 & R2 --> RED["mask_red"]
    G["그레이"] --> T["threshold<br/>cut = max(detect_value − 30, 80)"]
    T --> GRAY["mask_gray"]
    RED & GRAY --> OR["OR 결합"]
    OR --> MO["MORPH_CLOSE → MORPH_OPEN (3×3)"]
    MO --> OUT["마스크 (선=255, 도로=0)"]
```

### ⑤ 3등분 히스토그램

```
histogram = np.sum(mask, axis=0)          # 열별 합
LEFT   = sum(histogram[0      : W/3 ])
CENTER = sum(histogram[W/3    : 2W/3])
RIGHT  = sum(histogram[2W/3   : W   ])
ratio  = sum / (구역폭 × 높이 × 255)     # 0.0 ~ 1.0, 낮을수록 주행 가능
```

### ⑥ 방향 결정 (우선순위)

```mermaid
flowchart TD
    A["L, C, R 계산"] --> B{"1) |R − L| > Direction_Threshold ?"}
    B -->|예| C{"R > L ?"}
    C -->|예| D["◀ LEFT<br/>오른쪽에 선이 많음"]
    C -->|아니오| E["▶ RIGHT<br/>왼쪽에 선이 많음"]
    B -->|아니오| F{"2) center_ratio < 20% ?"}
    F -->|예| G["▲ 직진"]
    F -->|아니오| H{"3) (L + R)/2 < Up_Threshold ?"}
    H -->|예| I["🎲 막다른 길<br/>부저 3회 + 랜덤 회전"]
    H -->|아니오| J["▲ 직진 (기본)"]
    style D fill:#FFD700,color:#111
    style E fill:#FFD700,color:#111
    style G fill:#90EE90,color:#111
    style J fill:#90EE90,color:#111
    style I fill:#FF6B6B,color:#111
```

### ⑦ 차량 제어

| 방향 | M0, M1 (왼쪽) | M2, M3 (오른쪽) | LED |
|------|---------------|-----------------|-----|
| UP | +up | +up | 1 (초록) |
| LEFT | −down | +up | 3 (노랑) |
| RIGHT | +up | −down | 3 (노랑) |

- `motor_enabled = False`(SPACE) 또는 `paused`(p) 면 모터 0
- 카메라·서보 명령은 **값이 바뀔 때만** 전송 → 프레임 지연과 I2C 부하 감소

---

## 🔬 자율주행 알고리즘 심화

이 장은 "왜 이렇게 설정하는가"를 숫자로 설명합니다. 기준은 기본값입니다.
(ROI 695/812, 처리 영상 320×240, Direction_Threshold 35,000, Up_Threshold 220,000)

### A. 왜 320×240 해상도로 처리하는가

| 항목 | 320×240 | 640×480 | 비고 |
|------|---------|---------|------|
| 픽셀 수 | 76,800 | 307,200 | **4배 차이** |
| HSV 변환 · 모폴로지 · 히스토그램 연산량 | 1 | 약 4 | 픽셀 수에 비례 |
| Raspberry Pi 실측 FPS (대시보드 포함) | 약 15 | 한 자릿수로 떨어짐 | 화면 합성 비용 포함 |
| 1프레임 동안 차가 움직이는 거리 | 짧음 | 김 | 판단이 늦을수록 커브를 지나침 |

1. **반응 속도가 정확도보다 중요합니다.** 도로선이 보이는지만 판단하면 되므로 고해상도의 세밀함이 필요 없습니다. 대신 프레임이 빨리 돌아야 차가 커브를 지나치기 전에 회전을 시작합니다.
2. **임계값의 "단위"가 해상도에 묶여 있습니다.** 히스토그램 합은 `폭 × 높이 × 255` 에 비례하므로, 처리 해상도를 바꾸면 Direction_Threshold · Up_Threshold 를 모두 다시 맞춰야 합니다.
3. **처리 해상도는 원근 변환 출력 크기로 고정됩니다.** 코드는 `warp_to_birdseye(..., Config.CAM_WIDTH, Config.CAM_HEIGHT)` 로 항상 **320×240** 결과를 만듭니다. 카메라가 실제로 640×480을 보내더라도 판단에 쓰는 마스크는 320×240입니다.
   > 대시보드의 `ROI y: 333 ~ 389` 처럼 값이 240보다 크면 카메라가 640×480으로 동작 중인 것입니다. 시작 로그 `[OK] Camera initialized (W x H)` 로 확인하세요. 판단 결과에는 영향이 없지만 원본 처리량이 늘어 FPS가 떨어집니다.

### B. ROI(관심 영역)는 왜 화면 아래쪽 띠인가

```mermaid
flowchart TB
    subgraph FRAME["카메라 원본 (세로 240 기준)"]
        direction TB
        T["0 ~ 166px : 먼 곳 · 벽 · 조명 · 반사<br/>→ 노이즈가 많아 제외"]
        R["166 ~ 194px : ROI (기본 695~812 / 1000)<br/>→ 차 바로 앞 도로"]
        B["194 ~ 240px : 차체 · 범퍼가 보일 수 있음<br/>→ 제외"]
    end
    R -->|"원근 변환으로 320×240 으로 펼침"| W["판단용 마스크"]
    style R fill:#90EE90,color:#111
```

| 이유 | 설명 |
|------|------|
| **가까운 도로만 본다** | 먼 곳은 원근 때문에 선이 좁고 흐려지며, 벽 · 조명 · 바닥 반사가 섞입니다. |
| **지금 행동할 정보만 필요** | 이 알고리즘은 "지금 이 순간 좌/직/우"만 결정하므로, 바로 앞 30cm 정도의 도로 상태가 가장 중요합니다. |
| **연산량 감소** | 띠 영역만 펼쳐서 판단하므로 배경이 결과에 섞이지 않습니다. |
| **차체 제외** | 너무 아래(Bottom 값이 크면)에는 차 앞부분이 찍혀 항상 같은 흰 영역이 생깁니다. |

**ROI를 펼칠 때 생기는 효과 (중요)**

- 기본 ROI 높이는 약 **28px** 인데, 원근 변환은 이를 **240px** 로 늘립니다 → 세로로 약 **8.6배** 늘어남.
- 그래서 마스크에서 **세로로 지나가는 차선은 위아래로 꽉 찬 기둥**이 되고, ROI 안에 **가로로 지나가는 선(정지선 · 커브 시작)은 두꺼운 띠**가 됩니다.
- 히스토그램 값의 크기는 ROI 높이가 아니라 **출력 높이 240** 에 비례합니다. ROI를 바꿔도 임계값 단위는 그대로지만, **같은 선이 차지하는 비율**이 달라지므로 판단 결과는 달라집니다.

| 조정 | 효과 | 주의 |
|------|------|------|
| Look Area Top ↓ (띠를 위로 넓힘) | 더 멀리 봄 → 커브를 일찍 감지 | 반사 · 배경이 섞이기 쉬움 |
| Look Area Top ↑ | 가까이만 봄 → 안정적 | 커브 감지가 늦음 |
| Look Area Bottom ↑ | 바로 앞까지 포함 | 차체가 찍히면 항상 흰 영역 발생 |
| 띠를 너무 얇게 | 한두 줄 노이즈가 8~20배로 확대됨 | 판단이 흔들림 |

### C. 서보 모터(카메라)를 낮게 봐야 하는 이유

서보 2번(Tilt)은 **0° 가 가장 아래**입니다 (0번 파일에서 `I` 키 = 위로 +5°). 기본값은 **0°** 입니다.

```mermaid
flowchart LR
    subgraph LOW["Tilt 낮게 (0~10°)"]
        L1["화면 대부분이 바닥 도로"]
        L2["선이 크고 굵게 보임"]
        L3["천장 조명 · 벽 반사 없음"]
        L4["ROI 띠가 항상 도로 위"]
    end
    subgraph HIGH["Tilt 높게 (30° 이상)"]
        H1["화면에 벽 · 사람 · 조명"]
        H2["도로선이 화면 아래 일부"]
        H3["밝은 배경이 '선'으로 오검출"]
        H4["ROI 를 다시 맞춰야 함"]
    end
```

1. **ROI가 도로를 벗어나지 않게** — ROI는 화면 비율(1/1000)로 지정하므로, 카메라를 들면 같은 ROI가 벽이나 먼 바닥을 보게 됩니다.
2. **밝은 배경 = 도로선으로 오인** — 이 알고리즘은 "밝은 것 = 선"으로 판단합니다. 벽 · 하늘 · 조명이 들어오면 그대로 선으로 계산됩니다.
3. **원근 왜곡 감소** — 아래를 볼수록 바닥이 정면에 가깝게 찍혀 좌우 차선 두께가 비슷해지고, 3등분 비교가 공정해집니다.
4. **반사 감소** — 바닥을 비스듬히(멀리) 볼수록 조명 반사가 강해집니다. 아래를 보면 반사각이 커져 반사가 줄어듭니다.
5. **트레이드오프** — 너무 아래를 보면 앞을 덜 보므로 **속도를 낮춰야** 합니다 (Speed Fast 15 정도).

**Pan(서보 1번)이 90°가 아니라 95°인 이유:** 서보 혼과 카메라 브래킷의 조립 오차 때문에 "정면"이 90°에서 조금 어긋납니다. 차마다 다르므로 0번 파일에서 직선 도로 중앙에 차를 놓고 그리드(G)의 중앙선이 도로 중앙에 오도록 맞춘 값을 사용합니다.

### D. 히스토그램 숫자 감각 익히기

320×240 마스크 기준:

| 기준 | 값 | 의미 |
|------|----|------|
| 한 열(세로 1px)이 모두 선일 때 | 240 × 255 = **61,200** | 히스토그램 1칸의 최댓값 |
| 한 구역(폭 약 106px) 전체가 선일 때 | 106 × 61,200 ≈ **6,487,000** | ratio 100% |
| 구역 비율 1% | ≈ **65,000** | |
| **Direction_Threshold 35,000** | ≈ 0.57 열 ≈ **구역의 0.5%** | 좌우 차이가 이보다 크면 회전 |
| **Up_Threshold 220,000** | ≈ 3.6 열 ≈ **구역의 3.4%** | 좌우 평균이 이보다 작으면 막다른 길 |

> **예시 (실제 대시보드 화면):** L 44%, C 67%, R 55% → R − L ≈ 11% ≈ **714,000**.
> 35,000 보다 20배 크므로 규칙 1이 항상 걸려 **계속 LEFT** 만 나옵니다.
> 이 경우 알고리즘이 틀린 것이 아니라, **그 차량 · 조명 · 트랙에 맞게 임계값을 다시 잡아야** 하는 상태입니다.

### E. 좌우 차이(R − L)를 하드웨어마다 다르게 설정해야 하는 이유

같은 코드 · 같은 트랙이어도 차량마다 **"똑바로 서 있을 때의 R − L"** 이 0이 아닙니다.

```mermaid
flowchart TB
    subgraph CAUSE["R − L 이 0 이 아닌 원인"]
        C1["📷 카메라 장착 오차<br/>Pan 각도 · 기울어짐"]
        C2["🔍 렌즈 특성<br/>가장자리 어두움(비네팅) · 왜곡"]
        C3["💡 조명 방향<br/>한쪽 창문 · 천장등 반사"]
        C4["🛞 모터 편차<br/>좌우 모터 속도 차 → 차가 한쪽으로 흐름"]
        C5["🔋 배터리 전압<br/>전압이 낮으면 저속에서 한쪽 바퀴가 덜 돎"]
    end
    CAUSE --> OFF["정지 상태에서도 R − L = 오프셋"]
    OFF --> BAD["DirTh 가 오프셋보다 작으면<br/>항상 한쪽으로만 회전"]
```

| 원인 | 히스토그램에 나타나는 모습 | 대응 |
|------|---------------------------|------|
| 카메라 Pan 오차 | 직선에서 한쪽 차선이 더 넓게 보임 | Pan 각도 보정 (예: 95°) |
| 카메라 기울어짐(Roll) | 위쪽/아래쪽에서 차선 위치가 달라 한쪽 합이 큼 | 브래킷 재조립, 또는 ROI 를 얇게 |
| 렌즈 비네팅 | 가장자리가 어두워 바깥 차선이 덜 검출 | Line Brightness Cut ↓, Brightness ↑ |
| 한쪽 조명 · 반사 | 한쪽만 밝은 얼룩이 선으로 검출 | RGB 가중치 (B↑, R↓), 조명 위치 변경 |
| 모터 좌우 편차 | 직진 명령에도 차가 한쪽으로 흘러 계속 보정 회전 | 0번에서 직진 테스트 후 속도 보정 |

**차량별 보정 절차 (권장)**

1. **0번 파일**로 직선 트랙 중앙에 차를 두고 Pan/Tilt 를 맞춥니다 (그리드 중앙선 = 도로 중앙).
2. **1번 파일**을 실행하고 `SPACE` 로 **모터를 끈 상태**에서 4번 패널의 `R-L = ...` 값을 봅니다. 이것이 그 차의 **오프셋**입니다.
3. Direction_Threshold 를 **|오프셋| × 1.5 ~ 2** 정도로 설정합니다. (예: 오프셋 200,000 → 300,000 ~ 400,000)
4. 차를 트랙 왼쪽/오른쪽 가장자리 쪽으로 옮겨 보며, 그때는 반대쪽으로 회전 판단(규칙 1)이 나오는지 확인합니다.
5. 0번 파일에서 **W** 로 직진시켜 차가 한쪽으로 흐르면, 모터 편차가 원인입니다 (속도를 약간 올리면 편차 비율이 줄어듭니다).

### F. 한 프레임 처리 과정 상세

```mermaid
sequenceDiagram
    participant T as 트랙바
    participant C as 카메라
    participant V as 영상 처리
    participant D as 판단
    participant M as 모터/LED
    participant S as 화면
    T->>V: params 읽기 (값이 바뀐 카메라/서보 설정만 전송)
    C->>V: frame (원본)
    V->>V: ① ROI 좌표 계산
    V->>V: ② 원근 변환 → 320×240
    V->>V: ③ 그레이 (1번 표준 / 2·3번 RGB 가중)
    V->>V: ④ 마스크 = 빨강(HSV) OR 밝은 회색 → 열기/닫기
    V->>D: ⑤ 열별 합 → L / C / R
    D->>D: ⑥ 규칙 1 → 2 → 3 → 4 순서로 첫 번째로 맞는 규칙 적용
    D->>M: 방향 → 모터 4개 + LED
    D->>S: ⑦ 대시보드 (패널 · 히스토그램 · 상태바)
    S->>T: 키 입력 처리 후 다음 프레임
```

**판단 규칙 자세히**

| 순서 | 조건 | 결과 | 의도 |
|------|------|------|------|
| 1 | \|R − L\| > DirTh | 선이 **적은** 쪽으로 회전 | 커브에서는 바깥쪽 선이 화면 한쪽을 많이 차지 → 반대쪽(길이 열린 쪽)으로 회전 |
| 2 | C 비율 < 20% | 직진 | 좌우가 비슷하고 앞이 비어 있으면 그대로 진행 |
| 3 | (L + R) / 2 < UpTh | 부저 3회 + 랜덤 회전 | 앞(C)은 막혔는데 양옆에 선이 거의 없음 = 선이 정면을 가로막는 상황 |
| 4 | 그 외 | 직진 | 판단이 애매하면 일단 진행 |

**주행 동작 특성**

- **제자리 회전(피벗):** 회전 시 한쪽은 `−down_speed`(8), 다른 쪽은 `+up_speed`(15)로 돌기 때문에, 완전한 제자리 회전이 아니라 **조금 앞으로 나가며 도는 회전**이 됩니다.
- **기억이 없는 판단:** 매 프레임 독립적으로 판단하므로, 임계값 근처에서는 LEFT ↔ UP 이 빠르게 번갈아 나올 수 있습니다 (지그재그).
- **막다른 길 부저는 0.75초 동안 멈춤:** `beep(times=3)` 는 0.25초 × 3번 동안 루프를 멈추고, 그동안 **모터는 직전 명령을 유지**합니다. 속도를 높였다면 이 구간에서 트랙을 벗어날 수 있습니다.
- **FPS 와 속도의 관계:** 15 FPS 면 판단 간격은 약 67ms 입니다. 속도를 2배로 올리면 판단 사이에 2배 더 움직이므로 Look Area Top 을 낮춰(더 멀리 보기) 미리 반응하게 해야 합니다.

### G. 알고리즘 개선 실습 아이디어

| 주제 | 방법 | 기대 효과 |
|------|------|----------|
| 판단 흔들림 줄이기 | 최근 N 프레임 방향의 다수결 또는 R − L 이동평균 | 지그재그 감소 |
| 비례 조향 | 회전/직진 둘 중 하나 대신 `좌속도 = base − k·(R−L)`, `우속도 = base + k·(R−L)` | 부드러운 커브 주행 (P 제어) |
| 오프셋 자동 보정 | 시작 시 정지 상태로 1초간 R − L 평균을 저장해 이후 값에서 빼기 | 차량별 보정 자동화 |
| 막다른 길 처리 | 랜덤 대신 서보를 좌우로 돌려 더 비어 있는 쪽 선택 | 탈출 성공률 향상 |
| 부저 비차단화 | `time.sleep` 대신 프레임 카운터로 부저 ON/OFF | 0.75초 멈춤 제거 |

---

## 📐 도식으로 보는 자율주행

### 전체 개념 지도

```mermaid
mindmap
  root((Raspbot v2 자율주행))
    하드웨어
      카메라 USB
      서보 Pan Tilt
      모터 4개
      LED 부저
    영상 처리
      ROI
      원근 변환
      그레이 변환
        표준 1번
        RGB 가중 2번 3번
      도로선 마스크
        빨강 HSV
        밝은 회색
        모폴로지
    판단
      3등분 히스토그램
      좌우 차이
      중앙 클리어
      막다른 길
    제어
      직진
      제자리 회전
      LED 색
    UI
      대시보드
      Camera Settings
      단축키
```

### 학습 여정

```mermaid
journey
    title 실습 순서와 난이도
    section 준비
      camera_test 로 카메라 확인: 5: 학생
      0번 수동 주행 · 서보 · 화질: 4: 학생
    section 기본 자율주행
      1번 ROI 맞추기: 3: 학생
      1번 임계값 맞추기: 2: 학생
    section 빛 반사 대응
      2번 RGB 가중치 조정: 3: 학생
      3번 프리셋 · 최종 주행: 4: 학생
    section 심화
      비례 조향 · 이동평균 구현: 2: 학생
```

### 0번 파일 동작 상태도

```mermaid
stateDiagram-v2
    [*] --> STOP
    STOP --> FORWARD: W / ↑
    STOP --> BACKWARD: S / ↓
    STOP --> LEFT: A / ←
    STOP --> RIGHT: D / →
    FORWARD --> LEFT: A
    FORWARD --> RIGHT: D
    FORWARD --> BACKWARD: S
    LEFT --> FORWARD: W
    RIGHT --> FORWARD: W
    BACKWARD --> FORWARD: W
    FORWARD --> STOP: SPACE
    BACKWARD --> STOP: SPACE
    LEFT --> STOP: SPACE
    RIGHT --> STOP: SPACE
    STOP --> [*]: ESC / Q
    note right of STOP
        모터 0 + 부저 OFF
        SPACE 바가 빨간색
    end note
```

### 1~3번 실행 상태도 (모터 · 일시정지)

```mermaid
stateDiagram-v2
    [*] --> Driving
    state Driving {
        [*] --> Decide
        Decide --> Straight: 규칙 2 · 4
        Decide --> Turn: 규칙 1
        Decide --> DeadEnd: 규칙 3
        DeadEnd --> Turn: 부저 3회 후 랜덤
        Straight --> Decide: 다음 프레임
        Turn --> Decide: 다음 프레임
    }
    Driving --> Paused: p
    Paused --> Driving: p
    Driving --> MotorOff: SPACE
    MotorOff --> Driving: SPACE
    note right of MotorOff
        화면 · 판단은 계속
        모터 출력만 0
    end note
    Driving --> [*]: ESC / q
    Paused --> [*]: ESC / q
    MotorOff --> [*]: ESC / q
```

### 3번 파일 코드 구조 (클래스 · 함수 관계)

```mermaid
classDiagram
    class Config {
        +CAM_WIDTH 320
        +CAM_HEIGHT 240
        +SPEED_UP / SPEED_DOWN
        +R_WEIGHT / G_WEIGHT / B_WEIGHT
        +RGB_PRESETS
        +DIRECTION_THRESHOLD
        +UP_THRESHOLD
        +ROI_TOP / ROI_BOTTOM
    }
    class RobotState {
        +motor_enabled
        +paused
        +show_help
        +fps
        +last_camera_params
        +last_servo
    }
    class SettingsPanel {
        +get(key)
        +set(key, value)
        +all()
        +compose(image)
    }
    class VisionPipeline {
        compute_roi()
        warp_to_birdseye()
        weighted_gray()
        detect_road_lines()
        analyze_zones()
    }
    class Decision {
        decide_direction()
    }
    class Control {
        drive()
        stop_car()
        beep()
    }
    class Dashboard {
        build_dashboard()
        panel_camera()
        panel_gray()
        panel_mask()
        panel_analysis()
        histogram_strip()
        status_bar()
    }
    Config <.. VisionPipeline : 기본값
    SettingsPanel --> VisionPipeline : params
    VisionPipeline --> Decision : zones
    Decision --> Control : direction
    RobotState --> Control : motor_enabled / paused
    VisionPipeline --> Dashboard : 중간 이미지
    Decision --> Dashboard : direction · reason
```

### 주행 상황별 판단 시나리오

#### ① 직선 도로 (정상)

```mermaid
flowchart LR
    subgraph MASK["마스크"]
        direction LR
        L["LEFT<br/>왼쪽 차선 일부"]
        C["CENTER<br/>검정 도로"]
        R["RIGHT<br/>오른쪽 차선 일부"]
    end
    MASK --> V["L ≈ R · C 낮음"]
    V --> R1{"|R−L| > DirTh?"} -->|아니오| R2{"C < 20%?"} -->|예| UP["▲ 직진"]
    style UP fill:#90EE90,color:#111
```

#### ② 왼쪽으로 휘는 커브

```mermaid
flowchart LR
    subgraph MASK["마스크"]
        direction LR
        L["LEFT<br/>검정 (길이 열림)"]
        C["CENTER<br/>빨간 커브선 일부"]
        R["RIGHT<br/>바깥쪽 선이 많이 보임"]
    end
    MASK --> V["R ≫ L"]
    V --> R1{"|R−L| > DirTh?"} -->|"예, R > L"| LEFT["◀ LEFT 회전"]
    style LEFT fill:#FFD700,color:#111
```

#### ③ 오른쪽으로 휘는 커브

```mermaid
flowchart LR
    subgraph MASK["마스크"]
        direction LR
        L["LEFT<br/>바깥쪽 선이 많이 보임"]
        C["CENTER<br/>커브선 일부"]
        R["RIGHT<br/>검정 (길이 열림)"]
    end
    MASK --> V["L ≫ R"]
    V --> R1{"|R−L| > DirTh?"} -->|"예, L > R"| RIGHT["▶ RIGHT 회전"]
    style RIGHT fill:#FFD700,color:#111
```

#### ④ 정면을 가로막는 선 (막다른 길)

```mermaid
flowchart LR
    subgraph MASK["마스크"]
        direction LR
        L["LEFT<br/>선 거의 없음"]
        C["CENTER<br/>가로선이 꽉 참"]
        R["RIGHT<br/>선 거의 없음"]
    end
    MASK --> V["L ≈ R ≈ 작음 · C 높음"]
    V --> R1{"|R−L| > DirTh?"} -->|아니오| R2{"C < 20%?"} -->|아니오| R3{"(L+R)/2 < UpTh?"} -->|예| DE["🎲 부저 3회 + 랜덤 회전"]
    style DE fill:#FF6B6B,color:#111
```

#### ⑤ 바닥 반사 (RGB 필터 전 / 후)

```mermaid
flowchart TB
    subgraph B["RGB 필터 전 (1번)"]
        B1["오른쪽 바닥 반사 → 흰 점"] --> B2["R 증가"] --> B3["직선인데 LEFT ❌"]
    end
    subgraph A["RGB 필터 후 (2·3번)"]
        A1["반사가 기준값 아래로"] --> A2["L ≈ R 유지"] --> A3["직진 ✅"]
    end
    B -->|"B weight ↑ · R weight ↓"| A
    style B3 fill:#f8d7da,color:#111
    style A3 fill:#d1e7dd,color:#111
```

### 처리 데이터 크기 변화

```mermaid
flowchart LR
    F["원본 프레임<br/>320×240×3 (또는 640×480×3)<br/>uint8 BGR"] --> W["Bird's-eye<br/>320×240×3"]
    W --> G["그레이<br/>320×240×1"]
    W --> H["HSV<br/>320×240×3"]
    G & H --> M["마스크<br/>320×240 (0 / 255)"]
    M --> HI["열 히스토그램<br/>320개 값"]
    HI --> Z["구역 합<br/>L · C · R 3개 값"]
    Z --> D["방향<br/>1개 (UP/LEFT/RIGHT)"]
```

> 수만 개의 픽셀이 최종적으로 **단 하나의 방향**으로 줄어드는 과정입니다. 각 단계에서 정보를 어떻게 줄이는지가 알고리즘의 핵심입니다.

### 차량 보정(캘리브레이션) 흐름

```mermaid
flowchart TB
    A["0번: 직선 트랙 중앙에 차 배치"] --> B["Pan 조절 → 그리드 중앙선 = 도로 중앙"]
    B --> C["Tilt 를 가장 낮게 (0~10°)"]
    C --> D["W 로 직진 → 한쪽으로 흐르는지 확인"]
    D --> E{"흐름?"}
    E -->|"예"| E1["모터 편차 기록<br/>속도 조금 ↑ 해서 재확인"]
    E -->|"아니오"| F
    E1 --> F["1번: SPACE 로 모터 OFF"]
    F --> G["4번 패널 R-L 값 = 오프셋 확인"]
    G --> H["Direction_Threshold = |오프셋| × 1.5~2"]
    H --> I["ROI 를 도로 바로 앞 띠로 맞춤"]
    I --> J{"반사 오검출?"}
    J -->|"예"| K["2·3번: RGB 가중치 조정"]
    J -->|"아니오"| L["모터 ON · 저속 주행"]
    K --> L
    L --> M{"커브를 놓침?"}
    M -->|"예"| N["DirTh ↓ · Look Area Top ↓ · 속도 ↓"]
    M -->|"아니오"| O["✅ 보정 완료 → Config 에 값 저장"]
    N --> L
```

### 문제 해결 결정 트리

```mermaid
flowchart TB
    P{"어떤 문제?"} --> P1["계속 한쪽으로만 회전"]
    P --> P2["커브에서 트랙 이탈"]
    P --> P3["직선에서 지그재그"]
    P --> P4["막다른 길 부저가 자주 울림"]
    P --> P5["화면 · 창 문제"]

    P1 --> Q1{"정지 상태 R-L 이 큼?"}
    Q1 -->|예| A1["DirTh ↑ 또는 Pan 보정"]
    Q1 -->|아니오| A1b["반사 확인 → RGB 필터"]

    P2 --> A2["속도 ↓ · DirTh ↓ · Look Area Top ↓"]
    P3 --> A3["DirTh ↑ · Speed Slow(turn) ↓"]
    P4 --> A4["Up_Threshold ↓ · ROI 에 가로선이 잡히는지 확인"]

    P5 --> Q5{"무엇?"}
    Q5 -->|"설정 창에 옛 배너"| A5["Pi 에 최신 파일 복사"]
    Q5 -->|"방향키 무반응"| A6["W A S D 사용 · Key 값 확인"]
    Q5 -->|"대시보드가 작음"| A7["1~3번은 원래 크기 · PANEL_W/H 조정"]
```

---

## 🧪 실습 진행 가이드 — 전체 알고리즘을 보여주고, 하나씩 테스트하며 설명하기

> **실습 목적:** Raspbot 에서 자율주행이 **어떻게 동작하는지 이해하고, 직접 테스트**해 보는 것입니다.
> 완벽한 주행 성능보다 **"왜 이렇게 움직였는가"를 대시보드 숫자와 코드로 설명할 수 있는 것**이 목표입니다.

### 실습 트랙 환경: 넓은 레이싱 경기장

우리 트랙은 좁은 차선이 아니라 **넓은 레이싱 경기장**입니다. 이 점이 알고리즘의 동작 방식을 결정합니다.

```mermaid
flowchart TB
    subgraph TRACK["레이싱 경기장 (위에서 본 모습)"]
        direction LR
        WL["⬜ 바깥 경계선<br/>(회색/흰색)"]
        ROAD["⬛⬛⬛⬛⬛⬛<br/>넓은 검정 노면<br/>(상처 · 반사 있음)<br/>⬛⬛⬛⬛⬛⬛"]
        WR["⬜ 안쪽 경계선<br/>(회색/흰색)"]
        CURVE["🟥 커브 구간 표시<br/>(빨간 선)"]
    end
    CAR["🚗 Raspbot<br/>카메라 시야 = 차 바로 앞 일부"] --> ROAD
```

| 특징 | 좁은 차선 도로 | 우리 레이싱 경기장 |
|------|---------------|--------------------|
| 노면 폭 | 차 폭의 1.5배 정도 | **차 폭보다 훨씬 넓음** |
| 카메라에 보이는 선 | 양쪽 차선이 항상 보임 | 대부분 **검정 노면만** 보이고, 가장자리에 가까워질 때만 **한쪽 경계선**이 보임 |
| 알고리즘의 역할 | 차선 중앙 유지 (Lane Keeping) | **경계선을 피해 노면 안에 머무르기** (Boundary Avoidance) |
| 주행 궤적 | 차선 중앙을 따라감 | 노면 위를 달리다 경계선에 가까워지면 **반대쪽으로 꺾음** |

```mermaid
flowchart LR
    A["노면 한가운데<br/>마스크 거의 검정"] -->|"규칙 2: C < 20%"| S["▲ 직진"]
    S --> B["오른쪽 경계선에 접근<br/>마스크 오른쪽에 흰 선"]
    B -->|"규칙 1: R ≫ L"| L["◀ 왼쪽으로 회전"]
    L --> A2["다시 노면 가운데"]
    A2 --> S2["▲ 직진"]
    S2 --> C["왼쪽 경계선에 접근"]
    C -->|"규칙 1: L ≫ R"| R["▶ 오른쪽으로 회전"]
    R --> A
```

> **핵심 이해:** 넓은 경기장에서 이 알고리즘은 **"선을 따라가는"** 것이 아니라 **"선에서 멀어지는"** 방식입니다.
> 경계선은 **벽**처럼 동작하고, 차는 벽에 부딪히기 전에 방향을 바꿉니다. 그래서 주행 궤적은 노면 안에서 **완만한 지그재그**가 될 수 있습니다.

**넓은 경기장에서 특히 중요한 설정**

| 설정 | 이유 | 권장 |
|------|------|------|
| Look Area Top (ROI) | 경계선을 **얼마나 일찍** 보는가 = 반응 거리 | 커브에서 늦으면 ↓ (더 멀리) |
| Direction_Threshold | 경계선이 **얼마나 보이면** 회전하는가 | 정지 상태 오프셋보다 크게, 너무 크면 경계선을 넘음 |
| Speed Fast | 경계선을 본 뒤 회전할 때까지 이동 거리 | 처음엔 낮게 (15) |
| RGB 필터 | 넓은 노면 = **반사가 생길 면적도 넓음** | 2·3번에서 반드시 조정 |
| 막다른 길 규칙 3 | 넓은 경기장에서는 거의 발생하지 않아야 정상 | 자주 울리면 Up_Threshold ↓ 또는 반사 확인 |

---

### 실습 전체 알고리즘 지도 (실습 시작 시 먼저 보여주기)

실습을 시작할 때 이 그림을 먼저 띄우고, **"지금 테스트하는 것이 이 그림의 어디인가"** 를 매번 짚어 줍니다.

```mermaid
flowchart TB
    subgraph S0["0번 · 하드웨어 준비"]
        H1["카메라 영상 확인"]
        H2["서보 Pan / Tilt 보정"]
        H3["모터 방향 · 편차 확인"]
    end
    subgraph S1["1번 · 기본 자율주행"]
        P1["① ROI"] --> P2["② 원근 변환"]
        P2 --> P3["③ 표준 그레이 + 빨강 HSV"]
        P3 --> P4["④ 마스크"]
        P4 --> P5["⑤ 3등분 히스토그램"]
        P5 --> P6["⑥ 규칙 1~4 판단"]
        P6 --> P7["⑦ 모터 · LED"]
    end
    subgraph S2["2번 · 반사 대응"]
        R1["③' RGB 가중 그레이<br/>(바닥 상처 반사 억제)"]
    end
    subgraph S3["3번 · 최종본"]
        F1["함수화 구조 + 프리셋<br/>경기장 주행"]
    end
    S0 --> S1
    P3 -.교체.-> R1
    S1 --> S2 --> S3
    style S0 fill:#fff3cd,color:#111
    style S2 fill:#e1f5fe,color:#111
    style S3 fill:#d1e7dd,color:#111
```

| 파일 | 알고리즘 지도에서 다루는 부분 | 실습의 질문 |
|------|------------------------------|-------------|
| `camera_test.py` | 입력 (카메라) | 카메라가 보이는가? |
| `0_manual_drive.py` | 하드웨어 (서보 · 모터 · 카메라 화질) | 내 차는 어떤 특성을 가졌는가? |
| `1_autoplot___test.py` | ① ~ ⑦ 전체 | 대시보드 숫자로 판단을 설명할 수 있는가? |
| `2_autoplot___rgb_filter.py` | ③ 그레이 변환 교체 | 바닥 반사를 왜 선으로 오인하고, 어떻게 줄이는가? |
| `3_autoplot_ rgb_filter_setting.py` | 전체 + 구조 개선 | 내 차에 맞는 값으로 경기장을 완주하는가? |

### 공통 실행 방법

```mermaid
flowchart LR
    A["Pi 전원 ON<br/>VNC 접속"] --> B["터미널 열기"]
    B --> C["실습 폴더로 이동<br/>cd ~/Desktop/test"]
    C --> D["파일 확인<br/>ls"]
    D --> E["python3 파일명.py"]
    E --> F["창 클릭 후 키 입력"]
    F --> G["ESC 로 종료"]
```

```bash
cd ~/Desktop/test
```

```bash
ls
```

실습 폴더에 아래 파일이 **모두** 있어야 합니다.

```
camera_test.py
0_manual_drive.py
1_autoplot___test.py
2_autoplot___rgb_filter.py
3_autoplot_ rgb_filter_setting.py
settings_panel.py        ← 0~3번이 모두 사용 (없으면 ModuleNotFoundError)
```

| 공통 규칙 | 이유 |
|-----------|------|
| **키 입력은 영상 창을 클릭한 뒤** | OpenCV 는 포커스가 있는 창의 키만 받음 (터미널에 입력하면 무시됨) |
| **처음엔 바퀴를 띄우거나 모터 OFF 로 시작** | 설정이 맞지 않은 상태에서 차가 튀어나가는 것 방지 |
| **종료는 ESC** (Ctrl+C 도 가능) | `cleanup()` 이 모터 정지 · 서보 복귀 · 카메라 해제를 수행 |
| **한 번에 하나만 실행** | 카메라(`/dev/video0`)는 한 프로그램만 열 수 있음 |
| **값은 바로 기록** | 트랙바 값은 프로그램을 끄면 사라짐 → 기록지 · `Config` 에 반영 |

```mermaid
sequenceDiagram
    participant U as 교육생
    participant T as 터미널
    participant W as 영상 창
    participant C as 차량
    U->>T: python3 파일명.py
    T->>C: 하드웨어 초기화 (모터 0, 서보 기본 각도)
    T->>W: 창 생성 + 트랙바
    loop 실습
        U->>W: 창 클릭 → 키 입력 / 트랙바 조절
        W->>C: 모터 · 서보 명령
        C-->>W: 카메라 영상 → 대시보드
        T-->>U: 로그 출력 (10프레임마다)
    end
    U->>W: ESC
    T->>C: cleanup (모터 정지 · 서보 복귀)
```

---

### 📷 실습 0 — camera_test.py

#### 실행

```bash
python3 camera_test.py
```

#### 이 파일의 역할

```mermaid
flowchart LR
    A["VideoCapture(0)"] --> B["640×480 요청"] --> C["프레임 읽기"] --> D["Camera Test 창에 표시"]
    D --> E["q / ESC 종료"]
```

#### 중점 관찰 포인트

| # | 볼 것 | 정상 | 비정상일 때 |
|---|-------|------|-------------|
| 1 | 창이 뜨는가 | 영상이 계속 갱신 | `[ERROR] Camera not opened` → USB 재연결 |
| 2 | 영상 지연 | 손을 흔들면 거의 바로 반응 | 지연이 크면 다른 카메라 프로그램 종료 |
| 3 | 화면 방향 | 위아래 · 좌우가 실제와 같음 | 뒤집혀 있으면 카메라 장착 확인 |
| 4 | 노면 반사 | 트랙 위에 차를 놓고 바닥을 봄 | 밝은 점이 많으면 2번 실습에서 집중 |

#### 설명 포인트
- `cv2.VideoCapture(0)` 의 `0` = 첫 번째 카메라 장치 (`/dev/video0`)
- 카메라 영상이 늦으면 → 판단도 늦음 → 자율주행 반응이 늦음 (모든 실습의 기초)

#### 체크리스트
- [ ] 영상이 보인다
- [ ] 지연이 거의 없다
- [ ] `q` 로 정상 종료된다

---

### 🎮 실습 1 — 0_manual_drive.py (수동 주행 · 하드웨어 보정)

#### 실행

```bash
python3 0_manual_drive.py
```

**화면:** `Manual Drive` 창 하나 (위쪽 트랙바 + 카메라 영상 + 하단 상태바)

#### 이 파일이 알고리즘 지도에서 하는 일

```mermaid
flowchart LR
    K["키보드<br/>W A S D · SPACE"] --> ST["DriveState.motion"]
    ST --> AM["apply_motion()"]
    AM --> M["모터 4개"]
    TB["트랙바"] --> SV["apply_servo_params()"] --> SERVO["서보 Pan / Tilt"]
    TB --> CP["apply_camera_params()"] --> CAM["카메라 화질"]
    CAM --> V["build_view()<br/>그리드 · 서보 게이지 · 키 안내"]
```

#### 코드 위치 (설명할 때 열어서 보여주기)

| 기능 | 함수 | 파일 위치 |
|------|------|-----------|
| 키 코드 (W A S D · 방향키) | `KEY_UP` … `KEY_RIGHT` | `0_manual_drive.py:103` |
| 모터 명령 변환 | `apply_motion()` | `0_manual_drive.py:162` |
| SPACE 전체 정지 | `stop_all()` | `0_manual_drive.py:176` |
| 서보 (값이 바뀔 때만 전송) | `apply_servo_params()` | `0_manual_drive.py:195` |
| 키 처리 | `handle_key()` | `0_manual_drive.py:345` |
| 화면 키 안내 | `draw_key_guide()` | `0_manual_drive.py:234` |

#### 테스트 순서

```mermaid
flowchart TB
    T1["테스트 1 · 화면 읽기"] --> T2["테스트 2 · 바퀴 띄우고 W A S D"]
    T2 --> T3["테스트 3 · SPACE 정지"]
    T3 --> T4["테스트 4 · 서보 I J K L C"]
    T4 --> T5["테스트 5 · 카메라 화질"]
    T5 --> T6["테스트 6 · 경기장에서 직진"]
    T6 --> T7["테스트 7 · 경계선 앞에서 영상 확인"]
    T7 --> REC["보정값 기록"]
```

#### 테스트 1 · 화면 읽기

| 화면 요소 | 의미 |
|-----------|------|
| 좌상단 Servo 게이지 | Pan(가로) · Tilt(세로) 현재 각도 |
| 우상단 큰 글씨 | 현재 동작 (STOP / FORWARD / …) |
| 주황 세로선 2개 | 화면 3등분 (자율주행에서 L · C · R 구역과 같은 개념) |
| 중앙 흰 십자 | 카메라 정중앙 |
| 우하단 키 안내 | W A S D + SPACE = STOP, 누른 키가 색으로 강조 |
| 하단 상태바 | Speed · Turn · LED · Beep · FPS · 마지막 키 |

> **질문:** 화면을 3등분한 주황 선이 왜 수동 주행 프로그램에도 있을까? → **1번에서 판단할 L · C · R 구역을 미리 눈으로 익히기 위해서**

#### 테스트 2 · 바퀴를 띄우고 W A S D

| 키 | 기대 동작 | 관찰 포인트 | 코드 설명 |
|----|-----------|-------------|-----------|
| W | 네 바퀴 모두 앞으로 | 네 바퀴 속도가 같은가? | `set_motors(speed, speed, speed, speed)` |
| S | 네 바퀴 모두 뒤로 | | 음수 속도 = 역회전 |
| A | 왼쪽 뒤로 · 오른쪽 앞으로 | 차가 제자리에서 왼쪽으로 도는 방향인가? | `(-t, -t, +t, +t)` |
| D | 왼쪽 앞으로 · 오른쪽 뒤로 | | `(+t, +t, -t, -t)` |

```mermaid
flowchart LR
    subgraph LEFT_TURN["A : 제자리 좌회전"]
        direction TB
        LF["M0 왼앞 −"] --- RF["M2 오앞 +"]
        LB["M1 왼뒤 −"] --- RB["M3 오뒤 +"]
    end
    subgraph RIGHT_TURN["D : 제자리 우회전"]
        direction TB
        LF2["M0 왼앞 +"] --- RF2["M2 오앞 −"]
        LB2["M1 왼뒤 +"] --- RB2["M3 오뒤 −"]
    end
```

> **바퀴가 반대로 돌면?** 모터 배선 방향 문제입니다. 1~3번 자율주행에서도 같은 부호를 쓰므로, **여기서 먼저 발견**해야 합니다.

#### 테스트 3 · SPACE 정지

| 관찰 | 설명 |
|------|------|
| 손을 떼도 W 동작이 계속됨 | `state.motion` 이 **상태로 유지**되기 때문 (매 프레임 `apply_motion` 이 같은 명령 전송) |
| SPACE → 모든 바퀴 정지, 화면의 SPACE 바 빨강 | `stop_all()` : motion = STOP, 모터 0, 부저 OFF |
| 부저(B)를 켠 상태에서 SPACE | 부저도 꺼짐 → "모든 것을 멈추는" 비상 정지 |

```mermaid
stateDiagram-v2
    [*] --> STOP
    STOP --> FORWARD: W
    STOP --> BACKWARD: S
    STOP --> LEFT: A
    STOP --> RIGHT: D
    FORWARD --> STOP: SPACE
    BACKWARD --> STOP: SPACE
    LEFT --> STOP: SPACE
    RIGHT --> STOP: SPACE
```

> **질문:** 왜 키를 떼면 멈추게 만들지 않았을까? → OpenCV 는 "키를 뗐다"는 신호를 주지 않습니다. 그래서 **상태 유지 + 명확한 정지 키** 방식을 택했습니다.

#### 테스트 4 · 서보 (I J K L C)

| 키 | 동작 | 관찰 |
|----|------|------|
| I / K | Tilt +5° / −5° | 화면에 벽 · 조명이 들어오는 각도 확인 |
| J / L | Pan +5° / −5° | 화면 중앙 십자가 좌우로 이동 |
| C | Pan 95° · Tilt 0° 복귀 | 기본 정면 |

```mermaid
flowchart LR
    T0["Tilt 0°<br/>바닥만 보임 ✅"] --> T30["Tilt 30°<br/>먼 노면 + 경기장 밖 일부"] --> T60["Tilt 60° 이상<br/>벽 · 조명 · 사람 ❌"]
    style T0 fill:#d1e7dd,color:#111
    style T60 fill:#f8d7da,color:#111
```

> **넓은 경기장 포인트:** Tilt 를 들면 멀리 보여 커브를 일찍 볼 수 있지만, 경기장 **바깥 바닥 · 관중석 · 조명**까지 보여 오검출이 늘어납니다. 대부분 **0~10°** 가 안정적입니다.

#### 테스트 5 · 카메라 화질 (트랙바)

| 트랙바 | 올리면 | 경기장에서 볼 것 |
|--------|--------|------------------|
| Cam Brightness | 전체가 밝아짐 | 노면 반사가 **하얗게 포화**되는지 |
| Cam Contrast | 밝고 어두운 차이 커짐 | 회색 경계선과 검정 노면의 구분 |
| Cam Color(Saturation) | 색이 진해짐 | 빨간 커브선이 선명해지는지 |
| Cam Gain | 어두운 곳이 밝아짐 (노이즈 증가) | 노면에 자글자글한 점이 생기는지 |

> 여기서 정한 Brightness · Contrast 를 1~3번 `Config.BRIGHTNESS` · `Config.CONTRAST` 에 반영합니다.

#### 테스트 6 · 경기장에서 직진 (바닥에 내려서)

```mermaid
flowchart LR
    P["경기장 직선 구간 중앙에 차를 놓음"] --> W["W (저속 30)"]
    W --> O{"차가 곧게 가는가?"}
    O -->|"예"| OK["모터 편차 작음 ✅"]
    O -->|"왼쪽으로 휨"| LF["오른쪽 모터가 더 빠름"]
    O -->|"오른쪽으로 휨"| RF["왼쪽 모터가 더 빠름"]
    LF & RF --> NOTE["기록 → 자율주행에서 한쪽 회전이 잦을 수 있음"]
```

#### 테스트 7 · 경계선 앞에서 영상 확인 (1번 실습 예고)

| 차 위치 | 화면에서 볼 것 | 1번에서의 의미 |
|---------|----------------|----------------|
| 노면 한가운데 | 3등분 모두 검정 | 규칙 2 → 직진 |
| 오른쪽 경계선 30cm 앞 | 오른쪽 구역 아래쪽에 경계선 | 규칙 1 → LEFT |
| 왼쪽 경계선 30cm 앞 | 왼쪽 구역 아래쪽에 경계선 | 규칙 1 → RIGHT |
| 반사가 있는 노면 | 밝은 얼룩 | 오검출 후보 → 2번 실습 |

#### 보정 기록지

| 항목 | 기본값 | 내 차량 | 확인 방법 |
|------|--------|---------|-----------|
| Pan (정면) | 95 | | 직선 구간에서 중앙 십자 = 진행 방향 |
| Tilt | 0 | | 경기장 밖이 보이지 않는 최대 각도 |
| Brightness | 32 | | 반사가 포화되지 않는 값 |
| Contrast | 0 | | 경계선이 뚜렷한 값 |
| 직진 시 휘는 방향 | — | | 테스트 6 |
| 바퀴 방향 이상 | — | 있음 / 없음 | 테스트 2 |

#### 체크리스트
- [ ] W A S D 방향이 모두 맞다
- [ ] SPACE 로 즉시 정지한다
- [ ] Pan · Tilt 보정값을 기록했다
- [ ] 경계선이 화면 어느 구역에 보이는지 확인했다

---
### 🤖 실습 2 — 1_autoplot___test.py (기본 자율주행 · 알고리즘 전체)

#### 실행

```bash
python3 1_autoplot___test.py
```

**화면:** 왼쪽 `Raspbot Dashboard` (원래 크기 640×620) + 오른쪽 `Camera Settings` (트랙바)

> ⚠️ 시작하자마자 **모터가 ON** 입니다. 실행 직후 대시보드 창을 클릭하고 **SPACE 로 모터 OFF** 한 뒤 관찰부터 시작하세요. (상태바에 `MOTOR OFF` 빨간 글씨 확인)

#### 이 파일의 알고리즘 (실습 시작 시 띄우기)

```mermaid
flowchart TB
    IN["📷 프레임"] --> A["① compute_roi()<br/>Look Area Top/Bottom → 픽셀 좌표"]
    A --> B["② warp_to_birdseye()<br/>ROI → 320×240 평면"]
    B --> C["③ detect_road_lines()<br/>빨강(HSV) OR 밝은 회색(표준 그레이)"]
    C --> D["④ analyze_zones()<br/>열 합 → L · C · R"]
    D --> E["⑤ decide_direction()<br/>규칙 1 → 2 → 3 → 4"]
    E --> F["⑥ drive()<br/>모터 4개 + LED"]
    E --> G["⑦ build_dashboard()<br/>패널 1~5 + 상태바"]
    TB2["🎛️ Camera Settings 트랙바"] -.-> A & C & E & F
```

#### 코드 위치

| 단계 | 함수 | 파일 위치 | 대시보드에서 보이는 곳 |
|------|------|-----------|------------------------|
| ① ROI | `compute_roi()` | `1_autoplot___test.py:283` | 패널 1 초록 영역 |
| ② 원근 변환 | `warp_to_birdseye()` | `1_autoplot___test.py:300` | 패널 2 |
| ③ 마스크 | `detect_road_lines()` | `1_autoplot___test.py:307` | 패널 3 (흰색 = 선) |
| ④ 3등분 | `analyze_zones()` | `1_autoplot___test.py:331` | 패널 3 의 %, 패널 4 막대, 패널 5 |
| ⑤ 판단 | `decide_direction()` | `1_autoplot___test.py:353` | 패널 4 화살표 · 규칙 강조 |
| ⑥ 제어 | `drive()` | `1_autoplot___test.py:397` | 실제 바퀴 · LED |
| ⑦ 화면 | `build_dashboard()` | `1_autoplot___test.py:653` | 전체 |
| 한 프레임 전체 | `process_one_frame()` | `1_autoplot___test.py:717` | — |

#### 대시보드 읽는 법

```mermaid
flowchart TB
    subgraph D["Raspbot Dashboard"]
        direction TB
        subgraph ROW1[" "]
            direction LR
            P1["① Camera + ROI<br/>초록 = 판단에 쓰는 영역<br/>ROI y: 픽셀 범위"]
            P2["② Bird's-eye<br/>ROI 를 펼친 모습"]
        end
        subgraph ROW2[" "]
            direction LR
            P3["③ Mask<br/>흰색 = 선 · 검정 = 노면<br/>아래 % = L C R 비율<br/>초록 칠 = 선택된 방향"]
            P4["④ Analysis<br/>막대: 구역별 선 비율<br/>카드: 결정 방향<br/>게이지: R−L vs DirTh<br/>규칙 1~4 중 적용된 것 강조"]
        end
        P5["⑤ Column histogram — 320개 열의 선 양"]
        SB["상태바 — MOTOR · LED · Speed · FPS · Frame"]
    end
```

#### 테스트 순서

```mermaid
flowchart TB
    T1["테스트 1 · 모터 OFF · 대시보드 읽기 (3분)"] --> T2["테스트 2 · ROI 실험 (5분)"]
    T2 --> T3["테스트 3 · 마스크와 Line Brightness Cut (4분)"]
    T3 --> T4["테스트 4 · 오프셋 측정 → Direction_Threshold (6분)"]
    T4 --> T5["테스트 5 · 경기장 위치별 판단 (5분)"]
    T5 --> T6["테스트 6 · p 일시정지 / SPACE 비교 (2분)"]
    T6 --> T7["테스트 7 · 모터 ON 저속 주행 (5분)"]
```

#### 테스트 1 · 모터 OFF 상태로 대시보드 읽기

| 순서 | 할 일 | 볼 것 |
|------|-------|-------|
| 1 | 대시보드 클릭 → SPACE | 상태바 `MOTOR OFF` |
| 2 | 차를 경기장 노면 한가운데에 | 패널 3 거의 검정, % 낮음 |
| 3 | 패널 4 | STRAIGHT, 규칙 2 강조 |
| 4 | 터미널 로그 | `[#00010] UP | L 2% C 1% R 3% | 2) center ...` 형식 |

> 화면 · 로그 · 차량 동작이 **같은 숫자**로 연결된다는 것을 먼저 보여줍니다.

#### 테스트 2 · ROI 실험 (① 단계)

| 조작 (Camera Settings) | 관찰 | 설명 |
|------------------------|------|------|
| Look Area Top 695 → 400 | 초록 영역이 위로 커짐, 패널 3 에 먼 노면 · 반사 · 경기장 밖 | 먼 곳 = 노이즈 · 반사가 많음 |
| Look Area Top → 780 | 초록 띠가 아주 얇아짐, 패널 3 이 크게 출렁임 | 얇은 띠가 240px 로 늘어나 작은 점도 크게 보임 |
| Look Area Bottom → 1000 | 차 앞부분이 찍힘 | 차체가 항상 '선'으로 계산 |
| 기본값 (695 / 812) 복귀 | 안정적 | 1/1000 단위 → `top_y = 695 × H / 1000` |

```mermaid
flowchart LR
    subgraph WIDE["넓은 경기장에서 ROI 를 정하는 기준"]
        Q1{"경계선을 몇 cm 앞에서 봐야<br/>회전이 늦지 않은가?"} --> A1["속도가 빠를수록 Top ↓ (멀리)"]
        Q2{"반사 · 경기장 밖이 들어오는가?"} --> A2["들어오면 Top ↑ 또는 Tilt ↓"]
    end
```

> **확인:** 패널 1 의 `ROI y: 333 ~ 389` 처럼 240 보다 큰 값이면 카메라가 640×480 으로 동작 중입니다 (판단은 320×240 으로 고정).

#### 테스트 3 · 마스크와 Line Brightness Cut (③ 단계)

| 조작 | 관찰 (패널 3) | 설명 |
|------|---------------|------|
| 차를 경계선 위에 | 경계선이 흰 기둥으로 | 기준보다 밝음 → 255 |
| Line Brightness Cut 120 → 150 | 흐린 회색 경계선이 일부 사라짐 | 기준 = max(150 − 30, 80) = 120 |
| Line Brightness Cut → 90 | 노면 상처 반사가 흰 점으로 등장 | 기준 = 80 → 반사도 '선' |
| 빨간 커브선 위에 | Cut 을 바꿔도 빨간 선은 흰색 유지 | 빨강은 **HSV 로 따로** 검출 |

```mermaid
flowchart LR
    W["Bird's-eye"] --> H["HSV → 빨강 범위"] --> OR(("OR"))
    W --> G["표준 그레이 → 기준값 이상"] --> OR
    OR --> MO["닫기 · 열기<br/>(작은 구멍 · 점 정리)"] --> M["패널 3 마스크"]
```

#### 테스트 4 · 오프셋 측정 → Direction_Threshold (⑤ 단계 · 가장 중요)

```mermaid
sequenceDiagram
    participant S as 교육생
    participant C as 차 (모터 OFF)
    participant D as 패널 4
    S->>C: 직선 구간 노면 중앙, 진행 방향과 평행하게
    D-->>S: R-L = ? (예: +40,000)
    S->>S: 이 값 = 내 차의 오프셋
    S->>D: Turn if L-R diff > 를 오프셋 × 1.5~2 로
    D-->>S: STRAIGHT · 규칙 2
    S->>C: 오른쪽 경계선 앞으로 이동
    D-->>S: LEFT · 규칙 1 ✅
    S->>C: 왼쪽 경계선 앞으로 이동
    D-->>S: RIGHT · 규칙 1 ✅
```

| 상황 | 패널 4 게이지 | 조치 |
|------|---------------|------|
| 노면 중앙인데 계속 LEFT | 마커가 오른쪽 노란 구간 | DirTh ↑ 또는 Pan 재보정 |
| 경계선 바로 앞인데 STRAIGHT | 마커가 회색 구간 안 | DirTh ↓ |
| 노면 중앙 STRAIGHT, 경계선 앞 회전 | 정상 | 값 기록 |

> **넓은 경기장 포인트:** 노면 중앙에서는 L · R 모두 작아 R − L 도 작습니다. **경계선 하나가 한쪽 구역에 들어올 때 R − L 이 크게 튀는 지점**이 곧 회전 시작점입니다. DirTh 를 올리면 경계선에 **더 가까이 가서** 회전하고, 내리면 **더 멀리서** 회전합니다.

#### 테스트 5 · 경기장 위치별 판단

| 차 위치 | 기대 결과 | 적용 규칙 | 패널 4 확인 |
|---------|-----------|-----------|-------------|
| 직선 노면 중앙 | STRAIGHT | 2 | C 막대 낮음 (초록) |
| 오른쪽 경계선 앞 | LEFT | 1 | R 막대 높음 · 게이지 오른쪽 |
| 왼쪽 경계선 앞 | RIGHT | 1 | L 막대 높음 · 게이지 왼쪽 |
| 커브 진입 (바깥 빨간선이 정면 비스듬히) | 안쪽 방향 회전 | 1 | 바깥쪽 막대 높음 |
| 경계선을 정면으로 마주봄 | 부저 3회 + 랜덤 | 3 | C 높음 · L R 낮음 |

```mermaid
flowchart TB
    subgraph POS["경기장 위 테스트 위치"]
        direction LR
        P1["① 중앙"] --- P2["② 오른쪽 경계 앞"] --- P3["③ 왼쪽 경계 앞"] --- P4["④ 커브 진입"] --- P5["⑤ 경계선 정면"]
    end
    P1 --> R2["규칙 2 ▲"]
    P2 --> R1a["규칙 1 ◀"]
    P3 --> R1b["규칙 1 ▶"]
    P4 --> R1c["규칙 1 (안쪽)"]
    P5 --> R3["규칙 3 🎲"]
```

#### 테스트 6 · p 일시정지 vs SPACE 모터 OFF

| 키 | 상태바 | 판단 · 화면 | 모터 | 부저 (규칙 3) |
|----|--------|-------------|------|---------------|
| p | `PAUSED` (주황) | 계속 | 정지 | 울리지 않음 |
| SPACE | `MOTOR OFF` (빨강) | 계속 | 정지 | 울림 |

> 관찰 · 튜닝할 때는 **p**, 주행 중 비상 정지는 **SPACE** 를 쓰도록 안내합니다.

#### 테스트 7 · 모터 ON 저속 주행

| 단계 | 할 일 | 볼 것 | 설명 |
|------|-------|-------|------|
| 1 | Speed Fast 15, Slow 8 | 차가 노면 위를 달리다 경계선 앞에서 회전 | 경계선 = 벽 |
| 2 | 직선에서 흔들림 | LEFT ↔ STRAIGHT 반복 | 매 프레임 독립 판단 (기억 없음) |
| 3 | Speed Fast 25 | 커브에서 경계선을 넘음 | 15 FPS ≈ 67ms 마다 판단, 그 사이 더 많이 이동 |
| 4 | 규칙 3 발생 | 0.75초 멈칫 | `beep()` 의 `time.sleep` (개선 과제) |

```mermaid
flowchart LR
    SP["속도 ↑"] --> MOVE["판단 간격 동안 이동 거리 ↑"]
    MOVE --> LATE["경계선 앞에서 회전이 늦음"]
    LATE --> FIX1["Look Area Top ↓ (더 멀리 보기)"]
    LATE --> FIX2["DirTh ↓ (더 일찍 회전)"]
    LATE --> FIX3["속도 ↓"]
```

#### 체크리스트
- [ ] 대시보드 패널 1~5 와 상태바를 설명할 수 있다
- [ ] ROI 를 바꾸면 무엇이 달라지는지 말할 수 있다
- [ ] 내 차의 오프셋(R−L)을 측정하고 DirTh 를 정했다
- [ ] 위치별로 어떤 규칙이 적용되는지 확인했다
- [ ] 저속으로 경기장 일부 구간을 주행했다

---

### 🌈 실습 3 — 2_autoplot___rgb_filter.py (바닥 상처 반사와 RGB 필터)

#### 실행

```bash
python3 2_autoplot___rgb_filter.py
```

**화면:** 왼쪽 `Raspbot Dashboard` + 오른쪽 `Camera Settings` (RGB 트랙바 3개 추가, 총 16개)

> 이 파일은 **위에서 아래로 순서대로 실행되는 스크립트형**입니다. 실행하면 터미널에 `STEP 1 ~ STEP 10` 이 차례로 출력되어, 코드 구조를 그대로 따라가며 설명하기 좋습니다.
> ⚠️ 시작 시 모터 ON → 대시보드 클릭 후 **SPACE** 로 모터 OFF 부터.

#### 이 파일이 1번과 다른 곳 (알고리즘 지도의 ③)

```mermaid
flowchart LR
    subgraph ONE["1번"]
        A1["Bird's-eye"] --> B1["cvtColor 표준 그레이<br/>0.299R + 0.587G + 0.114B"] --> C1["밝기 기준"]
    end
    subgraph TWO["2번"]
        A2["Bird's-eye"] --> B2["weighted_gray()<br/>R×r% + G×g% + B×b%"] --> C2["밝기 기준"]
        TBR["R / G / B weight 트랙바"] --> B2
    end
    ONE -->|"③ 만 교체"| TWO
    style B2 fill:#fff3cd,color:#111
```

#### 코드 위치

| 기능 | 함수 / 위치 | 파일 위치 |
|------|-------------|-----------|
| RGB 기본값 | `DEFAULT_R/G/B_WEIGHT` | `2_autoplot___rgb_filter.py:95` |
| 트랙바 목록 | `SETTINGS_ITEMS` | `2_autoplot___rgb_filter.py:239` |
| RGB 가중 그레이 | `weighted_gray()` | `2_autoplot___rgb_filter.py:348` |
| 마스크 (그레이 + 검정 노면 제외) | `detect_road_lines()` | `2_autoplot___rgb_filter.py:392` |
| 한 프레임 처리 | `process_frame()` | `2_autoplot___rgb_filter.py:579` |
| 판단 | `decide_direction()` | `2_autoplot___rgb_filter.py:880` |
| 메인 루프 | `while True:` | `2_autoplot___rgb_filter.py:1156` |

#### 대시보드 (1번과 패널 배치가 다름)

| 위치 | 패널 | 볼 것 |
|------|------|-------|
| 좌상 | 1. Camera + ROI | 원본 · ROI |
| 우상 | 2. Bird's-eye view | 반사가 컬러로 어떻게 보이는지 |
| 좌하 | **3. RGB weighted gray** | 반사가 **얼마나 밝게** 남는지 ← 핵심 |
| 우하 | 4. Line mask + decision | DIR · L/C/R 합 · RGB 값 |
| 하단 | 히스토그램 + 상태바 | MOTOR · FPS · RGB |

#### 문제 상황: 넓은 노면 = 반사 면적도 넓다

```mermaid
flowchart TB
    W["넓은 검정 노면"] --> S["주행 흔적 · 긁힘 · 광택"]
    L["경기장 조명 · 창문"] --> S
    S --> R["반사 → 밝은 점 · 줄"]
    R --> G["그레이에서 기준값보다 밝음"]
    G --> M["마스크에 흰 점"]
    M --> H1["한쪽 구역 합 ↑ → 노면 중앙에서도 회전 ❌"]
    M --> H2["중앙 구역 합 ↑ → 규칙 2 실패 → 막다른 길 오판 ❌"]
    style H1 fill:#f8d7da,color:#111
    style H2 fill:#f8d7da,color:#111
```

#### 테스트 순서

```mermaid
flowchart TB
    T1["테스트 1 · 반사 찾기 (3분)"] --> T2["테스트 2 · 1번과 같은 조건에서 오검출 재현 (3분)"]
    T2 --> T3["테스트 3 · 원리 설명 (5분)"]
    T3 --> T4["테스트 4 · B ↑ R ↓ 조정 (6분)"]
    T4 --> T5["테스트 5 · 경계선이 남는지 확인 (3분)"]
    T5 --> T6["테스트 6 · 빨간 커브선 확인 (2분)"]
    T6 --> T7["테스트 7 · 반사 구간 주행 비교 (3분)"]
```

#### 테스트 1 · 반사 찾기

| 할 일 | 볼 것 |
|-------|-------|
| 모터 OFF 로 차를 노면 위 여러 곳에 놓기 | 패널 2 (컬러) 에서 밝은 점 · 줄 |
| 조명 아래 · 창가 쪽 | 반사가 강해지는 위치 |
| 반사가 가장 심한 위치를 정해 표시 | 이후 모든 테스트를 이 위치에서 |

#### 테스트 2 · 오검출 재현

| 조작 | 관찰 |
|------|------|
| R 30 · G 40 · B 60 (기본값) | 패널 3 에서 반사가 밝게 남는지 |
| 패널 4 마스크 | 반사 위치에 흰 점 |
| 판단 | 노면 중앙인데 LEFT/RIGHT, 또는 규칙 3 |

> 1번을 같은 위치에서 실행해 비교하면 더 명확합니다 (한 번에 하나만 실행).

#### 테스트 3 · 원리 설명

| 픽셀 종류 | 색 성분 | 표준 그레이 | B 를 강조하면 |
|-----------|---------|-------------|---------------|
| 회색 · 흰 경계선 | R ≈ G ≈ B 모두 높음 | 밝음 | 여전히 밝음 ✅ |
| 따뜻한 조명의 반사 | R > G > B | 꽤 밝음 | **어두워짐** ✅ |
| 검정 노면 | 모두 낮음 | 어두움 | 어두움 ✅ |

```mermaid
flowchart LR
    subgraph BEFORE["표준 (기준 120)"]
        direction TB
        b1["경계선 200 → 선"]
        b2["반사 123 → 선 ❌"]
        b3["노면 40 → 도로"]
    end
    subgraph AFTER["RGB R20 G30 B70 (기준 120)"]
        direction TB
        a1["경계선 240 → 선"]
        a2["반사 115 → 도로 ✅"]
        a3["노면 48 → 도로"]
    end
    BEFORE --> AFTER
    style b2 fill:#f8d7da,color:#111
    style a2 fill:#d1e7dd,color:#111
```

> 숫자는 이해를 돕기 위한 예시입니다. 실제 값은 패널 3 에서 직접 확인합니다.

#### 테스트 4 · B ↑ R ↓ 조정

| 순서 | 조작 | 패널 3 · 4 에서 볼 것 |
|------|------|-----------------------|
| 1 | B weight 60 → 70 → 80 | 반사 점이 점점 어두워짐 |
| 2 | R weight 30 → 20 | 노랗던 반사가 더 어두워짐 |
| 3 | 세 값의 합 확인 | 합이 100 보다 크면 전체가 밝음, 작으면 어두움 |
| 4 | 마스크에서 반사 점이 사라지는 지점 | 그 값을 기록 |

```mermaid
flowchart TB
    S["반사 위치에 차"] --> A{"패널 3 에서 반사가 경계선만큼 밝은가?"}
    A -->|"예"| B["B +10 · R −10"] --> A
    A -->|"아니오"| C{"패널 4 마스크에 흰 점?"}
    C -->|"예"| D["Line Brightness Cut +10"] --> C
    C -->|"아니오"| E["값 기록 ✅"]
```

#### 테스트 5 · 경계선이 남는지 확인

| 할 일 | 정상 | 문제 시 |
|-------|------|---------|
| 차를 경계선 앞으로 | 마스크에 경계선이 흰 기둥으로 남음 | 경계선까지 사라지면 G ↑ 또는 Cut ↓ |
| 노면 중앙 | 마스크 거의 검정 · STRAIGHT | |

> **반사는 지우고 경계선은 남기는 균형점**을 찾는 것이 이 실습의 목표입니다.

#### 테스트 6 · 빨간 커브선 확인

| 조작 | 관찰 | 설명 |
|------|------|------|
| R weight 를 0 으로 | 패널 3 에서 빨간 선이 어두워짐 | 그레이 경로에서는 R 성분이 줄어듦 |
| 패널 4 마스크 | 빨간 선은 여전히 흰색 | 빨강은 **HSV 마스크**가 따로 잡아서 OR 로 합침 |

#### 테스트 7 · 반사 구간 주행 비교

| 설정 | 반사 구간에서의 동작 |
|------|----------------------|
| 기본값 (R30 G40 B60) | |
| 내가 찾은 값 | |

#### 2번 코드 구조 설명 포인트 (스크립트형)

```mermaid
flowchart TB
    S1["STEP 1 import"] --> S2["STEP 2 DEFAULT_* 설정"]
    S2 --> S3["STEP 3 하드웨어 초기화 (함수 정의 후 바로 실행)"]
    S3 --> S4["STEP 4 설정 창 · 대시보드 창"]
    S4 --> S5["STEP 5~8 함수 정의만 (실행 X)"]
    S5 --> S9["STEP 9 while True 메인 루프"]
    S9 --> S10["STEP 10 finally: cleanup"]
```

> 2번은 전역 변수(`mouse_use`, `led_state` …)를 `global` 로 바꾸는 구조입니다. 3번에서는 이를 `RobotState` 로 정리합니다 → **같은 알고리즘, 다른 코드 구조**를 비교하는 좋은 소재입니다.

#### 체크리스트
- [ ] 반사가 생기는 위치를 찾았다
- [ ] 기본값에서 반사 오검출을 재현했다
- [ ] B ↑ R ↓ 로 반사가 어두워지는 것을 확인했다
- [ ] 경계선은 남고 반사는 사라지는 값을 기록했다
- [ ] 빨간 선이 RGB 필터 영향을 받지 않는 이유를 설명할 수 있다

---

### 🏁 실습 4 — 3_autoplot_ rgb_filter_setting.py (최종본 · 경기장 주행)

#### 실행

```bash
python3 "3_autoplot_ rgb_filter_setting.py"
```

> 파일 이름에 **공백**이 있으므로 반드시 **따옴표**로 감쌉니다. 따옴표 없이 실행하면 `No such file` 오류가 납니다.
> ⚠️ 시작 시 모터 ON → 대시보드 클릭 후 **SPACE** 로 모터 OFF 부터.

#### 이 파일의 알고리즘 (1번 구조 + 2번 필터)

```mermaid
flowchart TB
    IN["📷 프레임"] --> A["① compute_roi()"]
    A --> B["② warp_to_birdseye()"]
    B --> G["③ weighted_gray()<br/>float 계산 후 0~255 clip"]
    B --> H["HSV 빨강"]
    G --> M["④ detect_road_lines(color, gray)"]
    H --> M
    M --> Z["⑤ analyze_zones()"]
    Z --> D["⑥ decide_direction() → drive()"]
    D --> V["⑦ build_dashboard()"]
    K["1 / 2 키 프리셋"] -.-> G
    style G fill:#fff3cd,color:#111
```

#### 코드 위치

| 기능 | 함수 / 위치 | 파일 위치 |
|------|-------------|-----------|
| RGB 기본값 · 프리셋 | `Config.R_WEIGHT` … `RGB_PRESETS` | `3_autoplot_ rgb_filter_setting.py:81` |
| RGB 가중 그레이 (clip) | `weighted_gray()` | `3_autoplot_ rgb_filter_setting.py:320` |
| 마스크 | `detect_road_lines()` | `3_autoplot_ rgb_filter_setting.py:332` |
| 그레이 패널 (주황 = 선 후보) | `panel_gray()` | `3_autoplot_ rgb_filter_setting.py:469` |
| 프리셋 키 처리 | `handle_key()` | `3_autoplot_ rgb_filter_setting.py:732` |
| 한 프레임 처리 | `process_one_frame()` | `3_autoplot_ rgb_filter_setting.py:755` |

#### 대시보드

| 위치 | 패널 | 볼 것 |
|------|------|-------|
| 좌상 | 1. Camera + ROI | ROI |
| 우상 | **2. RGB weighted gray** | **주황 = 기준값보다 밝은 픽셀 (선 후보)** — 반사가 주황이면 오검출 |
| 좌하 | 3. Road-line mask | 최종 마스크 · L C R % |
| 우하 | 4. Zone analysis | 막대 · 결정 · 게이지 · 규칙 |
| 하단 | 5. Histogram · 상태바 (RGB 값 포함) | |

#### 2번과 3번 비교 (설명 포인트)

| 항목 | 2번 | 3번 | 왜 바꿨나 |
|------|-----|-----|-----------|
| 구조 | 스크립트 + 전역 변수 | `Config` · `RobotState` · `main()` | 값과 상태를 한곳에서 관리 |
| 그레이 계산 | `addWeighted` (uint8) | float → clip | 가중치 합 > 100% 에서도 계산이 명확 |
| 반사 확인 | 회색 패널 | **주황 오버레이** | 선 후보를 바로 눈으로 확인 |
| RGB 조정 | 트랙바만 | 트랙바 + **1 / 2 프리셋** | 조명이 바뀔 때 빠르게 전환 |
| Bird's-eye 패널 | 있음 | 없음 (그레이 패널로 대체) | 반사 판단에 필요한 화면 우선 |

#### 테스트 순서

```mermaid
flowchart TB
    T1["테스트 1 · 내 값 입력 (3분)"] --> T2["테스트 2 · 프리셋 1 / 2 비교 (2분)"]
    T2 --> T3["테스트 3 · 주황 오버레이로 반사 점검 (2분)"]
    T3 --> T4["테스트 4 · 경기장 한 바퀴 저속 (4분)"]
    T4 --> T5["테스트 5 · 속도 올리며 한계 찾기 (4분)"]
```

#### 테스트 1 · 내 값 입력

0번 · 1번 · 2번에서 기록한 값을 트랙바로 입력합니다.

| 트랙바 | 출처 | 내 값 |
|--------|------|-------|
| Cam Pan / Tilt | 0번 테스트 4 | |
| Look Area Top / Bottom | 1번 테스트 2 | |
| Turn if L-R diff > | 1번 테스트 4 | |
| RGB R / G / B weight | 2번 테스트 4 | |
| Line Brightness Cut | 1번 테스트 3 · 2번 | |

> 수업 후에는 이 값을 `Config` 클래스에 직접 써 두면, 다음 실행부터 기본값으로 시작합니다.

#### 테스트 2 · 프리셋 1 / 2

| 키 | 바뀌는 값 | 상황 |
|----|-----------|------|
| `1` | R30 G40 B70 | 밝은 조명 · 반사 많음 |
| `2` | R60 G40 B30 | 어두운 경기장 |

> 터미널에 `>>> RGB preset 'Bright': R30 G40 B70` 이 출력되고, Camera Settings 트랙바도 같이 움직이는지 확인합니다 (`SETTINGS_PANEL.set()`).

#### 테스트 3 · 주황 오버레이로 반사 점검

| 패널 2 상태 | 의미 | 조치 |
|-------------|------|------|
| 경계선만 주황 | 이상적 | 그대로 |
| 노면 반사도 주황 | 반사가 선 후보 | B ↑ R ↓ 또는 Cut ↑ |
| 경계선도 주황이 아님 | 기준이 너무 높음 | Cut ↓ 또는 G ↑ |

#### 테스트 4 · 경기장 한 바퀴 (저속)

```mermaid
flowchart LR
    S["출발 · 직선"] --> C1["커브 1"] --> L["직선"] --> C2["커브 2"] --> E["출발점"]
    S -.관찰.-> O1["노면 중앙에서 STRAIGHT 유지?"]
    C1 -.관찰.-> O2["경계선 앞에서 안쪽으로 회전?"]
    L -.관찰.-> O3["반사 구간에서 흔들림?"]
```

| 구간 | 관찰 | 문제 시 |
|------|------|---------|
| 직선 | 노면 안에서 직진 · 가끔 경계선에서 반대쪽으로 | 계속 한쪽 회전 → DirTh 재확인 |
| 커브 | 바깥 경계선 앞에서 안쪽으로 회전 | 경계선을 넘음 → 속도 ↓ · Top ↓ · DirTh ↓ |
| 반사 구간 | 흔들림 없이 통과 | 흔들림 → RGB 재조정 |

#### 테스트 5 · 속도 한계 찾기

| Speed Fast | 완주 | 메모 |
|------------|------|------|
| 15 | | |
| 20 | | |
| 25 | | |
| 30 | | |

> 속도를 올릴수록 **판단 간격(약 67ms) 동안 이동 거리**가 늘어납니다. 어느 속도에서 커브를 놓치기 시작하는지 찾고, 그 이유를 FPS · ROI · DirTh 로 설명하게 합니다.

#### 체크리스트
- [ ] 따옴표로 실행할 수 있다
- [ ] 내 보정값을 모두 입력했다
- [ ] 프리셋 1 / 2 의 차이를 확인했다
- [ ] 주황 오버레이로 반사를 점검했다
- [ ] 경기장 한 바퀴를 저속으로 주행했다
- [ ] 속도 한계와 그 이유를 설명할 수 있다

---

### 📊 실습 전체 비교표 — 무엇을 보고, 무엇을 바꾸는가

| 파일 | 실행 명령 | 먼저 할 일 | 중점 관찰 | 주로 바꾸는 값 | 핵심 질문 |
|------|-----------|-----------|-----------|----------------|-----------|
| camera_test | `python3 camera_test.py` | — | 영상 · 지연 | — | 카메라가 정상인가? |
| 0 | `python3 0_manual_drive.py` | 바퀴 띄우기 | 바퀴 방향 · 직진 휨 · 시야 | Pan · Tilt · 화질 · 속도 | 내 차의 특성은? |
| 1 | `python3 1_autoplot___test.py` | SPACE 모터 OFF | 패널 3 · 4 · R−L | ROI · Cut · DirTh · 속도 | 왜 이 방향을 골랐나? |
| 2 | `python3 2_autoplot___rgb_filter.py` | SPACE 모터 OFF | 패널 3 (RGB gray) · 반사 | R · G · B weight · Cut | 반사를 왜 선으로 보나? |
| 3 | `python3 "3_autoplot_ rgb_filter_setting.py"` | SPACE 모터 OFF · 내 값 입력 | 패널 2 주황 · 주행 결과 | 전부 + 프리셋 | 내 차로 완주하는가? |

### 🔑 단축키 비교

| 키 | 0번 | 1번 | 2번 | 3번 |
|----|-----|-----|-----|-----|
| W A S D | 주행 | — | — | — |
| SPACE | **전체 정지** | 모터 ON/OFF | 모터 ON/OFF | 모터 ON/OFF |
| ESC | 종료 | 종료 | 종료 | 종료 |
| q | 종료 | 종료 | — | 종료 |
| p | 스냅샷 | 일시정지 | 일시정지 | 일시정지 |
| s | 후진 | 스냅샷 | 스냅샷 | 스냅샷 |
| h | — | 도움말 | 도움말 | 도움말 |
| l | 서보 오른쪽 | LED | LED | LED |
| e | LED | — | — | — |
| b | 부저 | 부저 | 부저 | 부저 |
| d | 우회전 | 디버그 로그 | — | 디버그 로그 |
| 1 / 2 | — | — | — | RGB 프리셋 |
| I J K L C | 서보 | — | — | — |
| G | 그리드 | — | — | — |

> ⚠️ **0번과 1~3번은 같은 키가 다른 기능**입니다 (p · s · l · d). 파일을 바꿀 때 상태바의 단축키 안내를 먼저 읽게 하세요.

### 🧭 실습 중 막혔을 때

```mermaid
flowchart TB
    Q{"증상"} --> A["창이 안 뜸 · ModuleNotFoundError"]
    Q --> B["키를 눌러도 반응 없음"]
    Q --> C["차가 튀어나감"]
    Q --> D["계속 한쪽으로만 회전"]
    Q --> E["경계선을 넘어감"]
    Q --> F["노면 중앙에서 부저"]
    A --> A1["settings_panel.py 가 같은 폴더에 있는지 · 카메라 다른 프로그램 종료"]
    B --> B1["영상 창을 클릭해 포커스 · 0번 방향키는 W A S D 로"]
    C --> C1["SPACE · 시작 직후 모터 OFF 습관"]
    D --> D1["모터 OFF 로 R−L 측정 → DirTh ↑ · Pan 재보정"]
    E --> E1["속도 ↓ · Look Area Top ↓ · DirTh ↓"]
    F --> F1["반사 확인 → RGB · Cut 조정 · Up_Threshold ↓"]
```

### 🎓 실습 후 정리 질문

1. 넓은 경기장에서 이 알고리즘은 "선을 따라가는" 방식인가, "선을 피하는" 방식인가? 근거는?
2. 내 차의 오프셋(R−L)은 얼마였고, 왜 0 이 아니었는가?
3. Direction_Threshold 를 올리면 차는 경계선에 더 가까이 가는가, 더 멀리서 회전하는가?
4. 바닥 반사가 선으로 오인되는 이유와, RGB 필터가 그것을 줄이는 원리를 설명하라.
5. 속도를 올렸을 때 커브를 놓치는 이유를 FPS 와 연결해 설명하라.
6. 테슬라라면 이 규칙들을 어떻게 다르게 만들까?

---

## ⚙️ 파라미터 튜닝 가이드

### 트랙바 목록 (화면 이름 기준)

| 그룹 | 화면 이름 | 키 | 기본값 | 범위 | 파일 |
|------|-----------|----|--------|------|------|
| 서보 | Cam Pan L<->R deg | servo_1_angle | 95 | 0~180 | 0·1·2·3 |
| | Cam Tilt Dn<->Up deg | servo_2_angle | 0 | 0~110 | 0·1·2·3 |
| ROI | Look Area Top | roi_top_y | 695 | 0~1000 | 1·2·3 |
| | Look Area Bottom | roi_bottom_y | 812 | 0~1000 | 1·2·3 |
| 검출 | Line Brightness Cut | detect_value | 120 | 0~150 | 1·2·3 |
| RGB | RGB Filter R/G/B weight | r/g/b_weight | 30 / 40 / 60 | 0~100 | 2·3 |
| 판단 | Turn if L-R diff > | direction_threshold | 35,000 | 0~500,000 | 1·2·3 |
| | Dead End if avg < | up_threshold | 220,000 | 0~500,000 | 1·2·3 |
| 속도 | Speed Fast(straight) | motor_up_speed | 15 | 0~255 | 1·2·3 |
| | Speed Slow(turn) | motor_down_speed | 8 | 0~255 | 1·2·3 |
| | Drive speed / Turn speed | speed / turn_speed | 30 / 25 | 0~255 | 0 |
| 화질 | Cam Brightness / Contrast | brightness / contrast | 32 / 0 | 0~100 | 0·1·2·3 |
| | Cam Color(Saturation) / Gain | saturation / gain | 0~50 / 0 | 0~100 | 0·1·2·3 |

### 상황별 권장

| 상황 | 조정 |
|------|------|
| 직선 구간 안정 | Turn if L-R diff ↑, Speed Fast ↑, Look Area Top ↓ (멀리) |
| 곡선 구간 | Turn if L-R diff ↓ (민감), Speed Fast ↓, Look Area Top ↑ (가까이) |
| 빛 반사 심함 | B weight 70~80, R weight 20~30, Line Brightness Cut ↑ |
| 어두운 환경 | R 60 / G 40 / B 30 (3번: `2` 키) |

### 권장 실습 순서

1. **0번**에서 카메라 화질(Brightness/Contrast)과 서보 각도를 정하고 모터 방향 확인
2. 정한 값을 1~3번 `Config`(또는 `DEFAULT_*`)에 반영
3. **1번**에서 ROI와 임계값을 맞춤 (4번 패널의 게이지·규칙 강조를 보며)
4. 빛 반사가 있으면 **2·3번**에서 RGB 가중치 조정 → 2번 그레이 패널의 주황 영역이 선에만 남도록

---

## 🔧 트러블슈팅

| 증상 | 원인 | 해결 |
|------|------|------|
| 0번에서 방향키가 안 먹음 | OpenCV 백엔드/VNC 마다 키 코드가 다름 | W A S D 사용, 상태바 `Key` 값을 `KEY_*` 집합에 추가 |
| 바퀴 방향이 반대 | 모터 배선/장착 방향 | 0번에서 확인 후 `apply_motion`/`drive` 부호 조정 |
| 0번에서 트랙바가 많아 영상이 작음 | 트랙바가 같은 창 위쪽을 차지 | 0번의 `DASH_SCALE` 조정 또는 창 크기 직접 조절 (1~3번은 설정 창이 분리되고 대시보드는 원래 크기 약 640×620 고정) |
| 1~3번 대시보드 크기를 바꾸고 싶음 | `WINDOW_AUTOSIZE` 라 드래그로 조절 불가 | `Config.PANEL_W / PANEL_H` (2번은 `PANEL_W, PANEL_H`) 값 변경 |
| 설정 창에 예전 배너/그룹 제목 줄이 보임 | Pi 의 실행 폴더(예: `~/Desktop/test`)에 옛 파일이 남아 있음 | 저장소의 `settings_panel.py` 와 0~3번 파일을 다시 복사 |
| 빛 반사를 선으로 오검출 | 반사광이 밝게 보임 | B weight ↑, R weight ↓, Line Brightness Cut ↑ |
| 회전이 너무 잦음 | Direction_Threshold 낮음 | 값 ↑ |
| 회전을 안 함 | Direction_Threshold 높음 | 값 ↓ |
| 막다른 길 부저가 계속 울림 | Up_Threshold 높음 | 값 ↓ |
| `ModuleNotFoundError: settings_panel` | 다른 폴더에서 실행 | `03_self_driving/` 안의 파일을 그대로 실행 (자동 경로 추가됨) |

---

**작성일**: 2026-11-30  
**대상 파일**: `0_manual_drive.py`, `1_autoplot___test.py`, `2_autoplot___rgb_filter.py`, `3_autoplot_ rgb_filter_setting.py`, `settings_panel.py`, `camera_test.py`  
**파일 위치**: `03_self_driving/SELF_DRIVING_가이드_v4.md`
