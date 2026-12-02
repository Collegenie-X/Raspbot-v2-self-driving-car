#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[5일차 ①] 신호등 · 주차 · 장애물 최종 주행 — 스레드/이벤트 "없는" 버전 (단일 while 루프)

  04_drive_onnx.py 의 구조(카메라 → N프레임마다 YOLO → 차선 히스토그램 → 모터)를 그대로 두고
  미션 판단만 day5_common.MissionFSM 으로 바꿨습니다.

  한 루프 안에서 순서대로:
    ① cap.read()          (카메라 기다림)
    ② YOLO 추론 (every N)   (100~200ms 동안 모터 명령 못 바꿈)  ← 한계 1
    ③ 확인기 → FSM
    ④ 부저 ON + 끌 시각 기록  ([FIX-5] sleep 없음)
    ⑤ 차선(LaneDecider) + 모터
  → 06_day5_thread.py 와 비교해 보세요.

  04_drive_onnx.py 와 같은 주행 버그 수정 적용 ([FIX-번호] 검색):
    FIX-1~4 day5_common.LaneDecider (비율 정규화 · 정면 벽 · 회전 유지 · 랜덤 1회)
    FIX-5 논블로킹 부저   FIX-8 카메라 버퍼 1   FIX-9 프레임 실패 시 정지 후 재시도

실행:
  python3 05_day5_basic.py --model models/day5.onnx            # 실기 (SPACE 로 모터 ON)
  python3 05_day5_basic.py --model models/day5.onnx --mock     # 라즈봇 없이 (PC 웹캠)
  python3 05_day5_basic.py --model models/day5.onnx --mock --video test.mp4
  python3 05_day5_basic.py --selftest                          # 하드웨어·모델 없이 FSM 점검
키: SPACE 모터 ON/OFF, P 일시정지, S 스냅샷, ESC 종료
"""
import argparse
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import day5_common as dc  # noqa: E402

ap = argparse.ArgumentParser(description="5일차 최종 주행 (스레드 없음)")
ap.add_argument("--model", default=str(HERE / "models" / "day5.onnx"))
ap.add_argument("--every", type=int, default=2, help="N 프레임마다 YOLO")
ap.add_argument("--conf", type=float, default=0.45)
ap.add_argument("--mock", action="store_true", help="Raspbot 없이 실행")
ap.add_argument("--video", default=None, help="카메라 대신 영상 파일")
ap.add_argument("--no-show", action="store_true")
ap.add_argument("--selftest", action="store_true")
ARGS = ap.parse_args()

if ARGS.selftest:
    sys.exit(0 if dc.selftest() else 1)

import cv2  # noqa: E402

cfg = dc.Day5Config(conf=ARGS.conf)

# ---------- [체크 1] 모델 ----------
model_path = Path(ARGS.model).expanduser()
if not model_path.exists():
    sys.exit(f"[ERROR] 모델 없음: {model_path}\n  PC 에서 yolo export model=best.pt format=onnx imgsz=320 후 복사")
det = dc.OnnxDetector(model_path)
print(f"[MODEL] {model_path.name} imgsz={det.size} classes={det.names}")
for w in dc.check_model_classes(det.names):
    print("[WARN]", w)

# ---------- [체크 2] 하드웨어 / 카메라 ----------
bot = dc.open_bot(ARGS.mock)
cap = cv2.VideoCapture(ARGS.video if ARGS.video else 0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)   # [FIX-8]
ok, frame = cap.read()
if not ok:
    sys.exit("[ERROR] 카메라/영상에서 프레임을 읽지 못함")
print(f"[CAM] {frame.shape[1]}x{frame.shape[0]}")

bot.Ctrl_Servo(1, cfg.pan)
bot.Ctrl_Servo(2, cfg.tilt_drive)
motor_on, paused = False, False


def set_wheels(w):
    w = w if (w and motor_on and not paused) else (0, 0, 0, 0)
    for i, s in enumerate(w):
        bot.Ctrl_Muto(i, int(max(-255, min(255, s))))


class BeepPlayer:
    """[FIX-5] 부저 패턴을 루프 틱마다 진행 (time.sleep 없음 → 화면·판단이 멈추지 않음)."""

    def __init__(self):
        self.steps, self.until = [], 0.0

    def play(self, pattern):
        self.steps = list(pattern) + [(False, 0.0)]
        self.until = 0.0
        self.tick(time.time())

    def tick(self, now):
        while self.steps and now >= self.until:
            on, dur = self.steps.pop(0)
            bot.Ctrl_BEEP_Switch(1 if on else 0)
            self.until = now + dur


beeper = BeepPlayer()
lane = dc.LaneDecider()          # [FIX-1~4] 상태를 가진 차선 판단기


fsm, confirmer = dc.MissionFSM(cfg), dc.Confirmer(cfg)
dets, det_frame, det_time, infer_ms = {}, 0, 0.0, 0.0
frame_count, fps, t_fps = 0, 0.0, time.time()
read_fail = 0

try:
    while True:
        ok, frame = cap.read()
        if not ok:
            # [FIX-9] 한 번 실패로 종료하지 않음 — 정지 후 재시도 (영상 파일은 끝나면 종료)
            read_fail += 1
            set_wheels(None)
            if ARGS.video or read_fail >= 30:
                print("[CAM] 프레임 없음 → 종료")
                break
            time.sleep(0.03)
            continue
        read_fail = 0
        frame_count += 1
        now = time.time()
        beeper.tick(now)

        # ② YOLO (N 프레임마다, 이 동안 제어 멈춤)
        events = set()
        if frame_count % ARGS.every == 0:
            t0 = time.time()
            raw = det.predict(frame, conf=cfg.conf, iou=cfg.iou)
            infer_ms = (time.time() - t0) * 1000
            h, w = frame.shape[:2]
            dets = dc.to_dets(raw, w, h, cfg)
            det_frame += 1
            det_time = now
            events = set(confirmer.update(dc.presence(dets, cfg)))
            if events:
                print(f"[EVENT] {sorted(events)}  ({infer_ms:.0f}ms)")
        # [체크 3] 오래된 검출은 사용 안 함
        fresh = dets if now - det_time <= cfg.max_det_age_s else {}

        # ③ FSM
        cmd = fsm.step(events, fresh, now, det_frame)

        # ④ 명령 실행
        if cmd.tilt is not None:
            bot.Ctrl_Servo(2, min(cmd.tilt, 110))
        if cmd.beep:
            beeper.play(cmd.beep)     # [FIX-5] 논블로킹
        if cmd.use_lane:
            binary, _ = dc.lane_binary(frame)
            direction, wall = lane.step(binary, now)
            if wall and motor_on:
                beeper.play(dc.BEEP_SHORT)
            set_wheels(dc.direction_to_wheels(direction, *cmd.lane_speed))
        else:
            lane.reset()              # 미션 중(정지·추적)에는 차선 상태 초기화
            set_wheels(cmd.wheels)

        # 화면
        if frame_count % 10 == 0:
            fps = 10 / (time.time() - t_fps)
            t_fps = time.time()
        if not ARGS.no_show:
            info = f"FPS {fps:.1f} YOLO {infer_ms:.0f}ms motor {'ON' if motor_on else 'OFF'}"
            cv2.imshow("day5 basic", dc.draw(frame, fresh, fsm.state, cmd.note, info))
            key = cv2.waitKey(1) & 0xFF
            if key == 27:
                break
            if key == 32:
                motor_on = not motor_on
                print("Motor", "ON" if motor_on else "OFF")
            if key == ord("p"):
                paused = not paused
            if key == ord("s"):
                os.makedirs(HERE / "snapshots", exist_ok=True)
                cv2.imwrite(str(HERE / "snapshots" / time.strftime("day5_%H%M%S.png")), frame)
except KeyboardInterrupt:
    pass
finally:
    for i in range(4):
        bot.Ctrl_Muto(i, 0)
    bot.Ctrl_BEEP_Switch(0)
    bot.Ctrl_Servo(1, 90)
    bot.Ctrl_Servo(2, 25)
    cap.release()
    cv2.destroyAllWindows()
    print("[END] FSM log:", " | ".join(fsm.log[-20:]))
