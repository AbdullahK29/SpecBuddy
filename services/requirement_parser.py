"""Reads the pc_requirements HTML from the Steam appdetails API and turns it into numbers
(the same columns as the offline catalog: GPU/CPU PassMark scores and RAM in GB)."""
import re

from bs4 import BeautifulSoup

from services.hardware_keys import cpu_key, gpu_key, keys_in

LINE_LABELS = {"processor": "cpu", "cpu": "cpu", "memory": "ram", "graphics": "gpu", "video card": "gpu", "video": "gpu", "notes": "notes", "additional notes": "notes"}


def html_to_lines(html: str) -> dict:
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup.find_all(["br", "li", "p"]):
        tag.insert_before("\n")  # one requirement per line, with the label and value kept together
    text = soup.get_text("")
    found = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        label, value = line.split(":", 1)
        kind = LINE_LABELS.get(label.strip().lower())
        if kind and value.strip():
            found.setdefault(kind, value.strip())
    return found


def ram_gb(text: str | None) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s*(gb|mb)", str(text or "").lower())
    if not m:
        return None
    value = float(m.group(1))
    return value / 1024 if m.group(2) == "mb" else value


def fps_target(notes: str | None) -> int | None:
    """Some games say what the spec aims for, e.g. '720p/30 fps, Low Quality Settings'."""
    m = re.search(r"(\d{2,3})\s*fps", str(notes or "").lower())
    return int(m.group(1)) if m else None


class RequirementParser:
    def __init__(self, hardware_catalog):
        self.hw = hardware_catalog

    def _lowest(self, text, key_fn, table):
        scores = [table[k]["score"] for k in keys_in(text, key_fn) if k in table and table[k].get("score")]
        return min(scores) if scores else None

    def parse_level(self, html: str) -> dict:
        lines = html_to_lines(html)
        return {
            "gpu": self._lowest(lines.get("gpu"), gpu_key, self.hw.gpus),
            "cpu": self._lowest(lines.get("cpu"), cpu_key, self.hw.cpus),
            "ram": ram_gb(lines.get("ram")),
            "fps_target": fps_target(lines.get("notes")),
            "text": lines,
        }

    def parse(self, pc_requirements: dict | list | None) -> dict:
        if not isinstance(pc_requirements, dict):
            pc_requirements = {}
        low = self.parse_level(pc_requirements.get("minimum", ""))
        high = self.parse_level(pc_requirements.get("recommended", ""))
        return {
            "req_gpu_min": low["gpu"], "req_gpu_rec": high["gpu"],
            "req_cpu_min": low["cpu"], "req_cpu_rec": high["cpu"],
            "req_ram_min": low["ram"], "req_ram_rec": high["ram"],
            "fps_target_min": low["fps_target"], "fps_target_rec": high["fps_target"],
        }
