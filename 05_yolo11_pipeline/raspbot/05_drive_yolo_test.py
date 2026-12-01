#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[Step 04 - Raspbot] Test the dice model (zip made on the PC) on top of the real self-driving code

Runs 03_self_driving/2_autoplot___rgb_filter.py unchanged (same camera settings as when collecting)
and draws dice boxes on the dashboard panel '1. Camera + ROI'.

Model search order:
  file / folder / zip given with --model
  -> otherwise the newest dice_model_*.zip in models/ is unzipped automatically
     (no zip -> models/ folder itself, e.g. models/best.onnx)
  -> inside it: best_ncnn_model/ (fastest) -> best.onnx -> best.pt
     (ultralytics not installed -> best.onnx is used, run with onnxruntime only)

Run (Raspbot VNC terminal):
  python3 04_drive_yolo_test.py                    # use the newest zip
  python3 04_drive_yolo_test.py --stop-on-dice     # stop + beep when a dice is seen
  python3 04_drive_yolo_test.py --conf 0.3 --every 2
  python3 04_drive_yolo_test.py --model models/dice_model_20261201-1530.zip
  python3 04_drive_yolo_test.py --model models/best.onnx   # no torch / ultralytics needed
  python3 04_drive_yolo_test.py --make-ncnn        # zip has no ncnn -> convert on the Raspbot (once)

Keys: same as the driving code (SPACE motor, P pause, S snapshot, ESC quit)

Setup (Raspbot, once):
  minimal (best.onnx only, ~60MB):  pip install --no-cache-dir onnxruntime numpy
  full (ncnn / .pt too, needs torch): pip install ultralytics ncnn onnxruntime
"""
import argparse
import time
import zipfile
from pathlib import Path

import cv2
import numpy as np

from drive_hooks import is_stopped, run_drive

HERE = Path(__file__).resolve().parent
MODELS = HERE / "models"
COLOR = (0, 255, 255)        # box color (yellow, BGR)


def has_ultralytics() -> bool:
    try:
        import ultralytics  # noqa: F401
        return True
    except ImportError:
        return False


class OnnxDetector:
    """YOLO11 detect .onnx with onnxruntime only (no torch / ultralytics).
    Same steps as ultralytics: letterbox -> RGB/255 -> run -> conf filter -> NMS."""

    def __init__(self, path: Path):
        import ast
        import onnxruntime as ort
        self.sess = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        inp = self.sess.get_inputs()[0]
        self.input_name = inp.name
        self.size = int(inp.shape[2]) if isinstance(inp.shape[2], int) else 320
        meta = self.sess.get_modelmeta().custom_metadata_map
        self.names = ast.literal_eval(meta["names"]) if "names" in meta else {0: "dice"}

    def predict(self, frame, conf=0.5, iou=0.5):        # 0.5 = ultralytics predict default
        h, w = frame.shape[:2]
        r = min(self.size / h, self.size / w)                     # letterbox (keep aspect)
        nw, nh = round(w * r), round(h * r)
        px, py = (self.size - nw) / 2, (self.size - nh) / 2
        img = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_LINEAR)
        img = cv2.copyMakeBorder(img, round(py - 0.1), round(py + 0.1), round(px - 0.1),
                                 round(px + 0.1), cv2.BORDER_CONSTANT, value=(114, 114, 114))
        blob = img[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255.0
        out = self.sess.run(None, {self.input_name: np.ascontiguousarray(blob)})[0][0].T  # (N, 4+nc)
        scores = out[:, 4:]
        cls = scores.argmax(1)
        sc = scores[np.arange(len(cls)), cls]
        keep = sc >= conf
        out, cls, sc = out[keep], cls[keep], sc[keep]
        if not len(sc):
            return []
        cx, cy, bw, bh = out[:, 0], out[:, 1], out[:, 2], out[:, 3]
        x1 = (cx - bw / 2 - px) / r
        y1 = (cy - bh / 2 - py) / r
        boxes = np.stack([x1, y1, bw / r, bh / r], 1)
        boxes[:, 2:] += boxes[:, :2]                            # -> x1, y1, x2, y2
        keep = self.nms(boxes, sc, iou)                         # NMS first, then clip to the frame
        boxes[:, [0, 2]] = boxes[:, [0, 2]].clip(0, w)
        boxes[:, [1, 3]] = boxes[:, [1, 3]].clip(0, h)
        return [(self.names.get(int(cls[i]), str(cls[i])), float(sc[i]), boxes[i].tolist())
                for i in keep]

    @staticmethod
    def nms(boxes, scores, iou):
        """Keep the best box, drop boxes overlapping it more than iou, repeat."""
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


def resolve_model(arg: str | None, make_ncnn: bool = False, imgsz: int = 320) -> Path:
    """Unzip if it is a zip; for a folder pick ncnn -> onnx -> pt in that order."""
    path = Path(arg).expanduser() if arg else None
    if path is None:
        zips = sorted(MODELS.glob("dice_model_*.zip"))
        if zips:
            path = zips[-1]                              # names contain the time -> last = newest
        else:
            path = MODELS                                # e.g. models/best.onnx copied directly
    if path.suffix == ".zip":
        out = MODELS / path.stem
        if not out.exists():
            print(f"Unzipping: {path.name} -> {out}")
            zipfile.ZipFile(path).extractall(out)
        path = out
    if path.is_dir() and not path.name.endswith("_ncnn_model"):
        if make_ncnn and (path / "best.pt").exists() \
                and not (path / "best_ncnn_model" / "model.ncnn.param").exists():
            from ultralytics import YOLO               # once on the Raspbot: best.pt -> ncnn
            print("Converting to ncnn (first time only, 1~2 min)...")
            YOLO(str(path / "best.pt")).export(format="ncnn", imgsz=imgsz)
        order = ("best_ncnn_model/model.ncnn.param", "best.onnx", "best.pt")
        if not has_ultralytics():                        # onnxruntime only -> onnx is the one we can run
            order = ("best.onnx",)
        for cand in order:
            if (path / cand).exists():
                return (path / cand).parent if cand.endswith(".param") else path / cand
        raise SystemExit(f"[ERROR] No model found in {path}\n"
                         "        Copy best.onnx (or the zip made by 03_train_export.py) with scp.")
    if not path.exists():
        raise SystemExit(f"[ERROR] Model not found: {path}")
    return path


def main():
    ap = argparse.ArgumentParser(description="Dice model driving test")
    ap.add_argument("--model", help="zip / folder / best_ncnn_model / best.onnx / best.pt")
    ap.add_argument("--conf", type=float, default=0.5, help="detection confidence (lower = detects more)")
    ap.add_argument("--imgsz", type=int, default=320, help="same as export (fixed for onnx/ncnn)")
    ap.add_argument("--every", type=int, default=3, help="run YOLO every N frames (keeps driving smooth)")
    ap.add_argument("--stop-on-dice", action="store_true", help="motor OFF + beep when a dice is seen")
    ap.add_argument("--make-ncnn", action="store_true",
                    help="if the zip has no ncnn, convert best.pt -> ncnn on the Raspbot (fastest format)")
    args = ap.parse_args()

    model_path = resolve_model(args.model, args.make_ncnn, args.imgsz)
    print(f"Model: {model_path}")
    if model_path.suffix == ".onnx":
        model = OnnxDetector(model_path)               # onnxruntime only (no torch)
        print("Backend: onnxruntime")

        def detect(frame):
            return model.predict(frame, conf=args.conf)
    else:
        if not has_ultralytics():
            raise SystemExit("[ERROR] ncnn / .pt need ultralytics. Use --model models/best.onnx instead.")
        from ultralytics import YOLO                   # import here: loading torch is slow
        model = YOLO(str(model_path), task="detect")
        print("Backend: ultralytics")

        def detect(frame):
            r = model.predict(frame, imgsz=args.imgsz, conf=args.conf, verbose=False)[0]
            return [(model.names[int(b.cls)], float(b.conf), b.xyxy[0].tolist()) for b in r.boxes]

    state = {"n": 0, "dets": [], "ms": 0.0}

    def on_dashboard(views, g):
        frame = g["cap"].last_frame                    # raw camera frame (no ROI lines or text)
        if frame is None:
            return
        state["n"] += 1
        if state["n"] % args.every == 0:               # frames in between reuse the last result
            t0 = time.time()
            state["dets"] = detect(frame)
            state["ms"] = (time.time() - t0) * 1000
            if state["dets"]:
                print("DICE:", ", ".join(f"{n} {c:.2f}" for n, c, _ in state["dets"]),
                      f"({state['ms']:.0f}ms)")
                if args.stop_on_dice and not is_stopped(g):
                    g["mouse_use"] = False
                    g["car_stop"]()
                    g["bot"].Ctrl_BEEP_Switch(1)
                    time.sleep(0.1)
                    g["bot"].Ctrl_BEEP_Switch(0)
                    print(">>> Dice found -> stopped (press SPACE to drive again)")

        img = views["frame"]                           # camera view with ROI (same size as the frame)
        for name, conf, (x1, y1, x2, y2) in state["dets"]:
            p1, p2 = (int(x1), int(y1)), (int(x2), int(y2))
            cv2.rectangle(img, p1, p2, COLOR, 2)
            cv2.putText(img, f"{name} {conf:.2f}", (p1[0], max(12, p1[1] - 4)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR, 2)
        cv2.putText(img, f"YOLO {state['ms']:.0f}ms dice:{len(state['dets'])}",
                    (10, img.shape[0] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, COLOR, 1)

    run_drive(on_dashboard=on_dashboard)


if __name__ == "__main__":
    main()
