#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[Step 01 - Raspbot] Collect photos while driving with the real self-driving code

Runs 03_self_driving/2_autoplot___rgb_filter.py unchanged (same camera settings as driving)
and adds one key: C = capture.

  SPACE : motor ON/OFF (stop)                        <- original
  C     : (while stopped) save the raw camera photo  <- added
  P     : pause (C also works while paused)
  ESC   : quit                                       (L, B, H, S keys work as before)

Saved files:
  raspbot/data/raw/20261201-1201-22.jpg      (YYYYMMDD-HHMM-SS, same second -> -2, -3 ...)
  raspbot/data/raw/capture_log.csv           (camera settings for each photo, to reuse when testing)

Class workflow:
  1) Place one dice on the track
  2) Drive; when the dice is in view press SPACE (stop)
  3) Press C to save -> move or turn the dice and save several photos
  4) Press SPACE to drive again -> next dice
  Tip: 10~20% background photos without a dice reduce false detections.

Run (Raspbot VNC terminal):
  cd ~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot
  python3 01_collect_drive.py

Next step (copy photos to the PC):
  scp -r pi@<RASPBOT_IP>:~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot/data/raw ./data/
  python 02_label.py
"""
import csv
import time
from pathlib import Path

import cv2

from drive_hooks import camera_params, is_stopped, run_drive

HERE = Path(__file__).resolve().parent
SAVE_DIR = HERE / "data" / "raw"
LOG = SAVE_DIR / "capture_log.csv"
KEY_CAPTURE = (ord("c"), ord("C"))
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


def main():
    SAVE_DIR.mkdir(parents=True, exist_ok=True)
    count = {"n": len(list(SAVE_DIR.glob("*.jpg")))}

    def on_key(key, g):
        if key not in KEY_CAPTURE:
            return False                         # every other key goes to the original code
        frame = g["cap"].last_frame              # raw camera frame (no ROI lines or text)
        if not is_stopped(g):
            print(">>> Press SPACE to stop first, then press C to capture")
        elif frame is None:
            print(">>> No camera frame yet")
        else:
            path = make_filename()
            cv2.imwrite(str(path), frame)
            params = camera_params(g)
            write_log(path.name, params)
            count["n"] += 1
            print(f">>> [SAVE {count['n']:03d}] {path.name}  (pan {params.get('servo_1_angle')}, "
                  f"tilt {params.get('servo_2_angle')}, sat {params.get('saturation')})")
            g["bot"].Ctrl_BEEP_Switch(1)          # short beep = saved
            time.sleep(0.05)
            g["bot"].Ctrl_BEEP_Switch(0)
        return True

    print(f"\nSave folder: {SAVE_DIR}  ({count['n']} photos now)")
    print("SPACE: stop/drive | C: capture (while stopped) | ESC: quit\n")
    run_drive(on_key=on_key)
    print(f"\nDone: {len(list(SAVE_DIR.glob('*.jpg')))} photos in {SAVE_DIR}")
    print("Next step -> copy data/raw to the PC, then run: python 02_label.py")


if __name__ == "__main__":
    main()
