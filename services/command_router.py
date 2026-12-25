"""One handler per intent. Each returns a reply dict: {reply, cards, chips}."""
from services import response_builder as rb
from services.game_recommender import genres_in

REQUIRED_PARTS = ("CPU", "GPU", "RAM")


class CommandRouter:
    def __init__(self, extractor, profiles, states, lookup, verdict, recommender, advisor, handoff):
        self.extractor = extractor
        self.profiles = profiles
        self.states = states
        self.lookup = lookup
        self.verdict = verdict
        self.recommender = recommender
        self.advisor = advisor
        self.handoff = handoff

    # ---------- Set_Hardware_Profile ----------
    def set_profile(self, sid: str, hw: dict) -> dict:
        state = self.states.get(sid)
        base = state.pending_profile or self.profiles.get(sid) or {}
        updated = bool(self.profiles.get(sid))
        candidate = dict(base)
        for part in ("cpu", "gpu"):
            if hw.get(part):
                candidate[part] = hw[part]
        if hw.get("ram_gb"):
            candidate["ram_gb"] = hw["ram_gb"]
        if hw.get("is_laptop") is not None:
            candidate["is_laptop"] = hw["is_laptop"]
        found_any = hw.get("cpu") or hw.get("gpu") or hw.get("ram_gb")
        if hw.get("unknown_parts") and not found_any:
            state.awaiting = "specs"
            return rb.reply(rb.unknown_part_text(hw["unknown_parts"]), [self.handoff.card("Unknown hardware part")],
                            ["It's close to an RTX 3050", "Help"])
        missing = [p for p in REQUIRED_PARTS if not candidate.get(p.lower() if p != "RAM" else "ram_gb")]
        state.pending_profile = candidate
        if missing:
            state.awaiting = "specs"
            text = rb.missing_text(missing, candidate)
            if hw.get("unknown_parts"):
                text = rb.unknown_part_text(hw["unknown_parts"]) + " " + text
            chips = {"CPU": ["Ryzen 5 5600", "Intel Core i5-12400F"], "GPU": ["RTX 3060", "Radeon 760M"], "RAM": ["8GB RAM", "16GB RAM"]}[missing[0]]
            return rb.reply(text, [rb.profile_card(candidate, "So far")], chips)
        state.awaiting = "confirm"
        return rb.reply(rb.confirm_text(candidate, updated), [rb.profile_card(candidate, "Your PC")], ["Yes, save it", "No, let me fix it"])

    def confirm_profile(self, sid: str) -> dict:
        state = self.states.get(sid)
        saved = self.profiles.save(sid, state.pending_profile)
        state.pending_profile, state.awaiting = None, None
        text = "Saved! I'll remember your PC for this chat."
        if saved.get("cpu", {}).get("assumed"):
            text += " Tip: tell me the exact CPU model (like Ryzen 5 7640HS) for a more accurate answer."
        if state.pending_game:
            game, state.pending_game = state.pending_game, None
            result = self.check_game(sid, game, None)
            result["reply"] = text + "\n\n" + result["reply"]
            return result
        return rb.reply(text, [rb.profile_card(saved, "Saved PC")], rb.DEFAULT_CHIPS)

    # ---------- Check_Game_Compatibility ----------
    def check_game(self, sid: str, game_text: str | None, setting: str | None, ask_new: bool = False) -> dict:
        state = self.states.get(sid)
        profile = self.profiles.get(sid)
        if not game_text:
            if state.last_game and not ask_new:
                return self._verdict_for(sid, state.last_game, setting)
            state.awaiting = "game"
            return rb.reply(rb.ASK_GAME, chips=["Hogwarts Legacy", "Cyberpunk 2077", "GTA 5"])
        if not profile:
            state.pending_game = game_text
            state.awaiting = "specs"
            return rb.reply(rb.NEED_PROFILE.format(example=rb.EXAMPLE_SPECS) + f" Then I'll check {game_text} for you.", chips=rb.NO_PROFILE_CHIPS)
        result = self.lookup.find(game_text)
        if result["status"] == "match":
            return self._verdict_for(sid, result["game"], setting)
        if result["status"] == "suggest":
            state.awaiting, state.game_choices = "game_choice", result["options"]
            return rb.reply(rb.suggest_text(game_text, result["options"]), chips=result["options"] + ["None of these"])
        state.awaiting = "game"
        return rb.reply(rb.not_found_text(game_text), [self.handoff.card("Game not found")], ["Try another game", "Help"])

    def _verdict_for(self, sid: str, game: dict, setting: str | None) -> dict:
        state = self.states.get(sid)
        card = self.verdict.evaluate(game, self.profiles.get(sid), setting)
        state.last_game, state.last_verdict, state.awaiting = game, card, None
        chips = ["What should I upgrade?", "Suggest similar games", "Check another game"]
        if card["verdict"] == "runs_well":
            chips = ["Can I run it on max?" if card.get("method") == "ml_model" else "Check another game", "Suggest similar games", "Check my profile"]
        cards = [card]
        if card["verdict"] == "unknown":
            cards.append(self.handoff.card("No requirements listed", game))
        return rb.reply(rb.verdict_text(card), cards, chips)

    # ---------- Recommend_Games ----------
    def recommend(self, sid: str, text: str) -> dict:
        profile = self.profiles.get(sid)
        if not profile:
            self.states.get(sid).awaiting = "specs"
            return rb.reply(rb.NEED_PROFILE.format(example=rb.EXAMPLE_SPECS), chips=rb.NO_PROFILE_CHIPS)
        genres, word = genres_in(text)
        state = self.states.get(sid)
        if not genres and "similar" in text.lower() and state.last_game:
            genres = state.last_game.get("genres", [])[:1]
            word = genres[0] if genres else None
        exclude = {state.last_game["name"]} if state.last_game else set()
        card = self.recommender.recommend(profile, genres, exclude)
        chips = ["Suggest strategy games", "Suggest racing games", "What should I upgrade?"]
        if card["items"]:
            chips = [f"Can I run {card['items'][0]['name']}?"] + chips[:2]
        return rb.reply(rb.recommend_text(card, word), [card], chips)

    # ---------- Check_Current_Profile ----------
    def show_profile(self, sid: str) -> dict:
        profile = self.profiles.get(sid)
        if not profile:
            return rb.reply("I don't have a PC saved for you yet. " + rb.NEED_PROFILE.format(example=rb.EXAMPLE_SPECS), chips=rb.NO_PROFILE_CHIPS)
        return rb.reply("Here is the PC I have saved for you. To change a part, just tell me, e.g. \"I upgraded my RAM to 16GB\".",
                        [rb.profile_card(profile, "Saved PC")], ["Can I run Hogwarts Legacy?", "I upgraded my RAM to 16GB", "Undo"])

    # ---------- Upgrade_Advice ----------
    def upgrade(self, sid: str, text: str, game_text: str | None, setting: str | None) -> dict:
        profile = self.profiles.get(sid)
        state = self.states.get(sid)
        if not profile:
            state.awaiting = "specs"
            return rb.reply(rb.NEED_PROFILE.format(example=rb.EXAMPLE_SPECS), chips=rb.NO_PROFILE_CHIPS)
        game = None
        if game_text:
            found = self.lookup.find(game_text)
            if found["status"] == "match":
                game = found["game"]
            elif found["status"] == "suggest":
                state.awaiting, state.game_choices = "game_choice", found["options"]
                return rb.reply(rb.suggest_text(game_text, found["options"]), chips=found["options"])
        elif state.last_game:
            game = state.last_game
        card = self.advisor.advise(profile, game, setting or "max")
        chips = ["Check another game", "Suggest games for my PC", "Check my profile"]
        if game:
            chips.insert(0, f"Can I run {game['name']}?")
        return rb.reply(rb.upgrade_text(card), [card], chips[:3])
