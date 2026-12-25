def test_hogwarts_8gb_is_below_minimum_because_of_ram(games, verdict, demo_profile):
    """'Done when' check from the backend mind map."""
    card = verdict.evaluate(games.find("Hogwarts Legacy")["game"], demo_profile)
    assert card["verdict"] == "below_min"
    assert card["main_problem"] == "RAM"
    assert card["method"] == "requirements_rule"
    ram = next(p for p in card["parts"] if p["part"] == "RAM")
    assert ram["word"] == "Low"


def test_strong_pc_runs_hogwarts_well(games, verdict, strong_profile):
    card = verdict.evaluate(games.find("Hogwarts Legacy")["game"], strong_profile)
    assert card["verdict"] == "runs_well"


def test_known_game_uses_ml_model(games, verdict, strong_profile):
    card = verdict.evaluate(games.find("GTA 5")["game"], strong_profile)
    assert card["method"] == "ml_model"
    assert card["fps"]["med"]["fps"] >= card["fps"]["max"]["fps"] > 0
    assert card["fps"]["med"]["low"] <= card["fps"]["med"]["fps"] <= card["fps"]["med"]["high"]


def test_ml_game_still_applies_ram_rule(games, verdict, strong_profile):
    low_ram = dict(strong_profile, ram_gb=4.0)
    card = verdict.evaluate(games.find("PUBG")["game"], low_ram)
    assert card["verdict"] == "below_min" and card["main_problem"] == "RAM"


def test_weaker_gpu_gives_lower_fps(games, verdict, strong_profile, demo_profile):
    game = games.find("GTA 5")["game"]
    fast = verdict.evaluate(game, strong_profile)["fps"]["med"]["fps"]
    weak = verdict.evaluate(game, dict(demo_profile, ram_gb=16.0))["fps"]["med"]["fps"]
    assert weak < fast


def test_part_status_rules(verdict):
    assert verdict.part_status("RAM", 8, 16, 16) == "low"
    assert verdict.part_status("RAM", 16, 8, 16) == "ok"
    assert verdict.part_status("GPU", 5000, 4000, 9000) == "weak"
    assert verdict.part_status("GPU", 5000, None, None) == "unknown"


def test_game_matching(games):
    assert games.find("minecraft")["status"] != "match" or games.find("minecraft")["game"]["name"].lower().startswith("minecraft")
    assert games.find("hogwart legasy")["status"] == "suggest"
    assert "Hogwarts Legacy" in games.find("hogwart legasy")["options"]
    assert games.find("cyberpunk")["game"]["name"] == "Cyberpunk 2077"
