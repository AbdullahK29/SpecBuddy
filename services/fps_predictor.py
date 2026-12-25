"""Wraps the trained FPS model (ml/train_fps_models.py).

Model: HistGradientBoostingRegressor on log(FPS), trained on OpenML fps_benchmark (44992).
Features: gpu_score, cpu_score, cpu_thread, setting (0 = med, 1 = max), game_code.
Two quantile models (10% and 90%) give the FPS range shown to the user.

The training data only has desktop parts from 2016-2019 (GPU scores 5,090 to 21,796). Trees cannot
extrapolate, so for a weaker part we predict at the lowest trained score and scale down with
power-law exponents fitted on the low-end rows (stored in the model file as gpu_exponent / cpu_exponent).
"""
import math

import joblib
import pandas as pd

from services.app_settings import FPS_MODEL_FILE

FEATURES = ["gpu_score", "cpu_score", "cpu_thread", "setting", "game_code"]


class FpsPredictor:
    def __init__(self, path=FPS_MODEL_FILE):
        bundle = joblib.load(path)
        self.model, self.low, self.high, self.meta = bundle["model"], bundle["low"], bundle["high"], bundle["meta"]
        self.game_codes: dict = self.meta["game_codes"]
        # The first prediction is slow (thread pool start-up), so do it now instead of on the user's first question.
        self.predict(next(iter(self.game_codes)), self.meta["gpu_min"], self.meta["cpu_min"], self.meta["thread_min"])

    def knows(self, game_key: str | None) -> bool:
        return game_key in self.game_codes

    def predict(self, game_key: str, gpu_score: float, cpu_score: float, cpu_thread: float, setting: str = "med") -> dict:
        m = self.meta
        g = min(max(gpu_score, m["gpu_min"]), m["gpu_max"])
        c = min(max(cpu_score, m["cpu_min"]), m["cpu_max"])
        t = min(max(cpu_thread, m["thread_min"]), m["thread_max"])
        row = pd.DataFrame([[g, c, t, 1 if setting == "max" else 0, self.game_codes[game_key]]], columns=FEATURES)
        scale = 1.0
        if gpu_score < m["gpu_min"]:
            scale *= (gpu_score / m["gpu_min"]) ** m["gpu_exponent"]
        if cpu_score < m["cpu_min"]:
            scale *= (cpu_score / m["cpu_min"]) ** m["cpu_exponent"]
        fps = math.exp(self.model.predict(row)[0]) * scale
        low = math.exp(self.low.predict(row)[0]) * scale
        high = math.exp(self.high.predict(row)[0]) * scale
        low, high = min(low, fps), max(high, fps)
        return {
            "fps": round(fps),
            "low": round(low),
            "high": round(high),
            "outside_training_range": gpu_score < m["gpu_min"] or cpu_score < m["cpu_min"]
            or gpu_score > m["gpu_max"] or cpu_score > m["cpu_max"],
        }
