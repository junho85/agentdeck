"""favorites.py: 업무 처리대가 정한 칸(fav_pos)에 즐겨찾기를 놓고 남은 칸을 스페이스로 채운다."""
import json
import unittest
from unittest import mock

import favorites
from favorites import Fav


def _resp(agents):
    m = mock.MagicMock()
    m.__enter__.return_value.read.return_value = json.dumps({"agents": {"list": agents}}).encode()
    return m


class FavoritesTest(unittest.TestCase):
    def test_uses_fav_pos_from_work_desk(self):
        agents = [{"terminal": "t1", "title": "A", "fav": True, "fav_pos": 7},
                  {"terminal": "t2", "title": "B", "fav": True, "fav_pos": 0},
                  {"terminal": "t3", "title": "C", "fav": True, "fav_pos": -1},  # 덱에 안 나옴
                  {"terminal": "t4", "title": "D", "fav": False}]
        with mock.patch("urllib.request.urlopen", return_value=_resp(agents)):
            favs = favorites.load()
        self.assertEqual([(f.terminal, f.pos) for f in favs], [("t2", 0), ("t1", 7)])

    def test_old_server_fills_from_front_by_order(self):
        agents = [{"terminal": "t1", "fav": True, "fav_order": 1}, {"terminal": "t2", "fav": True, "fav_order": 0}]
        with mock.patch("urllib.request.urlopen", return_value=_resp(agents)):
            favs = favorites.load()
        self.assertEqual([(f.terminal, f.pos) for f in favs], [("t2", 0), ("t1", 1)])

    def test_slots_put_spaces_in_free_keys(self):
        favs = [Fav("t2", "B", "", "", 0, 0), Fav("t1", "A", "", "", 0, 2)]
        s = favorites.slots(favs, ["w1", "w2", "w3"])
        self.assertEqual({i: (k, getattr(x, "terminal", x)) for i, (k, x) in s.items()},
                         {0: ("fav", "t2"), 1: ("ws", "w1"), 2: ("fav", "t1"), 3: ("ws", "w2"), 4: ("ws", "w3")})


if __name__ == "__main__":
    unittest.main()
