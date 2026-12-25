SID = "flowtest01"


def say(manager, text):
    return manager.handle_message(SID, text)


def save_demo_pc(manager):
    say(manager, "My specs are AMD Ryzen 5, Radeon 760M, and 8GB RAM.")
    return say(manager, "Yes, save it")


def test_confirm_before_saving(manager):
    r = say(manager, "My specs are AMD Ryzen 5, Radeon 760M, and 8GB RAM.")
    assert r["profile"] is None and "Yes, save it" in r["chips"]
    r = say(manager, "yes")
    assert r["profile"]["gpu"] == "Radeon 760M" and r["profile"]["ram_gb"] == 8


def test_game_question_before_specs_is_remembered(manager):
    r = say(manager, "Can I run Hogwarts Legacy?")
    assert "specs first" in r["reply"]
    say(manager, "My specs are AMD Ryzen 5, Radeon 760M, and 8GB RAM.")
    r = say(manager, "yes")
    verdict = next(c for c in r["cards"] if c["type"] == "verdict")
    assert verdict["game"] == "Hogwarts Legacy" and verdict["verdict"] == "below_min"


def test_missing_part_is_asked_for(manager):
    r = say(manager, "I have an RTX 3060 and 16GB RAM")
    assert "CPU" in r["reply"]
    r = say(manager, "Ryzen 5 5600")
    assert "Yes, save it" in r["chips"]


def test_undo_restores_previous_profile(manager):
    save_demo_pc(manager)
    say(manager, "I upgraded my RAM to 16GB")
    assert say(manager, "yes")["profile"]["ram_gb"] == 16
    assert say(manager, "undo")["profile"]["ram_gb"] == 8


def test_restart_clears_profile(manager):
    save_demo_pc(manager)
    assert say(manager, "Restart")["profile"] is None


def test_follow_up_uses_last_game(manager):
    save_demo_pc(manager)
    say(manager, "can i run gta 5")
    r = say(manager, "What should I upgrade to run this game on High settings?")
    upgrade = next(c for c in r["cards"] if c["type"] == "upgrade")
    assert upgrade["game"] == "Grand Theft Auto V"


def test_error_case_unrecognised_then_handoff(manager):
    r1 = say(manager, "what is the weather today")
    assert "didn't get that" in r1["reply"]
    r2 = say(manager, "tell me a joke")
    assert any(c["type"] == "handoff" for c in r2["cards"])


def test_error_case_two_requests_in_one_message(manager):
    r = say(manager, "My specs are Ryzen 5 3600, RTX 3060 and 16GB. Can I run Elden Ring?")
    types = [c["type"] for c in r["cards"]]
    assert "profile" in types and "verdict" in types and r["profile"] is not None


def test_error_case_misspelled_game(manager):
    save_demo_pc(manager)
    r = say(manager, "can i run hogwart legasy")
    assert "Hogwarts Legacy" in r["chips"]
    r = say(manager, "Hogwarts Legacy")
    assert any(c["type"] == "verdict" for c in r["cards"])


def test_recommendations_and_profile(manager):
    save_demo_pc(manager)
    r = say(manager, "Suggest some RPGs that will run on my laptop.")
    recs = next(c for c in r["cards"] if c["type"] == "recommendations")
    assert recs["items"] and all(i["verdict"] in ("runs_well", "runs_low") for i in recs["items"])
    r = say(manager, "What hardware do you have saved for me?")
    assert r["cards"][0]["type"] == "profile"


def test_exit_keeps_profile(manager):
    save_demo_pc(manager)
    r = say(manager, "exit")
    assert "Bye" in r["reply"] and r["profile"] is not None
