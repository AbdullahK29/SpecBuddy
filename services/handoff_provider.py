"""Handoff (Part A requirement): when the bot cannot help, send the user to a better source."""
from services.app_settings import CAN_YOU_RUN_IT_URL, PASSMARK_CPU_URL, PASSMARK_GPU_URL, STEAM_STORE_PAGE_URL


class HandoffProvider:
    def card(self, reason: str, game: dict | None = None) -> dict:
        links = [{"label": "Can You Run It (automatic PC scan)", "url": CAN_YOU_RUN_IT_URL}]
        if game and game.get("appid"):
            links.insert(0, {"label": f"{game['name']} on Steam (official requirements)", "url": STEAM_STORE_PAGE_URL.format(app_id=game["appid"])})
        links += [{"label": "PassMark GPU scores", "url": PASSMARK_GPU_URL}, {"label": "PassMark CPU scores", "url": PASSMARK_CPU_URL}]
        return {"type": "handoff", "reason": reason, "links": links,
                "text": "These sites can check what I could not. Your saved PC stays here when you come back."}
