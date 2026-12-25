"""All paths, thresholds and limits in one place, so the rest of the code has no magic numbers."""
import os
from pathlib import Path

APP_TITLE = "SpecBuddy"

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
PROCESSED_DIR = DATA_DIR / "processed"
MODELS_DIR = ROOT_DIR / "models"
WEB_DIR = ROOT_DIR / "web"
DB_PATH = Path(os.getenv("RIGBOT_DB_PATH", str(ROOT_DIR / "db" / "rigbot.db")))
SCHEMA_FILE = ROOT_DIR / "db" / "schema.sql"

HARDWARE_FILE = PROCESSED_DIR / "hardware.json"
CATALOG_FILE = PROCESSED_DIR / "catalog.csv"
FPS_MODEL_FILE = MODELS_DIR / "fps_model.joblib"
INTENT_MODEL_FILE = MODELS_DIR / "intent_model.joblib"

SESSION_ID_PATTERN = r"^[A-Za-z0-9_-]{8,64}$"
MAX_MESSAGE_LENGTH = 500

# Intent classifier: below this confidence the bot shows the fallback message.
INTENT_CONFIDENCE_THRESHOLD = 0.40
# After this many misunderstood messages in a row, the bot offers the handoff screen.
MAX_FAILED_UNDERSTANDING_TRIES = 2

# Verdict thresholds in frames per second.
FPS_SMOOTH = 60
FPS_PLAYABLE = 30

# Game name matching (rapidfuzz scores from 0 to 100).
GAME_MATCH_ACCEPT_SCORE = 90
GAME_MATCH_SUGGEST_SCORE = 70
GAME_SUGGESTION_COUNT = 3
RECOMMENDATION_COUNT = 5

# Hardware name matching when the regex keys fail.
HARDWARE_FUZZY_ACCEPT_SCORE = 88

# Live Steam lookup (used only for games that are not in the offline catalog).
STEAM_LIVE_LOOKUP = os.getenv("RIGBOT_STEAM_LIVE", "1") == "1"
STEAM_SEARCH_URL = "https://store.steampowered.com/api/storesearch/"
STEAM_DETAILS_URL = "https://store.steampowered.com/api/appdetails"
STEAM_STORE_PAGE_URL = "https://store.steampowered.com/app/{app_id}"
STEAM_REQUEST_TIMEOUT_SECONDS = 8
STEAM_CACHE_MAX_AGE_DAYS = 30

CAN_YOU_RUN_IT_URL = "https://www.systemrequirementslab.com/cyri"
PASSMARK_GPU_URL = "https://www.videocardbenchmark.net/gpu_list.php"
PASSMARK_CPU_URL = "https://www.cpubenchmark.net/cpu_list.php"
