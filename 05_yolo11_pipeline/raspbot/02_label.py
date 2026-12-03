#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[02단계 · PC] 수집한 사진에 주사위 박스 그리기 (라벨링)  ※ 이 파일 하나로 단독 실행

  ① data/raw/*.jpg  →  data/labeled/images/ 로 복사 (파일 이름 그대로, 이미 있으면 건너뜀)
  ② 라벨링 창에서 박스 그리기 → data/labeled/labels/<이름>.txt (YOLO 포맷)
  ③ 라벨 점검 → reports/label_check.md, reports/label_preview/*.jpg

라벨링 도구 조작 (창을 한 번 클릭한 뒤):
  마우스 드래그 = 박스,  오른쪽 클릭 = 박스 삭제,  0~9 = 클래스 선택
  d/space = 저장 후 다음,  a = 이전,  f = 라벨 없는 다음 사진
  u/ESC = 마지막 박스 취소,  c = 모두 지우기,  q = 저장 후 종료
  ※ 주사위가 없는 배경 사진은 박스 없이 d 로 넘기면 빈 txt 가 생겨 '배경' 사진으로 학습됩니다.

실행 (PC 의 05_yolo11_pipeline/raspbot 에서, 라즈봇의 data/raw 를 먼저 복사):
  python 02_label.py            # 복사 + 라벨링 + 점검
  python 02_label.py --check    # 점검만
  python 02_label.py --fix      # 점검 + 좌표 클리핑·잘못된 줄 정리

필요 패키지: opencv-python, numpy, pyyaml
다음 단계 → python 03_train_export.py
"""
import argparse
import os
import random
import shutil
import sys
from pathlib import Path


def _need(modules):
    """필요한 패키지가 없으면 원인과 해결 방법을 알려 주고 종료 (ModuleNotFoundError 대신)."""
    import importlib.util
    missing = [pip for mod, pip in modules.items() if importlib.util.find_spec(mod) is None]
    if not missing:
        return
    v = sys.version_info
    msg = [f"[ERROR] 필요한 패키지가 없습니다: {', '.join(missing)}",
           f"        지금 실행한 파이썬: {sys.executable}  (Python {v.major}.{v.minor})"]
    if v >= (3, 13):
        msg.append("        ⚠ Python 3.13 이상은 PyTorch/ultralytics 가 설치되지 않을 수 있습니다 → 3.12 권장")
    msg += ["", "  해결 (이 폴더에서, 처음 한 번만):",
            "    python3.12 -m venv .venv              # Windows: py -3.12 -m venv .venv",
            "    source .venv/bin/activate             # Windows: .venv\\Scripts\\Activate.ps1",
            "    pip install --prefer-binary -r requirements.txt",
            f"    python {Path(sys.argv[0]).name}"]
    sys.exit("\n".join(msg))


_need({"cv2": "opencv-python", "numpy": "numpy", "yaml": "PyYAML"})

import cv2
import numpy as np
import yaml


HERE = Path(__file__).resolve().parent
CONFIG = HERE / "config.yaml"
RAW = HERE / "data" / "raw"
IMAGES = HERE / "data" / "labeled" / "images"
LABELS = HERE / "data" / "labeled" / "labels"
REPORTS = HERE / "reports"
IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp"}

# 라벨링 창 설정
WIN = "Dice Label Tool"
MAX_W, MAX_H, MAX_ZOOM = 1280, 800, 2.0   # 큰 사진은 축소, 작은 사진(320x240)은 최대 2배 확대
PANEL_H = 110                              # 사진 위 안내 패널 높이
HELP = ["drag:box  R-click:delete  0-9:class",
        "d/space:next  a:prev  f:next unlabeled  u/ESC:undo  c:clear  q:quit"]
TINY_AREA = 0.0004                         # 이미지 면적의 0.04% 미만 박스 → 경고


# ───────────────────────── 공통 도우미 ─────────────────────────
def load_classes():
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8")) if CONFIG.exists() else {}
    return cfg.get("classes") or ["dice"]


def list_images():
    return sorted(p for p in IMAGES.glob("*") if p.suffix.lower() in IMG_EXT)


def label_of(img: Path) -> Path:
    return LABELS / (img.stem + ".txt")


def read_labels(txt: Path):
    """YOLO txt → [(cls, xc, yc, w, h), ...]  (잘못된 줄은 건너뜀)"""
    out = []
    if txt.exists():
        for line in txt.read_text(encoding="utf-8").split("\n"):
            p = line.split()
            if len(p) == 5:
                try:
                    out.append((int(float(p[0])), *map(float, p[1:])))
                except ValueError:
                    pass
    return out


def write_labels(txt: Path, boxes):
    txt.parent.mkdir(parents=True, exist_ok=True)
    txt.write_text("".join(f"{c} {xc:.6f} {yc:.6f} {w:.6f} {h:.6f}\n" for c, xc, yc, w, h in boxes),
                   encoding="utf-8")


def yolo_to_xyxy(b, w, h):
    _, xc, yc, bw, bh = b
    return (xc - bw / 2) * w, (yc - bh / 2) * h, (xc + bw / 2) * w, (yc + bh / 2) * h


def color_of(c):
    return [(0, 200, 255), (0, 255, 0), (255, 128, 0), (255, 0, 255), (0, 0, 255)][c % 5]


def draw_box(img, xyxy, text, color, thick=2):
    x1, y1, x2, y2 = map(int, xyxy)
    cv2.rectangle(img, (x1, y1), (x2, y2), color, thick)
    if text:
        cv2.putText(img, text, (x1, max(12, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)


# ───────────────────────── ① 사진 복사 ─────────────────────────
def copy_new_images() -> int:
    IMAGES.mkdir(parents=True, exist_ok=True)
    new = 0
    for src in sorted(RAW.glob("*.jpg")):
        dst = IMAGES / src.name
        if not dst.exists():
            shutil.copy2(src, dst)
            new += 1
    total = len(list_images())
    print(f"① 새 사진 {new} 장 복사 → {IMAGES}  (전체 {total} 장)")
    if total == 0:
        sys.exit(f"[ERROR] 사진이 없습니다. 먼저 01_collect_drive.py (라즈봇) 로 {RAW} 에 사진을 모으세요.")
    return total


# ───────────────────────── ② 라벨링 도구 ─────────────────────────
class LabelTool:
    """boxes 는 항상 '원본 픽셀 좌표' [cls, x1, y1, x2, y2] 로 보관, 저장할 때만 YOLO(0~1) 로 변환."""

    def __init__(self, images, names):
        self.images, self.names = images, names
        self.idx, self.cls = 0, 0
        self.boxes, self.img, self.scale = [], None, 1.0
        self.drag_start = self.drag_now = None
        self.dirty = False

    def load(self):
        self.img = cv2.imread(str(self.images[self.idx]))
        if self.img is None:
            print(f"  [WARN] 읽을 수 없는 사진: {self.images[self.idx]}")
            return False
        h, w = self.img.shape[:2]
        self.scale = min(MAX_ZOOM, MAX_W / w, (MAX_H - PANEL_H) / h)
        self.boxes = [[b[0], *yolo_to_xyxy(b, w, h)] for b in read_labels(label_of(self.images[self.idx]))]
        self.dirty = False
        return True

    def save(self, force=False):
        """force=True 이면 박스 0개여도 빈 txt 생성 → '검토 완료된 배경'."""
        txt = label_of(self.images[self.idx])
        if self.img is None or (not self.dirty and not force and txt.exists()):
            return
        h, w = self.img.shape[:2]
        write_labels(txt, [(c, (x1 + x2) / 2 / w, (y1 + y2) / 2 / h, (x2 - x1) / w, (y2 - y1) / h)
                           for c, x1, y1, x2, y2 in self.boxes if x2 - x1 >= 2 and y2 - y1 >= 2])
        self.dirty = False

    def on_mouse(self, event, x, y, *_):
        if self.img is None:
            return
        h, w = self.img.shape[:2]
        if y < PANEL_H and event in (cv2.EVENT_LBUTTONDOWN, cv2.EVENT_RBUTTONDOWN):
            return
        ox = min(max(x / self.scale, 0), w - 1)                 # 창 좌표 → 원본 좌표
        oy = min(max((y - PANEL_H) / self.scale, 0), h - 1)
        if event == cv2.EVENT_LBUTTONDOWN:
            self.drag_start = self.drag_now = (ox, oy)
        elif event == cv2.EVENT_MOUSEMOVE and self.drag_start:
            self.drag_now = (ox, oy)
        elif event == cv2.EVENT_LBUTTONUP and self.drag_start:
            (x1, y1), (x2, y2) = self.drag_start, (ox, oy)
            self.drag_start = None
            if abs(x2 - x1) * self.scale > 4 and abs(y2 - y1) * self.scale > 4:
                self.boxes.append([self.cls, min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)])
                self.dirty = True
        elif event == cv2.EVENT_RBUTTONDOWN:
            hits = [((b[3] - b[1]) * (b[4] - b[2]), i) for i, b in enumerate(self.boxes)
                    if b[1] <= ox <= b[3] and b[2] <= oy <= b[4]]
            if hits:                                            # 겹치면 가장 작은 박스 삭제
                self.boxes.pop(min(hits)[1])
                self.dirty = True

    def render(self):
        vis = self.img.copy()
        for c, *xyxy in self.boxes:
            draw_box(vis, xyxy, f"{c}:{self.names[c] if c < len(self.names) else c}", color_of(c))
        if self.drag_start and self.drag_now:
            draw_box(vis, (*self.drag_start, *self.drag_now), "", color_of(self.cls), 1)
        if self.scale != 1:
            vis = cv2.resize(vis, None, fx=self.scale, fy=self.scale,
                             interpolation=cv2.INTER_AREA if self.scale < 1 else cv2.INTER_LINEAR)
        done = sum(label_of(p).exists() for p in self.images)
        status = (f"[{self.idx + 1}/{len(self.images)}] {self.images[self.idx].name} | "
                  f"class {self.cls}:{self.names[self.cls]} | boxes {len(self.boxes)} | "
                  f"labeled {done}/{len(self.images)}{' *' if self.dirty else ''}")
        lines = [status] + HELP + [" ".join(f"{i}:{n}" for i, n in enumerate(self.names))]
        vh, vw = vis.shape[:2]
        canvas = np.full((PANEL_H + vh, max(vw, 720), 3), 25, np.uint8)
        canvas[PANEL_H:, :vw] = vis
        for k, t in enumerate(lines):
            cv2.putText(canvas, t, (10, 22 + k * 22), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (0, 255, 255) if k == 0 else (230, 230, 230), 1, cv2.LINE_AA)
        cv2.imshow(WIN, canvas)

    def goto(self, i):
        self.save()
        self.idx = max(0, min(len(self.images) - 1, i))
        while not self.load():                                  # 손상된 사진은 목록에서 제거
            self.images.pop(self.idx)
            if not self.images:
                sys.exit("[ERROR] 읽을 수 있는 사진이 없습니다.")
            self.idx = min(self.idx, len(self.images) - 1)

    def next_unlabeled(self):
        n = len(self.images)
        for k in range(1, n + 1):
            i = (self.idx + k) % n
            if not label_of(self.images[i]).exists():
                return self.goto(i)
        print("  ✅ 모든 사진에 라벨이 있습니다.")

    def run(self, start=0):
        cv2.namedWindow(WIN, cv2.WINDOW_AUTOSIZE)
        cv2.setMouseCallback(WIN, self.on_mouse)
        self.idx = start
        self.goto(start)
        while True:
            self.render()
            key = cv2.waitKey(20) & 0xFF
            if key == 255:
                if cv2.getWindowProperty(WIN, cv2.WND_PROP_VISIBLE) < 1:   # 창 닫기 버튼
                    break
                continue
            ch = chr(key)
            if ch.isdigit() and int(ch) < len(self.names):
                self.cls = int(ch)
            elif ch in ("d", " "):
                self.save(force=True)
                if self.idx < len(self.images) - 1:
                    self.goto(self.idx + 1)
            elif ch == "a":
                self.goto(self.idx - 1)
            elif ch == "f":
                self.save(force=True)
                self.next_unlabeled()
            elif key == 27 or ch == "u":
                if self.drag_start:
                    self.drag_start = self.drag_now = None
                elif self.boxes:
                    self.boxes.pop()
                    self.dirty = True
            elif ch == "c":
                self.boxes, self.dirty = [], True
            elif ch == "q":
                break
        self.save()
        cv2.destroyAllWindows()


def has_display() -> bool:
    if sys.platform in ("win32", "darwin"):
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def label_images(names):
    images = list_images()
    if not has_display():
        sys.exit("[ERROR] 화면(DISPLAY)이 없습니다. PC 에서 실행하거나 VNC/모니터를 연결하세요.")
    LABELS.mkdir(parents=True, exist_ok=True)
    (LABELS.parent / "classes.txt").write_text("\n".join(names) + "\n", encoding="utf-8")
    start = next((i for i, p in enumerate(images) if not label_of(p).exists()), 0)
    print("② 라벨링 도구 실행 (라벨 없는 사진부터) — 창을 클릭한 뒤 키보드 사용, q: 종료")
    tool = LabelTool(images, names)
    tool.run(start)
    done = sum(label_of(p).exists() for p in tool.images)
    print(f"  라벨 완료: {done}/{len(tool.images)}")


# ───────────────────────── ③ 라벨 점검 ─────────────────────────
def check_file(txt: Path, n_cls: int):
    """라벨 파일 1개 검사 → (정상 박스, 에러 목록, 경고 목록, 수정 필요 여부)"""
    good, errors, warns, changed = [], [], [], False
    for ln, line in enumerate(txt.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        p = line.split()
        try:
            if len(p) != 5:
                raise ValueError
            c = int(float(p[0]))
            xc, yc, w, h = map(float, p[1:])
        except ValueError:
            errors.append(f"L{ln}: 형식 오류 → '{line}'")
            changed = True
            continue
        if not 0 <= c < n_cls:
            errors.append(f"L{ln}: 클래스 ID {c} 범위 밖")
            changed = True
            continue
        if w <= 0 or h <= 0:
            errors.append(f"L{ln}: 폭/높이 ≤ 0")
            changed = True
            continue
        x1, y1, x2, y2 = xc - w / 2, yc - h / 2, xc + w / 2, yc + h / 2
        if min(x1, y1) < -0.01 or max(x2, y2) > 1.01:
            errors.append(f"L{ln}: 박스가 사진 밖")
        if min(x1, y1) < 0 or max(x2, y2) > 1:                  # 0~1 로 클리핑
            x1, y1, x2, y2 = max(0, x1), max(0, y1), min(1, x2), min(1, y2)
            xc, yc, w, h = (x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1
            changed = True
        if w * h < TINY_AREA:
            warns.append(f"L{ln}: 매우 작은 박스")
        good.append((c, xc, yc, w, h))
    return good, errors, warns, changed


def check_labels(names, fix=False, n_preview=24) -> int:
    print("③ 라벨 점검")
    images = list_images()
    if not images:
        sys.exit(f"[ERROR] 사진이 없습니다: {IMAGES}")
    counts = [0] * len(names)
    errors, warns = {}, {}
    unlabeled, background, labeled = [], [], []
    for img in images:
        txt = label_of(img)
        if not txt.exists():
            unlabeled.append(img)
            continue
        good, e, w, changed = check_file(txt, len(names))
        if e:
            errors[img.name] = e
        if w:
            warns[img.name] = w
        if fix and changed:
            write_labels(txt, good)
        labeled.append(img)
        if not good:
            background.append(img)
        for b in good:
            counts[b[0]] += 1
    stems = {p.stem for p in images}
    orphans = [t for t in LABELS.glob("*.txt") if t.stem not in stems] if LABELS.exists() else []

    notes = []
    for i, n in enumerate(names):
        if counts[i] == 0:
            notes.append(f"클래스 '{n}' 라벨 0개 — 학습 불가")
        elif counts[i] < 50:
            notes.append(f"클래스 '{n}' 라벨 {counts[i]}개 (권장: 100~300개 이상)")
    if labeled and len(background) / len(labeled) > 0.3:
        notes.append(f"배경 사진 비율 {len(background) / len(labeled):.0%} (권장 ≤ 10~20%)")
    n_err = sum(map(len, errors.values()))
    n_warn = sum(map(len, warns.values()))

    print(f"  전체 {len(images)} | 라벨 완료 {len(labeled)} | 미라벨 {len(unlabeled)} | "
          f"배경 {len(background)} | 사진 없는 라벨 {len(orphans)}")
    for i, n in enumerate(names):
        print(f"  {i}:{n:<10} 박스 {counts[i]}")
    print(f"  ERROR {n_err} 건 | WARN {n_warn} 건")
    for g in notes:
        print(f"  ⚠ {g}")
    for name, es in list(errors.items())[:10]:
        print(f"  ❌ {name}: {es[0]}")

    REPORTS.mkdir(parents=True, exist_ok=True)
    md = ["# 라벨 품질 점검 리포트", "", "| 항목 | 값 |", "|---|---|",
          f"| 전체 사진 | {len(images)} |", f"| 라벨 완료 | {len(labeled)} |",
          f"| 미라벨 | {len(unlabeled)} |", f"| 배경(빈 라벨) | {len(background)} |",
          f"| 사진 없는 라벨 | {len(orphans)} |", f"| ERROR | {n_err} |", f"| WARN | {n_warn} |", "",
          "## 클래스별 박스 수", ""] + [f"- {i}:{n} = {counts[i]}" for i, n in enumerate(names)]
    md += ["", "## 전체 경고", ""] + [f"- ⚠ {g}" for g in notes or ["없음"]]
    md += ["", "## 파일별 ERROR", ""] + ([f"- `{k}`: " + "; ".join(v) for k, v in errors.items()] or ["- 없음"])
    md += ["", "## 파일별 WARN", ""] + ([f"- `{k}`: " + "; ".join(v) for k, v in warns.items()] or ["- 없음"])
    (REPORTS / "label_check.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    prev = REPORTS / "label_preview"
    prev.mkdir(parents=True, exist_ok=True)
    for old in prev.glob("*.jpg"):
        old.unlink()
    for img in random.Random(0).sample(labeled, min(n_preview, len(labeled))):
        im = cv2.imread(str(img))
        if im is None:
            continue
        h, w = im.shape[:2]
        for b in check_file(label_of(img), len(names))[0]:
            draw_box(im, yolo_to_xyxy(b, w, h), names[b[0]], color_of(b[0]))
        cv2.imwrite(str(prev / img.name), im)

    print(f"  리포트: {REPORTS / 'label_check.md'}")
    print(f"  미리보기: {prev}  ← 박스 위치를 눈으로 확인하세요")
    if n_err and not fix:
        print("  ERROR 는 다시 라벨링하거나 --fix 로 자동 정리하세요.")
    return 1 if (n_err and not fix) else 0


def main():
    ap = argparse.ArgumentParser(description="주사위 라벨링 (단독 실행)")
    ap.add_argument("--check", action="store_true", help="라벨 점검만 실행")
    ap.add_argument("--fix", action="store_true", help="점검 시 좌표 클리핑·잘못된 줄 정리")
    args = ap.parse_args()

    names = load_classes()
    if not args.check:
        copy_new_images()
        label_images(names)
    rc = check_labels(names, fix=args.fix)
    print("\n다음 단계 → python 03_train_export.py")
    sys.exit(rc)


if __name__ == "__main__":
    main()
