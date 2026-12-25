"""Error case 2 from Part A: two requests in one message.

"My specs are ... can I run Elden Ring?" is handled fully (save, then check).
Other pairs ("recommend RPGs and what should I upgrade") are split: the bot answers the first
and offers the second as a chip, so nothing the user asked for is lost."""
import re

from services.intent_classifier import TASK_INTENTS

SPLITTER = re.compile(r"(?<=[?.!])\s+|\s*;\s*|\s+(?:and\s+also|and\s+then|also|plus)\s+|\s+and\s+(?=(?:what|which|can|will|show|suggest|recommend|tell|how|is|do)\b)", re.I)


class MultiIntentDetector:
    def __init__(self, intent_classifier, min_confidence: float = 0.5):
        self.classifier = intent_classifier
        self.min_confidence = min_confidence

    def split(self, text: str) -> list[tuple[str, str]]:
        """Returns [(part_text, intent), ...] when the message holds two different task requests, else []."""
        parts = [p.strip(" ,.") for p in SPLITTER.split(text) if p and len(p.strip(" ,.")) >= 4]
        if len(parts) < 2:
            return []
        found = []
        for part in parts:
            intent, conf = self.classifier.predict(part)
            if intent in TASK_INTENTS and conf >= self.min_confidence and all(intent != f[1] for f in found):
                found.append((part, intent))
        return found if len(found) >= 2 else []
