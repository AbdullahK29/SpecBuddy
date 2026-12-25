import pytest

from services.upgrade_advisor import UpgradeAdvisor


@pytest.fixture(scope="module")
def advisor(hardware, verdict, games):
    return UpgradeAdvisor(hardware, verdict, games)


def test_hogwarts_upgrade_starts_with_ram(advisor, games, demo_profile):
    card = advisor.advise(demo_profile, games.find("Hogwarts Legacy")["game"])
    parts = [s["part"] for s in card["steps"]]
    assert parts[0] == "RAM" and "GPU" in parts
    assert card["laptop_note"]  # laptop users are told the GPU usually can't be swapped


def test_ml_game_upgrade_reaches_60_fps(advisor, games, verdict, demo_profile, hardware):
    game = games.find("GTA 5")["game"]
    card = advisor.advise(dict(demo_profile, ram_gb=16.0), game)
    gpu_step = next(s for s in card["steps"] if s["part"] == "GPU")
    new_gpu = hardware.lookup_gpu(gpu_step["to"])
    cpu = demo_profile["cpu"]
    assert verdict.fps.predict("grandTheftAuto5", new_gpu["score"], cpu["score"], cpu["thread"], "max")["fps"] >= 60


def test_no_upgrade_needed_for_strong_pc(advisor, games, strong_profile):
    card = advisor.advise(strong_profile, games.find("Dota 2")["game"])
    assert card["steps"] == []


def test_general_advice_without_game(advisor, demo_profile):
    card = advisor.advise(demo_profile, None)
    assert card["steps"] and card["game"] is None
