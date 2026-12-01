#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[02단계 · PC] 수집한 사진에 주사위 박스 그리기 (라벨링)

  ① data/raw/*.jpg  →  data/labeled/images/ 로 복사 (파일 이름 그대로, 이미 있으면 건너뜀)
  ② pc/scripts/01_label_tool.py 로 라벨링 (클래스 0 = dice)
  ③ pc/scripts/03_check_labels.py 로 라벨 점검

라벨링 도구 조작:
  마우스 드래그 = 박스,  오른쪽 클릭 = 박스 삭제,  d/space = 다음,  a = 이전,
  f = 라벨 없는 다음 사진,  q = 저장 후 종료
  ※ 주사위가 없는 배경 사진은 박스 없이 넘기면 '배경' 사진으로 학습됩니다.

실행 (PC 의 05_yolo11_pipeline/raspbot 에서, 라즈봇의 data/raw 를 먼저 복사):
  python 02_label.py            # 복사 + 라벨링 + 점검
  python 02_label.py --check    # 점검만

다음 단계 → python 03_train_export.py
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PC_SCRIPTS = HERE.parent / "pc" / "scripts"
CONFIG = HERE / "config.yaml"
RAW = HERE / "data" / "raw"
IMAGES = HERE / "data" / "labeled" / "images"


def run(script, *args):
    cmd = [sys.executable, str(PC_SCRIPTS / script), "--config", str(CONFIG), *args]
    print("\n$ " + " ".join(cmd))
    return subprocess.run(cmd).returncode


def copy_new_images() -> int:
    IMAGES.mkdir(parents=True, exist_ok=True)
    new = 0
    for src in sorted(RAW.glob("*.jpg")):
        dst = IMAGES / src.name
        if not dst.exists():
            shutil.copy2(src, dst)
            new += 1
    total = len(list(IMAGES.glob("*.jpg")))
    print(f"① 새 사진 {new} 장 복사 → {IMAGES}  (전체 {total} 장)")
    if total == 0:
        sys.exit(f"[ERROR] 사진이 없습니다. 먼저 01_collect_drive.py (라즈봇) 로 {RAW} 에 사진을 모으세요.")
    return total


def main():
    ap = argparse.ArgumentParser(description="주사위 라벨링")
    ap.add_argument("--check", action="store_true", help="라벨 점검만 실행")
    args = ap.parse_args()

    if not args.check:
        copy_new_images()
        print("② 라벨링 도구 실행 (라벨 없는 사진부터)")
        rc = run("01_label_tool.py", "--only-unlabeled")
        if rc != 0:
            sys.exit(rc)

    print("③ 라벨 점검")
    rc = run("03_check_labels.py")
    print("\n다음 단계 → python 03_train_export.py")
    sys.exit(rc)


if __name__ == "__main__":
    main()
