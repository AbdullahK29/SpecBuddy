"""Offline game catalog: 3,953 popular Windows games from Steam Dataset 2025, with their
minimum and recommended requirements already turned into PassMark scores and GB of RAM."""
import math
import re

import pandas as pd
from rapidfuzz import fuzz, process

from services.app_settings import CATALOG_FILE, GAME_MATCH_ACCEPT_SCORE, GAME_MATCH_SUGGEST_SCORE, GAME_SUGGESTION_COUNT
from services.known_games import KNOWN_GAMES

REQ_FIELDS = ["req_gpu_min", "req_gpu_rec", "req_cpu_min", "req_cpu_rec", "req_ram_min", "req_ram_rec"]


def normalize(name: str) -> str:
    t = str(name).lower().replace("®", "").replace("™", "").replace("&", " and ")
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _num(value):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return float(value)


class GameCatalog:
    def __init__(self, path=CATALOG_FILE):
        df = pd.read_csv(path)
        df["genres"] = df["genres"].fillna("")
        df["norm"] = df["name"].map(normalize)
        df["recommendations_total"] = df["recommendations_total"].fillna(0)
        self.df = df.sort_values("recommendations_total", ascending=False).drop_duplicates("norm").reset_index(drop=True)
        self._by_norm = {n: i for i, n in enumerate(self.df["norm"])}
        self._by_appid = {int(a): i for i, a in enumerate(self.df["appid"])}
        self._names = list(self.df["norm"])
        # Known games (the 24 games in the FPS dataset) are matched by alias first.
        self._aliases = []
        for key, info in KNOWN_GAMES.items():
            for alias in info["aliases"] + [info["display"].lower()]:
                self._aliases.append((normalize(alias), key))
        self._aliases.sort(key=lambda a: -len(a[0]))

    # ---------- records ----------
    def _record(self, i: int, known_key: str | None = None) -> dict:
        row = self.df.iloc[i]
        rec = {
            "appid": int(row["appid"]),
            "name": row["name"],
            "release_year": int(row["release_year"]) if not pd.isna(row["release_year"]) else None,
            "genres": [g for g in row["genres"].split("|") if g],
            "popularity": int(row["recommendations_total"]),
            "known_key": known_key,
            "source": "catalog",
        }
        rec.update({f: _num(row[f]) for f in REQ_FIELDS})
        return rec

    def known_record(self, key: str) -> dict:
        info = KNOWN_GAMES[key]
        if info["appid"] and info["appid"] in self._by_appid:
            rec = self._record(self._by_appid[info["appid"]], known_key=key)
        else:
            rec = {"appid": info["appid"], "release_year": None, "genres": [], "popularity": 0, "source": "known"}
            rec.update({f: None for f in REQ_FIELDS})
        rec["name"] = info["display"]
        rec["known_key"] = key
        return rec

    def by_appid(self, appid: int) -> dict | None:
        i = self._by_appid.get(int(appid))
        return self._record(i, self._known_key_for_appid(appid)) if i is not None else None

    def _known_key_for_appid(self, appid) -> str | None:
        for key, info in KNOWN_GAMES.items():
            if info["appid"] and int(info["appid"]) == int(appid):
                return key
        return None

    # ---------- search ----------
    def find(self, query: str) -> dict:
        """Returns {"status": "match", "game": record} or {"status": "suggest", "options": [names]} or {"status": "none"}."""
        q = normalize(query)
        if not q:
            return {"status": "none", "options": []}
        for alias, key in self._aliases:
            if q == alias or (len(alias) >= 5 and re.search(rf"\b{re.escape(alias)}\b", q)):
                return {"status": "match", "game": self.known_record(key)}
        if q in self._by_norm:
            i = self._by_norm[q]
            return {"status": "match", "game": self._record(i, self._known_key_for_appid(self.df.iloc[i]["appid"]))}
        hits = process.extract(q, self._names, scorer=fuzz.WRatio, limit=8)
        if not hits:
            return {"status": "none", "options": []}
        top = hits[0][1]
        # Among near-equal scores, prefer the more popular game (the frame is sorted by popularity).
        best = min((h for h in hits if h[1] >= top - 2), key=lambda h: h[2])
        if top >= GAME_MATCH_ACCEPT_SCORE and len(q) >= 4 and self._close(q, best[0]):
            i = best[2]
            return {"status": "match", "game": self._record(i, self._known_key_for_appid(self.df.iloc[i]["appid"]))}
        options = [self.df.iloc[h[2]]["name"] for h in sorted(hits, key=lambda h: (-h[1], h[2]))
                   if h[1] >= GAME_MATCH_SUGGEST_SCORE and fuzz.ratio(q, h[0]) >= 60]
        if options:
            return {"status": "suggest", "options": list(dict.fromkeys(options))[:GAME_SUGGESTION_COUNT]}
        return {"status": "none", "options": []}

    @staticmethod
    def _close(query: str, name: str) -> bool:
        """WRatio alone lets 'minecraft' match 'raft'. Also require a near-equal spelling,
        or every word of the query to appear in the name ('hogwarts' -> 'hogwarts legacy')."""
        return fuzz.ratio(query, name) >= 85 or set(query.split()) <= set(name.split())

    def games_with_genres(self, genres: list[str] | None, limit: int = 400) -> list[dict]:
        df = self.df
        if genres:
            mask = df["genres"].map(lambda g: any(x in g.split("|") for x in genres))
            df = df[mask]
        return [self._record(i, self._known_key_for_appid(df.loc[i, "appid"])) for i in df.index[:limit]]
