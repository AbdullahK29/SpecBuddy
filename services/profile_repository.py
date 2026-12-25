"""Stores each user's hardware profile in SQLite, keyed by session ID, with a history for Undo."""
import json

from services.database import Database, now_iso


class ProfileRepository:
    def __init__(self, db: Database):
        self.db = db

    def get(self, session_id: str) -> dict | None:
        with self.db.connect() as con:
            row = con.execute("SELECT profile_json FROM profiles WHERE session_id = ?", (session_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def save(self, session_id: str, profile: dict) -> dict:
        """Save a new profile version. The old version goes into the history first."""
        profile = dict(profile, saved_at=now_iso())
        old = self.get(session_id)
        with self.db.connect() as con:
            if old:
                con.execute(
                    "INSERT INTO profile_history (session_id, profile_json, created_at) VALUES (?, ?, ?)",
                    (session_id, json.dumps(old), now_iso()),
                )
            con.execute(
                "INSERT INTO profiles (session_id, profile_json, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(session_id) DO UPDATE SET profile_json = excluded.profile_json, updated_at = excluded.updated_at",
                (session_id, json.dumps(profile), now_iso()),
            )
        return profile

    def undo(self, session_id: str) -> tuple[bool, dict | None]:
        """Go back one version. Returns (changed, profile after undo)."""
        with self.db.connect() as con:
            last = con.execute(
                "SELECT id, profile_json FROM profile_history WHERE session_id = ? ORDER BY id DESC LIMIT 1",
                (session_id,),
            ).fetchone()
            current = con.execute("SELECT 1 FROM profiles WHERE session_id = ?", (session_id,)).fetchone()
            if last:
                con.execute("DELETE FROM profile_history WHERE id = ?", (last[0],))
                con.execute(
                    "UPDATE profiles SET profile_json = ?, updated_at = ? WHERE session_id = ?",
                    (last[1], now_iso(), session_id),
                )
                return True, json.loads(last[1])
            if current:
                # The first saved profile has no older version, so undo removes it.
                con.execute("DELETE FROM profiles WHERE session_id = ?", (session_id,))
                return True, None
        return False, None

    def delete(self, session_id: str) -> None:
        with self.db.connect() as con:
            con.execute("DELETE FROM profiles WHERE session_id = ?", (session_id,))
            con.execute("DELETE FROM profile_history WHERE session_id = ?", (session_id,))

    def add_feedback(self, session_id: str, game: str | None, verdict: str | None, helpful: bool) -> None:
        with self.db.connect() as con:
            con.execute(
                "INSERT INTO feedback (session_id, game, verdict, helpful, created_at) VALUES (?, ?, ?, ?, ?)",
                (session_id, game, verdict, int(helpful), now_iso()),
            )
