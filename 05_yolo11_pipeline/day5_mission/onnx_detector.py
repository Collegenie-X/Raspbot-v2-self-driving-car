# -*- coding: utf-8 -*-
"""
YOLO11 ONNX 검출기 (04_drive_onnx.py 와 동일)
  det = OnnxDetector("best.onnx")
  det.predict(frame, conf=0.45) → [(클래스이름, 점수, [x1, y1, x2, y2]), ...]

  ■ 멈춤 방지
    - conf 가 낮으면 후보 박스가 수천 개 → 파이썬 NMS 가 수 초 걸려 루프 전체가 멈춤
      → 점수 상위 MAX_CANDIDATES 개만 NMS, 결과도 MAX_DET 개까지만
    - NaN / 크기 0 박스 버리기 (화면 그릴 때 int(nan) 오류 방지)
    - onnxruntime 쓰레드 수 제한 (Pi 코어를 YOLO 가 다 먹어서 카메라 · 화면이 굶지 않게)
"""
import ast
import os

import cv2
import numpy as np


MAX_CANDIDATES = 100   # NMS 에 넣을 최대 후보 수
MAX_DET = 20           # 최종 결과 최대 개수
MIN_CONF = 0.10        # conf 를 아무리 낮춰도 이 아래로는 안 내려감


class OnnxDetector:
    def __init__(self, path):
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.intra_op_num_threads = max(1, min(3, (os.cpu_count() or 4) - 1))  # 코어 1개는 남겨 둠
        so.inter_op_num_threads = 1
        self.sess = ort.InferenceSession(str(path), sess_options=so, providers=["CPUExecutionProvider"])
        inp = self.sess.get_inputs()[0]
        self.input_name = inp.name
        self.size = int(inp.shape[2]) if isinstance(inp.shape[2], int) else 320
        meta = self.sess.get_modelmeta().custom_metadata_map
        self.names = ast.literal_eval(meta["names"]) if "names" in meta else {}

    def predict(self, frame, conf=0.5, iou=0.5):
        # ① letterbox: 비율 유지하며 size x size 로 (빈 곳은 회색 114)
        if frame is None or frame.ndim != 3 or frame.shape[0] < 2 or frame.shape[1] < 2:
            return []
        conf = max(float(conf), MIN_CONF)
        h, w = frame.shape[:2]
        r = min(self.size / h, self.size / w)
        nw, nh = round(w * r), round(h * r)
        px, py = (self.size - nw) / 2, (self.size - nh) / 2
        img = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_LINEAR)
        img = cv2.copyMakeBorder(img, round(py - 0.1), round(py + 0.1), round(px - 0.1),
                                 round(px + 0.1), cv2.BORDER_CONSTANT, value=(114, 114, 114))
        # ② BGR → RGB, 0~1, (1,C,H,W)
        blob = img[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255.0
        out = self.sess.run(None, {self.input_name: np.ascontiguousarray(blob)})[0][0].T
        # ③ 점수 필터
        scores = out[:, 4:]
        cls = scores.argmax(1)
        sc = scores[np.arange(len(cls)), cls]
        keep = (sc >= conf) & np.isfinite(out[:, :4]).all(1) & (out[:, 2] > 1) & (out[:, 3] > 1)
        out, cls, sc = out[keep], cls[keep], sc[keep]
        if not len(sc):
            return []
        if len(sc) > MAX_CANDIDATES:                  # 상위 후보만 (NMS 시간 제한)
            top = np.argsort(sc)[::-1][:MAX_CANDIDATES]
            out, cls, sc = out[top], cls[top], sc[top]
        # ④ 원본 좌표로 되돌리기 + NMS
        cx, cy, bw, bh = out[:, 0], out[:, 1], out[:, 2], out[:, 3]
        boxes = np.stack([(cx - bw / 2 - px) / r, (cy - bh / 2 - py) / r,
                          (cx + bw / 2 - px) / r, (cy + bh / 2 - py) / r], 1)
        keep = self.nms(boxes, sc, iou)[:MAX_DET]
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
