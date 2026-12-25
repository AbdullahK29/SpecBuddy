import pandas as pd

from services.app_settings import PROCESSED_DIR
from services.intent_classifier import IntentClassifier


def test_held_out_accuracy_meets_85_percent_target():
    """Part A success criterion: the bot understands at least 85% of messages."""
    clf = IntentClassifier()
    test = pd.read_csv(PROCESSED_DIR / "intent_test.csv")
    correct = 0
    for row in test.itertuples():
        intent, conf = clf.predict(row.text)
        final = intent if conf >= clf.threshold else "out_of_scope"
        correct += final == row.intent
    assert correct / len(test) >= 0.85


def test_core_intents():
    clf = IntentClassifier()
    assert clf.predict("Can my PC run Hogwarts Legacy?")[0] == "check_game_compatibility"
    assert clf.predict("Suggest some RPGs that will run on my laptop.")[0] == "recommend_games"
    assert clf.predict("What hardware do you have saved for me?")[0] == "check_current_profile"
    assert clf.predict("What should I upgrade to run this game on High settings?")[0] == "upgrade_advice"
    assert clf.predict("My specs are AMD Ryzen 5, Radeon 760M, and 8GB RAM.")[0] == "set_hardware_profile"
