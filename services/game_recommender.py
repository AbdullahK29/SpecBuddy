"""Recommends popular catalog games (optionally in a genre) that the user's PC can run."""
import re

from services.app_settings import RECOMMENDATION_COUNT

CJK = re.compile(r"[぀-ヿ㐀-鿿가-힯]")

# What users type -> Steam genre names in the catalog.
GENRE_WORDS = {
    "rpg": ["RPG"], "role playing": ["RPG"], "role-playing": ["RPG"],
    "shooter": ["Action"], "fps": ["Action"], "action": ["Action"], "fighting": ["Action"],
    "adventure": ["Adventure"], "open world": ["Adventure", "RPG"], "story": ["Adventure"], "horror": ["Adventure"],
    "racing": ["Racing"], "car": ["Racing"], "driving": ["Racing"],
    "strategy": ["Strategy"], "rts": ["Strategy"], "simulation": ["Simulation"], "sim": ["Simulation"],
    "sports": ["Sports"], "football": ["Sports"], "casual": ["Casual"], "puzzle": ["Casual"],
    "indie": ["Indie"], "mmo": ["Massively Multiplayer"], "multiplayer": ["Massively Multiplayer"],
    "free": ["Free To Play"], "free to play": ["Free To Play"],
}


def genres_in(text: str) -> tuple[list[str], str | None]:
    t = f" {text.lower()} "
    for word in sorted(GENRE_WORDS, key=len, reverse=True):
        if f" {word} " in t or f" {word}s " in t or f" {word}," in t or f" {word}?" in t:
            return GENRE_WORDS[word], word
    return [], None


class GameRecommender:
    def __init__(self, game_catalog, verdict_engine):
        self.games = game_catalog
        self.verdict = verdict_engine

    def recommend(self, profile: dict, genres: list[str] | None = None, exclude: set | None = None) -> dict:
        exclude = exclude or set()
        well, low = [], []
        for game in self.games.games_with_genres(genres, limit=250):
            if game["name"] in exclude or game.get("req_gpu_min") is None or CJK.search(game["name"]):
                continue  # skip games with no GPU requirement, and titles not written in English
            card = self.verdict.evaluate(game, profile)
            item = {"name": game["name"], "label": card["label"], "verdict": card["verdict"],
                    "genres": game["genres"][:3], "year": game.get("release_year"), "store_url": card.get("store_url")}
            if card["verdict"] == "runs_well":
                well.append(item)
            elif card["verdict"] == "runs_low":
                low.append(item)
            if len(well) >= RECOMMENDATION_COUNT:
                break
        items = (well + low)[:RECOMMENDATION_COUNT]
        return {"type": "recommendations", "genres": genres or [], "items": items,
                "only_low": bool(items) and not well,
                "method_label": "Popular Steam games checked against your saved PC"}
