import os
import sys
import tempfile
import warnings
from pathlib import Path

# Tests never touch the real database or the internet.
os.environ["RIGBOT_DB_PATH"] = str(Path(tempfile.mkdtemp()) / "test.db")
os.environ["RIGBOT_STEAM_LIVE"] = "0"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
warnings.filterwarnings("ignore")

import pytest  # noqa: E402

from services.factory import build_manager  # noqa: E402
from services.fps_predictor import FpsPredictor  # noqa: E402
from services.game_catalog import GameCatalog  # noqa: E402
from services.hardware_catalog import HardwareCatalog  # noqa: E402
from services.verdict_engine import VerdictEngine  # noqa: E402


@pytest.fixture(scope="session")
def hardware():
    return HardwareCatalog()


@pytest.fixture(scope="session")
def games():
    return GameCatalog()


@pytest.fixture(scope="session")
def verdict():
    return VerdictEngine(FpsPredictor())


@pytest.fixture
def manager():
    return build_manager(db_path=":memory:", steam_live=False)


@pytest.fixture
def demo_profile(hardware):
    """The example from the assignment: Ryzen 5, Radeon 760M, 8 GB RAM."""
    return {"cpu": hardware.lookup_cpu("AMD Ryzen 5"), "gpu": hardware.lookup_gpu("Radeon 760M"), "ram_gb": 8.0, "is_laptop": True}


@pytest.fixture
def strong_profile(hardware):
    return {"cpu": hardware.lookup_cpu("Ryzen 5 5600X"), "gpu": hardware.lookup_gpu("RTX 3070"), "ram_gb": 16.0, "is_laptop": False}
