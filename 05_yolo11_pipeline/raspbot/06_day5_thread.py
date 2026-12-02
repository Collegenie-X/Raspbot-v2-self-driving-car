#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[5일차 ②] 신호등 · 주차 · 장애물 최종 주행 — threading + threading.Event 버전

  CameraThread : 최신 프레임 1장만 유지              (카메라 대기가 제어를 막지 않음)
  YoloThread   : 최신 프레임 추론 → 확인기 → Event.set() (추론 지연이 제어를 막지 않음)
  BeepThread   : Queue 로 받은 패턴 재생                  (삐익이 제어를 막지 않음)
  Main(제어)   : Event 를 모아 FSM.step() → 차선/모터/서보 (~40Hz)

  04_drive_onnx.py 와 같은 주행 버그 수정 적용 ([FIX-번호] 검색):
    FIX-1~4 day5_common.LaneDecider   FIX-5 BeepThread(원래 논블로킹)
    FIX-8 카메라 버퍼 1               FIX-9 카메라 연속 실패 시 정지 후 재시도

  Event 규칙:  set() 은 YoloThread 만, clear() 는 Main 만  → 경쟁 상태 없음
  I2C 규칙  :  모터/서보/부저 모두 hw_lock 안에서만        → 버스 충돌 없음

실행:
  python3 06_day5_thread.py --model models/day5.onnx
  python3 06_day5_thread.py --model models/day5.onnx --mock [--video test.mp4]
  python3 06_day5_thread.py --selftest
키: SPACE 모터 ON/OFF, P 일시정지, S 스냅샷, ESC 종료
"""
import argparse
import os
import queue
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import day5_common as dc  # noqa: E402

ap = argparse.ArgumentParser(description="5일차 최종 주행 (thread + event)")
ap.add_argument("--model", default=str(HERE / "models" / "day5.onnx"))
ap.add_argument("--conf", type=float, default=0.45)
ap.add_argument("--mock", action="store_true")
ap.add_argument("--video", default=None)
ap.add_argument("--no-show", action="store_true")
ap.add_argument("--hz", type=float, default=40.0, help="제어 루프 주기")
ap.add_argument("--selftest", action="store_true")
ARGS = ap.parse_args()

if ARGS.selftest:
    sys.exit(0 if dc.selftest() else 1)

import cv2  # noqa: E402

cfg = dc.Day5Config(conf=ARGS.conf)
EVENT_NAMES = ("red", "green", "car", "oo", "xx", "tlight", "tl_cut")


# ============================================================
# 공유 상태
# ============================================================
class Shared:
    def __init__(self):
        self.stop = threading.Event()                          # 전체 종료
        self.ev = {n: threading.Event() for n in EVENT_NAMES}  # YOLO → 제어
        self.frame_lock = threading.Lock()
        self.frame, self.frame_id, self.frame_time = None, 0, 0.0
        self.det_lock = threading.Lock()
        self.dets, self.det_id, self.det_time, self.infer_ms = {}, 0, 0.0, 0.0
        self.hw_lock = threading.Lock()                        # I2C 직렬화
        self.beep_q = queue.Queue()
        self.errors = queue.Queue()                            # 스레드 예외 전달

    def get_frame(self):
        with self.frame_lock:
            return (None if self.frame is None else self.frame.copy()), self.frame_id

    def get_dets(self):
        with self.det_lock:
            return dict(self.dets), self.det_id, self.det_time, self.infer_ms


class Worker(threading.Thread):
    """예외가 나면 조용히 죽지 않고 Main 에 알리고 전체 종료."""

    def __init__(self, sh, name):
        super().__init__(daemon=True, name=name)
        self.sh = sh

    def run(self):
        try:
            self.loop()
        except Exception as e:  # noqa: BLE001
            self.sh.errors.put(f"{self.name}: {e!r}")
            self.sh.stop.set()


class CameraThread(Worker):
    def __init__(self, sh, cap):
        super().__init__(sh, "camera")
        self.cap = cap

    def loop(self):
        fails = 0
        while not self.sh.stop.is_set():
            ok, frame = self.cap.read()
            if not ok:
                fails += 1                           # [FIX-9] 바로 죽지 않고 재시도
                if fails > 50:                       # [체크] 카메라 끊김
                    raise RuntimeError("camera read failed 50x")
                time.sleep(0.02)
                continue
            fails = 0
            with self.sh.frame_lock:
                self.sh.frame, self.sh.frame_id = frame, self.sh.frame_id + 1
                self.sh.frame_time = time.time()
            if ARGS.video:
                time.sleep(1 / 30)                   # 영상 파일은 실제 속도로


class YoloThread(Worker):
    def __init__(self, sh, det):
        super().__init__(sh, "yolo")
        self.det = det
        self.confirmer = dc.Confirmer(cfg)

    def loop(self):
        last = -1
        while not self.sh.stop.is_set():
            frame, fid = self.sh.get_frame()
            if frame is None or fid == last:        # 같은 프레임 두 번 추론하지 않음
                time.sleep(0.003)
                continue
            last = fid
            t0 = time.time()
            raw = self.det.predict(frame, conf=cfg.conf, iou=cfg.iou)
            ms = (time.time() - t0) * 1000
            h, w = frame.shape[:2]
            dets = dc.to_dets(raw, w, h, cfg)
            with self.sh.det_lock:
                self.sh.dets, self.sh.det_time, self.sh.infer_ms = dets, time.time(), ms
                self.sh.det_id += 1
            for name in self.confirmer.update(dc.presence(dets, cfg)):
                self.sh.ev[name].set()               # ★ 이벤트 발생
                print(f"[EVENT] {name} ({ms:.0f}ms)")


class BeepThread(Worker):
    def __init__(self, sh, bot):
        super().__init__(sh, "beep")
        self.bot = bot

    def loop(self):
        while not self.sh.stop.is_set():
            try:
                pattern = self.sh.beep_q.get(timeout=0.1)
            except queue.Empty:
                continue
            for on, dur in pattern:
                with self.sh.hw_lock:
                    self.bot.Ctrl_BEEP_Switch(1 if on else 0)
                if self.sh.stop.wait(dur):           # 종료 요청 시 즉시 빠져나옴
                    break
            with self.sh.hw_lock:
                self.bot.Ctrl_BEEP_Switch(0)


# ============================================================
# 준비 + 체크
# ============================================================
model_path = Path(ARGS.model).expanduser()
if not model_path.exists():
    sys.exit(f"[ERROR] 모델 없음: {model_path}")
detector = dc.OnnxDetector(model_path)
print(f"[MODEL] {model_path.name} imgsz={detector.size} classes={detector.names}")
for w in dc.check_model_classes(detector.names):
    print("[WARN]", w)

bot = dc.open_bot(ARGS.mock)
cap = cv2.VideoCapture(ARGS.video if ARGS.video else 0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)              # [FIX-8] 드라이버 버퍼 최소화 (지연 감소)
if not cap.isOpened():
    sys.exit("[ERROR] 카메라 열기 실패")

sh = Shared()
with sh.hw_lock:
    bot.Ctrl_Servo(1, cfg.pan)
    bot.Ctrl_Servo(2, cfg.tilt_drive)

motor_on, paused = False, False


def set_wheels(w):
    w = w if (w and motor_on and not paused) else (0, 0, 0, 0)
    with sh.hw_lock:
        for i, s in enumerate(w):
            bot.Ctrl_Muto(i, int(max(-255, min(255, s))))


def collect_events():
    """set 된 Event 를 모으고 clear (소비). 제어 스레드만 호출."""
    got = set()
    for n, e in sh.ev.items():
        if e.is_set():
            e.clear()
            got.add(n)
    return got


# ============================================================
# 메인 제어 루프
# ============================================================
threads = [CameraThread(sh, cap), YoloThread(sh, detector), BeepThread(sh, bot)]
for t in threads:
    t.start()

fsm = dc.MissionFSM(cfg)
lane = dc.LaneDecider()          # [FIX-1~4] 상태를 가진 차선 판단기
period = 1.0 / ARGS.hz
loop_n, t_fps, ctrl_hz = 0, time.time(), 0.0
last_frame_id = -1
sh.beep_q.put(dc.BEEP_DOUBLE)

try:
    while not sh.stop.is_set():
        t_loop = time.time()
        frame, fid = sh.get_frame()
        if frame is None:
            time.sleep(0.01)
            continue
        dets, det_id, det_time, infer_ms = sh.get_dets()
        now = time.time()
        stale = now - det_time > cfg.max_det_age_s
        fresh = {} if stale else dets                    # [체크] 오래된 검출 무시

        # [FIX-9] 카메라가 0.3초 이상 새 프레임을 못 주면 '옛 화면'으로 달리지 않고 정지
        if now - sh.frame_time > 0.3:
            set_wheels(None)
            time.sleep(0.01)
            continue

        events = collect_events()
        cmd = fsm.step(events, fresh, now, det_id)

        if cmd.tilt is not None:
            with sh.hw_lock:
                bot.Ctrl_Servo(2, min(cmd.tilt, 110))
        if cmd.beep:
            sh.beep_q.put(cmd.beep)                      # 논블로킹!
        if cmd.use_lane:
            if fid != last_frame_id:                     # 새 프레임일 때만 차선 계산
                binary, _ = dc.lane_binary(frame)
                direction, wall = lane.step(binary, now)
                if wall and motor_on:
                    sh.beep_q.put(dc.BEEP_SHORT)
                set_wheels(dc.direction_to_wheels(direction, *cmd.lane_speed))
        else:
            lane.reset()                                 # 미션 중에는 차선 상태 초기화
            set_wheels(cmd.wheels)
        last_frame_id = fid

        loop_n += 1
        if loop_n % 20 == 0:
            ctrl_hz = 20 / (time.time() - t_fps)
            t_fps = time.time()
        if not ARGS.no_show:
            info = (f"CTRL {ctrl_hz:.0f}Hz YOLO {infer_ms:.0f}ms "
                    f"{'STALE ' if stale else ''}motor {'ON' if motor_on else 'OFF'}")
            cv2.imshow("day5 thread", dc.draw(frame, fresh, fsm.state, cmd.note, info))
            key = cv2.waitKey(1) & 0xFF
            if key == 27:
                break
            if key == 32:
                motor_on = not motor_on
                print("Motor", "ON" if motor_on else "OFF")
                if not motor_on:
                    set_wheels(None)
            if key == ord("p"):
                paused = not paused
            if key == ord("s"):
                os.makedirs(HERE / "snapshots", exist_ok=True)
                cv2.imwrite(str(HERE / "snapshots" / time.strftime("day5t_%H%M%S.png")), frame)

        # [체크] 스레드 살아있는지
        if not all(t.is_alive() for t in threads):
            print("[ERROR] worker thread died")
            break
        time.sleep(max(0.0, period - (time.time() - t_loop)))
except KeyboardInterrupt:
    pass
finally:
    sh.stop.set()
    while not sh.errors.empty():
        print("[THREAD ERROR]", sh.errors.get())
    for t in threads:
        t.join(timeout=1.0)
    with sh.hw_lock:
        for i in range(4):
            bot.Ctrl_Muto(i, 0)
        bot.Ctrl_BEEP_Switch(0)
        bot.Ctrl_Servo(1, 90)
        bot.Ctrl_Servo(2, 25)
    cap.release()
    cv2.destroyAllWindows()
    print("[END] FSM log:", " | ".join(fsm.log[-20:]))
