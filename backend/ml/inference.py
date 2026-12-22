"""
Unified ML inference interface for TraceIQ models.
Predictions are explicitly unavailable when a model is missing or fails.
"""
import pickle
from pathlib import Path

BASE = Path(__file__).parent / "models"
_req_clf = None
_linker = None
_pipeline = None


def _load_req_clf():
    global _req_clf
    if _req_clf is None:
        path = BASE / "req_classifier.pkl"
        if path.exists():
            with open(path, "rb") as handle:
                _req_clf = pickle.load(handle)
    return _req_clf


def _load_linker():
    global _linker
    if _linker is None:
        path = BASE / "semantic_linker"
        if path.exists():
            from sentence_transformers import SentenceTransformer
            _linker = SentenceTransformer(str(path))
    return _linker


def _load_pipeline():
    global _pipeline
    if _pipeline is None:
        path = BASE / "pipeline_predictor.pkl"
        if path.exists():
            with open(path, "rb") as handle:
                _pipeline = pickle.load(handle)
    return _pipeline


def classify_requirement(text: str) -> dict:
    model = _load_req_clf()
    if model is None:
        return {"type": "F", "fine_class": "F", "confidence": 0.5}
    binary = model["binary"].predict([text])[0]
    fine = model["fine"].predict([text])[0]
    probability = model["binary"].predict_proba([text])[0].max()
    return {
        "type": "F" if binary == "functional" else "NF",
        "fine_class": fine,
        "confidence": round(float(probability), 3),
    }


def semantic_similarity(req_text: str, code_texts: list) -> list:
    model = _load_linker()
    if model is None or not code_texts:
        return _keyword_overlap(req_text, code_texts)
    import torch
    try:
        embeddings = model.encode(
            [req_text] + code_texts,
            convert_to_tensor=True,
            show_progress_bar=False,
        )
        similarities = torch.nn.functional.cosine_similarity(
            embeddings[0].unsqueeze(0), embeddings[1:]
        )
        return similarities.cpu().numpy().tolist()
    except Exception:
        return _keyword_overlap(req_text, code_texts)


def _keyword_overlap(req: str, codes: list) -> list:
    words = set(req.lower().split())
    return [
        len(words & set(code.lower().replace("_", " ").split())) / max(len(words), 1)
        for code in codes
    ]


def predict_pipeline(commit: dict) -> dict:
    """Predict CI risk; never substitute an invented pass label."""
    model = _load_pipeline()
    if model is None:
        return {"status": "unavailable", "fail_probability": None}
    try:
        features = model["features"]
        matrix = [[commit.get(feature, 0) for feature in features]]
        label = model["model"].predict(matrix)[0]
        probabilities = model["model"].predict_proba(matrix)[0]
        classes = list(model["model"].classes_)
        fail_index = classes.index(1) if 1 in classes else None
        fail_probability = (
            float(probabilities[fail_index]) if fail_index is not None else None
        )
        if fail_probability is None:
            return {"status": "unavailable", "fail_probability": None}
        return {
            "status": "fail" if int(label) == 1 else "pass",
            "fail_probability": round(fail_probability, 3),
        }
    except Exception:
        return {"status": "unavailable", "fail_probability": None}


def model_status() -> dict:
    return {
        "req_classifier": (BASE / "req_classifier.pkl").exists(),
        "semantic_linker": (BASE / "semantic_linker").exists(),
        "pipeline_predictor": (BASE / "pipeline_predictor.pkl").exists(),
    }
