"""Dialogue flow: decides what each message means, then calls the right handler.

Order of checks for every message:
1. Control commands (Restart, Undo, Help, Exit, talk to a human) - always work, at any point.
2. Answers to a question the bot just asked (confirm specs, pick a game, type a game name).
3. Two requests in one message.
4. Understanding: entities (hardware, game) + the ML intent classifier.
5. Fallback when not understood; handoff after two misses in a row.
"""
import re

from services import response_builder as rb
from services.app_settings import MAX_FAILED_UNDERSTANDING_TRIES
from services.intent_classifier import (CHECK_GAME, CHECK_PROFILE, GOODBYE, GREETING, HELP, OUT_OF_SCOPE, RECOMMEND,
                                        SET_PROFILE, UPGRADE)

RESTART = re.compile(r"^(restart|start over|reset|clear)\W*$", re.I)
START_AGAIN = re.compile(r"^(start again|new chat|back to chat|continue)\W*$", re.I)
UNDO = re.compile(r"^(undo|undo that|go back|undo last change)\W*$", re.I)
HELP_CMD = re.compile(r"^(help|menu|\?|options|commands)\W*$", re.I)
EXIT = re.compile(r"^(exit|quit|end chat|close)\W*$", re.I)
HANDOFF = re.compile(r"\b(human|real person|agent|support|customer service|talk to (someone|a person))\b", re.I)
ANOTHER = re.compile(r"\b(another|other|different|new)\s+game\b|^try another", re.I)
NONE_OF_THESE = re.compile(r"^(none of (these|them)|neither|no(ne)?)\W*$", re.I)
RAM_WORDS = re.compile(r"\b(ram|memory|gb|gigs?)\b", re.I)
GAME_QUESTION = re.compile(r"\b(run|play|handle|work|playable|compatible|requirements)\b", re.I)


class ConversationManager:
    def __init__(self, classifier, multi, extractor, profiles, states, router, handoff, games):
        self.classifier = classifier
        self.multi = multi
        self.extractor = extractor
        self.profiles = profiles
        self.states = states
        self.router = router
        self.handoff = handoff
        self.games = games

    def handle_message(self, session_id: str, text: str) -> dict:
        result = self._handle(session_id, text.strip())
        result.setdefault("cards", [])
        result.setdefault("chips", rb.DEFAULT_CHIPS)
        result["profile"] = rb.profile_snapshot(self.profiles.get(session_id))
        return result

    def welcome(self, session_id: str) -> dict:
        has = self.profiles.get(session_id)
        result = rb.reply(rb.WELCOME_BACK if has else rb.WELCOME, chips=rb.DEFAULT_CHIPS if has else rb.NO_PROFILE_CHIPS)
        result["profile"] = rb.profile_snapshot(has)
        return result

    # ------------------------------------------------------------------
    def _handle(self, sid: str, text: str) -> dict:
        state = self.states.get(sid)

        # 1. control commands
        if RESTART.match(text):
            self.profiles.delete(sid)
            self.states.reset(sid)
            return rb.reply(rb.RESTARTED, chips=rb.NO_PROFILE_CHIPS)
        if START_AGAIN.match(text):
            # Fresh conversation, but the saved PC is kept (unlike Restart).
            self.states.reset(sid)
            has = self.profiles.get(sid)
            return rb.reply(rb.WELCOME_BACK if has else rb.WELCOME, chips=rb.DEFAULT_CHIPS if has else rb.NO_PROFILE_CHIPS)
        if UNDO.match(text):
            if state.pending_profile:
                state.pending_profile, state.awaiting = None, None
                return rb.reply("Okay, I dropped the specs I hadn't saved yet.", chips=rb.DEFAULT_CHIPS)
            changed, profile = self.profiles.undo(sid)
            if not changed:
                return rb.reply(rb.UNDO_NOTHING)
            if profile:
                return rb.reply(rb.UNDO_DONE, [rb.profile_card(profile, "Saved PC")])
            return rb.reply(rb.UNDO_REMOVED, chips=rb.NO_PROFILE_CHIPS)
        if HELP_CMD.match(text):
            state.failed_tries = 0
            return rb.reply(rb.HELP, chips=["Set my specs", "Can I run GTA 5?", "Suggest RPGs for my PC"])
        if EXIT.match(text):
            self.states.reset(sid).ended = True
            return rb.reply(rb.GOODBYE, chips=["Start again"])
        if HANDOFF.search(text):
            return rb.reply("I'm a bot, so I can't pass you to a person, but these sites can help with what I can't:",
                            [self.handoff.card("User asked for more help", state.last_game)], ["Back to chat", "Help"])

        # 2. answers to the bot's last question
        if state.awaiting == "confirm" and state.pending_profile:
            if self.extractor.is_yes(text):
                return self.router.confirm_profile(sid)
            if self.extractor.is_no(text) and not self._has_hardware(self.extractor.extract_hardware(text), text):
                state.pending_profile, state.awaiting = None, "specs"
                return rb.reply("No problem. Type your specs again, or just the part that is wrong (for example \"my GPU is a GTX 1650\").",
                                chips=["My GPU is a GTX 1650", "I have 16GB RAM"])
        if state.awaiting == "game_choice":
            choice = next((c for c in state.game_choices if c.lower() == text.lower()), None)
            if choice:
                state.game_choices = []
                return self.router.check_game(sid, choice, None)
            if NONE_OF_THESE.match(text):
                state.awaiting, state.game_choices = "game", []
                return rb.reply("Okay. Type the game's full name as it appears on Steam.", chips=["Help"])

        # 3. two requests in one message
        hw = self.extractor.extract_hardware(text)
        has_hw = self._has_hardware(hw, text)
        game_text = self.extractor.extract_game(text)
        setting = self.extractor.extract_setting(text)
        if has_hw and game_text and GAME_QUESTION.search(text) and (hw.get("cpu") or hw.get("gpu") or hw.get("ram_gb")):
            return self._specs_and_game(sid, hw, game_text, setting)
        pairs = [] if has_hw else self.multi.split(text)
        if pairs:
            first_text, _ = pairs[0]
            second_text, _ = pairs[1]
            result = self._handle(sid, first_text)
            result["reply"] = "You asked two things, so I'll answer one at a time.\n\n" + result["reply"]
            result["chips"] = [second_text[:60]] + [c for c in result.get("chips", []) if c != second_text][:2]
            return result

        # 4. understanding
        intent, confidence = self.classifier.predict(text)
        understood = self.classifier.understood(intent, confidence)
        if has_hw and (intent not in (CHECK_GAME, RECOMMEND, UPGRADE, CHECK_PROFILE) or confidence < 0.6):
            intent, understood = SET_PROFILE, True
        elif state.awaiting == "specs" and has_hw:
            intent, understood = SET_PROFILE, True
        elif state.awaiting in ("game", "game_choice") and (not understood or intent in (OUT_OF_SCOPE, SET_PROFILE)) and len(text) <= 60:
            intent, understood, game_text = CHECK_GAME, True, text
        elif not understood:
            whole = self.games.find(text)
            if whole["status"] == "match" and len(text) >= 3:
                intent, understood, game_text = CHECK_GAME, True, text

        if not understood:
            return self._fallback(sid)
        state.failed_tries = 0
        return self._route(sid, intent, text, hw, game_text, setting)

    def _route(self, sid, intent, text, hw, game_text, setting) -> dict:
        state = self.states.get(sid)
        if intent == SET_PROFILE:
            if not self._has_hardware(hw, text):
                state.awaiting = "specs"
                return rb.reply("Sure. Tell me your CPU, GPU and RAM, for example: \"" + rb.EXAMPLE_SPECS + "\".", chips=rb.NO_PROFILE_CHIPS)
            return self.router.set_profile(sid, hw)
        if intent == CHECK_GAME:
            ask_new = bool(ANOTHER.search(text))
            return self.router.check_game(sid, None if ask_new else game_text, setting, ask_new=ask_new)
        if intent == RECOMMEND:
            return self.router.recommend(sid, text)
        if intent == CHECK_PROFILE:
            return self.router.show_profile(sid)
        if intent == UPGRADE:
            return self.router.upgrade(sid, text, game_text, setting)
        if intent == HELP:
            return rb.reply(rb.HELP, chips=["Set my specs", "Can I run GTA 5?", "Suggest RPGs for my PC"])
        if intent == GREETING:
            has = self.profiles.get(sid)
            return rb.reply(rb.WELCOME_BACK if has else rb.WELCOME, chips=rb.DEFAULT_CHIPS if has else rb.NO_PROFILE_CHIPS)
        if intent == GOODBYE:
            self.states.reset(sid).ended = True
            return rb.reply(rb.GOODBYE, chips=["Start again"])
        return self._fallback(sid)

    def _specs_and_game(self, sid, hw, game_text, setting) -> dict:
        """'My specs are X, Y, Z. Can I run Elden Ring?' -> save the specs, then answer about the game."""
        state = self.states.get(sid)
        result = self.router.set_profile(sid, hw)
        if state.awaiting == "confirm":
            self.profiles.save(sid, state.pending_profile)
            state.pending_profile, state.awaiting = None, None
            check = self.router.check_game(sid, game_text, setting)
            check["reply"] = ("You gave me your specs and a game in one message, so I saved your PC first "
                              "(press Undo if anything is wrong).\n\n" + check["reply"])
            check["cards"] = [rb.profile_card(self.profiles.get(sid), "Saved PC")] + check["cards"]
            return check
        state.pending_game = game_text
        return result

    def _fallback(self, sid) -> dict:
        state = self.states.get(sid)
        state.failed_tries += 1
        has_profile = bool(self.profiles.get(sid))
        chips = ["Can I run GTA 5?", "Check my profile", "Help"] if has_profile else ["Set my specs", "Can I run GTA 5?", "Help"]
        if state.failed_tries >= MAX_FAILED_UNDERSTANDING_TRIES:
            state.failed_tries = 0
            return rb.reply(rb.FALLBACK_AGAIN, [self.handoff.card("Message not understood twice")], chips)
        return rb.reply(rb.FALLBACK, chips=chips)

    @staticmethod
    def _has_hardware(hw: dict, text: str) -> bool:
        return bool(hw.get("cpu") or hw.get("gpu") or hw.get("unknown_parts") or (hw.get("ram_gb") and RAM_WORDS.search(text)))
