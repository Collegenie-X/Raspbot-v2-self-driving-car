# -*- coding: utf-8 -*-
"""
[5차시] 오류 · 멈춤 체크 전용 모듈 (04 / 05 / 06 · day5_drive 가 같이 씀)

  ■ 이 파일이 하는 일
    1. report(where, e) : 오류를 하나씩 모두 출력 + 로그 파일에 저장 (번호 · 시각 · 쓰레드 · 단계 · 줄 번호)
    2. step(name)       : "지금 어느 단계인지" 기록 → 오류 · 멈춤 메시지에 단계 이름이 찍힘
    3. watchdog         : 한 단계가 HANG_S 초 넘게 안 끝나면 [HANG] + 멈춘 코드 줄 출력 (멈춤은 예외가 아니라서)
    4. notice(text)     : 오류는 아니지만 알려 줄 상황 (카메라 다시 여는 중, 보드 재연결 등)
    5. 키 입력          : read_key() = OpenCV 창 + 터미널 둘 다에서 키 받기, 받은 키는 [KEY] 출력
    6. 화면 메시지      : last_msg(상태바 빨간 글씨) · status["why"](정지 이유) · message_screen(프레임 없을 때)
    7. 파이썬 자체가 죽는 오류(Segmentation fault 등)도 faulthandler 로 로그 파일에 남김

  ■ 로그 파일
    logs/run_YYYYMMDD_HHMMSS.log  ← 실행할 때마다 새로 만들어짐. 멈춘 뒤 이 파일을 보면 원인이 남아 있음

  사용:  import safety as E  →  E.step("YOLO"), E.report("YOLO", e), E.read_key(1) ...
"""
import faulthandler
import queue
import sys
import threading
import time
import traceback
from pathlib import Path

import cv2
import numpy as np

import config as C

# ---------- 로그 파일 ----------
LOG_DIR = Path(__file__).resolve().parent / "logs"
try:
    LOG_DIR.mkdir(exist_ok=True)
    LOG_PATH = LOG_DIR / time.strftime("run_%Y%m%d_%H%M%S.log")
    _log_file = open(LOG_PATH, "a", buffering=1, encoding="utf-8")
    faulthandler.enable(file=_log_file, all_threads=True)   # 파이썬이 통째로 죽어도 기록
except Exception as _e:                                    # 로그를 못 만들어도 프로그램은 계속
    LOG_PATH, _log_file = None, None
    print("[WARN] cannot create log file:", _e)
_log_lock = threading.Lock()


def log(text):
    """터미널에 출력하고 로그 파일에도 한 줄 남긴다."""
    print(text)
    if _log_file:
        try:
            with _log_lock:
                _log_file.write(text + "\n")
        except Exception:
            pass


log(f"[LOG] {time.strftime('%Y-%m-%d %H:%M:%S')} start: {' '.join(sys.argv)}  -> {LOG_PATH}")

PANEL_W, PANEL_H = 320, 240               # day5_drive 대시보드 한 칸 크기와 같게


_err_last = {}
last_msg = {"text": "", "t": 0.0}       # 화면에 띄울 마지막 오류 메시지


# ---------- 단계 추적: 지금 어느 단계에서 일하는 중인지 기록 (쓰레드별) ----------
HANG_S = 2.0                             # 한 단계가 이 시간(초) 넘게 안 끝나면 [HANG] 출력
_steps = {}                              # 쓰레드 id → [쓰레드 이름, 단계 이름, 시작 시각, 이미 알렸나]
_err_count = 0


def step(name):
    """지금부터 name 단계를 시작한다고 기록한다 (예: step("YOLO")).
    흐름: 04/05/06 루프 · 쓰레드가 각 단계 직전에 부른다. 오류 · 멈춤 메시지에 이 이름이 찍힌다.
    """
    t = threading.current_thread()
    _steps[t.ident] = [t.name, name, time.time(), False]


def current_step():
    """이 쓰레드가 지금 기록해 둔 단계 이름."""
    s = _steps.get(threading.current_thread().ident)
    return s[1] if s else "?"


def report(where, e):
    """오류를 하나씩 모두 출력한다: 번호 · 쓰레드 · 단계 · 오류 내용 · 몇 번째 줄인지.
    흐름: 04/05/06 의 메인 루프 · 쓰레드가 except 에서 부른다. 출력만 하고 프로그램은 계속 돈다.
    사용: current_step, traceback.print_exception
    """
    global _err_count
    _err_count += 1
    st = current_step()
    last_msg["text"], last_msg["t"] = f"#{_err_count} [{st}] {type(e).__name__}: {e}"[:70], time.time()
    log(f"\n[ERROR #{_err_count}] {time.strftime('%H:%M:%S')} "
        f"thread={threading.current_thread().name} step={st} ({where})")
    log(f"  {type(e).__name__}: {e}")
    log("".join(traceback.format_exception(type(e), e, e.__traceback__)).rstrip())


def _watchdog():
    """감시 쓰레드: 어떤 단계가 HANG_S 초 넘게 안 끝나면, 그 쓰레드가 멈춰 있는 코드 줄을 출력한다.
    (멈춤은 예외가 아니라서 report 로는 안 잡힘 → 이것으로 찾는다)
    """
    while True:
        time.sleep(0.5)
        now = time.time()
        frames = sys._current_frames()
        for tid, info in list(_steps.items()):
            tname, name, t0, told = info
            if now - t0 > HANG_S and not told:
                info[3] = True
                log(f"\n[HANG] {time.strftime('%H:%M:%S')} thread={tname} "
                    f"stuck in step '{name}' for {now - t0:.1f}s. Stuck here:")
                if tid in frames:
                    log("".join(traceback.format_stack(frames[tid])).rstrip())
                last_msg["text"], last_msg["t"] = f"HANG: '{name}' {now - t0:.1f}s", now
            elif told and now - t0 <= HANG_S:
                info[3] = False


def start_watchdog():
    """감시 쓰레드를 시작한다 (04/05/06 main 시작 시 한 번)."""
    threading.Thread(target=_watchdog, name="watchdog", daemon=True).start()
    print(f"[DEBUG] watchdog on: prints [HANG] if any step takes > {HANG_S}s")


def notice(text):
    """오류가 아닌 상황 메시지(카메라 다시 여는 중 등)를 화면에 띄운다."""
    log(f"[INFO] {time.strftime('%H:%M:%S')} {text}")
    last_msg["text"], last_msg["t"] = text[:70], time.time()


def message_screen(win, text):
    """카메라 프레임이 없을 때 검은 화면에 메시지를 띄운다 (창이 멈춘 것처럼 보이지 않게)."""
    if not getattr(C, "SHOW_SCREEN", True):   # 화면 끔 → 터미널 출력만
        return
    img = np.zeros((PANEL_H * 2 + 40, PANEL_W * 2, 3), np.uint8)
    cv2.putText(img, text[:60], (10, PANEL_H), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
    cv2.putText(img, "Still running - SPACE go/stop, ESC quit", (10, PANEL_H + 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
    cv2.imshow(win, img)


# ---------- 키 입력: OpenCV 창 + 터미널 둘 다에서 받기 ----------
# cv2.waitKey 는 OpenCV 창이 포커스일 때만 키를 받는다 (Settings 창 · 터미널을 클릭하면 안 먹음).
# → 터미널에서 누른 키도 받도록 쓰레드 하나가 터미널을 읽어 둔다.
_term_keys = queue.Queue()
_term_restore = None
KEY_NAMES = {27: "ESC", 32: "SPACE", ord("l"): "L", ord("L"): "L", ord("q"): "Q"}
status = {"why": ""}                     # 상태바에 보여 줄 "왜 멈췄나" 설명


def start_terminal_keys():
    """터미널 키 읽기 쓰레드를 시작한다 (터미널에서 실행했을 때만). Enter 없이 바로 읽힌다."""
    global _term_restore
    if not sys.stdin.isatty():
        print("[KEY] no terminal -> keys only in the dashboard window")
        return
    try:
        import select
        import termios
        import tty
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        tty.setcbreak(fd)                # 한 글자씩 바로 읽기 (Ctrl+C 는 그대로 동작)
        _term_restore = lambda: termios.tcsetattr(fd, termios.TCSADRAIN, old)
    except Exception as e:
        print("[KEY] terminal keys unavailable:", e)
        return

    def run():
        while True:
            try:
                r, _, _ = select.select([sys.stdin], [], [], 0.1)
                if r:
                    ch = sys.stdin.read(1)
                    if ch:
                        _term_keys.put(ord(ch) & 0xFF)
            except Exception:
                time.sleep(0.1)

    threading.Thread(target=run, name="terminal-keys", daemon=True).start()
    print("[KEY] keys work in the dashboard window AND in this terminal (SPACE, L, ESC/q)")


def restore_terminal():
    """터미널을 원래 모드로 되돌린다 (shutdown 에서 부름)."""
    if _term_restore:
        try:
            _term_restore()
        except Exception:
            pass


def read_key(wait_ms=1):
    """OpenCV 창 키 → 없으면 터미널 키. 받은 키는 [KEY] 로 출력한다. 'q' 는 ESC 와 같다.
    흐름: 04/05/06 이 cv2.waitKey 대신 부른다 (waitKey 는 창을 다시 그리는 역할도 하므로 항상 부름).
    """
    k = cv2.waitKey(max(1, int(wait_ms))) & 0xFF
    src = "window"
    if k == 255:
        try:
            k, src = _term_keys.get_nowait(), "terminal"
        except queue.Empty:
            return 255
    if k in (ord("q"), ord("Q")):
        k = 27
    if k >= 128:                          # 한글 입력 상태에서 누른 키 → 깨진 글자
        notice("Korean input mode? Press Han/Eng key to switch to English, then use SPACE / L / ESC")
    log(f"[KEY] {KEY_NAMES.get(k, repr(chr(k)))} ({src})")
    return k
