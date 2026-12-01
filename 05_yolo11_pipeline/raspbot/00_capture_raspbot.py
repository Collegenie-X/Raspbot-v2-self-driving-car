#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[Step 0] Take YOLO training photos with the Raspbot camera  (run on the Raspbot VNC/monitor screen)

Watch the camera, aim it with the servo trackbars, tune the camera settings,
and press SPACE to save one photo at a time. There is no photo limit.

Save location:
  <current folder>/raspbot/20261201-1201-22.jpg   (YYYYMMDD-HHMM-SS, 320x240)
  Several photos in the same second get -2, -3 ... (20261201-1201-22-2.jpg).
  The raspbot folder is created automatically.

Trackbars (top of the window):
  Pan  (servo 1) : camera left/right  0 ~ 180  (90 = straight ahead)
  Tilt (servo 2) : camera down/up     0 ~ 110
  Brightness / Contrast / Saturation / Gain : camera settings (0 ~ 100)
      Defaults 32 / 0 / 0 / 0 = same as the self-driving code (Saturation 0 = almost grayscale)
      Note: YOLO works best when training photos and driving use the same camera settings.

Keys (click the camera window first):
  SPACE : save one photo (the view flashes white briefly)
  ESC   : quit

Run:
  cd ~/Desktop/raspbot
  python3 00_capture_raspbot.py                      # saves to ./raspbot/
  python3 00_capture_raspbot.py --pan 95 --tilt 0    # start angles (self-driving code defaults)
  python3 00_capture_raspbot.py --out dice           # other folder name (./dice/)

Next step (copy to the PC):
  scp -r pi@<RASPBOT_IP>:~/Desktop/raspbot/raspbot ./data/raw/

This single file can be copied to the Raspbot on its own (it does not read config.yaml).
"""
import argparse
import os
import sys
import time
from pathlib import Path

# Prevent the OpenCV window from failing to open on Raspberry Pi OS (Wayland)
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")

import cv2
import numpy as np

# Raspbot library path (also look in ../lib/raspbot when run inside the repository)
sys.path.append(str(Path(__file__).resolve().parent.parent.parent / "lib" / "raspbot"))

WIN = "Raspbot Capture  [SPACE: save | ESC: quit]"
WIDTH, HEIGHT = 320, 240               # saved photo size (same as the self-driving code)
KEY_SPACE, KEY_ESC = 32, 27
PAN_MAX, TILT_MAX = 180, 110

# Camera setting trackbars: (trackbar name, OpenCV property, default, max)
# Defaults match the settings window of 03_self_driving/2_autoplot___rgb_filter.py
#   -> training photos look the same as the camera view while driving
CAMERA_SETTINGS = [
    ("Brightness", cv2.CAP_PROP_BRIGHTNESS, 32, 100),
    ("Contrast",   cv2.CAP_PROP_CONTRAST,    0, 100),
    ("Saturation", cv2.CAP_PROP_SATURATION,  0, 100),   # 0 = almost grayscale (driving default)
    ("Gain",       cv2.CAP_PROP_GAIN,        0, 100),
]


class Servo:
    """Controls the two camera servos. Without Raspbot_Lib (e.g. on a PC) only the view runs."""

    def __init__(self):
        self.bot, self.last = None, (None, None)
        try:
            from Raspbot_Lib import Raspbot
            self.bot = Raspbot()
            print("  Raspbot connected: trackbars control the servos")
        except Exception as e:          # no library, I2C error, ... -> keep capturing anyway
            print(f"  [WARN] Servo control skipped (no Raspbot): {e}")

    def set(self, pan: int, tilt: int) -> None:
        """Send I2C commands only when the value changes (every frame would be slow)."""
        if (pan, tilt) == self.last or self.bot is None:
            self.last = (pan, tilt)
            return
        self.bot.Ctrl_Servo(1, pan)                  # servo 1: left/right
        self.bot.Ctrl_Servo(2, min(tilt, TILT_MAX))  # servo 2: down/up (max 110)
        self.last = (pan, tilt)


PANEL_H = 112                          # height of the info panel under the video


def info_panel(saved, total, pan, tilt, cam, last_name) -> np.ndarray:
    """Info panel drawn under the video (kept separate so it never covers the image)."""
    panel = np.full((PANEL_H, WIDTH, 3), 30, np.uint8)
    bright, contrast, sat, gain = cam
    lines = [
        (f"saved {saved}   total {total}   ({WIDTH}x{HEIGHT})", (0, 255, 0)),
        (f"Servo   Pan {pan:3d}   Tilt {tilt:3d}", (255, 200, 0)),
        (f"Camera  Bright {bright}  Contrast {contrast}", (0, 220, 255)),
        (f"        Sat {sat}  Gain {gain}", (0, 220, 255)),
        (f"last: {last_name}" if last_name else "last: -", (220, 220, 220)),
        ("SPACE: save    ESC: quit", (150, 150, 150)),
    ]
    for i, (text, color) in enumerate(lines):
        cv2.putText(panel, text, (6, 16 + i * 18), cv2.FONT_HERSHEY_SIMPLEX, 0.42, color, 1, cv2.LINE_AA)
    return panel


def make_filename(out: Path) -> Path:
    """20261201-1201-22.jpg (YYYYMMDD-HHMM-SS). Adds -2, -3 ... if the name already exists."""
    stem = time.strftime("%Y%m%d-%H%M-%S")
    path = out / f"{stem}.jpg"
    n = 2
    while path.exists():
        path = out / f"{stem}-{n}.jpg"
        n += 1
    return path


def has_display() -> bool:
    return sys.platform in ("darwin", "win32") or bool(
        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="raspbot", help="save folder (default: ./raspbot)")
    ap.add_argument("--pan", type=int, default=90, help="start pan angle (servo 1, 0~180)")
    ap.add_argument("--tilt", type=int, default=25, help="start tilt angle (servo 2, 0~110)")
    ap.add_argument("--camera", type=int, default=0, help="camera index (default 0)")
    args = ap.parse_args()

    if not has_display():
        raise SystemExit("[ERROR] No display. Run this from VNC or a monitor (photos are taken by key press).")

    out = (Path.cwd() / args.out).resolve()        # relative to the current folder
    out.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise SystemExit("[ERROR] Cannot open the camera. Check that no other program is using it.")
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)
    for _ in range(10):                            # first frames have unstable exposure -> skip
        cap.read()

    # Window + servo / camera trackbars
    servo = Servo()
    cv2.namedWindow(WIN, cv2.WINDOW_AUTOSIZE)
    cv2.createTrackbar("Pan  L<->R", WIN, max(0, min(args.pan, PAN_MAX)), PAN_MAX, lambda v: None)
    cv2.createTrackbar("Tilt Dn<->Up", WIN, max(0, min(args.tilt, TILT_MAX)), TILT_MAX, lambda v: None)
    for name, _prop, default, vmax in CAMERA_SETTINGS:
        cv2.createTrackbar(name, WIN, default, vmax, lambda v: None)
    last_cam = None                                # camera settings are applied only on change

    total = len(list(out.glob("*.jpg")))
    saved, flash_until, last_name = 0, 0.0, ""
    print(f"  Save folder: {out}  ({total} photos now)")
    print("  Trackbars = camera aim/settings,  SPACE = save one photo,  ESC = quit")

    try:
        while True:
            cam = tuple(cv2.getTrackbarPos(name, WIN) for name, *_ in CAMERA_SETTINGS)
            if cam != last_cam:                    # apply only changed values (no cap.set every frame)
                for (name, prop, *_), value in zip(CAMERA_SETTINGS, cam):
                    cap.set(prop, value)
                last_cam = cam
                print("  Camera settings: " + ", ".join(f"{n} {v}" for (n, *_), v in zip(CAMERA_SETTINGS, cam)))

            ok, frame = cap.read()
            if not ok:
                print("  [WARN] Failed to read a frame - retrying")
                time.sleep(0.1)
                continue
            if frame.shape[1] != WIDTH or frame.shape[0] != HEIGHT:
                # Resize ourselves if the camera does not support 320x240
                frame = cv2.resize(frame, (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)

            pan = cv2.getTrackbarPos("Pan  L<->R", WIN)
            tilt = cv2.getTrackbarPos("Tilt Dn<->Up", WIN)
            servo.set(pan, tilt)

            view = frame.copy()                    # never draw on the saved photo (frame)
            if time.time() < flash_until:          # brief white flash right after saving
                view = cv2.addWeighted(view, 0.5, view * 0 + 255, 0.5, 0)
            cv2.imshow(WIN, np.vstack([view, info_panel(saved, total, pan, tilt, cam, last_name)]))

            key = cv2.waitKey(1) & 0xFF
            if key == KEY_ESC:
                break
            if key == KEY_SPACE:
                path = make_filename(out)
                cv2.imwrite(str(path), frame)
                saved += 1
                total += 1
                last_name = path.name
                flash_until = time.time() + 0.15
                print(f"  [SAVE {saved:03d}] {path.name}  (pan {pan}, tilt {tilt}, "
                      f"bright {cam[0]}, contrast {cam[1]}, sat {cam[2]}, gain {cam[3]})")
            if cv2.getWindowProperty(WIN, cv2.WND_PROP_VISIBLE) < 1:   # window close button
                break
    except KeyboardInterrupt:                      # release the camera cleanly on Ctrl+C
        pass
    finally:
        cap.release()
        cv2.destroyAllWindows()

    print(f"\n  Saved {saved} photos this time ({total} in folder) -> {out}")
    print(f"  Copy to PC: scp -r pi@<RASPBOT_IP>:{out} ./data/raw/")


if __name__ == "__main__":
    main()
