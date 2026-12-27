"""Optional local category detection and named visual reference matching."""
from concurrent.futures import ThreadPoolExecutor, TimeoutError as WorkerTimeout
from contextlib import ExitStack, contextmanager
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import unicodedata

# User-facing vocabulary, independent of the order of the model's categories.
NAMES = {
    "hand": "mão", "person": "pessoa", "bicycle": "bicicleta", "car": "carro",
    "motorcycle": "motocicleta", "airplane": "avião", "bus": "ônibus", "train": "trem",
    "truck": "caminhão", "boat": "barco", "traffic light": "semáforo", "fire hydrant": "hidrante",
    "stop sign": "placa de pare", "parking meter": "parquímetro", "bench": "banco",
    "bird": "pássaro", "cat": "gato", "dog": "cachorro", "horse": "cavalo", "sheep": "ovelha",
    "cow": "vaca", "elephant": "elefante", "bear": "urso", "zebra": "zebra", "giraffe": "girafa",
    "backpack": "mochila", "umbrella": "guarda-chuva", "handbag": "bolsa", "tie": "gravata",
    "suitcase": "mala", "frisbee": "frisbee", "skis": "esquis", "snowboard": "snowboard",
    "sports ball": "bola", "kite": "pipa", "baseball bat": "taco de beisebol",
    "baseball glove": "luva de beisebol", "skateboard": "skate", "surfboard": "prancha de surfe",
    "tennis racket": "raquete", "bottle": "garrafa", "wine glass": "taça", "cup": "xícara",
    "fork": "garfo", "knife": "faca", "spoon": "colher", "bowl": "tigela", "banana": "banana",
    "apple": "maçã", "sandwich": "sanduíche", "orange": "laranja", "broccoli": "brócolis",
    "carrot": "cenoura", "hot dog": "cachorro-quente", "pizza": "pizza", "donut": "rosquinha",
    "cake": "bolo", "chair": "cadeira", "couch": "sofá", "potted plant": "planta em vaso",
    "bed": "cama", "dining table": "mesa", "toilet": "vaso sanitário", "tv": "televisão",
    "laptop": "notebook", "mouse": "mouse", "remote": "controle remoto", "keyboard": "teclado",
    "cell phone": "celular", "microwave": "micro-ondas", "oven": "forno", "toaster": "torradeira",
    "sink": "pia", "refrigerator": "geladeira", "book": "livro", "clock": "relógio", "vase": "vaso",
    "scissors": "tesoura", "teddy bear": "ursinho", "hair drier": "secador", "toothbrush": "escova de dentes",
}


def _key(text):
    return " ".join(unicodedata.normalize("NFKD", text.casefold()).encode("ascii", "ignore").decode().split())


def category(text):
    aliases = {"moto": "motorcycle", "caneca": "cup", "copo": "cup", "smartphone": "cell phone",
               "maos": "hand", "televisor": "tv", "telefone": "cell phone"}
    aliases.update({_key(name): key for key, name in NAMES.items()})
    aliases.update({key: key for key in NAMES})
    return aliases.get(_key(text))


def _detections(rows, target):
    if not isinstance(rows, list) or len(rows) > 12:
        raise ValueError("invalid detector response")
    items = []
    for row in rows:
        if not isinstance(row, list) or len(row) != 3:
            raise ValueError("invalid detection")
        label, score, rect = row
        if (not isinstance(label, str) or label not in NAMES or label == "hand" or not isinstance(rect, list)
                or len(rect) != 4 or not all(type(x) in (int, float) and math.isfinite(x)
                                            for x in [score, *rect]) or not 0 <= score <= 1):
            raise ValueError("invalid label, box or score")
        if score < .35:
            continue
        x, y, w, h = rect
        box = [max(0., x), max(0., y), min(1., x+w), min(1., y+h)]
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        items.append({"source": "centernet", "class": label,
                      "label": NAMES[label], "score": score, "box": box, "requested": label == target})
    return sorted(items, key=lambda d: (not d["requested"], -d["score"]))


class Detector:
    def __init__(self):
        node = shutil.which("node")
        if not node:
            raise ValueError("Node.js ausente. Consulte docs/recognition.md.")
        root = Path(os.environ.get("REA3D_MODELS", Path.home() / ".rea3d")).resolve()
        self.command = [node, str(Path(__file__).with_name("detect.cjs")), str(root)]
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.worker = None
        try:
            self._start()
        except BaseException:
            self.close()
            raise

    def _start(self):
        self.worker = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL)
        if self._exchange(b"") != "ready":
            self._stop()
            raise ValueError("Resposta inesperada do detector local.")

    def _stop(self):
        if self.worker is not None:
            process, self.worker = self.worker, None
            if process.poll() is None:
                process.kill()
            process.wait()
            process.stdout.close()
            try:
                process.stdin.close()
            except BrokenPipeError:
                pass

    def close(self):
        self._stop()
        self.pool.shutdown()

    def _exchange(self, frame):
        process = self.worker

        def exchange():
            if frame:
                process.stdin.write(frame)
                process.stdin.flush()
            line = process.stdout.readline(16384)
            if not line.endswith(b"\n"):
                raise ValueError("invalid response")
            return json.loads(line)

        try:
            return self.pool.submit(exchange).result(timeout=45)
        except (OSError, ValueError, WorkerTimeout, RecursionError) as exc:
            self._stop()
            raise ValueError("Falha no detector local. Confira Node.js e os modelos em docs/recognition.md.") from exc

    def predict(self, rgb, target):
        h, w = rgb.shape[:2]
        if min(h, w) < 32:
            return []
        if self.worker is None:
            self._start()
        header = h.to_bytes(4, "big") + w.to_bytes(4, "big")
        return _detections(self._exchange(header + rgb.tobytes()), target)


def hand_boxes(model, rgb, target):
    """Estimate visible extents only. Handedness scores do not measure detection quality."""
    if min(rgb.shape[:2]) < 32:
        return []
    try:
        hands = model.process(rgb).multi_hand_landmarks or []
    except RuntimeError as exc:
        raise ValueError("Falha ao analisar mãos.") from exc
    found = []
    for hand in hands:
        if len(hand.landmark) != 21:
            continue
        x = [p.x for p in hand.landmark]
        y = [p.y for p in hand.landmark]
        if not all(map(math.isfinite, x+y)):
            continue
        box = [max(0., min(x)), max(0., min(y)), min(1., max(x)), min(1., max(y))]
        if box[0] < box[2] and box[1] < box[3]:
            found.append({"source": "mediapipe", "class": "hand", "label": "mão",
                          "requested": target == "hand", "box": box})
    return found


def mentioned_category(request):
    """Suggest a class only for a single unambiguous term. Keep the user's override."""
    text = _key(request)
    if re.search(r"\b(nao|sem|ignorar|ignore|excluir|remover|exceto)\b", text):
        return None
    words = re.findall(r"[a-z0-9-]+", text)
    matches = set()
    for n in (1, 2, 3):
        for i in range(len(words)-n+1):
            name = category(" ".join(words[i:i+n]))
            if name and name != "hand":
                matches.add(name)
    return next(iter(matches)) if len(matches) == 1 else None


class Reference:
    """Look for a textured, approximately planar crop. Never infer object identity."""
    def __init__(self, path, label):
        import cv2
        from .matching import LIMIT, _features
        from .vision import analyze_image
        from PIL import Image

        try:
            details, _, rgb = analyze_image(Path(path), "none", 35, 1024)
        except (SyntaxError, OverflowError, TypeError, KeyError, IndexError, Image.DecompressionBombError) as exc:
            raise ValueError("Referência visual inválida.") from exc
        self.label = label or "Referência"
        self.digest = details["sha256"]
        self.size = details["analysis_size_px"]
        self.extractor = cv2.SIFT_create(nfeatures=LIMIT)
        if min(self.size) < 32:
            raise ValueError("Referência muito pequena.")
        self.features = _features(rgb, self.extractor)
        if len(self.features[0]) < 12:
            raise ValueError("Referência sem detalhes suficientes. Use uma face com textura.")

    def locate(self, rgb, details):
        import cv2
        import numpy as np
        from .matching import _features, _compare, _geometry

        if details["sha256"] == self.digest:
            return None, "source_image"
        data = _compare(self.features, _features(rgb, self.extractor), cv2.NORM_L2)
        if "points" not in data:
            return None, data["reason"]
        w, h = self.size
        width, height = details["analysis_size_px"]
        try:
            fit = _geometry(*data["points"], (self.size, [width, height]))
        except (np.linalg.LinAlgError, cv2.error):
            return None, "unstable_fit"
        if fit.get("model") != "homography" or fit["planar_frame_overlap_fraction"][0] < .65:
            return None, "insufficient_planar_support"
        corners = np.float32([[[0, 0], [w, 0], [w, h], [0, h]]])
        projected = cv2.perspectiveTransform(corners, np.array(fit["matrix"]))[0]
        if cv2.contourArea(projected, oriented=True) <= 0:
            return None, "flipped_projection"
        xy = np.clip(projected / [width, height], 0, 1)
        box = np.concatenate((xy.min(axis=0), xy.max(axis=0))).tolist()
        return {"label": self.label, "source": "reference", "requested": True, "box": box,
                "inliers": fit["inliers"], "inlier_fraction": fit["inlier_fraction"]}, "candidate"


@contextmanager
def configure(source, semantic, target, reference, hands, request):
    if not (semantic or reference or hands or target is not None):
        yield None
        return
    if source is None:
        raise ValueError("Forneça fotos para usar reconhecimento.")
    if target is not None and (not target.strip() or len(target) > 100 or re.search(r"[\x00-\x1f]", target)):
        raise ValueError("Informe um nome de alvo com 1 a 100 caracteres.")
    key = category(target) if target else (mentioned_category(request) if semantic and not reference else None)
    if target and not key and not reference:
        raise ValueError("Categoria desconhecida. Para uma peça específica use --reference com uma foto recortada.")
    ref = Reference(reference, target) if reference else None
    detector = Detector() if semantic or (target and key != "hand" and not ref) else None
    with ExitStack() as stack:
        if detector:
            stack.callback(detector.close)
        model = None
        if hands or (key == "hand" and ref is None):
            try:
                import mediapipe as mp
                if mp.__version__ != "0.10.21":
                    raise ImportError
                model = stack.enter_context(mp.solutions.hands.Hands(
                    static_image_mode=True, max_num_hands=4, min_detection_confidence=.5))
            except (ImportError, AttributeError, RuntimeError, OSError) as exc:
                raise ValueError("Instale o extra hands em ambiente separado. Veja docs/recognition.md.") from exc
        yield detector, key, ref, model
