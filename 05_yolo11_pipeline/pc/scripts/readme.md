# pc/scripts — YOLO11 학습 파이프라인 스크립트 사용법

수집한 사진으로 **정리 → 라벨링 → 점검 → 분할 → 학습 → 검증 → 테스트 → 추론 → 변환**까지 하는 스크립트 모음입니다.
모든 스크립트는 `pc/config.yaml` 하나를 읽고, 설정 파일 안의 상대경로(`data/raw` 등)는 **`pc/` 폴더 기준**입니다.

## 0. 준비 (처음 한 번)

`pc/scripts` 폴더에서 가상환경을 만듭니다. **Python 3.12 를 사용하세요.** (3.15 는 onnxruntime 이 아직 없어 설치 실패)

```bash
rm -rf venv && python3.12 -m venv venv && source venv/bin/activate && pip install -r ../../requirements.txt
```

이후에는 터미널을 열 때마다:

```bash
cd ~/Documents/GitHub/Raspbot-v2-self-driving-car/05_yolo11_pipeline/pc/scripts && source venv/bin/activate
```

> `ModuleNotFoundError: No module named 'cv2'` 가 나오면 → 가상환경이 활성화되지 않은 것입니다 (`(venv)` 표시 확인).

### 공통 옵션

| 옵션 | 뜻 |
|---|---|
| `--config <파일>` | 다른 설정 파일 사용 (기본 `../config.yaml`). 예: `--config ../config.demo.yaml` (데모 데이터) |
| `-y` | 값을 하나씩 묻지 않고 config 기본값으로 바로 실행 (05~09단계) |

---

## 1. 전체 순서

```
data/raw (사진·동영상)
  → 01 정리 → 02 라벨링 → 03 점검 → 04 분할 → 05 학습 → 06 검증 → 07 테스트 → 08 추론 → 09 변환 → 10 (Pi) 카메라 테스트
```

| 파일 | 단계 | 무엇을 하나 | 입력 → 출력 |
|---|---|---|---|
| `01_prepare_images.py` | 1 | 사진·동영상 정리 | `data/raw/` → `data/labeled/images/` |
| `02_label_tool.py` | 2 | 박스 라벨링 (마우스) | `images/` → `data/labeled/labels/*.txt` |
| `02b_auto_label.py` | 2 보조 | 기존 모델로 자동 사전 라벨링 | 모델 + `images/` → `labels/` |
| `02c_convert_voc_to_yolo.py` | 2 보조 | LabelImg XML → YOLO txt | `*.xml` → `labels/` |
| `03_check_labels.py` | 3 | 라벨 오류 점검 | `labeled/` → `reports/label_check.md` |
| `04_split_dataset.py` | 4 | train/val/test 분할 + data.yaml | `labeled/` → `datasets/raspbot/` |
| `05_train.py` | 5 | YOLO11 학습 | `data.yaml` → `models/best.pt` |
| `06_validate.py` | 6 | mAP·P·R 합격 판정 | `best.pt` → `reports/validate_*.md` |
| `07_test.py` | 7 | 실사용 조건 오탐·미탐 분석 | `best.pt` → `reports/test_*.md`, `test_failures/` |
| `08_predict.py` | 8 | 새 사진·동영상·카메라에 적용 + FPS | `best.pt` → `runs/predict/` |
| `09_export.py` | 9 | 라즈베리파이용 ONNX/NCNN 변환 | `best.pt` → `best.onnx`, `best_ncnn_model/` |
| `10_yolo11_test.py` | Pi | 라즈봇 카메라에 탐지 박스 표시 | `best.onnx` → 화면 |
| `common.py` | – | 공통 함수 모듈 (직접 실행하지 않음) | – |

---

## 2. 파일별 설명

### `01_prepare_images.py` — 수집 데이터 정리

**하는 일**
1. 동영상에서 N 프레임마다 1장 추출 (`prepare.video_every_n`)
2. 너무 큰 이미지는 축소, 너무 작거나 깨진 이미지는 제외
3. 거의 같은 사진(연속 프레임)을 dHash 로 제거
4. `<원본폴더/파일이름>_<번호>.jpg` 로 저장 → 4단계에서 같은 원본끼리 묶는 데 사용

```bash
python3 01_prepare_images.py
```

```bash
python3 01_prepare_images.py --src ~/captures --every 5 --dedupe 0
```

| 옵션 | 뜻 |
|---|---|
| `--src` | 원본 폴더 (기본 `data/raw`) |
| `--dst` | 출력 폴더 (기본 `data/labeled/images`) |
| `--every` | 동영상 몇 프레임마다 1장 |
| `--dedupe` | 중복 판정 거리 (0 = 중복 제거 끄기) |

---

### `02_label_tool.py` — 라벨링 도구

**하는 일**: 이미지에 마우스로 박스를 그려 `labels/<이미지이름>.txt` (YOLO 형식)로 저장합니다.
박스 없이 넘긴 이미지는 빈 txt 가 생겨 '배경 사진'으로 학습됩니다.

```bash
python3 02_label_tool.py --only-unlabeled
```

| 키 | 동작 | 키 | 동작 |
|---|---|---|---|
| 왼쪽 드래그 | 박스 그리기 | 오른쪽 클릭 | 박스 삭제 |
| `0`~`9` | 클래스 선택/변경 | `d` / Space | 저장 후 다음 |
| `a` | 저장 후 이전 | `f` | 라벨 없는 다음 사진 |
| `u` / ESC | 바로 이전 취소 (드래그 중이면 그 박스) | `c` | 모든 박스 지우기 |
| `s` | 저장 | `h` | 도움말 |
| `q` | 저장 후 종료 | | |

옵션: `--only-unlabeled` (라벨 없는 사진부터), `--start N` (N번째 사진부터). 자세한 구조: `02_label_tool.md`

---

### `02b_auto_label.py` — 자동 사전 라벨링 (선택)

**하는 일**: 이미 학습된 모델로 라벨 없는 사진에 박스를 미리 만들어 둡니다. 사람은 02 로 **검토·수정만** 하면 됩니다.
⚠ 자동 라벨은 반드시 사람이 확인하세요.

```bash
python3 02b_auto_label.py --weights ../models/best.pt --conf 0.4
```

옵션: `--weights` (필수), `--conf`, `--imgsz`, `--overwrite` (이미 있는 라벨도 덮어쓰기)

---

### `02c_convert_voc_to_yolo.py` — XML 라벨 변환 (선택)

**하는 일**: LabelImg 를 PascalVOC 모드로 썼거나 XML 라벨을 받은 경우 YOLO txt 로 변환합니다.

```bash
python3 02c_convert_voc_to_yolo.py --xml-dir ../data/labeled/xml
```

---

### `03_check_labels.py` — 라벨 품질 점검

**하는 일**: 학습 전에 라벨 오류를 찾습니다.
- **ERROR**: 형식 오류, 클래스 번호 범위 밖, 좌표가 0~1 밖, 크기 0, 이미지 손상
- **WARN**: 라벨 없는 이미지, 이미지 없는 라벨, 아주 작은 박스, 중복 박스, 클래스 불균형
- `reports/label_preview/` 에 박스를 그린 샘플 → **눈으로 꼭 확인**

```bash
python3 03_check_labels.py
```

```bash
python3 03_check_labels.py --fix
```

옵션: `--fix` (좌표 잘라내기·잘못된 줄 삭제), `--preview N` (미리보기 수), `--strict` (ERROR 시 종료코드 1)

---

### `04_split_dataset.py` — 데이터셋 분할

**하는 일**: 라벨이 있는 사진만 train 70% / val 20% / test 10% 로 나누고 `data.yaml` 을 만듭니다.
같은 동영상·세션에서 나온 사진은 같은 쪽에 넣어 **데이터 누수**(test 점수 부풀림)를 막습니다.

```bash
python3 04_split_dataset.py
```

옵션: `--no-group` (그룹 분할 끄기), `--link` (복사 대신 링크, 디스크 절약)

---

### `05_train.py` — 학습

**하는 일**: `yolo11n.pt`(COCO 사전학습)에서 시작해 우리 데이터로 전이학습합니다.
가장 좋은 모델을 `models/best.pt` 로 자동 복사합니다. 결과 그래프는 `runs/train/<이름>/`.

```bash
python3 05_train.py -y
```

```bash
python3 05_train.py --epochs 50 --batch 8 --model yolo11s.pt
```

```bash
python3 05_train.py --resume
```

옵션: `--model`, `--epochs`, `--imgsz`, `--batch`, `--device` (auto/cpu/mps/0), `--name`, `--resume` (중단된 학습 이어서)
확인할 그래프: `results.png` (loss ↓, mAP ↑), `confusion_matrix.png`. 자세한 구조: `05_train.md`

---

### `06_validate.py` — 검증 (합격/불합격)

**하는 일**: 정답과 비교해 Precision · Recall · mAP50 · mAP50-95 를 계산하고 config 의 합격 기준으로 **PASS / FAIL** 을 판정합니다.

| 지표 | 뜻 |
|---|---|
| Precision | "있다"고 한 것 중 맞은 비율 (오탐 ↓ 이면 ↑) |
| Recall | 실제 물체 중 찾아낸 비율 (놓침 ↓ 이면 ↑) |
| mAP50 | 박스가 대략 맞았는지 (IoU 0.5) |
| mAP50-95 | 박스 위치까지 정확한지 (더 엄격) |

```bash
python3 06_validate.py -y
```

```bash
python3 06_validate.py --split test -y
```

옵션: `--weights`, `--split` (val/test), `--imgsz`, `--device`. 종료코드 PASS=0, FAIL=2

---

### `07_test.py` — 실사용 조건 테스트

**하는 일**: 로봇과 같은 조건(conf 0.5, 320px)으로 test 사진을 한 장씩 추론해 정답과 비교합니다.
TP(정탐) / FP(오탐) / FN(미탐) / WRONG(클래스 틀림)을 세고, 틀린 사진은 `reports/test_failures/` 에 저장 (초록=정답, 빨강=예측).

```bash
python3 07_test.py -y
```

```bash
python3 07_test.py --conf 0.4 --imgsz 640
```

옵션: `--weights`, `--split`, `--conf`, `--imgsz`, `--device`

---

### `08_predict.py` — 추론 (사진·동영상·카메라)

**하는 일**: 학습에 쓰지 않은 새 데이터에 모델을 적용해 결과를 눈으로 확인하고 FPS 를 측정합니다.

```bash
python3 08_predict.py --source ../raw/drive.mp4
```

```bash
python3 08_predict.py --source 0 --show
```

```bash
python3 08_predict.py --benchmark 100
```

옵션: `--weights` (.pt / .onnx / _ncnn_model), `--source` (파일·폴더·동영상·카메라번호), `--conf`, `--imgsz`, `--show` (화면 표시), `--no-save`, `--max-frames N`, `--benchmark N` (속도만 측정)

---

### `09_export.py` — 라즈베리파이용 변환

**하는 일**: `best.pt` 를 ONNX / NCNN 으로 변환하고, 같은 test 사진으로 원본과 결과가 같은지(일치율)·속도를 비교합니다.
라즈베리파이 CPU 에서는 NCNN/ONNX 가 .pt 보다 2~4배 빠릅니다.

```bash
python3 09_export.py -y
```

```bash
python3 09_export.py --formats onnx ncnn --imgsz 320
```

옵션: `--weights`, `--formats`, `--imgsz`, `--n-check N` (비교 사진 수)
⚠ 일부 macOS 에서는 NCNN 변환(pnnx)이 실패합니다 → ONNX 를 쓰거나 라즈베리파이에서 변환하세요. 자세한 구조: `09_export.md`

---

### `10_yolo11_test.py` — 라즈봇 카메라 탐지 테스트 (Pi 에서 실행)

**하는 일**: 카메라 영상에 탐지 박스만 그립니다 (**모터는 움직이지 않음**). 화면 위에 FPS·추론 시간 표시.

```bash
python3 10_yolo11_test.py --model ../models/best.onnx
```

```bash
python3 10_yolo11_test.py --source drive.mp4
```

```bash
python3 10_yolo11_test.py --headless
```

옵션: `--model`, `--source` (카메라 번호 또는 동영상), `--conf`, `--imgsz` (ONNX/NCNN 은 320 고정), `--every N` (N 프레임마다 추론), `--headless` (SSH: 화면 없이 콘솔 출력)
키: `q`/ESC 종료, `s` 화면 저장. 창이 안 뜨면 `export QT_QPA_PLATFORM=xcb`. 자세한 구조: `10_yolo11_test.md`

---

## 3. 데모 데이터로 전체 흐름 체험

라벨링이 끝난 가상 데이터(240장)로 03~09단계를 바로 돌려 볼 수 있습니다.

```bash
python3 03_check_labels.py --config ../config.demo.yaml && python3 04_split_dataset.py --config ../config.demo.yaml && python3 05_train.py -y --config ../config.demo.yaml && python3 06_validate.py -y --config ../config.demo.yaml && python3 07_test.py -y --config ../config.demo.yaml && python3 09_export.py -y --config ../config.demo.yaml
```

결과는 `pc/demo/` 아래(`models/`, `reports/`, `runs/`)에 저장됩니다.
