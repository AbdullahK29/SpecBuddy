"""Model 2: intent classifier (TF-IDF word + character n-grams, Logistic Regression).
Trained by ml/train_intent_model.py. Below the confidence threshold the bot shows the fallback."""
import joblib

from services.app_settings import INTENT_CONFIDENCE_THRESHOLD, INTENT_MODEL_FILE

SET_PROFILE = "set_hardware_profile"
CHECK_GAME = "check_game_compatibility"
RECOMMEND = "recommend_games"
CHECK_PROFILE = "check_current_profile"
UPGRADE = "upgrade_advice"
HELP = "help"
GREETING = "greeting"
GOODBYE = "goodbye"
OUT_OF_SCOPE = "out_of_scope"
TASK_INTENTS = {SET_PROFILE, CHECK_GAME, RECOMMEND, CHECK_PROFILE, UPGRADE}


class IntentClassifier:
    def __init__(self, path=INTENT_MODEL_FILE, threshold: float = INTENT_CONFIDENCE_THRESHOLD):
        bundle = joblib.load(path)
        self.pipeline = bundle["pipeline"]
        self.threshold = threshold

    def predict(self, text: str) -> tuple[str, float]:
        probs = self.pipeline.predict_proba([text])[0]
        i = int(probs.argmax())
        return str(self.pipeline.classes_[i]), float(probs[i])

    def understood(self, intent: str, confidence: float) -> bool:
        return confidence >= self.threshold and intent != OUT_OF_SCOPE
