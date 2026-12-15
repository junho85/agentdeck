"""오른쪽 아래 넓은 칸(458x196)에 들어갈 커스텀 시계 이미지."""

from __future__ import annotations

import io
from datetime import datetime

from PIL import Image, ImageDraw, ImageFont

import platform_compat
from i18n import tr


class _Draw(ImageDraw.ImageDraw):
    """글자를 그리거나 잴 때 화면 언어로 바꾸는 ImageDraw."""

    def text(self, xy, text, *args, **kwargs):
        return super().text(xy, tr(text), *args, **kwargs)

    def textlength(self, text, *args, **kwargs):
        return super().textlength(tr(text), *args, **kwargs)

W, H = 458, 196
WEEKDAYS = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"]
# _kr 의 index 는 macOS Apple SD Gothic Neo(.ttc) 안의 굵기 번호. 다른 OS 에선 같은 굵기의 글꼴로 바꾼다
_KR_WEIGHT = {0: "regular", 2: "medium", 4: "semibold", 6: "bold", 8: "light"}

try:  # 다른 도시 시각 (config.json "world_clocks": [{"name": "토론토", "tz": "America/Toronto"}])
    from config import CFG as _CFG

    WORLD_CLOCKS: list[dict] = list(_CFG.get("world_clocks") or [])[:2]  # 넓은 칸 시계는 첫 도시만, 키 두 개 시계는 두 도시까지
except Exception:
    WORLD_CLOCKS = []


def _world_line(now: datetime) -> str | None:
    """'토론토 02:29 어제' 처럼 도시 이름 + 시:분 (+ 날짜가 다르면 어제/내일)."""
    if not WORLD_CLOCKS:
        return None
    from zoneinfo import ZoneInfo

    c = WORLD_CLOCKS[0]
    try:
        there = (now if now.tzinfo else now.astimezone()).astimezone(ZoneInfo(c["tz"]))
    except Exception:
        return None
    here = now.date()
    day = "" if there.date() == here else (" 어제" if there.date() < here else " 내일")
    return f"{c.get('name') or c['tz'].split('/')[-1]} {there:%H:%M}{day}"


def _sf(size: int, weight: bytes = b"Semibold") -> ImageFont.FreeTypeFont:
    """큰 숫자용 둥근 글꼴 (macOS SF Rounded, Windows Segoe UI)."""
    return platform_compat.truetype("rounded", size, weight.decode().lower())


def _kr(size: int, index: int) -> ImageFont.FreeTypeFont:
    # index: 0 Regular, 2 Medium, 4 SemiBold, 6 Bold, 8 Light
    return platform_compat.truetype("kr", size, _KR_WEIGHT.get(index, "regular"))


try:  # 넓은 칸을 반으로 잘라 정사각형 키 두 개에 그리는 기기(Elgato Stream Deck)
    SPLIT_KEYS = str((_CFG.get("device") or {}).get("driver") or "").lower() == "elgato"
except Exception:
    SPLIT_KEYS = False

SHORT_DAYS = [w[0] for w in WEEKDAYS]  # 월 화 수 … (영어 화면은 _day 가 SHORT_DAYS_EN 을 쓴다)
SHORT_DAYS_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _day(dt: datetime) -> str:
    from i18n import LANG

    return (SHORT_DAYS_EN if LANG == "en" else SHORT_DAYS)[dt.weekday()]


def _fit_sf(d: "_Draw", text: str, size: int, max_w: int):
    """max_w 안에 들어가는 가장 큰 SF 글꼴."""
    while size > 20:
        f = _sf(size, b"Semibold")
        if d.textlength(text, font=f) <= max_w:
            return f
        size -= 2
    return _sf(size, b"Semibold")


def _center(d: "_Draw", cx: int, y: int, text: str, font, fill: str) -> None:
    d.text((cx, y), text, font=font, fill=fill, anchor="ma")


def render_clock_split(now: datetime | None = None) -> bytes:
    """키 두 개용 시계: 왼쪽 반 = 이곳 시각, 오른쪽 반 = world_clocks 도시 시각.

    반쪽(229x196)이 각각 정사각형 키로 줄어들므로 큰 글씨 세 줄만 둔다.
    """
    now = (now or datetime.now()).astimezone()
    img = Image.new("RGB", (W, H), "#0d0e14")
    d = _Draw(img)
    half = W // 2
    digits = _fit_sf(d, "00:00", 90, half - 22)
    label = _kr(38, 6)
    sub = _kr(34, 4)

    _center(d, half // 2, 12, f"{now.month}/{now.day} {_day(now)}", label, "#7aa2f7")
    _center(d, half // 2, 62, now.strftime("%H:%M"), digits, "#e6e9f5")

    cities = []
    from zoneinfo import ZoneInfo

    for c in WORLD_CLOCKS[:2]:
        try:
            cities.append((c.get("name") or c["tz"].split("/")[-1], now.astimezone(ZoneInfo(c["tz"]))))
        except Exception:
            pass

    def rel(there: datetime) -> str:
        return "" if there.date() == now.date() else ("어제" if there.date() < now.date() else "내일")

    cx = half + half // 2
    if len(cities) == 1:  # 도시 하나: 이름 / 큰 시각 / 날짜
        name, there = cities[0]
        _center(d, cx, 12, name, label, "#e0af68")
        _center(d, cx, 62, there.strftime("%H:%M"), digits, "#e6e9f5")
        r = rel(there)
        _center(d, cx, 150, r or f"{there.month}/{there.day} {_day(there)}", sub, "#e0af68" if r else "#a9b1d6")
    elif len(cities) == 2:  # 도시 둘: 칸을 위아래로 나눠 「이름 요일」 / 시각
        small_digits = _fit_sf(d, "00:00", 58, half - 44)
        for i, (name, there) in enumerate(cities):
            y0 = 2 + i * 96
            text = f"{name} {_day(there)}"
            size = 30
            while size > 18 and d.textlength(text, font=_kr(size, 6)) > half - 16:
                size -= 2
            _center(d, cx, y0, text, _kr(size, 6), ("#e0af68", "#7dcfff")[i])
            _center(d, cx, y0 + 30, there.strftime("%H:%M"), small_digits, "#e6e9f5")
    # 하루 진행 막대 (왼쪽 칸 아래)
    frac = (now.hour * 60 + now.minute) / 1440
    d.rectangle((14, 160, half - 14, 172), fill="#1f2233")
    d.rectangle((14, 160, 14 + int((half - 28) * frac), 172), fill="#3d59a1")

    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


# Agents(작업 현황) 페이지 오른쪽 아래 끝 키에 고정하는 앱 실행 버튼
# config.json "agents_launcher": {"name": "업무 처리대", "open": "/path/to/App.app"}
try:
    AGENTS_LAUNCHER: dict = dict(_CFG.get("agents_launcher") or {})
except Exception:
    AGENTS_LAUNCHER = {}


def _app_icon(path: str, size: int):
    """.app 의 아이콘(Contents/Resources/*.icns)을 size 정사각형 RGBA 로. 없으면 None."""
    import glob
    import os

    icns = sorted(glob.glob(os.path.join(path, "Contents", "Resources", "*.icns")))
    if not icns:
        return None
    try:
        return Image.open(icns[0]).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
    except Exception:
        return None


def render_agents_wide(now: datetime | None = None) -> bytes:
    """키 두 개용 Agents 페이지 넓은 칸: 왼쪽 = 이곳 날짜와 시각, 오른쪽 = 앱 실행 버튼."""
    now = (now or datetime.now()).astimezone()
    img = Image.new("RGB", (W, H), "#0d0e14")
    d = _Draw(img)
    half = W // 2
    digits = _fit_sf(d, "00:00", 90, half - 22)
    _center(d, half // 2, 12, f"{now.month}/{now.day} {_day(now)}", _kr(38, 6), "#7aa2f7")
    _center(d, half // 2, 62, now.strftime("%H:%M"), digits, "#e6e9f5")
    frac = (now.hour * 60 + now.minute) / 1440
    d.rectangle((14, 160, half - 14, 172), fill="#1f2233")
    d.rectangle((14, 160, 14 + int((half - 28) * frac), 172), fill="#3d59a1")

    # 오른쪽: 버튼 (아이콘 + 이름). 이름은 사용자 데이터라 번역하지 않는다
    d.rounded_rectangle((half + 8, 6, W - 8, H - 6), 22, fill="#1f2233", outline="#7aa2f7", width=4)
    icon = _app_icon(AGENTS_LAUNCHER.get("open", ""), 104)
    cx = half + half // 2
    if icon:
        img.paste(icon, (cx - 52, 16), icon)
    plain = ImageDraw.Draw(img)
    name = AGENTS_LAUNCHER.get("name", "")
    size = 40
    while size > 20 and plain.textlength(name, font=_kr(size, 6)) > half - 34:
        size -= 2
    plain.text((cx, 128 if icon else 98), name, font=_kr(size, 6), fill="#e6e9f5", anchor="ma" if icon else "mm")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def render_clock(now: datetime | None = None, status: list[tuple[str, str]] | None = None) -> bytes:
    """시:분 + 요일/날짜 + 하단 상태 칩 + 하루 진행 막대.

    status: [(텍스트, 색), ...] 하단에 점 칩으로 표시
    """
    if SPLIT_KEYS:
        return render_clock_split(now)
    now = now or datetime.now()
    img = Image.new("RGB", (W, H), "#0d0e14")
    d = _Draw(img)

    # 은은한 세로 그라데이션 배경
    top, bottom = (22, 24, 36), (12, 13, 19)
    for y in range(H):
        t = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))

    # 시간
    hh, mm = now.strftime("%H"), now.strftime("%M")
    big = _sf(104, b"Semibold")
    x, y = 24, 18
    d.text((x, y), hh, font=big, fill="#e6e9f5")
    x += d.textlength(hh, font=big)
    # 콜론은 강조색으로, 살짝 위로
    colon = _sf(92, b"Medium")
    d.text((x + 2, y + 2), ":", font=colon, fill="#7aa2f7")
    x += d.textlength(":", font=colon) + 4
    d.text((x, y), mm, font=big, fill="#e6e9f5")
    time_right = x + d.textlength(mm, font=big)

    # 요일 / 날짜 (오른쪽 정렬)
    rx = W - 22
    d.text((rx, 40), WEEKDAYS[now.weekday()], font=_kr(30, 6), fill="#7aa2f7", anchor="ra")
    d.text((rx, 80), f"{now.month}월 {now.day}일", font=_kr(26, 2), fill="#a9b1d6", anchor="ra")
    # 구분선 (시간과 날짜 사이)
    right_w = max(d.textlength(f"{now.month}월 {now.day}일", font=_kr(26, 2)),
                  d.textlength(WEEKDAYS[now.weekday()], font=_kr(30, 6)))
    sep_x = int((time_right + rx - right_w) / 2) - 4
    d.line([(sep_x, 42), (sep_x, 110)], fill="#2a2e42", width=2)
    # 다른 도시 시각 (날짜 아래 한 줄)
    if world := _world_line(now):
        d.text((rx, 116), world, font=_kr(22, 4), fill="#e0af68", anchor="ra")

    # 하단 상태 칩
    cx, cy = 26, 152
    chip = _kr(20, 2)
    for text, color in status or []:
        d.ellipse((cx, cy - 5, cx + 10, cy + 5), fill=color)
        d.text((cx + 16, cy), text, font=chip, fill="#c0caf5", anchor="lm")
        cx += 16 + d.textlength(text, font=chip) + 22

    # 하루 진행 막대 (맨 아래)
    frac = (now.hour * 60 + now.minute) / 1440
    d.rectangle((0, H - 6, W, H), fill="#1f2233")
    d.rectangle((0, H - 6, int(W * frac), H), fill="#3d59a1")

    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


if __name__ == "__main__":
    import sys

    open(sys.argv[1], "wb").write(render_clock(status=[("작업 3", "#7aa2f7"), ("확인 0", "#565f89"), ("추천 AGY", "#9ece6a")]))


def render_timer(remaining: float, state: str, end_at: float | None, color: str = "#f7768e") -> bytes:
    """뽀모도로용 넓은 칸: 남은 mm:ss 크게 + 상태 + 끝나는 시각."""
    img = Image.new("RGB", (W, H), "#0d0e14")
    d = _Draw(img)
    m, s = divmod(int(round(remaining)), 60)
    d.text((24, 98), f"{m:02d}:{s:02d}", font=_sf(112, b"Semibold"), fill="#e6e9f5", anchor="lm")
    label = {"running": "집중 중", "paused": "일시정지", "done": "완료!", "setup": "시간 선택"}.get(state, "")
    rx = W - 22
    d.text((rx, 62), label, font=_kr(30, 6), fill=color, anchor="ra")
    if state == "running" and end_at:
        d.text((rx, 104), datetime.fromtimestamp(end_at).strftime("%H:%M 종료"), font=_kr(24, 2), fill="#a9b1d6", anchor="ra")
    elif state == "paused":
        d.text((rx, 104), "아무 칸: 계속", font=_kr(22, 2), fill="#a9b1d6", anchor="ra")
    elif state == "done":
        d.text((rx, 104), "누르면 닫기", font=_kr(22, 2), fill="#a9b1d6", anchor="ra")
    d.text((24, 170), {"running": "짧게: 일시정지 · 길게: 취소", "paused": "'취소' 칸 또는 길게: 종료"}.get(state, ""),
           font=_kr(19, 2), fill="#565f89", anchor="lm")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


WT_COLORS = {"방치": "#e0af68", "정리 가능": "#9ece6a", "오래됨": "#ff9e64", "작업": "#7aa2f7", "정상": "#565f89"}


def render_worktree_summary(items, hint: str = "눌러서 워크트리 보기") -> bytes:
    """작업 현황 페이지의 넓은 칸: 워크트리 수 + 상태별 칩."""
    img = Image.new("RGB", (W, H), "#0d0e14")
    d = _Draw(img)
    d.text((24, 30), "워크트리", font=_kr(26, 6), fill="#bb9af7", anchor="lm")
    if items is None:
        d.text((24, 100), "연결 안 됨", font=_kr(40, 4), fill="#f7768e", anchor="lm")
    else:
        d.text((24, 100), str(len(items)), font=_sf(96, b"Semibold"), fill="#e6e9f5", anchor="lm")
        counts: dict[str, int] = {}
        for w in items:
            counts[w.state] = counts.get(w.state, 0) + 1
        y = 46
        for st in ("방치", "정리 가능", "오래됨", "작업"):
            if counts.get(st):
                d.ellipse((190, y - 6, 202, y + 6), fill=WT_COLORS[st])
                d.text((212, y), f"{st} {counts[st]}", font=_kr(24, 4), fill="#c0caf5", anchor="lm")
                y += 34
    d.text((24, 172), hint, font=_kr(19, 2), fill="#565f89", anchor="lm")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def render_message(title: str, lines: list[str], color: str = "#bb9af7") -> bytes:
    """워크트리 페이지의 넓은 칸: 안내/결과 메시지."""
    img = Image.new("RGB", (W, H), "#0d0e14")
    d = _Draw(img)
    d.text((24, 34), title, font=_kr(28, 6), fill=color, anchor="lm")
    for i, line in enumerate(lines[:4]):
        d.text((24, 78 + i * 30), line, font=_kr(21, 2), fill="#c0caf5", anchor="lm")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def render_market(indices, breadth: tuple[int, int], view_label: str) -> bytes:
    """히트맵 페이지의 넓은 칸: KOSPI·KOSDAQ + 상승/하락 종목 수 + 지금 보기."""
    img = Image.new("RGB", (W, H), "#0d0e14")
    d = _Draw(img)
    for i, ix in enumerate(indices[:2]):
        x = 24 + i * 220
        up = (ix.change or 0) >= 0
        col = "#e5484d" if up else "#3b6ff5"
        d.text((x, 30), ix.name, font=_kr(22, 6), fill="#a9b1d6", anchor="lm")
        d.text((x, 74), ix.price, font=_sf(40, b"Semibold"), fill="#e6e9f5", anchor="lm")
        d.text((x, 114), "-" if ix.change is None else f"{ix.change:+.2f}%", font=_sf(28, b"Semibold"), fill=col,
               anchor="lm")
    rise, fall = breadth
    d.text((24, 160), f"▲ {rise}", font=_kr(22, 4), fill="#e5484d", anchor="lm")
    d.text((120, 160), f"▼ {fall}", font=_kr(22, 4), fill="#3b6ff5", anchor="lm")
    status = "장중" if any(ix.status == "OPEN" for ix in indices) else "장 마감"
    d.text((W - 22, 160), f"{view_label} · {status}", font=_kr(20, 2), fill="#565f89", anchor="rm")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()
