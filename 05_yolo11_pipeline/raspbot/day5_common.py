# -*- coding: utf-8 -*-
"""
[5일차 공통 모듈] 05_day5_basic.py(스레드 X)와 06_day5_thread.py(스레드+이벤트)가 같이 쓰는 부품

  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐
  │ OnnxDetector │  │ Confirmer    │  │ lane_*       │  │ MissionFSM   │
  │ (04번 그대로)│→ │ N프레임 확인 │  │ (04번 히스토 │  │ 미션 판단    │
  │ YOLO11 .onnx │  │ + 면적 필터  │  │  그램 주행)  │  │ (순수 로직)  │
  └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘
                                                         │
                                       Command(left, right, pitch, beep)

MissionFSM 은 하드웨어를 직접 건드리지 않고 "명령(Command)" 만 돌려준다.
→ 두 버전은 '언제 / 어느 스레드에서' 이 FSM 을 부르느냐만 다르다.
→ 하드웨어 없이도 --selftest 로 시나리오 점검이 가능하다.

클래스 (YOLO11 학습 시 data.yaml 의 names)
  car   : 장애물          → 삐익 + 정지 → 사라지면 출발
  green : 초록불          → 출발
  oo    : 주차 O          → tracking → 가까우면 주차 완료
  red   : 빨간불          → 삐익 + 정지 → green 대기
  xx    : 주차 X          → 따라가지 않고 반대로 피함
  tlight: (선택) 신호등 몸체/하단 → 고개 들기 트리거
"""

from __future__ import annotations

import ast
import random
import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

# ============================================================
# 0. 설정값 (트랙에서 실측하여 조정)
# ============================================================
REQUIRED_CLASSES = ("car", "green", "oo", "red", "xx")
OPTIONAL_CLASSES = ("tlight",)


@dataclass
class Day5Config:
    # --- YOLO ---
    conf: float = 0.45
    iou: float = 0.5
    confirm: Dict[str, int] = field(default_factory=lambda: {
        "red": 2, "green": 2, "car": 2, "oo": 3, "xx": 3, "tlight": 2, "tl_cut": 2})
    release: int = 2                       # 이 프레임 수만큼 안 보이면 '사라짐'
    min_area: Dict[str, float] = field(default_factory=lambda: {
        "red": 0.0008, "green": 0.0008, "car": 0.03, "oo": 0.02, "xx": 0.015, "tlight": 0.004})
    max_det_age_s: float = 0.6             # 이보다 오래된 검출 결과는 무시 (지연 체크)

    # --- 서보 (Ctrl_Servo 2번 = 상하, 클수록 위) ---
    pan: int = 95
    tilt_drive: int = 0                    # 04번 기본값과 동일 (차선 위주)
    tilt_look_up: int = 45                 # 신호등 확인용
    servo_settle_s: float = 0.4
    look_up_votes: int = 5
    look_up_timeout_s: float = 3.0
    top_edge_px: int = 4                   # bbox 위쪽이 이 픽셀 이내 → '잘렸다'

    # --- 주행 (04번 기본값) ---
    speed_up: int = 15
    speed_down: int = 8
    park_speed: int = 12
    park_gain: float = 14.0                # center_x(-1~1) → 좌우 속도 차
    xx_avoid_gain: float = 8.0

    # --- 미션 ---
    red_timeout_s: float = 30.0
    green_ignore_red_s: float = 3.0
    car_min_stop_s: float = 1.5
    car_resume_delay_s: float = 1.0        # car 사라진 뒤 출발까지
    car_timeout_s: float = 10.0
    car_cooldown_s: float = 4.0
    park_done_area: float = 0.18
    park_done_bottom: float = 0.92
    park_lost_s: float = 1.0


BEEP_LONG = [(True, 0.6)]
BEEP_SHORT = [(True, 0.15)]
BEEP_DOUBLE = [(True, 0.15), (False, 0.1), (True, 0.15)]
BEEP_PARKED = BEEP_DOUBLE + [(False, 0.25)] + BEEP_DOUBLE


# ============================================================
# 1. 검출 결과 자료형
# ============================================================
@dataclass
class Det:
    name: str
    conf: float
    box: Tuple[float, float, float, float]   # x1, y1, x2, y2 (픽셀)
    area: float                              # 화면 대비 면적비 0~1
    cx: float                                # 중심 x (-1 왼쪽 ~ +1 오른쪽)
    bottom: float                            # bbox 하단 위치 (0 위 ~ 1 아래)


def to_dets(raw, w: int, h: int, cfg: Day5Config) -> Dict[str, Det]:
    """OnnxDetector.predict 결과 → 클래스별 '가장 큰' 박스 1개 (면적 필터 적용)."""
    out: Dict[str, Det] = {}
    for name, conf, (x1, y1, x2, y2) in raw:
        name = name.lower()
        area = max(0.0, x2 - x1) * max(0.0, y2 - y1) / float(w * h)
        if area < cfg.min_area.get(name, 0.0):
            continue
        d = Det(name, conf, (x1, y1, x2, y2), area, ((x1 + x2) / 2 - w / 2) / (w / 2), y2 / h)
        if name not in out or d.area > out[name].area:
            out[name] = d
    return out


def is_traffic_light_cut(dets: Dict[str, Det], cfg: Day5Config) -> bool:
    """카메라가 아래를 봐서 신호등 위쪽이 잘렸는지 판단.
       ① red/green 박스 윗변이 화면 맨 위에 붙어 있음
       ② 램프는 없고 신호등 몸체(tlight)만 보임"""
    for n in ("red", "green"):
        if n in dets and dets[n].box[1] <= cfg.top_edge_px:
            return True
    return "tlight" in dets and "red" not in dets and "green" not in dets


# ============================================================
# 2. YOLO11 ONNX 검출기 (04_drive_onnx.py 와 동일)
# ============================================================
class OnnxDetector:
    def __init__(self, path):
        import onnxruntime as ort
        self.sess = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        inp = self.sess.get_inputs()[0]
        self.input_name = inp.name
        self.size = int(inp.shape[2]) if isinstance(inp.shape[2], int) else 320
        meta = self.sess.get_modelmeta().custom_metadata_map
        self.names = ast.literal_eval(meta["names"]) if "names" in meta else {}

    def predict(self, frame, conf=0.5, iou=0.5):
        h, w = frame.shape[:2]
        r = min(self.size / h, self.size / w)
        nw, nh = round(w * r), round(h * r)
        px, py = (self.size - nw) / 2, (self.size - nh) / 2
        img = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_LINEAR)
        img = cv2.copyMakeBorder(img, round(py - 0.1), round(py + 0.1), round(px - 0.1),
                                 round(px + 0.1), cv2.BORDER_CONSTANT, value=(114, 114, 114))
        blob = img[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255.0
        out = self.sess.run(None, {self.input_name: np.ascontiguousarray(blob)})[0][0].T
        scores = out[:, 4:]
        cls = scores.argmax(1)
        sc = scores[np.arange(len(cls)), cls]
        keep = sc >= conf
        out, cls, sc = out[keep], cls[keep], sc[keep]
        if not len(sc):
            return []
        cx, cy, bw, bh = out[:, 0], out[:, 1], out[:, 2], out[:, 3]
        boxes = np.stack([(cx - bw / 2 - px) / r, (cy - bh / 2 - py) / r,
                          (cx + bw / 2 - px) / r, (cy + bh / 2 - py) / r], 1)
        keep = self.nms(boxes, sc, iou)
        boxes[:, [0, 2]] = boxes[:, [0, 2]].clip(0, w)
        boxes[:, [1, 3]] = boxes[:, [1, 3]].clip(0, h)
        return [(self.names.get(int(cls[i]), str(cls[i])), float(sc[i]), boxes[i].tolist())
                for i in keep]

    @staticmethod
    def nms(boxes, scores, iou):
        area = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
        order, keep = scores.argsort()[::-1], []
        while len(order):
            i, rest = order[0], order[1:]
            keep.append(i)
            xx1 = np.maximum(boxes[i, 0], boxes[rest, 0])
            yy1 = np.maximum(boxes[i, 1], boxes[rest, 1])
            xx2 = np.minimum(boxes[i, 2], boxes[rest, 2])
            yy2 = np.minimum(boxes[i, 3], boxes[rest, 3])
            inter = (xx2 - xx1).clip(0) * (yy2 - yy1).clip(0)
            order = rest[inter / (area[i] + area[rest] - inter + 1e-9) <= iou]
        return keep


def check_model_classes(names: Dict[int, str]) -> List[str]:
    """[체크] 모델 클래스가 5일차 미션과 맞는지 확인. 경고 문자열 목록을 돌려준다."""
    have = {str(v).lower() for v in names.values()}
    warns = []
    missing = [c for c in REQUIRED_CLASSES if c not in have]
    if missing:
        warns.append(f"모델에 필수 클래스 없음: {missing} (현재: {sorted(have)}) → 해당 미션은 동작하지 않음")
    if "tlight" not in have:
        warns.append("tlight 클래스 없음 → 신호등 잘림은 'red/green 박스가 화면 위에 붙음' 으로만 판단")
    extra = have - set(REQUIRED_CLASSES) - set(OPTIONAL_CLASSES)
    if extra:
        warns.append(f"미션과 무관한 클래스(무시됨): {sorted(extra)}")
    return warns


# ============================================================
# 3. 연속 N 프레임 확인기 (오탐 1프레임으로 급정지하지 않도록)
# ============================================================
class Confirmer:
    """present 가 N번 연속이면 rising-edge 로 한 번만 True. release 프레임 사라지면 재무장."""

    def __init__(self, cfg: Day5Config) -> None:
        self.cfg = cfg
        self.hit: Counter = Counter()
        self.miss: Counter = Counter()
        self.armed: Dict[str, bool] = {}

    def update(self, present: Dict[str, bool]) -> List[str]:
        fired = []
        for name, p in present.items():
            if p:
                self.hit[name] += 1
                self.miss[name] = 0
            else:
                self.hit[name] = 0
                self.miss[name] += 1
                if self.miss[name] >= self.cfg.release:
                    self.armed[name] = True
            if p and self.armed.get(name, True) and self.hit[name] >= self.cfg.confirm.get(name, 2):
                self.armed[name] = False
                fired.append(name)
        return fired


def presence(dets: Dict[str, Det], cfg: Day5Config) -> Dict[str, bool]:
    p = {n: (n in dets) for n in ("red", "green", "car", "oo", "xx", "tlight")}
    p["tl_cut"] = is_traffic_light_cut(dets, cfg)
    return p


# ============================================================
# 4. 차선 주행 (04_drive_onnx.py 의 히스토그램 3등분 방식, 로그/시각화 제거)
# ============================================================
def lane_binary(frame, detect_value=120, roi_top=695, roi_bottom=812, rgb=(30, 40, 60)):
    h, w = frame.shape[:2]
    top_y = max(0, min(int(roi_top * h / 1000), h - 1))
    bot_y = max(0, min(int(roi_bottom * h / 1000), h - 1))
    if top_y >= bot_y:
        top_y = max(0, bot_y - 50)
    m = 10
    src = np.float32([[m, bot_y], [w - m, bot_y], [w - m, top_y], [m, top_y]])
    dst = np.float32([[0, 240], [320, 240], [320, 0], [0, 0]])
    warped = cv2.warpPerspective(frame, cv2.getPerspectiveTransform(src, dst), (320, 240))
    r, g, b = (x / 100.0 for x in rgb)
    gray = cv2.addWeighted(cv2.addWeighted(warped[:, :, 2], r, warped[:, :, 1], g, 0), 1.0,
                           warped[:, :, 0], b, 0)
    hsv = cv2.cvtColor(warped, cv2.COLOR_BGR2HSV)
    red = cv2.inRange(hsv, (0, 70, 50), (10, 255, 255)) | cv2.inRange(hsv, (170, 70, 50), (180, 255, 255))
    _, g1 = cv2.threshold(gray, max(detect_value - 30, 80), 255, cv2.THRESH_BINARY)
    _, g2 = cv2.threshold(gray, 50, 255, cv2.THRESH_BINARY)
    mask = cv2.bitwise_or(red, cv2.bitwise_and(g1, g2))
    k = np.ones((3, 3), np.uint8)
    mask = cv2.morphologyEx(cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k), cv2.MORPH_OPEN, k)
    return mask, src


class LaneDecider:
    """04_drive_onnx.py 의 decide_direction + [FIX-1~4] 를 그대로 옮긴 차선 방향 판단기 (상태 보유).

      FIX-1 비율 = 진짜 선 픽셀 비율 (행 수까지 나눔)
      FIX-2 중앙 막힘 + 좌우 비슷 = '정면 벽' → 회피 방향을 wall_hold_s 동안 고정 (직진 돌진 금지)
      FIX-3 회전을 시작하면 turn_hold 프레임 동안 유지 (좌우 떨림 방지)
      FIX-4 막다른 길 랜덤은 한 번만 (직전 회전 방향 우선)
    step() 은 (direction, wall_started) 를 돌려준다. wall_started=True 이면 호출 측이 삑 1번.
    """

    def __init__(self, direction_threshold=35000, up_threshold=220000, center_clear=0.2,
                 turn_hold=4, wall_hold_s=0.8):
        self.direction_threshold = direction_threshold
        self.up_threshold = up_threshold
        self.center_clear = center_clear
        self.turn_hold = turn_hold
        self.wall_hold_s = wall_hold_s
        self.reset()

    def reset(self):
        self.last, self.hold, self.wall_dir, self.wall_until = "UP", 0, None, 0.0

    @staticmethod
    def analyze(binary):
        hist = np.sum(binary, axis=0)
        n, rows = len(hist), binary.shape[0]
        a, b = n // 3, 2 * n // 3
        L, C, R = int(hist[:a].sum()), int(hist[a:b].sum()), int(hist[b:].sum())
        full = rows * 255.0
        return L, C, R, L / max(1, a * full), C / max(1, (b - a) * full), R / max(1, (n - b) * full)

    def _set(self, d):
        if d != "UP" and d != self.last:
            self.hold = self.turn_hold
        self.last = d
        return d

    def step(self, binary, now=None):
        now = time.time() if now is None else now
        L, C, R, lr, cr, rr = self.analyze(binary)
        clear = cr < self.center_clear
        if self.wall_dir and now < self.wall_until and not clear:
            return self._set(self.wall_dir), False
        if clear:
            self.wall_dir = None
        if abs(R - L) > self.direction_threshold:
            return self._set("LEFT" if R > L else "RIGHT"), False
        if self.hold > 0 and self.last in ("LEFT", "RIGHT") and not clear:
            self.hold -= 1
            return self._set(self.last), False
        self.hold = 0
        if clear:
            return self._set("UP"), False
        if (L + R) // 2 > self.up_threshold or L == R:
            started = self.wall_dir is None
            if started:
                self.wall_dir = self.last if self.last in ("LEFT", "RIGHT") else random.choice(["LEFT", "RIGHT"])
                print(f"[LANE] wall ahead (C {cr:.2f}) -> {self.wall_dir}")
            self.wall_until = now + self.wall_hold_s
            return self._set(self.wall_dir), started
        return self._set("LEFT" if L < R else "RIGHT"), False


def lane_direction(binary, **kw) -> str:
    """상태 없는 1회 판단 (테스트용). 주행에는 LaneDecider 를 쓸 것."""
    return LaneDecider(**kw).step(binary)[0]


def direction_to_wheels(direction: str, up: int, down: int) -> Tuple[int, int, int, int]:
    """04번 control_car 와 같은 바퀴 배치 (FL, RL, FR, RR)."""
    if direction == "LEFT":
        return (-down, -down, up, up)
    if direction == "RIGHT":
        return (up, up, -down, -down)
    return (up, up, up, up)


# ============================================================
# 5. 미션 FSM (하드웨어 X, 시간·검출만 보고 명령 생성)
# ============================================================
LANE, RED_STOP, LOOK_UP_MOVE, LOOK_UP_VOTE, LOOK_DOWN, CAR_STOP, PARK_TRACK, PARKED = (
    "LANE", "RED_STOP", "LOOK_UP_MOVE", "LOOK_UP_VOTE", "LOOK_DOWN", "CAR_STOP", "PARK_TRACK", "PARKED")


@dataclass
class Command:
    wheels: Optional[Tuple[int, int, int, int]] = None   # None → 정지
    tilt: Optional[int] = None                           # None → 변경 없음
    beep: Optional[list] = None                          # 부저 패턴
    use_lane: bool = False                               # True → 차선 주행 결과로 wheels 채움
    lane_speed: Tuple[int, int] = (0, 0)
    note: str = ""


class MissionFSM:
    """events: 이번 틱에 '확정' 된 이벤트 이름 집합, dets: 최신 검출(신선도 체크 후)."""

    def __init__(self, cfg: Day5Config) -> None:
        self.cfg = cfg
        self.state = LANE
        self.t_state = 0.0
        self.ignore_red_until = 0.0
        self.car_cooldown_until = 0.0
        self.car_last_seen = 0.0
        self.oo_last_seen = 0.0
        self.votes: Counter = Counter()
        self.vote_frame = -1
        self.after_look = LANE
        self.log: List[str] = []

    def _go(self, s: str, now: float) -> None:
        self.log.append(f"{self.state}->{s}")
        print(f"[FSM] {self.state} -> {s}")
        self.state, self.t_state = s, now

    def step(self, events: set, dets: Dict[str, Det], now: float, det_frame: int = 0) -> Command:
        c = self.cfg
        st = self.state

        # ---------- 최우선: 장애물 ----------
        if st in (LANE, PARK_TRACK) and "car" in events and now >= self.car_cooldown_until:
            self.car_last_seen = now
            self._go(CAR_STOP, now)
            return Command(beep=BEEP_LONG, note="CAR! stop")

        if st == LANE:
            if "tl_cut" in events and now >= self.ignore_red_until:
                self._go(LOOK_UP_MOVE, now)
                return Command(tilt=c.tilt_look_up, note="traffic light cut → look up")
            if "red" in events and now >= self.ignore_red_until:
                self._go(RED_STOP, now)
                return Command(beep=BEEP_LONG, note="RED stop")
            if "oo" in events:
                self.oo_last_seen = now
                self._go(PARK_TRACK, now)
                return Command(beep=BEEP_SHORT, note="O found → park")
            cmd = Command(use_lane=True, lane_speed=(c.speed_up, c.speed_down))
            xx = dets.get("xx")
            if xx is not None and xx.area > 0.03:      # X 가 가까우면 반대쪽으로 바이어스
                cmd.note = "avoid XX"
                cmd.lane_speed = (c.speed_up, c.speed_down)
                bias = int(c.xx_avoid_gain * (1 if xx.cx >= 0 else -1))
                cmd.wheels = (c.speed_up - bias, c.speed_up - bias, c.speed_up + bias, c.speed_up + bias)
                cmd.use_lane = False
            return cmd

        if st == LOOK_UP_MOVE:                  # 서보가 움직이는 동안 정지, 흔들린 프레임 버림
            if now - self.t_state >= c.servo_settle_s:
                self.votes.clear()
                self.vote_frame = det_frame
                self._go(LOOK_UP_VOTE, now)
            return Command(note="settling")

        if st == LOOK_UP_VOTE:                  # 새 YOLO 결과마다 1표
            if det_frame > self.vote_frame:
                self.vote_frame = det_frame
                self.votes["red" if "red" in dets else "green" if "green" in dets else "none"] += 1
            total = sum(self.votes.values())
            if total >= c.look_up_votes or now - self.t_state > c.look_up_timeout_s:
                color = self.votes.most_common(1)[0][0] if total else "none"
                print(f"[LOOK_UP] votes={dict(self.votes)} → {color}")
                if color == "red":
                    self._go(RED_STOP, now)     # 고개 든 채로 green 대기
                    return Command(beep=BEEP_LONG, note="RED (looked up)")
                self.after_look = LANE
                self._go(LOOK_DOWN, now)
                return Command(tilt=c.tilt_drive, beep=BEEP_SHORT if color == "green" else None)
            return Command(note="voting")

        if st == LOOK_DOWN:
            if now - self.t_state >= c.servo_settle_s:
                self.ignore_red_until = now + c.green_ignore_red_s
                self._go(self.after_look, now)
            return Command(note="settling")

        if st == RED_STOP:
            timeout = now - self.t_state > c.red_timeout_s
            if "green" in events or timeout:
                print("[RED] GREEN → GO" if not timeout else "[RED] timeout → GO")
                self.after_look = LANE
                self._go(LOOK_DOWN, now)
                return Command(tilt=c.tilt_drive, beep=BEEP_SHORT)
            return Command(note="wait green")

        if st == CAR_STOP:
            if "car" in dets:
                self.car_last_seen = now
            held = now - self.t_state
            gone = now - self.car_last_seen >= c.car_resume_delay_s
            if (held >= c.car_min_stop_s and gone) or held >= c.car_timeout_s:
                self.car_cooldown_until = now + c.car_cooldown_s
                self._go(LANE, now)
                return Command(beep=BEEP_SHORT, note="car clear → go")
            return Command(note="car stop")

        if st == PARK_TRACK:
            oo = dets.get("oo")
            if oo is None:
                if now - self.oo_last_seen > c.park_lost_s:
                    self._go(LANE, now)
                    return Command(note="O lost")
                s = c.park_speed // 2
                return Command(wheels=(s, s, s, s), note="O briefly lost")
            self.oo_last_seen = now
            if oo.area >= c.park_done_area or oo.bottom >= c.park_done_bottom:
                self._go(PARKED, now)
                return Command(beep=BEEP_PARKED, note="PARKED")
            steer = c.park_gain * oo.cx
            if "xx" in dets:
                steer -= 0.5 * c.xx_avoid_gain * dets["xx"].cx
            speed = c.park_speed * max(0.5, 1.0 - oo.area / c.park_done_area)
            L, R = int(speed + steer), int(speed - steer)
            return Command(wheels=(L, L, R, R), note=f"track O cx={oo.cx:+.2f} area={oo.area:.3f}")

        return Command(note=st)   # PARKED


# ============================================================
# 6. 화면 그리기
# ============================================================
COLORS = {"red": (0, 0, 255), "green": (0, 200, 0), "car": (0, 140, 255),
          "oo": (255, 80, 40), "xx": (0, 220, 220), "tlight": (200, 200, 200)}


def draw(frame, dets: Dict[str, Det], state: str, note: str, info: str = ""):
    for d in dets.values():
        x1, y1, x2, y2 = map(int, d.box)
        col = COLORS.get(d.name, (255, 255, 255))
        cv2.rectangle(frame, (x1, y1), (x2, y2), col, 2)
        cv2.putText(frame, f"{d.name} {d.conf:.2f}", (x1, max(12, y1 - 4)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, col, 2)
    cv2.rectangle(frame, (0, 0), (frame.shape[1], 36), (0, 0, 0), -1)
    cv2.putText(frame, f"{state}  {note}"[:48], (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1)
    cv2.putText(frame, info[:52], (4, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
    return frame


# ============================================================
# 7. 하드웨어 래퍼 (실기 없으면 MockBot)
# ============================================================
class MockBot:
    def Ctrl_Muto(self, i, s): pass
    def Ctrl_Servo(self, i, a): print(f"[MOCK] servo{i}={a}")
    def Ctrl_BEEP_Switch(self, s): pass
    def Ctrl_WQ2812_ALL(self, s, m): pass


def open_bot(mock: bool):
    if mock:
        return MockBot()
    import os, sys
    sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib", "raspbot"))
    from Raspbot_Lib import Raspbot
    return Raspbot()


# ============================================================
# 8. 자체 점검 (하드웨어·모델 없이 FSM 시나리오 테스트)
# ============================================================
def _det(name, box, w=320, h=240, conf=0.9):
    return (name, conf, list(box))


def selftest() -> bool:
    """가짜 검출 시퀀스를 넣고 FSM 이 기대한 상태로 가는지 확인."""
    cfg = Day5Config()
    W, H = 320, 240
    ok = True

    def run(seq, dt=0.1):
        fsm, conf = MissionFSM(cfg), Confirmer(cfg)
        t = 0.0
        for i, raw in enumerate(seq):
            dets = to_dets(raw, W, H, cfg)
            ev = set(conf.update(presence(dets, cfg)))
            fsm.step(ev, dets, t, det_frame=i)
            t += dt
        return fsm

    def check(title, cond):
        nonlocal ok
        print(f"  {'PASS' if cond else 'FAIL'}  {title}")
        ok &= bool(cond)

    print("\n===== SELFTEST =====")
    red = _det("red", (150, 40, 170, 60))
    green = _det("green", (150, 40, 170, 60))
    red_cut = _det("red", (150, 0, 170, 14))
    car = _det("car", (100, 100, 220, 200))
    oo_far = _det("oo", (130, 120, 190, 160))
    oo_near = _det("oo", (90, 120, 230, 235))
    xx = _det("xx", (200, 120, 260, 160))

    f = run([[red]])
    check("red 1프레임만 → 오탐으로 보고 정지 안 함", f.state == LANE)
    f = run([[red], [red]])
    check("red 2프레임 연속 → RED_STOP", f.state == RED_STOP)
    f = run([[red]] * 3 + [[green]] * 2)
    check("red → green → LOOK_DOWN(출발 준비)", f.state == LOOK_DOWN)
    f = run([[red]] * 3 + [[green]] * 2 + [[]] * 6)
    check("green 후 settle 시간 지나면 LANE", f.state == LANE)
    f = run([[red]] * 3 + [[green]] * 2 + [[]] * 6 + [[red]] * 3)
    check("출발 직후 같은 red 재인식 무시", f.state == LANE)
    f = run([[red_cut]] * 2)
    check("신호등 위가 잘림 → LOOK_UP_MOVE", f.state == LOOK_UP_MOVE)
    f = run([[red_cut]] * 2 + [[]] * 5 + [[red]] * 6)
    check("고개 든 뒤 red 다수결 → RED_STOP", f.state == RED_STOP)
    f = run([[red_cut]] * 2 + [[]] * 5 + [[green]] * 6)
    check("고개 든 뒤 green 다수결 → LOOK_DOWN", f.state == LOOK_DOWN)
    f = run([[car]] * 2)
    check("car 2프레임 → CAR_STOP", f.state == CAR_STOP)
    f = run([[car]] * 2 + [[]] * 30)
    check("car 사라지고 delay 후 → LANE", f.state == LANE)
    f = run([[car]] * 2 + [[car]] * 200)
    check("car 계속 있어도 timeout 후 출발", f.state == LANE)
    f = run([[_det("car", (150, 110, 160, 118))]] * 3)
    check("멀리 있는 작은 car 는 무시(면적 필터)", f.state == LANE)
    f = run([[oo_far]] * 3)
    check("oo 3프레임 → PARK_TRACK", f.state == PARK_TRACK)
    f = run([[oo_far]] * 3 + [[oo_near]])
    check("oo 가까워짐 → PARKED", f.state == PARKED)
    f = run([[xx]] * 5)
    check("xx 만 보이면 주차 추적 안 함", f.state == LANE)
    f = run([[oo_far]] * 3 + [[]] * 15)
    check("oo 놓치면 LANE 복귀", f.state == LANE)
    f = run([[oo_far]] * 3 + [[oo_far, car]] * 2)
    check("주차 중에도 car 가 최우선", f.state == CAR_STOP)
    d = to_dets([red_cut], W, H, cfg)
    check("is_traffic_light_cut 판정", is_traffic_light_cut(d, cfg))
    w = check_model_classes({0: "dice"})
    check("dice 모델이면 클래스 경고", len(w) >= 1)
    w = check_model_classes({0: "car", 1: "green", 2: "oo", 3: "red", 4: "xx", 5: "tlight"})
    check("5일차 모델이면 경고 없음", len(w) == 0)
    blank = np.zeros((240, 320, 3), np.uint8)
    b, _ = lane_binary(blank)
    check("차선 검출 함수 동작(검정 화면 → UP)", lane_direction(b) == "UP")
    wall = np.zeros((240, 320), np.uint8); wall[:120, :] = 255   # [퀴즈] 정면 벽(위쪽 절반)
    ld = LaneDecider()
    seq = [ld.step(wall, now=i * 0.05) for i in range(10)]
    dirs = {d for d, _ in seq}
    check(f"FIX-2 정면 벽 → 직진 안 함, 방향 고정 {dirs}", "UP" not in dirs and len(dirs) == 1)
    check("FIX-2 정면 벽 삑은 처음 1번만", sum(1 for _, w in seq if w) == 1)
    ld = LaneDecider(); ld.last = "RIGHT"
    check("FIX-4 직전 RIGHT 였으면 벽에서도 RIGHT", ld.step(wall, 0)[0] == "RIGHT")
    check("FIX-1 center 비율 0~1", abs(LaneDecider.analyze(wall)[4] - 0.5) < 0.05)
    left_line = blank[:, :, 0].copy(); left_line[:, :100] = 255
    mid = blank[:, :, 0].copy(); mid[:, 100:220] = 255; mid[:, :10] = 255
    ld = LaneDecider(); ld.step(left_line, 0)
    check("FIX-3 회전 유지(hysteresis)", ld.step(mid, 0.05)[0] == "RIGHT")
    ld = LaneDecider(); ld.step(left_line, 0)
    check("중앙 뚫리면 즉시 UP", ld.step(blank[:, :, 0], 0.05)[0] == "UP")
    print("====================", "ALL PASS" if ok else "SOME FAILED")
    return ok


if __name__ == "__main__":
    import sys
    sys.exit(0 if selftest() else 1)
