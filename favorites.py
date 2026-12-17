"""업무 처리대(work-desk, http://127.0.0.1:8765)에서 즐겨찾기한 에이전트.

work-desk 가 이미 계산한 에이전트 목록(/api/state 의 agents.list)에서 fav 인 것만 돌려준다.
업무 처리대가 칸(fav_pos, 0~9: 위 두 줄 왼쪽 위부터)을 정해 주면 작업 현황(3페이지)의 그 칸에 놓는다.
fav_pos 가 없는 예전 서버면 정한 순서(fav_order, 없으면 즐겨찾기한 시각 fav_at)대로 앞자리부터 채운다.
빈 칸은 스페이스로 채운다(slots()). 이 맥의 로컬 서버만 읽고, 아무것도 바꾸지 않는다.
서버가 꺼져 있으면 마지막으로 받은 목록을 그대로 쓴다.
"""

from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass

from config import CFG

URL = str((CFG.get("favorites") or {}).get("url") or "http://127.0.0.1:8765/api/state")
MAX = int((CFG.get("favorites") or {}).get("max") or 5)  # 최대 칸 수 (기본: 윗줄 다섯 칸)


@dataclass(frozen=True)
class Fav:
    terminal: str  # Herdr 터미널 주소 (t5x 등) — 누르면 이 터미널로 이동
    title: str
    app: str
    state: str  # working / blocked / done / idle …
    unseen: int
    pos: int = -1  # 작업 현황 페이지의 칸(0~9)

    @property
    def kind(self) -> str:
        """화면 상태: attention(결정 필요) / done(안 본 완료) / working / idle."""
        if self.state in ("blocked", "waiting", "permission"):
            return "attention"
        if self.unseen > 0:
            return "done"
        if self.state == "working":
            return "working"
        return "idle"


_last: list[Fav] = []


def load(timeout: float = 3.0) -> list[Fav]:
    global _last
    try:
        with urllib.request.urlopen(URL, timeout=timeout) as r:
            d = json.loads(r.read())
        agents = (d.get("agents") or {}).get("list") or []
        favs = [a for a in agents if a.get("fav")]
        if any("fav_pos" in a for a in favs):  # 업무 처리대가 정한 칸
            placed = sorted((a for a in favs if isinstance(a.get("fav_pos"), int) and 0 <= a["fav_pos"] < 10),
                            key=lambda a: a["fav_pos"])
            pos = [a["fav_pos"] for a in placed]
        else:  # 예전 서버: 업무 처리대에서 정한 순서(fav_order), 없으면 즐겨찾기한 시각 순으로 앞자리부터
            placed = sorted(favs, key=lambda a: (a["fav_order"] if isinstance(a.get("fav_order"), int) and a["fav_order"] >= 0 else 10**9,
                                                 a.get("fav_at") or 0))[:MAX]
            pos = list(range(len(placed)))
        _last = [Fav(str(a.get("terminal") or ""), str(a.get("title") or a.get("where") or "?"), str(a.get("app") or ""),
                     str(a.get("state") or ""), int(a.get("unseen") or 0), i) for a, i in zip(placed, pos)]
    except Exception:
        pass  # 서버가 꺼져 있거나 응답이 이상하면 마지막 목록 유지
    return _last


def slots(favs: list[Fav], row: list, size: int = 10) -> dict[int, tuple[str, object]]:
    """작업 현황의 칸 → ("fav", Fav) 또는 ("ws", 스페이스). 즐겨찾기는 제 칸에, 스페이스는 남은 칸을 앞에서부터."""
    out: dict[int, tuple[str, object]] = {}
    for f in favs:
        if 0 <= f.pos < size and f.pos not in out:
            out[f.pos] = ("fav", f)
    free = [i for i in range(size) if i not in out]
    for i, w in zip(free, row):
        out[i] = ("ws", w)
    return out
