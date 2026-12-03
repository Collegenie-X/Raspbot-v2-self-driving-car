# 5차시 미션 주행 (Raspbot V2 전용)

신호등 · 장애물 차 · 자율 주차(OO / XX) 를 YOLO11 + RGB 필터 차선 주행으로 해결합니다.

| 파일 | 역할 |
|---|---|
| `05_day5_basic.py` | ① 기본판 — while 루프 하나 (부저 sleep 으로 멈칫) |
| `06_day5_thread.py` | ② 쓰레드 · 이벤트판 — 05 와 미션 로직 동일, 카메라/YOLO/부저만 쓰레드로 |
| `day5_drive.py` | 05·06 공용: 모터 · 차선(RGB 필터) · YOLO 결과 정리 · 트랙바 · 대시보드 |
| `config.py` | 모든 숫자 (트랙바 초기값 + 미션 시간/면적) |
| `onnx_detector.py` | YOLO11 ONNX 추론기 (04 와 동일) |
| `Raspbot_Lib.py` | 라즈봇 모터·서보·부저 (04 와 같은 파일 복사본) |
| `settings_panel.py` | 트랙바 창 (04 와 같은 파일 복사본) |
| `models/best.onnx` | PC 에서 export 한 YOLO11 모델을 여기에 넣기 |

이 폴더만 라즈베리파이에 복사해도 실행됩니다 (독립 폴더).

## 실행

```bash
cd day5_mission
python3 05_day5_basic.py      # 또는 06_day5_thread.py
```

키: `SPACE` 출발/정지 (처음엔 정지 상태로 시작), `L` LED 바 ON/OFF, `ESC` 종료

- 정지(PAUSE) 중에는 미션 판단도 멈춥니다. 화면은 계속 나오므로 트랙바 튜닝은 할 수 있습니다.
- LED 바 색: GO 초록 · STOP 빨강 · PARK 파랑 · PAUSE 노랑

## 미션 판단 순서 (위에서 먼저 걸리면 끝)

```mermaid
flowchart TD
    A[YOLO 결과] --> P{주차 완료?}
    P -->|예| S[STOP]
    P -->|아니오| T{3초 정지 중?}
    T -->|예| S
    T -->|아니오| W{초록불 대기 중?}
    W -->|green 보임| G1[삐익 → GO]
    W -->|아직| S
    W -->|대기 아님| R{red?}
    R -->|예| R1[삐익 · 3초 정지 · 초록불 대기]
    R -->|아니오| C{가까운 car?}
    C -->|예| C1[삐익 · 3초 정지 → 출발]
    C -->|아니오| O{oo?}
    O -->|가까움| O2[삐익 · 주차 완료]
    O -->|멀음| O1[PARK: OO 쪽으로 접근]
    O -->|아니오| X{xx?}
    X -->|예| X1[삐익만 · 계속 주행]
    X -->|아니오| GO[GO: 차선 주행]
    X1 --> GO
```

## 05 vs 06

```mermaid
flowchart LR
    subgraph B05["05 기본판 (루프 1개)"]
        direction TB
        a1[카메라 읽기] --> a2[차선] --> a3[YOLO N프레임마다] --> a4[미션] --> a5[모터] --> a6[화면]
        a6 --> a1
    end
    subgraph B06["06 쓰레드판"]
        direction TB
        t1[카메라 쓰레드] -->|lock| sh[(shared)]
        t2[YOLO 쓰레드] -->|lock| sh
        sh --> m[메인: 트랙바 → 차선 → 미션 → 모터 → 화면]
        m -->|beep_event| t3[부저 쓰레드]
        m -->|stop_event| t1 & t2 & t3
    end
```
