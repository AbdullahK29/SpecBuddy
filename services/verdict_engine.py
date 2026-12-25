"""Hybrid verdict.

1. Games in the FPS dataset (24 games) -> ML FPS model, plus the RAM rule.
2. Every other game -> rule check of the user's scores against the game's Steam minimum and
   recommended requirements. Labelled "Estimate from Steam requirements only".
The leave-one-game-out test showed the ML model is not reliable for games it has never seen
(MAE about 36 FPS), which is why the rule check is used for them.
"""
import math

from services.app_settings import FPS_PLAYABLE, FPS_SMOOTH, STEAM_STORE_PAGE_URL

LABELS = {"runs_well": "Runs well", "runs_low": "Runs on low settings", "below_min": "Below minimum", "unknown": "Not enough data"}
WORDS = {"ok": "OK", "weak": "Weak", "low": "Low", "unknown": "?"}
# Steam requirement lines are often generous for CPUs, so CPUs get more slack than GPUs.
TOLERANCE = {"GPU": 0.95, "CPU": 0.85, "RAM": 1.0}
METHOD_LABELS = {"ml_model": "ML prediction from measured FPS data", "requirements_rule": "Estimate from Steam requirements only"}


def fmt_score(value):
    return f"{int(round(value)):,}" if value else None


class VerdictEngine:
    def __init__(self, fps_predictor):
        self.fps = fps_predictor

    # ---------- part-by-part comparison ----------
    @staticmethod
    def part_status(part: str, yours, minimum, recommended) -> str:
        if yours is None or (minimum is None and recommended is None):
            return "unknown"
        tol = TOLERANCE[part]
        if minimum is not None and yours < minimum * tol:
            return "low"
        if recommended is not None:
            return "ok" if yours >= recommended * tol else "weak"
        return "ok"

    def compare_parts(self, game: dict, profile: dict) -> list[dict]:
        cpu, gpu, ram = profile.get("cpu") or {}, profile.get("gpu") or {}, profile.get("ram_gb")
        rows = [
            ("CPU", cpu.get("name"), cpu.get("score"), game.get("req_cpu_min"), game.get("req_cpu_rec"), "score"),
            ("GPU", gpu.get("name"), gpu.get("score"), game.get("req_gpu_min"), game.get("req_gpu_rec"), "score"),
            ("RAM", f"{ram:g} GB" if ram else None, ram, game.get("req_ram_min"), game.get("req_ram_rec"), "gb"),
        ]
        parts = []
        for part, name, value, mn, rc, unit in rows:
            status = self.part_status(part, value, mn, rc)
            if unit == "gb":
                need = " / ".join(x for x in [f"min {mn:g} GB" if mn else None, f"rec {rc:g} GB" if rc else None] if x)
                yours = name
            else:
                need = " / ".join(x for x in [f"min {fmt_score(mn)}" if mn else None, f"rec {fmt_score(rc)}" if rc else None] if x)
                yours = f"{name} ({fmt_score(value)})" if name else None
            parts.append({"part": part, "yours": yours or "not saved", "needs": need or "not listed by the game",
                          "status": status, "word": WORDS[status], "value": value, "min": mn, "rec": rc})
        return parts

    @staticmethod
    def weakest(parts: list[dict], level: str) -> str | None:
        ratios = [(p["value"] / p[level], p["part"]) for p in parts if p["value"] and p.get(level)]
        return min(ratios)[1] if ratios else None

    # ---------- main entry ----------
    def evaluate(self, game: dict, profile: dict, setting: str | None = None) -> dict:
        parts = self.compare_parts(game, profile)
        if self.fps.knows(game.get("known_key")) and (profile.get("gpu") and profile.get("cpu")):
            card = self._ml_verdict(game, profile, parts, setting)
        else:
            card = self._rule_verdict(game, parts, setting)
        card.update({
            "type": "verdict",
            "game": game["name"],
            "appid": game.get("appid"),
            "store_url": STEAM_STORE_PAGE_URL.format(app_id=game["appid"]) if game.get("appid") else None,
            "parts": [{k: p[k] for k in ("part", "yours", "needs", "status", "word")} for p in parts],
            "label": LABELS[card["verdict"]],
            "method_label": METHOD_LABELS[card["method"]],
        })
        notes = card.setdefault("notes", [])
        cpu = profile.get("cpu") or {}
        if cpu.get("assumed"):
            notes.append(f"You did not give the exact CPU model, so I used a typical {cpu['name'].split(' (')[0]} score.")
        if game.get("source") == "steam_live":
            notes.append("Requirements fetched live from the Steam store.")
        return card

    def _ml_verdict(self, game, profile, parts, setting):
        cpu, gpu, ram = profile["cpu"], profile["gpu"], profile.get("ram_gb")
        key = game["known_key"]
        med = self.fps.predict(key, gpu["score"], cpu["score"], cpu["thread"], "med")
        mx = self.fps.predict(key, gpu["score"], cpu["score"], cpu["thread"], "max")
        asked = mx if setting == "max" else med
        if setting == "max":
            verdict = "runs_well" if mx["fps"] >= FPS_SMOOTH else "runs_low" if med["fps"] >= FPS_PLAYABLE else "below_min"
        else:
            verdict = "runs_well" if med["fps"] >= FPS_SMOOTH else "runs_low" if med["fps"] >= FPS_PLAYABLE else "below_min"
        main_problem = None
        if verdict != "runs_well":
            m = self.fps.meta
            gpu_boost = self.fps.predict(key, m["gpu_max"], cpu["score"], cpu["thread"], "max")["fps"]
            cpu_boost = self.fps.predict(key, gpu["score"], m["cpu_max"], m["thread_max"], "max")["fps"]
            main_problem = "GPU" if gpu_boost >= cpu_boost else "CPU"
        notes = []
        ram_min = game.get("req_ram_min")
        if ram and ram_min and ram < ram_min:
            verdict, main_problem = "below_min", "RAM"
            notes.append(f"Your {ram:g} GB RAM is under the game's {ram_min:g} GB minimum, so it may stutter or not start, whatever the FPS estimate says.")
        if med["outside_training_range"]:
            notes.append("Your hardware is outside the range of the training data, so treat the FPS numbers as a rough guide.")
        fps_text = (f"Medium: about {med['fps']} FPS ({med['low']}-{med['high']}) · "
                    f"Max: about {mx['fps']} FPS ({mx['low']}-{mx['high']}) at 1080p")
        return {"verdict": verdict, "method": "ml_model", "fps_text": fps_text, "main_problem": main_problem,
                "fps": {"med": med, "max": mx, "asked": asked}, "notes": notes, "setting": setting or "med"}

    def _rule_verdict(self, game, parts, setting):
        statuses = {p["part"]: p["status"] for p in parts}
        known = [s for s in statuses.values() if s != "unknown"]
        if not known:
            return {"verdict": "unknown", "method": "requirements_rule", "main_problem": None,
                    "fps_text": "This game does not list requirements I can compare.", "notes": []}
        if "low" in known:
            low_parts = [p for p in parts if p["status"] == "low"]
            verdict = "below_min"
            main = self.weakest(low_parts, "min") or low_parts[0]["part"]
            fps_text = "Likely under 30 FPS, even on low settings (estimate)."
        elif all(s == "ok" for s in known) and statuses.get("GPU") != "unknown":
            verdict, main = "runs_well", None
            fps_text = "Around 60 FPS on high settings at 1080p (estimate)."
        else:
            verdict = "runs_low"
            weak_parts = [p for p in parts if p["status"] == "weak"]
            main = self.weakest(weak_parts, "rec") if weak_parts else None
            fps_text = self._rule_fps_text(parts, main)
        if setting == "max" and verdict == "runs_low":
            fps_text += " High or max settings are above what your PC can hold smoothly."
        notes = []
        if statuses.get("GPU") == "unknown":
            notes.append("The game's graphics requirement could not be matched to a benchmark score.")
        return {"verdict": verdict, "method": "requirements_rule", "main_problem": main, "fps_text": fps_text,
                "notes": notes, "setting": setting or "med"}

    @staticmethod
    def _rule_fps_text(parts, main=None) -> str:
        gpu = next(p for p in parts if p["part"] == "GPU")
        if gpu["status"] == "ok":
            return (f"Around 40-60 FPS on medium settings (estimate). Your {main or 'other parts'} "
                    "is below the recommended spec, so expect some drops.")
        if gpu["value"] and gpu["min"] and gpu["rec"] and gpu["rec"] > gpu["min"]:
            pos = math.log(gpu["value"] / gpu["min"]) / math.log(gpu["rec"] / gpu["min"])
            pos = min(max(pos, 0.0), 1.0)
            mid = 30 + 30 * pos
            return f"Around {int(mid * 0.85)}-{int(mid * 1.1)} FPS on low to medium settings (estimate)."
        return "Around 30-45 FPS on low to medium settings (estimate)."
