# -*- coding: utf-8 -*-
"""
YOLO11 ONNX 검출기 (04_drive_onnx.py 와 동일)
  det = OnnxDetector("best.onnx")
  det.predict(frame, conf=0.45) → [(클래스이름, 점수, [x1, y1, x2, y2]), ...]
"""
import ast

import cv2
import numpy as np


class OnnxDetector:
    def __init__(self, path):
        import onnxruntime as ort
        self.sess = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        inp = self.sess.get_inputs()[0]
        self.input_name = inp.name
        self.size = int(inp.shape[2]) if isinstance(inp.shape[2], int) else 320
        meta = self.sess.get_modelmeta().custom_metadata_map
        self.names = ast.literal_eval(meta["names"]) if "names" in meta else {}

    def predict(self, frame, conf=0.5, iou=0.5):
        # ① letterbox: 비율 유지하며 size x size 로 (빈 곳은 회색 114)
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
        keep = sc >= conf
        out, cls, sc = out[keep], cls[keep], sc[keep]
        if not len(sc):
            return []
        # ④ 원본 좌표로 되돌리기 + NMS
        cx, cy, bw, bh = out[:, 0], out[:, 1], out[:, 2], out[:, 3]
        boxes = np.stack([(cx - bw / 2 - px) / r, (cy - bh / 2 - py) / r,
                          (cx + bw / 2 - px) / r, (cy + bh / 2 - py) / r], 1)
        keep = self.nms(boxes, sc, iou)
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
