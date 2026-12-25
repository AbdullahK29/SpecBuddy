"""Live Steam path, tested with a fake client (real response format from the Colab test on 09/11/2026)."""
from services.database import Database
from services.game_lookup import GameLookup
from services.requirement_parser import RequirementParser
from services.steam_cache_repository import SteamCacheRepository

HOGWARTS_REQ = {
    "minimum": "<strong>Minimum:</strong><br><ul class=\"bb_ul\"><li><strong>Processor:</strong> Intel Core i5-6600 (3.3Ghz) or AMD Ryzen 5 1400 (3.2Ghz)<br></li>"
               "<li><strong>Memory:</strong> 16 GB RAM<br></li><li><strong>Graphics:</strong> NVIDIA GeForce GTX 960 4GB or AMD Radeon RX 470 4GB<br></li>"
               "<li><strong>Additional Notes:</strong> SSD (Preferred), HDD (Supported), 720p/30 fps, Low Quality Settings</li></ul>",
    "recommended": "<strong>Recommended:</strong><br><ul class=\"bb_ul\"><li><strong>Processor:</strong> Intel Core i7-8700 (3.2Ghz) or AMD Ryzen 5 3600 (3.6 Ghz)<br></li>"
                   "<li><strong>Memory:</strong> 16 GB RAM<br></li><li><strong>Graphics:</strong> NVIDIA GeForce 1080 Ti or AMD Radeon RX 5700 XT or INTEL Arc A770<br></li>"
                   "<li><strong>Additional Notes:</strong> SSD, 1080p/60 fps, High Quality Settings</li></ul>",
}


class FakeSteam:
    def __init__(self):
        self.calls = 0

    def search(self, term):
        self.calls += 1
        return [{"appid": 999001, "name": "Brand New Game 2026"}]

    def details(self, appid):
        return {"appid": appid, "name": "Brand New Game 2026", "type": "game", "genres": ["Action"],
                "pc_requirements": HOGWARTS_REQ, "release_year": 2026}


def test_parser_reads_steam_html(hardware):
    req = RequirementParser(hardware).parse(HOGWARTS_REQ)
    assert req["req_ram_min"] == 16 and req["req_ram_rec"] == 16
    assert req["req_gpu_min"] and req["req_gpu_rec"] > req["req_gpu_min"]
    assert req["fps_target_min"] == 30 and req["fps_target_rec"] == 60


def test_live_lookup_and_cache(hardware, games):
    steam = FakeSteam()
    lookup = GameLookup(games, steam, SteamCacheRepository(Database(":memory:")), RequirementParser(hardware), live=True)
    first = lookup.find("brand new game 2026")
    assert first["status"] == "match" and first["game"]["source"] == "steam_live"
    lookup.find("brand new game 2026")
    assert steam.calls == 1  # second time comes from the SQLite cache
