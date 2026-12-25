"""Upgrade advice.

For an ML game: re-runs the FPS model with each part from a cheapest-first upgrade list and
picks the first one that reaches 60 FPS on max settings.
For other games: finds each part below the game's recommended spec and picks the first part
from the upgrade list that meets it.
With no game: checks the 300 most popular catalog games and names the part that holds back the most of them.
"""
import math

from services.app_settings import FPS_SMOOTH

LAPTOP_NOTE = ("On most laptops only the RAM can be upgraded. The CPU and GPU are soldered to the board, "
               "so a faster GPU or CPU means a different laptop.")
RAM_STEPS = [8, 16, 32, 64]


def ram_step(needed: float) -> int:
    return next((s for s in RAM_STEPS if s >= needed), int(math.ceil(needed)))


class UpgradeAdvisor:
    def __init__(self, hardware_catalog, verdict_engine, game_catalog):
        self.hw = hardware_catalog
        self.verdict = verdict_engine
        self.games = game_catalog

    def advise(self, profile: dict, game: dict | None = None, setting: str = "max") -> dict:
        laptop = bool(profile.get("is_laptop"))
        if game is None:
            card = self._general(profile, laptop)
        elif self.verdict.fps.knows(game.get("known_key")):
            card = self._ml_game(profile, game, laptop)
        else:
            card = self._rule_game(profile, game, laptop)
        card["type"] = "upgrade"
        card["laptop_note"] = LAPTOP_NOTE if laptop and card["steps"] else None
        return card

    # ---------- helpers ----------
    def _better_gpu(self, current: float, needed: float, laptop: bool) -> dict | None:
        for g in self.hw.gpu_ladder(laptop):
            if g["score"] > current and g["score"] >= needed:
                return g
        return None

    def _better_cpu(self, current: float, needed: float) -> dict | None:
        for c in self.hw.cpu_ladder():
            if c["score"] > current and c["score"] >= needed:
                return c
        return None

    def _ram_step_if_needed(self, profile, game) -> dict | None:
        ram = profile.get("ram_gb") or 0
        target = game.get("req_ram_rec") or game.get("req_ram_min")
        if target and ram < target:
            new = ram_step(target)
            return {"part": "RAM", "from": f"{ram:g} GB", "to": f"{new} GB",
                    "why": f"{game['name']} recommends {target:g} GB.", "priority": 0 if ram < (game.get("req_ram_min") or 0) else 2}
        return None

    # ---------- ML games ----------
    def _ml_game(self, profile, game, laptop):
        cpu, gpu = profile["cpu"], profile["gpu"]
        key = game["known_key"]
        now = self.verdict.fps.predict(key, gpu["score"], cpu["score"], cpu["thread"], "max")["fps"]
        steps = []
        ram = self._ram_step_if_needed(profile, game)
        if ram:
            steps.append(ram)
        if now < FPS_SMOOTH:
            pick = None
            for g in self.hw.gpu_ladder(laptop):
                if g["score"] <= gpu["score"]:
                    continue
                fps = self.verdict.fps.predict(key, g["score"], cpu["score"], cpu["thread"], "max")["fps"]
                if fps >= FPS_SMOOTH:
                    pick = (g, fps)
                    break
            if pick:
                steps.append({"part": "GPU", "from": gpu["name"], "to": pick[0]["name"], "priority": 1,
                              "why": f"The FPS model predicts about {pick[1]} FPS on max settings with it (now about {now})."})
            else:
                for c in self.hw.cpu_ladder():
                    if c["score"] <= cpu["score"]:
                        continue
                    best_gpu = self.hw.gpu_ladder(laptop)[-1]
                    fps = self.verdict.fps.predict(key, max(best_gpu["score"], gpu["score"]), c["score"], c["thread"], "max")["fps"]
                    if fps >= FPS_SMOOTH:
                        steps.append({"part": "GPU", "from": gpu["name"], "to": best_gpu["name"], "priority": 1,
                                      "why": "A faster GPU is the biggest step."})
                        steps.append({"part": "CPU", "from": cpu["name"], "to": c["name"], "priority": 1,
                                      "why": f"With both, the model predicts about {fps} FPS on max settings."})
                        break
        summary = (f"Your PC already gets about {now} FPS on max settings in {game['name']}, so no upgrade is needed."
                   if not steps else f"To play {game['name']} on max settings at 60 FPS, upgrade in this order:")
        return {"game": game["name"], "target": "Max settings, 60 FPS", "steps": sorted(steps, key=lambda s: s["priority"]), "summary": summary,
                "method_label": "Based on the ML FPS model"}

    # ---------- other games ----------
    def _rule_game(self, profile, game, laptop):
        cpu, gpu = profile.get("cpu") or {}, profile.get("gpu") or {}
        steps = []
        ram = self._ram_step_if_needed(profile, game)
        if ram:
            steps.append(ram)
        gpu_need = game.get("req_gpu_rec") or game.get("req_gpu_min")
        if gpu_need and gpu.get("score", 0) < gpu_need * 0.95:
            pick = self._better_gpu(gpu.get("score", 0), gpu_need * 0.95, laptop)
            if pick:
                steps.append({"part": "GPU", "from": gpu.get("name"), "to": pick["name"], "priority": 1,
                              "why": f"Its score ({pick['score']:,.0f}) meets the game's recommended GPU ({gpu_need:,.0f})."})
        cpu_need = game.get("req_cpu_rec") or game.get("req_cpu_min")
        if cpu_need and cpu.get("score", 0) < cpu_need * 0.85:
            pick = self._better_cpu(cpu.get("score", 0), cpu_need * 0.85)
            if pick:
                steps.append({"part": "CPU", "from": cpu.get("name"), "to": pick["name"], "priority": 3,
                              "why": f"Its score ({pick['score']:,.0f}) meets the game's recommended CPU ({cpu_need:,.0f})."})
        summary = (f"Your PC already meets the recommended spec for {game['name']}." if not steps
                   else f"To play {game['name']} on high settings, upgrade in this order:")
        return {"game": game["name"], "target": "Recommended spec (high settings)", "steps": sorted(steps, key=lambda s: s["priority"]),
                "summary": summary, "method_label": "Based on Steam recommended requirements"}

    # ---------- no game ----------
    def _general(self, profile, laptop):
        counts = {"GPU": 0, "CPU": 0, "RAM": 0}
        needs = {"GPU": [], "CPU": [], "RAM": []}
        games = self.games.games_with_genres(None, limit=300)
        for game in games:
            for p in self.verdict.compare_parts(game, profile):
                if p["status"] in ("weak", "low"):
                    counts[p["part"]] += 1
                    if p["rec"] or p["min"]:
                        needs[p["part"]].append(p["rec"] or p["min"])
        steps = []
        for part in sorted(counts, key=lambda k: -counts[k]):
            if counts[part] == 0 or not needs[part]:
                continue
            target = sorted(needs[part])[int(len(needs[part]) * 0.75) - 1 if len(needs[part]) > 1 else 0]
            share = f"{counts[part]} of the {len(games)} most popular games"
            if part == "RAM":
                steps.append({"part": "RAM", "from": f"{profile.get('ram_gb', 0):g} GB", "to": f"{ram_step(target)} GB",
                              "why": f"RAM is below the recommended amount in {share}."})
            elif part == "GPU":
                pick = self._better_gpu(profile["gpu"]["score"], target * 0.95, laptop)
                if pick:
                    steps.append({"part": "GPU", "from": profile["gpu"]["name"], "to": pick["name"],
                                  "why": f"Your GPU is below the recommended spec in {share}."})
            else:
                pick = self._better_cpu(profile["cpu"]["score"], target * 0.85)
                if pick:
                    steps.append({"part": "CPU", "from": profile["cpu"]["name"], "to": pick["name"],
                                  "why": f"Your CPU is below the recommended spec in {share}."})
        summary = ("Your PC meets the recommended spec of almost every popular game. No upgrade needed."
                   if not steps else "Based on the 300 most popular Steam games, these upgrades help the most:")
        return {"game": None, "target": "Most popular games on high settings", "steps": steps[:3], "summary": summary,
                "method_label": "Based on Steam recommended requirements"}
