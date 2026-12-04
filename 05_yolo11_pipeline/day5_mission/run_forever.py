#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[5차시] 자동 재실행기 — 프로그램이 통째로 죽어도 다시 실행한다

  ■ 왜 필요한가
    04/05/06 안의 try/except 는 "파이썬 오류"는 잡지만, 아래 경우는 못 잡는다.
      - Segmentation fault (onnxruntime · OpenCV · 카메라 드라이버 안에서 죽음)
      - 메모리 부족으로 강제 종료 (Killed)
      - 예상 못 한 오류로 프로그램이 끝남
    → 이 파일이 프로그램을 "바깥에서" 지켜보다가, 비정상으로 끝나면 2초 뒤 다시 실행한다.

  ■ 언제 다시 실행하나
    ESC / Ctrl+C 로 정상 종료 (종료 코드 0) → 다시 실행하지 않고 끝
    그 외 (오류 · 강제 종료)                → logs/restart.log 에 기록하고 다시 실행
    재실행 후 다시 SPACE 를 눌러야 출발 (안전을 위해 정지 상태로 시작)

  실행:  python3 run_forever.py                    (기본: 05_day5_basic.py)
         python3 run_forever.py 06_day5_thread.py
         python3 run_forever.py 04_mission_basic.py
  멈춤:  프로그램 창에서 ESC, 또는 터미널에서 Ctrl+C
"""
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESTART_DELAY_S = 2.0

script = sys.argv[1] if len(sys.argv) > 1 else "05_day5_basic.py"
log_path = HERE / "logs" / "restart.log"
log_path.parent.mkdir(exist_ok=True)


def log(text):
    line = f"[RUN] {time.strftime('%Y-%m-%d %H:%M:%S')} {text}"
    print(line)
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def describe(code):
    """종료 코드를 사람이 읽을 수 있게 (음수 = 신호로 죽음)."""
    if code < 0:
        try:
            return f"killed by {signal.Signals(-code).name}"
        except ValueError:
            return f"killed by signal {-code}"
    return f"exit code {code}"


runs = 0
while True:
    runs += 1
    log(f"start #{runs}: {script}")
    try:
        code = subprocess.call([sys.executable, str(HERE / script)], cwd=HERE)
    except KeyboardInterrupt:
        log("Ctrl+C -> stop")
        break
    if code == 0:
        log("normal exit (ESC / Ctrl+C) -> stop")
        break
    log(f"CRASH: {describe(code)} -> restart in {RESTART_DELAY_S:.0f}s "
        f"(see the newest logs/run_*.log for the reason)")
    try:
        time.sleep(RESTART_DELAY_S)
    except KeyboardInterrupt:
        log("Ctrl+C -> stop")
        break
