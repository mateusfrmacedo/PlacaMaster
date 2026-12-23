"""CPU inference with the two default FastALPR models for Python 3.8."""

from pathlib import Path
from types import SimpleNamespace
import cv2
import numpy as np
import onnxruntime as ort


class ALPR:
    def __init__(self, root=None):
        root = root or Path(__file__).parent / "models"
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2

        def load(name):
            return ort.InferenceSession(
                str(root / name), options, providers=["CPUExecutionProvider"]
            )

        self.detector = load("detector.onnx")
        self.reader = load("reader.onnx")

    def recognize(self, plate):
        rgb = cv2.cvtColor(cv2.resize(plate, (128, 64)), cv2.COLOR_BGR2RGB)
        probs = self.reader.run(["plate"], {"input": rgb[None]})[0][0]
        alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ_"
        text = "".join(alphabet[i] for i in probs.argmax(axis=1)).rstrip("_")
        return SimpleNamespace(
            text=text, confidence=probs.max(axis=1)[: len(text)].tolist()
        )

    def predict(self, frame):
        if isinstance(frame, str):
            frame = cv2.imread(frame)
        h, w = frame.shape[:2]
        scale = 384 / max(h, w)
        width, height = max(1, round(w * scale)), max(1, round(h * scale))
        dx, dy = (384 - width) / 2, (384 - height) / 2
        x, y = int(dx), int(dy)
        canvas = np.full((384, 384, 3), 114, np.uint8)
        canvas[y : y + height, x : x + width] = cv2.resize(frame, (width, height))
        tensor = cv2.dnn.blobFromImage(canvas, 1 / 255, swapRB=True)
        rows = self.detector.run(["output0"], {"images": tensor})[0]
        results = []
        for _, left, top, right, bottom, _, score in rows:
            if score < 0.4:
                continue
            x1, y1 = max(0, int((left - dx) / scale)), max(0, int((top - dy) / scale))
            x2, y2 = min(w, int((right - dx) / scale)), min(
                h, int((bottom - dy) / scale)
            )
            if x1 >= x2 or y1 >= y2:
                continue
            box = SimpleNamespace(x1=x1, y1=y1, x2=x2, y2=y2)
            results.append(
                SimpleNamespace(
                    detection=SimpleNamespace(bounding_box=box),
                    ocr=self.recognize(frame[y1:y2, x1:x2]),
                )
            )
        return results
