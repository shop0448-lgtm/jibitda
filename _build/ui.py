# -*- coding: utf-8 -*-
"""집있다 화면 부품: 유형 색·아이콘, 공고 카드, 숫자 요약, 미니 캘린더, 지도 상자"""
import calendar, datetime as dt, json
from tpl import esc, u
from config import KAKAO_JS

# 유형별 색·아이콘 (카드·타일·지도 마커 공통)
TYPE_STYLE = {
    "happy": ("#0f766e", "🏢"), "national": ("#2563eb", "🏘️"), "permanent": ("#7c3aed", "🏠"),
    "integrated": ("#0891b2", "🏙️"), "longjeonse": ("#4f46e5", "🔑"), "buy": ("#d97706", "🏡"),
    "jeonse": ("#ca8a04", "📝"), "publicrent": ("#059669", "🏗️"), "sale": ("#dc2626", "🏬"),
    "newhope": ("#db2777", "💒"), "etc": ("#64748b", "🏠"),
}

def tcolor(t): return TYPE_STYLE.get(t, TYPE_STYLE["etc"])[0]
def ticon(t): return TYPE_STYLE.get(t, TYPE_STYLE["etc"])[1]

def money_range(sp, words):
    """공급표에서 보증금/월세 같은 금액 열의 최소~최대 (만원)"""
    vals = []
    for L in (sp or {}).get("lists", []):
        for k, label in (L.get("cols") or {}).items():
            if any(w in label for w in words):
                for r in L["rows"]:
                    s = str(r.get(k) or "").replace(",", "").strip()
                    if s.isdigit() and int(s) >= 1000: vals.append(int(s))
    if not vals: return None
    lo, hi = min(vals), max(vals)
    f = lambda v: (f"{v/100000000:.1f}억".replace(".0억", "억") if v >= 100000000 else f"{round(v/10000):,}만")
    return f(lo) if lo == hi else f"{f(lo)}~{f(hi)}"

def card(G, n, sp=None):
    t = n["type"]; c = tcolor(t)
    d = G.dday(n)
    tot = G.supply_total(sp) if sp else None
    dep = money_range(sp, ("보증금",)); rent = money_range(sp, ("월임대료", "임대료(월", "월세"))
    big = G.dday_txt(n) or G.status_txt(n)
    cls = "b-off" if d is None else "b-hot" if d <= 3 else "b-warn" if d <= 7 else "b-on"
    facts = [x for x in [G.REGION_NAME[n["region"]], ("마감 " + G.kdate(G.close_d(n))) if G.close_d(n) else "", tot] if x]
    money = " · ".join(x for x in [("보증금 " + dep) if dep else "", ("월 " + rent) if rent else ""] if x)
    return (f'<li class="card2{" closed" if not G.is_open(n) else ""}" style="--tc:{c}" data-r="{n["region"]}" data-t="{t}" '
            f'data-g="{" ".join(n["targets"])}" data-o="{1 if G.is_open(n) else 0}" data-n="{esc(n["name"])}">'
            f'<a href="{u("/notice/" + n["id"] + "/")}"><div class="c2top"><span class="ti">{ticon(t)}</span>'
            f'<span class="tn">{esc(G.TYPE_NAME[t])}</span><span class="dd {cls}">{esc(big)}</span></div>'
            f'<b class="c2t">{esc(n["name"])}</b><span class="c2m">{esc(" · ".join(facts))}</span>'
            + (f'<span class="c2p">{esc(money)}</span>' if money else "") + '</a></li>')

def card_list(G, items, supply, empty="현재 진행 중인 공고가 없습니다.", cols=""):
    if not items: return f'<p class="empty">{esc(empty)}</p>'
    return f'<ul class="cards2 {cols}">' + "".join(card(G, n, supply.get(n["id"])) for n in items) + "</ul>"

def stats(G, all_n, supply):
    op = [n for n in all_n if G.is_open(n)]
    week = [n for n in op if G.dday(n) is not None and G.dday(n) <= 7]
    new7 = [n for n in all_n if G.post_d(n) and (G.TODAY - G.post_d(n)).days <= 7]
    hh = 0
    for n in op:
        s = G.supply_total(supply.get(n["id"]))
        if s and s.endswith("세대"): hh += int(s[:-2].replace(",", ""))
    tiles = [("진행 중 공고", f"{len(op)}", "건", "/list/"), ("7일 내 마감", f"{len(week)}", "건", "/deadline/"),
             ("최근 7일 새 공고", f"{len(new7)}", "건", "/list/"), ("진행 중 공급", f"{hh:,}", "세대", "/list/")]
    return '<div class="stats">' + "".join(
        f'<a href="{u(h)}"><span>{esc(a)}</span><b>{b}<small>{c}</small></b></a>' for a, b, c, h in tiles) + "</div>"

def mini_calendar(G, all_n, year=None, month=None):
    y, m = year or G.TODAY.year, month or G.TODAY.month
    ev = {}
    for n in all_n:
        for kind, d in (("p", G.post_d(n)), ("c", G.close_d(n))):
            if d and d.year == y and d.month == m: ev.setdefault(d, []).append((kind, n))
    cells = "".join(f'<div class="mw">{w}</div>' for w in "일월화수목금토")
    for d in calendar.Calendar(firstweekday=6).itermonthdates(y, m):
        if d.month != m: cells += '<div class="md off"></div>'; continue
        es = ev.get(d, [])
        nc = sum(1 for k, _ in es if k == "c"); npst = len(es) - nc
        tip = " / ".join(("마감 " if k == "c" else "게시 ") + n["name"][:20] for k, n in es[:4])
        badge = (f'<i class="mc">{nc}</i>' if nc else "") + (f'<i class="mp">{npst}</i>' if npst else "")
        cls = "md" + (" today" if d == G.TODAY else "") + (" has" if es else "") + (" sun" if d.weekday() == 6 else "")
        cells += (f'<a class="{cls}" href="{u("/calendar/")}#d{d.isoformat()}" title="{esc(tip)}"><b>{d.day}</b>{badge}</a>'
                  if es else f'<div class="{cls}"><b>{d.day}</b></div>')
    return (f'<div class="mcal"><div class="mch"><b>{y}년 {m}월</b><span><i class="mc">마감</i><i class="mp">게시</i></span></div>'
            f'<div class="mgrid">{cells}</div></div>')

def map_box(pts=None, src=None, height=360, link=True):
    """카카오 지도 상자. pts: 이 페이지 전용 좌표 목록, src: 전체 지도 데이터 경로"""
    data = f' data-pts="{esc(json.dumps(pts, ensure_ascii=False, separators=(",", ":")))}"' if pts else ""
    data += f' data-src="{u(src)}"' if src else ""
    more = f'<a class="mlink" href="{u("/map/")}">전체 지도 크게 보기 →</a>' if link else ""
    return (f'<div class="mbox"><div class="kmap" style="height:{height}px"{data}><p class="mload">지도를 불러오는 중…</p></div>{more}</div>')

def map_head():
    return (f'<script src="https://dapi.kakao.com/v2/maps/sdk.js?appkey={KAKAO_JS}&autoload=false&libraries=clusterer"></script>'
            f'<script src="{u("/assets/minimap.js")}" defer></script>')

def type_tiles(G, counts):
    return '<ul class="ttiles">' + "".join(
        f'<li style="--tc:{tcolor(s)}"><a href="{u("/type/" + s + "/")}"><span class="ti">{ticon(s)}</span><b>{esc(G.TYPE_NAME[s])}</b>'
        f'<span>{c}건 진행 중</span></a></li>' for s, c in counts if c) + "</ul>"

def region_tiles(G, counts):
    mx = max([c for _, c in counts] or [1]) or 1
    return '<ul class="rtiles">' + "".join(
        f'<li><a href="{u("/region/" + s + "/")}" style="--a:{0.08 + 0.55 * c / mx:.2f}"><b>{esc(G.REGION_NAME[s])}</b><span>{c}건</span></a></li>'
        for s, c in counts if c) + "</ul>"
