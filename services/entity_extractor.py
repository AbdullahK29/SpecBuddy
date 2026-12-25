"""Pulls entities out of a message: CPU, GPU, RAM, laptop or desktop, game name, settings, yes / no."""
import re

CPU_WORDS = re.compile(r"\b(ryzen|core|intel|i[3579]|processor|cpu|athlon|pentium|celeron|xeon|threadripper)\b", re.I)
GPU_WORDS = re.compile(r"\b(geforce|radeon|gtx|rtx|rx|arc|graphics|gpu|vega|iris|uhd|nvidia|titan|mx\d{3}|\d{4}\s*(ti|super))\b", re.I)
SPLIT = re.compile(r",|;|/|\+|&|\bwith\b|\band\b|\bplus\b|\balso\b", re.I)
RAM_UNIT = re.compile(r"(\d{1,3})\s*(?:gb|gigs?|gigabytes?|g)\b", re.I)
RAM_WORDED = [re.compile(r"\b(?:ram|memory)\s*(?:is|of|=|:|to)?\s*(?:now\s*)?(\d{1,3})\b", re.I),
              re.compile(r"\b(\d{1,3})\s*(?:gb\s*)?(?:of\s*)?(?:ram|memory)\b", re.I)]
VRAM_BEFORE = re.compile(r"(\d{3,4}\s*(?:ti|super|xt)?|\d{3}m)\s*$", re.I)

SETTING_MAX = re.compile(r"\b(high|ultra|max|maximum|highest|epic|very high)\b", re.I)
SETTING_MED = re.compile(r"\b(low|medium|med|lowest|normal)\b", re.I)

YES = re.compile(r"^(yes|yeah|yep|yup|y|ok|okay|sure|correct|right|save|save it|yes save|looks good|that'?s right|confirm|go ahead|do it)\b", re.I)
NO = re.compile(r"^(no|nope|nah|n|wrong|incorrect|edit|change|not right|cancel)\b", re.I)

GAME_PATTERNS = [
    re.compile(r"\b(?:run|play|handle|playing|running|launch|start)\s+(?:the\s+game\s+)?(?P<g>.+)$", re.I),
    re.compile(r"^(?:will|would|does|is|can|could|how\s+(?:well\s+)?(?:will|would|does))\s+(?P<g>.+?)\s+(?:run|work|be playable|play|lag|go|start|even start)\b", re.I),
    re.compile(r"^(?:is|would)\s+(?P<g>.+?)\s+(?:playable|ok|okay|compatible|fine|going to lag)\b", re.I),
    re.compile(r"\b(?:check|about|for|in|vs|wanna know if i can run)\s+(?P<g>.+)$", re.I),
    re.compile(r"^(?P<g>.+?)\s+(?:compatibility|requirements|system requirements|reqs|vs my)\b", re.I),
    re.compile(r"\bmy\s+(?:pc|laptop|computer|system|specs)\s+vs\s+(?P<g>.+?)(?:\s+requirements)?$", re.I),
]
TRAILING = re.compile(
    r"(\s+(on|at|with|in|for|using)\s+(my|this|the|a|an|me|high|low|medium|ultra|max|maximum|1080p|1440p|4k)\b.*$"
    r"|\s+(smoothly|well|better|faster|smoother|fine|properly|please|pls|for me|then|now|requirements|settings)\b.*$"
    r"|\s+(to|that)\s+.*$|[?.!,]+$)", re.I)
NOT_GAMES = {"it", "this", "this game", "that", "that game", "the game", "a game", "games", "something", "my pc", "my laptop",
             "high", "ultra", "max", "high settings", "me", "you", "game", "my specs", "my system", "anything", "them"}
PRONOUN_GAME = re.compile(r"\b(it|this game|that game|this|that|the game|same game)\b", re.I)


class EntityExtractor:
    def __init__(self, hardware_catalog):
        self.hw = hardware_catalog

    # ---------- hardware ----------
    def extract_hardware(self, text: str) -> dict:
        laptop = self.laptop_flag(text)
        found = {"cpu": None, "gpu": None, "ram_gb": self.extract_ram(text), "is_laptop": laptop, "unknown_parts": []}
        stripped = RAM_UNIT.sub(" ", text)
        segments = [s.strip() for s in SPLIT.split(stripped) if s and s.strip()]
        for seg in segments:
            hit = False
            if CPU_WORDS.search(seg) and found["cpu"] is None:
                cpu = self.hw.lookup_cpu(seg)
                if cpu:
                    found["cpu"], hit = cpu, True
            if (GPU_WORDS.search(seg) or self.hw.gpu_key_for(seg)) and found["gpu"] is None:
                gpu = self.hw.lookup_gpu(seg, laptop=bool(laptop))
                if gpu:
                    found["gpu"], hit = gpu, True
            if not hit and (CPU_WORDS.search(seg) or GPU_WORDS.search(seg)) and re.search(r"\d", seg):
                found["unknown_parts"].append(self._tidy_part(seg))
        if found["is_laptop"] is None and found["cpu"] and found["cpu"].get("laptop_chip"):
            found["is_laptop"] = True
        if found["is_laptop"] and found["gpu"] and not found["gpu"]["integrated"]:
            found["gpu"] = self.hw.lookup_gpu(found["gpu"]["name"], laptop=True)
        return found

    @staticmethod
    def _tidy_part(seg: str) -> str:
        seg = re.sub(r"^(my\s+)?(specs?|pc|laptop|rig|cpu|gpu|processor|graphics card)\s*(are|is|has|:)?\s*", "", seg.strip(), flags=re.I)
        seg = re.sub(r"^((i\s+have|i'm\s+using|i\s+got|got|a|an)\s+)+", "", seg, flags=re.I)
        return seg.strip(" .")

    @staticmethod
    def laptop_flag(text: str) -> bool | None:
        t = text.lower()
        if re.search(r"\b(laptop|notebook|mobile|max-q)\b", t):
            return True
        if re.search(r"\b(desktop|tower|gaming pc)\b", t):
            return False
        return None

    @staticmethod
    def extract_ram(text: str) -> float | None:
        for pattern in RAM_WORDED:
            m = pattern.search(text)
            if m and 2 <= int(m.group(1)) <= 256:
                return float(m.group(1))
        candidates, vram_like = [], []
        for m in RAM_UNIT.finditer(text):
            value = int(m.group(1))
            before = text[: m.start()]
            if not 2 <= value <= 256:
                continue
            if VRAM_BEFORE.search(before[-12:]) and re.search(r"(gtx|rtx|rx|radeon|geforce|arc|\d{4})", before[-20:], re.I):
                # "GTX 1060 6GB" is video memory, not system RAM. But "gtx 1660 8gb" at the very end
                # of a spec list is usually the RAM, so keep it as a last resort.
                if value >= 8 and re.fullmatch(r"[\s.!?]*(ram|memory)?[\s.!?]*", text[m.end():], re.I):
                    vram_like.append(float(value))
                continue
            candidates.append(float(value))
        if candidates:
            return candidates[-1]
        return vram_like[-1] if vram_like else None

    # ---------- game and settings ----------
    @staticmethod
    def extract_setting(text: str) -> str | None:
        if SETTING_MAX.search(text):
            return "max"
        if SETTING_MED.search(text):
            return "med"
        return None

    @staticmethod
    def refers_to_previous_game(text: str) -> bool:
        return bool(PRONOUN_GAME.search(text))

    def extract_game(self, text: str) -> str | None:
        t = re.sub(r"\s+", " ", text.strip())
        t = re.sub(r"^(hey|hi|ok|okay|so|and|also|then|rigbot|specbuddy|please|pls)[,\s]+", "", t, flags=re.I)
        for pattern in GAME_PATTERNS:
            m = pattern.search(t)
            if not m:
                continue
            g = m.group("g").strip()
            for _ in range(3):
                g = TRAILING.sub("", g).strip()
            g = re.sub(r"^(the\s+game|game|a|the)\s+", "", g, flags=re.I).strip(" '\"")
            if g and g.lower() not in NOT_GAMES and len(g) >= 2 and not re.match(r"(my|this|a|an|for|on|at|with|in|to|me|it)\b", g, re.I):
                return g
        return None

    @staticmethod
    def is_yes(text: str) -> bool:
        return bool(YES.match(text.strip()))

    @staticmethod
    def is_no(text: str) -> bool:
        return bool(NO.match(text.strip()))
