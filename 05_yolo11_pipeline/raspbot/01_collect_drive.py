#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[Step 01 - Raspbot] Collect photos with the real self-driving camera view (motors OFF)

Runs the bundled copy 2_autoplot___rgb_filter.py unchanged (same camera settings as driving)
with the motors always OFF, and adds capture keys: SPACE or C.

  SPACE : save the raw camera photo (beep-beep)      <- changed (motors never run)
  C     : same as SPACE
  P     : pause
  ESC   : quit                                       (L, B, H, S keys work as before)

Saved files:
  raspbot/data/raw/20261201-1201-22.jpg      (YYYYMMDD-HHMM-SS, same second -> -2, -3 ...)
  raspbot/data/raw/capture_log.csv           (camera settings for each photo, to reuse when testing)

Class workflow:
  1) Place one dice in front of the camera (the car does not move)
  2) Press SPACE (or C) to save -> move or turn the dice by hand and save several photos
  3) Next dice
  Tip: 10~20% background photos without a dice reduce false detections.

Screen (same idea as 00_capture_raspbot.py):
  - the view flashes white briefly after each save
  - "CAPTURE n (total m)" is shown at the top-left of the camera view
  - saved photos are always 320x240 raw frames (no ROI lines or text)

Run (Raspbot VNC terminal):
  cd ~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot
  python3 01_collect_drive.py                 # saves to ./data/raw/
  python3 01_collect_drive.py --out dice      # other folder (./dice/, relative to the current folder)

Next step (copy photos to the PC):
  scp -r pi@<RASPBOT_IP>:~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot/data/raw ./data/
  python 02_label.py
"""
import argparse
import csv
import os
import sys
import time
from pathlib import Path

# Prevent the OpenCV window from failing to open on Raspberry Pi OS (Wayland)
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")

import cv2

from drive_hooks import camera_params, run_drive

HERE = Path(__file__).resolve().parent
SAVE_DIR = HERE / "data" / "raw"           # default; --out changes it in main()
LOG = SAVE_DIR / "capture_log.csv"
WIDTH, HEIGHT = 320, 240                    # saved photo size (same as 00_capture_raspbot.py)
FLASH_SEC = 0.15
KEY_CAPTURE = (32, ord("c"), ord("C"))      # SPACE or C = capture (motors stay OFF)
LOG_FIELDS = ["file", "servo_1_angle", "servo_2_angle", "brightness", "contrast",
              "saturation", "gain"]


def make_filename() -> Path:
    """20261201-1201-22.jpg (YYYYMMDD-HHMM-SS). Adds -2, -3 ... if the name already exists."""
    stem = time.strftime("%Y%m%d-%H%M-%S")
    path = SAVE_DIR / f"{stem}.jpg"
    n = 2
    while path.exists():
        path = SAVE_DIR / f"{stem}-{n}.jpg"
        n += 1
    return path


def write_log(name: str, params: dict) -> None:
    """Append the camera settings used for this photo to capture_log.csv."""
    new = not LOG.exists()
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        if new:
            w.writeheader()
        w.writerow({"file": name, **{k: params.get(k, "") for k in LOG_FIELDS[1:]}})


def has_display() -> bool:
    return sys.platform in ("darwin", "win32") or bool(
        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def main():
    global SAVE_DIR, LOG
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=None, help="save folder relative to the current folder (default: raspbot/data/raw)")
    args = ap.parse_args()
    if not has_display():
        raise SystemExit("[ERROR] No display. Run this from VNC or a monitor (photos are taken by key press).")
    if args.out:
        SAVE_DIR = (Path.cwd() / args.out).resolve()
        LOG = SAVE_DIR / "capture_log.csv"

    SAVE_DIR.mkdir(parents=True, exist_ok=True)
    total = len(list(SAVE_DIR.glob("*.jpg")))
    count = {"n": 0, "total": total, "last": "", "flash_until": 0.0}

    def on_key(key, g):
        if key not in KEY_CAPTURE:
            return False                         # every other key goes to the original code
        frame = g["cap"].last_frame              # raw camera frame (no ROI lines or text)
        if frame is None:
            print(">>> No camera frame yet")
        else:
            if frame.shape[1] != WIDTH or frame.shape[0] != HEIGHT:
                # Resize ourselves if the camera does not give 320x240
                frame = cv2.resize(frame, (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)
            path = make_filename()
            cv2.imwrite(str(path), frame)
            params = camera_params(g)
            write_log(path.name, params)
            count["n"] += 1
            count["total"] += 1
            count["last"] = path.name
            count["flash_until"] = time.time() + FLASH_SEC
            print(f">>> [SAVE {count['n']:03d}] {path.name}  (pan {params.get('servo_1_angle')}, "
                  f"tilt {params.get('servo_2_angle')}, sat {params.get('saturation')})")
            for _ in range(2):                    # "beep-beep" = saved
                g["bot"].Ctrl_BEEP_Switch(1)
                time.sleep(0.12)
                g["bot"].Ctrl_BEEP_Switch(0)
                time.sleep(0.08)
        return True

    def on_dashboard(views, g):
        """Draw on the dashboard view only (the saved photo comes from cap.last_frame, untouched)."""
        view = views.get("frame")
        if view is None:
            return
        if time.time() < count["flash_until"]:          # brief white flash right after saving
            view[:] = cv2.addWeighted(view, 0.5, view * 0 + 255, 0.5, 0)
        text = f"CAPTURE {count['n']}  (total {count['total']})"
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        cv2.rectangle(view, (0, 0), (tw + 12, th + 12), (0, 0, 0), -1)   # dark box so it is readable
        cv2.putText(view, text, (6, th + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2, cv2.LINE_AA)

    print(f"\nSave folder: {SAVE_DIR}  ({total} photos now)")
    print("Motors OFF (camera only) | SPACE or C: capture | ESC: quit\n")
    import inspect
    if "no_motor" not in inspect.signature(run_drive).parameters:
        raise SystemExit("[ERROR] drive_hooks.py is an old version (no motor-OFF support).\n"
                         "        Copy the new drive_hooks.py next to 01_collect_drive.py and run again.")
    try:
        run_drive(on_key=on_key, on_dashboard=on_dashboard, no_motor=True)
    except KeyboardInterrupt:                           # Ctrl+C -> still print the summary
        pass
    print(f"\nSaved {count['n']} photos this time ({count['total']} in folder) -> {SAVE_DIR}")
    print(f"Copy to PC: scp -r pi@<RASPBOT_IP>:{SAVE_DIR} ./data/")
    print("Next step -> python 02_label.py")


if __name__ == "__main__":
    main()
