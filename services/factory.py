"""Builds every service once and wires them together (models and data load at startup)."""
from services.command_router import CommandRouter
from services.conversation_manager import ConversationManager
from services.database import Database
from services.entity_extractor import EntityExtractor
from services.fps_predictor import FpsPredictor
from services.game_catalog import GameCatalog
from services.game_lookup import GameLookup
from services.game_recommender import GameRecommender
from services.handoff_provider import HandoffProvider
from services.hardware_catalog import HardwareCatalog
from services.intent_classifier import IntentClassifier
from services.multi_intent_detector import MultiIntentDetector
from services.profile_repository import ProfileRepository
from services.requirement_parser import RequirementParser
from services.session_state_store import SessionStateStore
from services.steam_cache_repository import SteamCacheRepository
from services.steam_client import SteamClient
from services.upgrade_advisor import UpgradeAdvisor
from services.verdict_engine import VerdictEngine
from services.app_settings import DB_PATH, STEAM_LIVE_LOOKUP


def build_manager(db_path=DB_PATH, steam_live: bool = STEAM_LIVE_LOOKUP, steam_client=None) -> ConversationManager:
    db = Database(db_path)
    hardware = HardwareCatalog()
    games = GameCatalog()
    profiles = ProfileRepository(db)
    states = SessionStateStore()
    classifier = IntentClassifier()
    extractor = EntityExtractor(hardware)
    verdict = VerdictEngine(FpsPredictor())
    lookup = GameLookup(games, steam_client or SteamClient(), SteamCacheRepository(db), RequirementParser(hardware), live=steam_live)
    handoff = HandoffProvider()
    router = CommandRouter(
        extractor=extractor, profiles=profiles, states=states, lookup=lookup, verdict=verdict,
        recommender=GameRecommender(games, verdict), advisor=UpgradeAdvisor(hardware, verdict, games), handoff=handoff,
    )
    return ConversationManager(classifier, MultiIntentDetector(classifier), extractor, profiles, states, router, handoff, games)
