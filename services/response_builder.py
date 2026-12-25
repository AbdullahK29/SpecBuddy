"""All of SpecBuddy's wording in one place (persona: a friendly, plain-spoken PC gaming helper).
Every reply = text + optional cards + quick-reply chips, so the user always sees what they can do next."""
from services.verdict_engine import fmt_score

DEFAULT_CHIPS = ["Can I run Hogwarts Legacy?", "Suggest RPGs for my PC", "What should I upgrade?"]
NO_PROFILE_CHIPS = ["My specs are Ryzen 5, Radeon 760M, 8GB RAM", "Help"]
EXAMPLE_SPECS = "My specs are AMD Ryzen 5 7640HS, Radeon 760M and 16GB RAM"


def reply(text: str, cards: list | None = None, chips: list | None = None) -> dict:
    return {"reply": text, "cards": cards or [], "chips": chips if chips is not None else DEFAULT_CHIPS}


def profile_snapshot(profile: dict | None) -> dict | None:
    if not profile:
        return None
    cpu, gpu = profile.get("cpu") or {}, profile.get("gpu") or {}
    return {
        "cpu": cpu.get("name"), "gpu": gpu.get("name"), "ram_gb": profile.get("ram_gb"),
        "cpu_score": cpu.get("score"), "gpu_score": gpu.get("score"),
        "is_laptop": bool(profile.get("is_laptop")), "cpu_assumed": bool(cpu.get("assumed")),
        "saved_at": profile.get("saved_at"),
    }


def profile_card(profile: dict, title: str) -> dict:
    cpu, gpu = profile.get("cpu") or {}, profile.get("gpu") or {}
    rows = [
        {"part": "CPU", "value": cpu.get("name") or "not given", "score": fmt_score(cpu.get("score"))},
        {"part": "GPU", "value": gpu.get("name") or "not given", "score": fmt_score(gpu.get("score"))},
        {"part": "RAM", "value": f"{profile['ram_gb']:g} GB" if profile.get("ram_gb") else "not given", "score": None},
    ]
    kind = "Laptop" if profile.get("is_laptop") else ("Desktop" if profile.get("is_laptop") is False else None)
    return {"type": "profile", "title": title, "rows": rows, "device": kind,
            "note": "Scores are PassMark benchmark scores (higher is faster)."}


# ---------- texts ----------
WELCOME = ("Hi, I'm SpecBuddy! I check if your PC can run a game, how well it will run, and what to upgrade. "
           "Start by telling me your CPU, GPU and RAM.")
WELCOME_BACK = "Welcome back! I still have your PC saved. Ask me about any game."
HELP = ("Here is what I can do:\n"
        "1. Save your PC: \"My specs are Ryzen 5 5600, RTX 3060, 16GB RAM\"\n"
        "2. Check a game: \"Can I run Cyberpunk 2077?\"\n"
        "3. Suggest games: \"Suggest some RPGs for my laptop\"\n"
        "4. Show your saved PC: \"What specs do you have for me?\"\n"
        "5. Upgrade advice: \"What should I upgrade to run it on high?\"\n"
        "Use the buttons on the left to Restart, Undo your last change, or Exit at any time.")
GOODBYE = "Bye, and happy gaming! Your PC stays saved, so you can come back any time."
NEED_PROFILE = "I need your PC specs first. Tell me your CPU, GPU and RAM, for example: \"{example}\"."
ASK_GAME = "Which game should I check? Type its name, for example \"Elden Ring\"."
FALLBACK = ("Sorry, I didn't get that. I can only help with PC games and hardware. "
            "Try one of the options below, or type \"help\".")
FALLBACK_AGAIN = ("I still didn't understand, sorry. You can rephrase, pick an option below, "
                  "or use one of these sites, which may help better:")
RESTARTED = "Starting over. I cleared your saved PC and our conversation. Tell me your CPU, GPU and RAM to begin."
UNDO_DONE = "Undone. Your PC is back to the previous version."
UNDO_REMOVED = "Undone. I removed the PC you saved, so there is no saved PC now."
UNDO_NOTHING = "There is nothing to undo yet."


def confirm_text(profile: dict, updated: bool) -> str:
    start = "I updated your PC to this." if updated else "Here is what I understood."
    return f"{start} Is it right? I'll save it once you say yes."


def missing_text(missing: list[str], profile: dict) -> str:
    have = [p for p in ("CPU", "GPU", "RAM") if p not in missing]
    got = f"Got your {', '.join(have)}. " if have else ""
    ask = {"CPU": "which CPU (processor) you have", "GPU": "which GPU (graphics card) you have", "RAM": "how much RAM you have, e.g. 16GB"}
    return got + "Please tell me " + " and ".join(ask[m] for m in missing) + "."


def unknown_part_text(parts: list[str]) -> str:
    names = ", ".join(f"\"{p}\"" for p in parts)
    return (f"I don't know {names} yet. My benchmark list may be missing new parts. "
            "Which older part is it closest to? You can also check its score on PassMark.")


def verdict_text(card: dict) -> str:
    if card["verdict"] == "unknown":
        return f"I found {card['game']}, but it doesn't list requirements I can compare."
    lead = {"runs_well": f"Yes! {card['game']} should run well on your PC.",
            "runs_low": f"{card['game']} will run, but only on low to medium settings.",
            "below_min": f"Sorry, your PC is below the minimum for {card['game']}."}[card["verdict"]]
    if card.get("main_problem"):
        lead += f" The main problem is your {card['main_problem']}."
    if card.get("method") == "ml_model" and card.get("setting") == "max":
        lead += f" On max settings it gets about {card['fps']['max']['fps']} FPS."
    return lead


def suggest_text(query: str, options: list[str]) -> str:
    return f"I couldn't find \"{query}\" exactly. Did you mean one of these?"


def not_found_text(query: str) -> str:
    return (f"I couldn't find \"{query}\" in my game list or on Steam. It may not be a Steam game, or the name may be "
            "different. Check the spelling, or try one of these sites:")


def recommend_text(card: dict, genre_word: str | None) -> str:
    if genre_word and len(genre_word) <= 3:
        genre_word = genre_word.upper()  # "rpg" -> "RPG", "mmo" -> "MMO"
    what = f"{genre_word} games" if genre_word else "games"
    if not card["items"]:
        return f"I couldn't find popular {what} that your PC runs well. An upgrade would open up more games."
    if card["only_low"]:
        return f"These popular {what} will run on your PC, but only on low settings:"
    return f"Here are popular {what} that should run well on your PC:"


def upgrade_text(card: dict) -> str:
    return card["summary"]
