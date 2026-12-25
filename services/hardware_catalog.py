"""Turns a CPU or GPU name typed by the user into a PassMark benchmark score.

Data: data/processed/hardware.json, built by ml/build_hardware_and_catalog.py from the Kaggle
PassMark files (May 2022) plus data/raw/hardware_additions.csv (newer parts, copied from PassMark).
"""
import json
import re

from rapidfuzz import fuzz, process

from services.app_settings import HARDWARE_FILE, HARDWARE_FUZZY_ACCEPT_SCORE
from services.hardware_keys import CPU_FAMILIES, clean_text, cpu_family, cpu_key, gpu_key, is_mobile_name

# Bare model numbers people type without "GTX"/"RTX", e.g. "a 1660 super".
BARE_GPU_NUMBERS = {
    "1050": "gtx", "1060": "gtx", "1070": "gtx", "1080": "gtx", "1630": "gtx", "1650": "gtx", "1660": "gtx",
    "2060": "rtx", "2070": "rtx", "2080": "rtx", "3050": "rtx", "3060": "rtx", "3070": "rtx", "3080": "rtx", "3090": "rtx",
    "4050": "rtx", "4060": "rtx", "4070": "rtx", "4080": "rtx", "4090": "rtx",
}
INTEGRATED_PREFIXES = ("radeon", "vega", "uhd", "irisxe", "hd")
LAPTOP_CPU_SUFFIX = re.compile(r"\d(h|hs|hx|u|p)$")

# Common upgrade parts, cheapest tier first. Only keys that exist in hardware.json are used.
GPU_UPGRADE_LADDER = ["gtx1650", "rtx3050", "rx6600", "rtx3060", "rx7600", "rtx4060", "rtx4060ti", "rx7700xt", "rtx4070", "rtx4080"]
CPU_UPGRADE_LADDER = ["i3-12100f", "ryzen5-5600", "i5-12400f", "ryzen5-5600x", "i5-13400f", "ryzen5-7600", "i5-14400f", "ryzen7-7800x3d"]


class HardwareCatalog:
    def __init__(self, path=HARDWARE_FILE):
        data = json.loads(open(path, encoding="utf-8").read())
        self.gpus: dict = data["gpu"]
        self.cpus: dict = data["cpu"]
        self.families: dict = data["cpu_family"]
        self._gpu_names = {v["name"]: k for k, v in self.gpus.items()}
        self._cpu_names = {v["name"]: k for k, v in self.cpus.items()}

    # ---------- GPU ----------
    def gpu_key_for(self, text: str) -> str | None:
        key = gpu_key(text)
        if key:
            return key
        t = clean_text(text)
        m = re.search(r"\b(\d{4})\s*(ti|super)?\b", t)
        if m and m.group(1) in BARE_GPU_NUMBERS:
            return f"{BARE_GPU_NUMBERS[m.group(1)]}{m.group(1)}{m.group(2) or ''}"
        if re.search(r"\b(intel\s*)?uhd\b", t):
            return "uhd620"
        if re.search(r"\bintel\s*(hd)?\s*graphics\b", t):
            return "uhd620"
        return None

    def lookup_gpu(self, text: str, laptop: bool = False) -> dict | None:
        key = self.gpu_key_for(text)
        if key not in self.gpus:
            key = self._fuzzy(text, self._gpu_names)
        if not key:
            return None
        row = self.gpus[key]
        mobile_text = laptop or is_mobile_name(text)
        use_mobile = mobile_text and row.get("mobile_score")
        score = row["mobile_score"] if use_mobile else (row["score"] or row.get("mobile_score"))
        name = row["name"] + (" Laptop GPU" if use_mobile and "laptop" not in row["name"].lower() else "")
        return {"name": name, "key": key, "score": float(score), "integrated": key.startswith(INTEGRATED_PREFIXES)}

    def gpu_by_key(self, key: str, laptop: bool = False) -> dict | None:
        if key not in self.gpus:
            return None
        return self.lookup_gpu(self.gpus[key]["name"] + (" laptop" if laptop else ""))

    # ---------- CPU ----------
    def lookup_cpu(self, text: str) -> dict | None:
        key = cpu_key(text)
        if key and key in self.cpus:
            row = self.cpus[key]
            return {"name": row["name"], "key": key, "score": row["score"], "thread": row["thread"],
                    "assumed": False, "laptop_chip": bool(LAPTOP_CPU_SUFFIX.search(key))}
        if key is None:
            fam = cpu_family(text)
            if fam and fam in self.families:
                f = self.families[fam]
                return {"name": f"{CPU_FAMILIES[fam]} (model not given)", "key": fam, "score": f["score"], "thread": f["thread"],
                        "assumed": True, "laptop_chip": False}
        fuzzy_key = self._fuzzy(text, self._cpu_names)
        if fuzzy_key:
            row = self.cpus[fuzzy_key]
            return {"name": row["name"], "key": fuzzy_key, "score": row["score"], "thread": row["thread"],
                    "assumed": False, "laptop_chip": bool(LAPTOP_CPU_SUFFIX.search(fuzzy_key))}
        return None

    def cpu_by_key(self, key: str) -> dict | None:
        return self.lookup_cpu(self.cpus[key]["name"]) if key in self.cpus else None

    # ---------- helpers ----------
    @staticmethod
    def _fuzzy(text: str, names: dict) -> str | None:
        query = re.sub(r"\b(my|cpu|gpu|graphics|card|processor|is|a|an|the|with)\b", " ", str(text), flags=re.I).strip()
        if len(query) < 4:
            return None
        match = process.extractOne(query, list(names), scorer=fuzz.token_set_ratio, score_cutoff=HARDWARE_FUZZY_ACCEPT_SCORE)
        return names[match[0]] if match else None

    def gpu_ladder(self, laptop: bool = False) -> list[dict]:
        return [g for g in (self.gpu_by_key(k, laptop) for k in GPU_UPGRADE_LADDER) if g]

    def cpu_ladder(self) -> list[dict]:
        return [c for c in (self.cpu_by_key(k) for k in CPU_UPGRADE_LADDER) if c]
