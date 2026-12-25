"""Short-term conversation memory (not saved to disk): what the bot is waiting for, the last game, etc."""
import threading
from dataclasses import dataclass, field


@dataclass
class SessionState:
    pending_profile: dict | None = None   # parsed specs waiting for the user's "Yes, save"
    pending_game: str | None = None       # game asked about before specs were saved
    awaiting: str | None = None           # "game", "specs", "game_choice" or None
    game_choices: list[str] = field(default_factory=list)
    last_game: dict | None = None         # last game record that was checked
    last_verdict: dict | None = None
    queued_message: str | None = None     # second request from a two-in-one message
    failed_tries: int = 0
    ended: bool = False


class SessionStateStore:
    def __init__(self):
        self._states: dict[str, SessionState] = {}
        self._lock = threading.Lock()

    def get(self, session_id: str) -> SessionState:
        with self._lock:
            return self._states.setdefault(session_id, SessionState())

    def reset(self, session_id: str) -> SessionState:
        with self._lock:
            self._states[session_id] = SessionState()
            return self._states[session_id]
