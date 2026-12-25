import pytest

from services.entity_extractor import EntityExtractor


@pytest.fixture(scope="module")
def ex(hardware):
    return EntityExtractor(hardware)


def test_assignment_example(ex):
    hw = ex.extract_hardware("My specs are AMD Ryzen 5, Radeon 760M, and 8GB RAM.")
    assert hw["cpu"]["assumed"] is True and "Ryzen 5" in hw["cpu"]["name"]
    assert hw["gpu"]["key"] == "radeon760m"
    assert hw["ram_gb"] == 8


def test_vram_is_not_ram(ex):
    hw = ex.extract_hardware("I have a GTX 1060 6GB, i5 9400F and 16 GB RAM.")
    assert hw["gpu"]["key"] == "gtx1060" and hw["cpu"]["key"] == "i5-9400f" and hw["ram_gb"] == 16


def test_laptop_gpu_uses_mobile_score(ex, hardware):
    hw = ex.extract_hardware("Ryzen 5 7640HS with RTX 4060 laptop and 16GB")
    assert hw["is_laptop"] is True
    assert hw["gpu"]["score"] < hardware.gpus["rtx4060"]["score"]


def test_partial_update(ex):
    hw = ex.extract_hardware("I upgraded my RAM to 16GB")
    assert hw["ram_gb"] == 16 and hw["cpu"] is None and hw["gpu"] is None


def test_unknown_part_is_reported(ex):
    hw = ex.extract_hardware("I have a radeon 890m")
    assert hw["gpu"] is None and hw["unknown_parts"] == ["radeon 890m"]


@pytest.mark.parametrize("text,game", [
    ("Can my PC run Hogwarts Legacy?", "Hogwarts Legacy"),
    ("Will GTA 5 work on my laptop?", "GTA 5"),
    ("How will Cyberpunk 2077 run for me?", "Cyberpunk 2077"),
    ("my pc vs hogwarts legacy requirements", "hogwarts legacy"),
    ("can my pc handle the witcher 3 at high", "witcher 3"),
    ("What should I upgrade to run this game on High settings?", None),
    ("Can I run it?", None),
])
def test_game_extraction(ex, text, game):
    assert ex.extract_game(text) == game


def test_settings(ex):
    assert ex.extract_setting("run it on ultra") == "max"
    assert ex.extract_setting("on medium please") == "med"
    assert ex.extract_setting("can i run it") is None
