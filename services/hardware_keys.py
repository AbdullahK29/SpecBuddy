import re
import pandas as pd

MOBILE_WORDS = ("mobile", "max-q", "laptop")
CPU_FAMILIES = {"ryzen3": "Ryzen 3", "ryzen5": "Ryzen 5", "ryzen7": "Ryzen 7", "ryzen9": "Ryzen 9", "i3": "Core i3", "i5": "Core i5", "i7": "Core i7", "i9": "Core i9"}


def clean_text(text):
    t = str(text).lower().replace("®", "").replace("™", "")
    return re.sub(r"\(r\)|\(tm\)", "", t)


def gpu_key(text):
    t = clean_text(text)
    m = re.search(r"\b(gtx|rtx|gt|gts)\s*(\d{3,4})(?:\s*(ti|super))?\b", t)
    if m:
        return f"{m.group(1)}{m.group(2)}{m.group(3) or ''}"
    m = re.search(r"geforce\s*(\d{3,4})(?:\s*(ti|super))?\b", t)
    if m:
        return f"gtx{m.group(1)}{m.group(2) or ''}"
    m = re.search(r"\bmx\s*(\d{3})\b", t)
    if m:
        return f"mx{m.group(1)}"
    m = re.search(r"\brx\s*(\d{3,4})(?:\s*(xt))?\b", t)
    if m:
        return f"rx{m.group(1)}{m.group(2) or ''}"
    m = re.search(r"radeon\s*(\d{3}m)\b", t)
    if m:
        return f"radeon{m.group(1)}"
    m = re.search(r"radeon\s*(\d{3,4})(?:\s*(xt))?\b", t)
    if m:
        return f"rx{m.group(1)}{m.group(2) or ''}"
    m = re.search(r"\b(r[579])\s*(\d{3}x?)\b", t)
    if m:
        return f"{m.group(1)}{m.group(2)}"
    m = re.search(r"\bhd\s*(\d{4})\b", t)
    if m:
        return f"hd{m.group(1)}"
    m = re.search(r"vega\s*(\d{1,2})\b", t)
    if m:
        return f"vega{m.group(1)}"
    if "titan x" in t:
        return "titanx"
    m = re.search(r"\barc\s*(a\d{3})\b", t)
    if m:
        return f"arc{m.group(1)}"
    if re.search(r"iris\s*xe", t):
        return "irisxe"
    m = re.search(r"uhd\s*graphics\s*(\d{3})", t)
    if m:
        return f"uhd{m.group(1)}"
    return None


def cpu_key(text):
    t = clean_text(text)
    m = re.search(r"\bi([3579])[\s-]*(\d{4,5})([a-z]{0,2})\b", t)
    if m:
        return f"i{m.group(1)}-{m.group(2)}{m.group(3)}"
    m = re.search(r"ryzen\s*([3579])\s*(\d{4})(x3d|[a-z]{0,2})\b", t)
    if m:
        return f"ryzen{m.group(1)}-{m.group(2)}{m.group(3)}"
    return None


def cpu_family(text):
    t = clean_text(text)
    m = re.search(r"ryzen\s*([3579])\b(?!\s*\d{4})", t)
    if m:
        return f"ryzen{m.group(1)}"
    m = re.search(r"(?:core\s*)?\bi([3579])\b(?![\s-]*\d{4})", t)
    if m:
        return f"i{m.group(1)}"
    return None


def keys_in(text, key_fn, splitter=r"/|\bor\b|,|;|\||\band\b"):
    out = []
    for piece in re.split(splitter, str(text), flags=re.I):
        k = key_fn(piece)
        if k:
            out.append(k)
    return out


def is_mobile_name(name):
    n = str(name).lower()
    return any(w in n for w in MOBILE_WORDS)
