#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[03단계 · PC] 주사위 모델 만들기 → 라즈봇용으로 변환 → zip 으로 묶기  ※ 이 파일 하나로 단독 실행

  ① 분할    data/labeled → data/dataset/{train,val,test}  (70 / 20 / 10) + data.yaml
  ② 학습    yolo11n.pt 전이학습 → models/best.pt
  ③ 검증    val 셋 mAP · Precision · Recall 합격 판정 (미달이면 경고만)
  ④ 테스트  test 셋 (실사용 조건 conf 0.5, 320px)
  ⑤ 변환    models/best.onnx + models/best_ncnn_model/ (Pi CPU 용)
  ⑥ 압축    export/dice_model_20261201-1530.zip

실행 (PC 의 05_yolo11_pipeline/raspbot 에서):
  python 03_train_export.py
  python 03_train_export.py --epochs 20      # 빠르게
  python 03_train_export.py --only-export    # 이미 학습한 best.pt 를 변환·압축만

필요 패키지: ultralytics, pyyaml (onnx 변환에 onnx, ncnn 변환에 ncnn/pnnx 는 ultralytics 가 자동 설치 시도)

다음 단계 (zip 을 라즈봇으로):
  scp export/dice_model_*.zip pi@<라즈봇IP>:~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot/models/
  (라즈봇에서) python3 04_drive_onnx.py
"""
import argparse
import random
import shutil
import sys
import time
import zipfile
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


_need({"yaml": "PyYAML", "ultralytics": "ultralytics"})

import yaml


HERE = Path(__file__).resolve().parent
CONFIG = HERE / "config.yaml"
IMAGES = HERE / "data" / "labeled" / "images"
LABELS = HERE / "data" / "labeled" / "labels"
DATASET = HERE / "data" / "dataset"
RUNS = HERE / "runs"
MODELS = HERE / "models"
EXPORT_DIR = HERE / "export"
IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp"}


def load_config() -> dict:
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8")) if CONFIG.exists() else {}
    cfg.setdefault("classes", ["dice"])
    for k in ("split", "train", "validate", "test", "export"):
        cfg.setdefault(k, {})
    return cfg


def pick_device(dev):
    """'auto' → CUDA 있으면 0, 아니면 cpu.
    ※ Mac 의 mps 는 자동 선택하지 않음 (torch/macOS 조합에 따라 학습 중 프로세스가 강제 종료됨).
      쓰고 싶으면 config.yaml 의 train.device 를 mps 로 직접 지정."""
    if str(dev) != "auto":
        return dev
    try:
        import torch
        if torch.cuda.is_available():
            return 0
    except ImportError:
        pass
    return "cpu"


# ───────────────────────── ① 분할 ─────────────────────────
def split_dataset(cfg) -> Path:
    print("\n▶▶▶ ① 데이터셋 분할")
    sc = cfg["split"]
    ratios = {"train": sc.get("train", 0.7), "val": sc.get("val", 0.2), "test": sc.get("test", 0.1)}
    # 라벨 txt 가 있는 사진만 사용 (빈 txt = 배경 사진도 포함)
    items = [p for p in sorted(IMAGES.glob("*"))
             if p.suffix.lower() in IMG_EXT and (LABELS / f"{p.stem}.txt").exists()]
    if len(items) < 10:
        sys.exit(f"❌ 라벨 완료 사진이 {len(items)} 장뿐입니다. 02_label.py 로 더 라벨링하세요.")
    random.Random(sc.get("seed", 42)).shuffle(items)

    n = len(items)
    n_val = max(1, round(n * ratios["val"]))
    n_test = max(1, round(n * ratios["test"])) if ratios["test"] > 0 else 0
    parts = {"val": items[:n_val], "test": items[n_val:n_val + n_test], "train": items[n_val + n_test:]}

    if DATASET.exists():
        shutil.rmtree(DATASET)                         # 이전 분할 결과 삭제 후 새로 만듦
    for split, imgs in parts.items():
        (DATASET / split / "images").mkdir(parents=True, exist_ok=True)
        (DATASET / split / "labels").mkdir(parents=True, exist_ok=True)
        for img in imgs:
            shutil.copy2(img, DATASET / split / "images" / img.name)
            shutil.copy2(LABELS / f"{img.stem}.txt", DATASET / split / "labels" / f"{img.stem}.txt")
        print(f"  {split:<5} {len(imgs)} 장")

    data_yaml = DATASET / "data.yaml"
    data = {"path": str(DATASET), "train": "train/images", "val": "val/images",
            "nc": len(cfg["classes"]), "names": {i: n for i, n in enumerate(cfg["classes"])}}
    if parts["test"]:
        data["test"] = "test/images"
    data_yaml.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"  data.yaml: {data_yaml}")
    return data_yaml


# ───────────────────────── ② 학습 ─────────────────────────
def train(cfg, data_yaml: Path, epochs=None) -> Path:
    from ultralytics import YOLO
    print("\n▶▶▶ ② 학습")
    tc = cfg["train"]
    start = tc.get("model", "yolo11n.pt")
    if (HERE / start).exists():
        start = str(HERE / start)
    device = pick_device(tc.get("device", "auto"))
    model = YOLO(start)
    model.train(data=str(data_yaml), epochs=epochs or tc.get("epochs", 50), imgsz=tc.get("imgsz", 320),
                batch=tc.get("batch", 16), device=device, workers=tc.get("workers", 4),
                patience=tc.get("patience", 15), seed=tc.get("seed", 42),
                project=str(RUNS), name="train", exist_ok=True, **(tc.get("extra") or {}))
    best = Path(model.trainer.save_dir) / "weights" / "best.pt"
    if not best.exists():
        sys.exit(f"❌ best.pt 가 생성되지 않았습니다: {best}")
    MODELS.mkdir(exist_ok=True)
    shutil.copy2(best, MODELS / "best.pt")
    print(f"  최종 모델: {MODELS / 'best.pt'}")
    return MODELS / "best.pt"


# ───────────────────────── ③ 검증 / ④ 테스트 ─────────────────────────
def evaluate(cfg, data_yaml: Path, split: str, title: str, conf: float, imgsz: int, iou=0.6):
    from ultralytics import YOLO
    print(f"\n▶▶▶ {title}")
    m = YOLO(str(MODELS / "best.pt")).val(data=str(data_yaml), split=split, imgsz=imgsz, conf=conf,
                                          iou=iou, device=pick_device(cfg["train"].get("device", "auto")),
                                          project=str(RUNS), name=f"val_{split}", exist_ok=True, verbose=False)
    got = {"map50": m.box.map50, "map50_95": m.box.map, "precision": m.box.mp, "recall": m.box.mr}
    th = cfg["validate"].get("thresholds", {})
    ok = True
    for k, v in got.items():
        need = th.get(k)
        mark = "" if need is None else ("✅" if v >= need else "❌")
        ok &= need is None or v >= need
        print(f"  {k:<10} {v:.3f}" + (f"  (기준 {need})  {mark}" if need is not None else ""))
    if not ok:
        print(f"⚠️  {title}: 합격 기준 미달 — 사진을 더 모으거나 epochs 를 늘려 보세요")


# ───────────────────────── ⑤ 변환 ─────────────────────────
def export(cfg):
    from ultralytics import YOLO
    print("\n▶▶▶ ⑤ 라즈봇용 변환 (onnx, ncnn)")
    ec = cfg["export"]
    for fmt in ec.get("formats", ["onnx", "ncnn"]):
        try:
            out = YOLO(str(MODELS / "best.pt")).export(format=fmt, imgsz=ec.get("imgsz", 320),
                                                       half=ec.get("half", False), device="cpu")
            print(f"  {fmt}: {out}")
        except Exception as e:                         # ncnn 변환 실패해도 onnx 는 살림
            print(f"  ⚠️  {fmt} 변환 실패: {e}")


# ───────────────────────── ⑥ 압축 ─────────────────────────
def make_zip(cfg) -> Path:
    """models/ 의 best.pt, best.onnx, best_ncnn_model/ 과 설명 파일을 zip 하나로 묶는다."""
    EXPORT_DIR.mkdir(exist_ok=True)
    out = EXPORT_DIR / f"dice_model_{time.strftime('%Y%m%d-%H%M')}.zip"
    ncnn = MODELS / "best_ncnn_model"
    info = (f"classes: {cfg['classes']}\n"
            f"imgsz: {cfg['export'].get('imgsz', 320)}\n"
            f"created: {time.strftime('%Y-%m-%d %H:%M')}\n"
            "라즈봇 사용 순서: best_ncnn_model/ (가장 빠름) → best.onnx → best.pt\n")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in (MODELS / "best.pt", MODELS / "best.onnx"):
            if f.exists():
                z.write(f, f.name)
        if (ncnn / "model.ncnn.param").exists():       # 변환이 끝까지 성공한 ncnn 만 넣음
            for f in ncnn.rglob("*"):
                z.write(f, str(f.relative_to(MODELS)))
        else:
            print("  ※ ncnn 변환본이 없어 onnx/pt 만 넣습니다.")
        z.writestr("model_info.txt", info)
    print(f"\n▶▶▶ ⑥ 압축: {out}  ({out.stat().st_size / 1e6:.1f} MB)")
    for n in zipfile.ZipFile(out).namelist():
        print("     ", n)
    return out


def main():
    ap = argparse.ArgumentParser(description="주사위 모델 학습 + 라즈봇용 변환/압축 (단독 실행)")
    ap.add_argument("--epochs", type=int, help="학습 반복 수 (기본: config.yaml)")
    ap.add_argument("--only-export", action="store_true", help="학습 없이 변환·압축만")
    args = ap.parse_args()
    cfg = load_config()

    if not args.only_export:
        data_yaml = split_dataset(cfg)
        train(cfg, data_yaml, args.epochs)
        vc, tc = cfg["validate"], cfg["test"]
        evaluate(cfg, data_yaml, "val", "③ 검증 (val)", vc.get("conf", 0.001), vc.get("imgsz", 320), vc.get("iou", 0.6))
        if (DATASET / "test" / "images").exists() and any((DATASET / "test" / "images").iterdir()):
            evaluate(cfg, data_yaml, "test", "④ 테스트 (test)", tc.get("conf", 0.5), tc.get("imgsz", 320))
    if not (MODELS / "best.pt").exists():
        sys.exit(f"❌ {MODELS / 'best.pt'} 가 없습니다. 먼저 학습하세요.")
    export(cfg)
    z = make_zip(cfg)

    print("\n다음 단계 → zip 을 라즈봇으로 복사:")
    print(f"  scp {z.relative_to(HERE)} pi@<라즈봇IP>:~/Raspbot-v2-self-driving-car/05_yolo11_pipeline/raspbot/models/")
    print("  (라즈봇에서) python3 04_drive_onnx.py")


if __name__ == "__main__":
    main()
