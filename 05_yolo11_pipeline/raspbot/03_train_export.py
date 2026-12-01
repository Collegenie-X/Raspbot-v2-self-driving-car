#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[03단계 · PC] 주사위 모델 만들기 → 라즈봇용으로 변환 → zip 으로 묶기

  ① 분할    pc/scripts/04_split_dataset.py   train 70 / val 20 / test 10
  ② 학습    pc/scripts/05_train.py           yolo11n.pt 전이학습 → models/best.pt
  ③ 검증    pc/scripts/06_validate.py        mAP · Precision · Recall 합격 판정
  ④ 테스트  pc/scripts/07_test.py            실사용 조건(conf 0.5, 320px) 오탐·미탐
  ⑤ 변환    pc/scripts/09_export.py          best.onnx + best_ncnn_model/ (Pi CPU 용)
  ⑥ 압축    export/dice_model_20261201-1530.zip

실행 (PC 의 05_yolo11_pipeline/raspbot 에서, pc/scripts/venv 의 파이썬 권장):
  python 03_train_export.py
  python 03_train_export.py --epochs 20      # 빠르게
  python 03_train_export.py --only-export    # 이미 학습한 best.pt 를 변환·압축만

다음 단계 (zip 을 라즈봇으로):
  scp export/dice_model_*.zip pi@<라즈봇IP>:~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot/models/
  (라즈봇에서) python3 04_drive_yolo_test.py
"""
import argparse
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
PC_SCRIPTS = HERE.parent / "pc" / "scripts"
CONFIG = HERE / "config.yaml"
MODELS = HERE / "models"
EXPORT_DIR = HERE / "export"


def run(title, script, *args, allow_fail=False):
    print(f"\n▶▶▶ {title}")
    cmd = [sys.executable, str(PC_SCRIPTS / script), "--config", str(CONFIG), *args]
    rc = subprocess.run(cmd).returncode
    if rc == 2 and allow_fail:          # 2 = 합격 기준 미달 (경고만 하고 계속)
        print(f"⚠️  {title}: 합격 기준 미달 — 사진을 더 모으거나 epochs 를 늘려 보세요")
    elif rc != 0:
        sys.exit(f"❌ {title} 실패 (rc={rc})")


def make_zip() -> Path:
    """models/ 의 best.pt, best.onnx, best_ncnn_model/ 과 설명 파일을 zip 하나로 묶는다."""
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    EXPORT_DIR.mkdir(exist_ok=True)
    out = EXPORT_DIR / f"dice_model_{time.strftime('%Y%m%d-%H%M')}.zip"
    files = [MODELS / "best.pt", MODELS / "best.onnx"]
    ncnn = MODELS / "best_ncnn_model"
    info = (f"classes: {cfg['classes']}\n"
            f"imgsz: {cfg['export']['imgsz']}\n"
            f"created: {time.strftime('%Y-%m-%d %H:%M')}\n"
            "라즈봇 사용 순서: best_ncnn_model/ (가장 빠름) → best.onnx → best.pt\n")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            if f.exists():
                z.write(f, f.name)
        # 변환이 끝까지 성공한 ncnn 폴더만 넣는다 (model.ncnn.param 이 있어야 완성본)
        if (ncnn / "model.ncnn.param").exists():
            for f in ncnn.rglob("*"):
                z.write(f, str(f.relative_to(MODELS)))
        else:
            print("  ※ ncnn 변환본이 없어 onnx/pt 만 넣습니다. "
                  "(라즈봇에서 04_drive_yolo_test.py --make-ncnn 으로 직접 변환 가능)")
        z.writestr("model_info.txt", info)
    print(f"\n▶▶▶ ⑥ 압축: {out}  ({out.stat().st_size / 1e6:.1f} MB)")
    for n in zipfile.ZipFile(out).namelist():
        print("     ", n)
    return out


def main():
    ap = argparse.ArgumentParser(description="주사위 모델 학습 + 라즈봇용 변환/압축")
    ap.add_argument("--epochs", type=int, help="학습 반복 수 (기본: config.yaml)")
    ap.add_argument("--only-export", action="store_true", help="학습 없이 변환·압축만")
    args = ap.parse_args()

    if not args.only_export:
        run("① 데이터셋 분할", "04_split_dataset.py")
        run("② 학습", "05_train.py", "-y", *(["--epochs", str(args.epochs)] if args.epochs else []))
        run("③ 검증 (val)", "06_validate.py", "--split", "val", "-y", allow_fail=True)
        run("④ 테스트 (test)", "07_test.py", "-y", allow_fail=True)
    if not (MODELS / "best.pt").exists():
        sys.exit(f"❌ {MODELS / 'best.pt'} 가 없습니다. 먼저 학습하세요.")
    run("⑤ 라즈봇용 변환 (onnx, ncnn)", "09_export.py", "-y")
    z = make_zip()

    print("\n다음 단계 → zip 을 라즈봇으로 복사:")
    print(f"  scp {z.relative_to(HERE)} pi@<라즈봇IP>:~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot/models/")
    print("  (라즈봇에서) python3 04_drive_yolo_test.py")


if __name__ == "__main__":
    main()
