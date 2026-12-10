# -*- coding: utf-8 -*-
"""집있다 부가 기능: 청약 캘린더, 유형별 가이드, 나에게 맞는 공공주택 찾기, 관심 공고(저장함),
공공주택 뉴스(네이버), 매입임대 주소 좌표(카카오), list.json, llms.txt"""
import os, re, json, time, html as _html, datetime as dt, urllib.request, urllib.parse, urllib.error, calendar
import generate as G
from tpl import page, esc, u, full
from config import NAME, SLOGAN
from content import GUIDES, CHECKED

FAILS = {}      # 서비스별 연속 실패 횟수 — 5번 연속 실패하면 그 서비스는 이번 실행에서 건너뜀
DEADLINE = time.time() + 15 * 60   # 부가 기능 전체 시간 한도(15분)

def _get(url, headers=None, timeout=20):
    svc = urllib.parse.urlparse(url).netloc
    if FAILS.get(svc, 0) >= 5 or time.time() > DEADLINE: return ""
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers=headers or {})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                FAILS[svc] = 0
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            body = ""
            try: body = e.read().decode("utf-8", "replace")[:200]
            except Exception: pass
            print(f"{svc} HTTP {e.code}:", re.sub(r"\s+", " ", body))
            if 400 <= e.code < 500: break          # 키·권한 문제는 다시 해도 같음
            time.sleep(2)
        except Exception as e:
            print("재시도", svc, e); time.sleep(2)
    FAILS[svc] = FAILS.get(svc, 0) + 1
    if FAILS[svc] == 5: print(f"{svc} 5번 연속 실패 — 이번 실행에서는 건너뜁니다.")
    return ""

def _load(name, default): return G.jload(os.path.join(G.DATA, name), default)
def _save(name, obj): G.jsave(os.path.join(G.DATA, name), obj)

# ───────────── 1) 목록 데이터 (저장함·맞춤찾기에서 사용) ─────────────
def export_list(all_n, supply):
    rows = []
    for n in sorted(all_n, key=G.sort_key):
        rows.append({"id": n["id"], "n": n["name"], "t": n["type"], "r": n["region"], "g": n["targets"],
                     "c": n.get("close", ""), "o": 1 if G.is_open(n) else 0, "s": G.supply_total(supply.get(n["id"])) or ""})
    G.write("data/list.json", json.dumps({"updated": G.UPDATED, "types": G.TYPE_NAME, "regions": G.REGION_NAME, "items": rows},
                                         ensure_ascii=False, separators=(",", ":")))
    return rows

# ───────────── 2) 매입임대 주소 → 좌표 (지도 화면은 다음 단계) ─────────────
ADDR_KEYS = ("SBD_LGO_ADR", "DNG_HS_ADR", "HS_ADR", "ADR")
def geocode(supply, limit=300):
    key = os.environ.get("KAKAO_REST_KEY")
    geo = _load("geo.json", {})
    if not key: return geo
    calls = 0
    for pid, sp in supply.items():
        for L in sp.get("lists", []):
            for r in L["rows"]:
                for k in ADDR_KEYS:
                    a = str(r.get(k) or "").strip()
                    if not a or a in geo or calls >= limit or FAILS.get("dapi.kakao.com", 0) >= 5 or time.time() > DEADLINE: continue
                    q = re.sub(r"\(.*?\)|외\s*\d+.*$", "", a).strip()
                    hit = None
                    for kind in ("address", "keyword"):
                        t = _get(f"https://dapi.kakao.com/v2/local/search/{kind}.json?" + urllib.parse.urlencode({"query": q, "size": 1}),
                                 {"Authorization": "KakaoAK " + key})
                        try:
                            docs = json.loads(t).get("documents") or []
                            if docs: hit = [round(float(docs[0]["y"]), 6), round(float(docs[0]["x"]), 6)]; break
                        except Exception: pass
                    geo[a] = hit; calls += 1; time.sleep(0.03)
    if calls: _save("geo.json", geo)
    print("주소 좌표 변환:", calls, "건")
    return geo

# ───────────── 3) 청약 캘린더 ─────────────
def calendar_page(all_n, supply):
    first = G.TODAY.replace(day=1)
    months = [first, (first + dt.timedelta(days=32)).replace(day=1)]
    ev = {}
    for n in all_n:
        for kind, d in (("게시", G.post_d(n)), ("마감", G.close_d(n))):
            if d: ev.setdefault(d, []).append((kind, n))
    body = (f'<h1>공공임대·공공분양 청약 캘린더</h1><p class="lead">LH 공고의 게시일과 접수 마감일을 달력으로 정리했습니다. '
            f'날짜를 눌러 그날의 공고를 확인하세요.</p>')
    for m in months:
        cal = calendar.Calendar(firstweekday=6)
        cells = ""
        for d in cal.itermonthdates(m.year, m.month):
            if d.month != m.month: cells += '<div class="cd off"></div>'; continue
            es = ev.get(d, [])
            dots = "".join(f'<i class="{"e-c" if k == "마감" else "e-p"}"></i>' for k, _ in es[:6])
            cls = "cd" + (" today" if d == G.TODAY else "") + (" has" if es else "")
            inner = f'<b>{d.day}</b><span class="dots">{dots}</span>' + (f'<small>{len(es)}</small>' if es else "")
            cells += f'<a class="{cls}" href="#d{d.isoformat()}">{inner}</a>' if es else f'<div class="{cls}">{inner}</div>'
        days = ""
        for d in sorted(x for x in ev if x.year == m.year and x.month == m.month):
            items = "".join(f'<li><span class="k {"e-c" if k == "마감" else "e-p"}">{k}</span><a href="{u("/notice/" + n["id"] + "/")}">{esc(n["name"])}</a></li>'
                            for k, n in sorted(ev[d], key=lambda x: x[0] != "마감"))
            days += f'<div class="cday" id="d{d.isoformat()}"><h3>{G.kdate(d)}</h3><ul>{items}</ul></div>'
        body += (f'<section class="sec"><h2>{m.year}년 {m.month}월</h2><div class="cal"><div class="cw">일</div><div class="cw">월</div><div class="cw">화</div>'
                 f'<div class="cw">수</div><div class="cw">목</div><div class="cw">금</div><div class="cw">토</div>{cells}</div>'
                 f'<p class="note"><i class="e-p dot"></i> 공고 게시 &nbsp; <i class="e-c dot"></i> 접수 마감</p>{days or "<p class=empty>이 달에 등록된 일정이 없습니다.</p>"}</section>')
    page(G.ROOT, "/calendar/", "공공임대·공공분양 청약 캘린더", "LH 행복주택·매입임대·전세임대·공공분양 공고의 게시일과 접수 마감일을 월별 달력으로 확인하세요.",
         body, [("청약 캘린더", "/calendar/")], og_type="website", updated=G.UPDATED)
    return "/calendar/"

# ───────────── 4) 유형별 가이드 ─────────────
def guide_pages(all_n, supply, extra_links=()):
    paths, links = [], []
    for slug, g in GUIDES.items():
        items = [n for n in all_n if n["type"] == slug]
        op, _ = G.split_open(items)
        rows = "".join(f"<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>" for k, v in g["rows"])
        tips = "".join(f"<li>{esc(t)}</li>" for t in g["tips"])
        nm = G.TYPE_NAME.get(slug, slug)
        qas = [(f"{nm}은 누가 신청할 수 있나요?", dict(g["rows"]).get("누가") or g["summary"]),
               (f"{nm} 공고는 어디서 보나요?", f"{NAME}의 {nm} 공고 페이지에서 진행 중인 공고를 마감일 순으로 볼 수 있고, 각 공고에서 LH 원문으로 이동해 신청합니다.")]
        body = (f'<article class="guide"><h1>{esc(g["title"])}</h1><p class="lead">{esc(g["summary"])}</p>'
                f'<p class="note">최종 확인 {CHECKED} · 출처: 마이홈포털·LH청약플러스 안내 및 공고문. 금액 기준은 매년 바뀌므로 신청 전 공고문을 확인하세요.</p>'
                f'<dl class="gdl">{rows}</dl>'
                f'<section class="sec"><h2>알아두면 좋은 점</h2><ul class="list">{tips}</ul></section>'
                f'<section class="sec"><h2>지금 진행 중인 {esc(nm)} 공고 <small>{len(op)}건</small></h2>{G.card_list(op[:10], supply, "지금 진행 중인 공고가 없습니다. 새 공고가 올라오면 이곳에 표시됩니다.")}'
                f'<p class="more"><a href="{u("/type/" + slug + "/")}">{esc(nm)} 공고 모두 보기 →</a></p></section>'
                f'{G.faq_html(qas)}'
                f'<p class="more"><a href="{u("/check/")}">나에게 맞는 공공주택 찾기 →</a></p></article>')
        art = {"@context": "https://schema.org", "@type": "Article", "headline": g["title"], "description": g["summary"],
               "dateModified": CHECKED, "inLanguage": "ko-KR", "author": {"@type": "Organization", "name": NAME},
               "publisher": {"@type": "Organization", "name": NAME}, "mainEntityOfPage": full(f"/guide/{slug}/")}
        page(G.ROOT, f"/guide/{slug}/", g["title"], g["summary"] + " 대상·소득·자산·거주기간·신청 방법을 정리했습니다.", body,
             [("가이드", "/guide/"), (nm, f"/guide/{slug}/")], [art, G.faq_ld(qas)], updated=G.UPDATED)
        paths.append(f"/guide/{slug}/"); links.append((g["title"], f"/guide/{slug}/", f"진행 중 공고 {len(op)}건"))
    G.hub_page("/guide/", "공공임대·공공분양 가이드", "행복주택·매입임대·전세임대·국민임대·통합공공임대·공공분양 등 유형별 자격과 신청 방법 정리.",
               "유형마다 대상·소득·자산 기준과 거주 기간이 다릅니다. 신청 순서·서류·소득 확인 같은 절차 가이드도 함께 보세요.", list(extra_links) + links, [("가이드", "/guide/")])
    return paths + ["/guide/"]

# ───────────── 5) 나에게 맞는 공공주택 찾기 ─────────────
def check_page():
    regs = "".join(f'<option value="{s}">{esc(n)}</option>' for s, n, _ in G.REGIONS if s != "nationwide")
    body = f"""<h1>나에게 맞는 공공주택 찾기</h1>
<p class="lead">4가지만 고르면 신청해 볼 만한 공공임대·공공분양 유형과 지금 진행 중인 공고를 보여드립니다. 입력한 내용은 저장하거나 전송하지 않습니다.</p>
<form id="ck" class="ck">
<fieldset><legend>1. 나이</legend>
<label><input type="radio" name="age" value="u19">만 19세 미만</label><label><input type="radio" name="age" value="y" checked>만 19~39세</label>
<label><input type="radio" name="age" value="m">만 40~64세</label><label><input type="radio" name="age" value="s">만 65세 이상</label></fieldset>
<fieldset><legend>2. 혼인</legend>
<label><input type="radio" name="mar" value="single" checked>미혼</label><label><input type="radio" name="mar" value="pre">결혼 예정(예비신혼)</label>
<label><input type="radio" name="mar" value="new">혼인 7년 이내</label><label><input type="radio" name="mar" value="old">혼인 7년 넘음</label></fieldset>
<fieldset><legend>3. 자녀</legend>
<label><input type="radio" name="kid" value="0" checked>없음</label><label><input type="radio" name="kid" value="1">1명</label>
<label><input type="radio" name="kid" value="2">2명 이상</label><label><input type="radio" name="kid" value="baby">2세 이하 아이 있음</label></fieldset>
<fieldset><legend>4. 해당되는 것 (여러 개 선택)</legend>
<label><input type="checkbox" name="x" value="student">대학생·취업준비생</label><label><input type="checkbox" name="x" value="low">수급자·차상위·한부모</label>
<label><input type="checkbox" name="x" value="own">지금 집이 있음(유주택)</label></fieldset>
<label class="rg">관심 지역 <select name="reg"><option value="">전체</option>{regs}</select></label>
<button type="submit" class="btn">결과 보기</button>
</form>
<div id="ckr" class="ckr"></div>
<p class="note">이 결과는 나이·혼인·자녀 기준의 간단한 안내입니다. 소득·자산 기준과 세부 자격은 유형별 가이드와 공고 원문에서 꼭 확인하세요.</p>"""
    page(G.ROOT, "/check/", "나에게 맞는 공공주택 찾기", "나이·혼인·자녀만 고르면 신청해 볼 만한 행복주택·매입임대·전세임대·신혼희망타운·공공분양 유형과 진행 중인 공고를 알려드립니다.",
         body, [("맞춤 찾기", "/check/")], og_type="website", updated=G.UPDATED)
    return "/check/"

# ───────────── 6) 저장함 ─────────────
def saved_page():
    body = ('<h1>관심 공고 저장함</h1><p class="lead">공고 페이지에서 ☆를 누르면 이곳에 모입니다. 로그인 없이 이 기기 브라우저에 저장됩니다.</p>'
            '<div id="sv"><p class="empty">저장한 공고가 없습니다.</p></div>'
            '<p class="note">카카오톡 알림이 열리면 저장한 공고의 마감 소식을 카톡으로 받을 수 있게 할 예정입니다.</p>')
    page(G.ROOT, "/saved/", "관심 공고 저장함", "저장한 공공임대·공공분양 공고를 한곳에서 확인하세요.", body, [("저장함", "/saved/")],
         robots="noindex,follow", updated=G.UPDATED)

# ───────────── 7) 공공주택 뉴스 (NAVER API HUB) ─────────────
NAVER = "https://naverapihub.apigw.ntruss.com/search/v1/"
NEWS_Q = ["행복주택", "매입임대", "전세임대", "공공임대주택", "공공분양 뉴홈", "신혼희망타운", "LH 임대 공고", "청년 주거 지원"]
HOUSE_RE = re.compile(r"임대|주택|분양|청약|주거|LH|SH|GH|입주")
def _strip(s): return _html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()
def _outlet(url):
    host = urllib.parse.urlparse(url or "").netloc.lower()
    return re.sub(r"^(www|m|news|biz)\.", "", host).split(":")[0]

NEWS_TOPIC = [("happy", "행복주택", ["행복주택"]), ("buy", "매입임대", ["매입임대", "매입"]), ("jeonse", "전세임대", ["전세임대", "든든전세", "전세"]),
              ("sale", "공공분양", ["공공분양", "뉴홈", "사전청약", "신혼희망", "분양"]), ("youth", "청년·신혼 주거", ["청년", "신혼", "신생아"]),
              ("etc", "공공임대 일반", [])]

def news_topic(x):
    t = x.get("title", "") + " " + x.get("desc", "")
    for slug, _, words in NEWS_TOPIC:
        if words and any(w in t for w in words): return slug
    return "etc"

def news_page(offline=False, all_n=None, supply=None):
    db = _load("news.json", {})
    cid, sec = os.environ.get("NAVER_CLIENT_ID"), os.environ.get("NAVER_CLIENT_SECRET")
    if cid and sec and not offline:
        for q in NEWS_Q:
            t = _get(NAVER + "news?" + urllib.parse.urlencode({"query": q, "display": 30, "sort": "date"}),
                     {"X-NCP-APIGW-API-KEY-ID": cid.strip(), "X-NCP-APIGW-API-KEY": sec.strip()})
            try: items = json.loads(t).get("items") or []
            except Exception: items = []
            for it in items:
                url = it.get("originallink") or it.get("link")
                title = _strip(it.get("title"))
                if not url or not HOUSE_RE.search(title): continue
                old = db.get(url, {})
                if old and old.get("desc"): continue
                try: p = dt.datetime.strptime(it.get("pubDate", ""), "%a, %d %b %Y %H:%M:%S %z").astimezone(G.KST).strftime("%Y-%m-%d %H:%M")
                except Exception: p = old.get("date", "")
                db[url] = {"url": url, "title": title, "desc": _strip(it.get("description"))[:180], "src": _outlet(url), "date": p, "q": q}
            time.sleep(0.15)
        keep = sorted(db.values(), key=lambda x: x["date"], reverse=True)[:300]
        db = {x["url"]: x for x in keep}
        _save("news.json", db)
    news = sorted(db.values(), key=lambda x: x["date"], reverse=True)
    for x in news: x["tp"] = news_topic(x)
    op = [n for n in (all_n or []) if G.is_open(n)]
    tabs = '<div class="chips ntabs"><button type="button" class="on" data-v="">전체</button>' + "".join(
        f'<button type="button" data-v="{s}">{esc(nm)}</button>' for s, nm, _ in NEWS_TOPIC if any(x["tp"] == s for x in news)) + "</div>"
    def rel(slug):
        if slug in G.TYPE_NAME:
            c = sum(1 for n in op if n["type"] == slug)
            return f'<a class="nrel" href="{u("/type/" + slug + "/")}">진행 중인 {esc(G.TYPE_NAME[slug])} 공고 {c}건 →</a>' if c else ""
        if slug == "youth":
            c = sum(1 for n in op if "youth" in n["targets"])
            return f'<a class="nrel" href="{u("/target/youth/")}">청년이 신청할 수 있는 공고 {c}건 →</a>' if c else ""
        return f'<a class="nrel" href="{u("/list/")}">진행 중인 공고 {len(op)}건 →</a>'
    lis = "".join(
        f'<li class="nitem" data-tp="{x["tp"]}"><a class="nt" href="{esc(x["url"])}" target="_blank" rel="noopener nofollow">{esc(x["title"])}</a>'
        + (f'<p class="nd">{esc(x["desc"])}</p>' if x.get("desc") else "")
        + f'<div class="nf"><span class="meta">{esc(x["src"])} · {esc(x["date"][:10])}</span>'
        f'<a class="nmore" href="{esc(x["url"])}" target="_blank" rel="noopener nofollow">원문 보기 →</a>{rel(x["tp"])}</div></li>' for x in news[:120])
    lst = f'{tabs}<ul class="news2">{lis}</ul>' if lis else '<p class="empty">뉴스를 모으는 중입니다. 다음 업데이트 때 표시됩니다.</p>'
    body = (f'<h1>공공임대·공공분양 뉴스</h1><p class="lead">행복주택·매입임대·전세임대·공공분양 관련 최신 기사를 주제별로 모았습니다. 기사 요약을 보고, 더 읽을 때는 언론사 원문으로 이동하세요.</p>'
            f'<p class="more"><a href="{u("/news/policy/")}">정부 정책 소식(정책브리핑) →</a> · <a href="{u("/report/")}">주간 리포트 →</a></p>'
            f'{lst}<p class="note">출처: 네이버 뉴스 검색 API. 요약은 검색 결과로 제공되는 기사 발췌이며, 기사 저작권은 각 언론사에 있습니다.</p>')
    page(G.ROOT, "/news/", "공공임대·공공분양 뉴스", "행복주택·매입임대·전세임대·공공분양·신혼희망타운 관련 최신 뉴스를 주제별 요약으로 모았습니다.", body,
         [("뉴스", "/news/")], og_type="website", updated=G.UPDATED)
    return "/news/", news[:3]

# ───────────── 8) llms.txt (AI 검색용 요약) ─────────────
def llms(all_n, supply):
    op = sorted([n for n in all_n if G.is_open(n)], key=G.sort_key)
    lines = [f"# {NAME}", "", f"> {SLOGAN}. 청년·신혼부부를 위한 LH 공공임대·공공분양 공고 모아보기. LH 공공데이터로 하루 두 번 자동 갱신.", "",
             f"데이터 기준: {G.UPDATED} · 진행 중 공고 {len(op)}건", "", "## 주요 페이지",
             f"- [전체 공고]({full('/list/')})", f"- [마감 임박]({full('/deadline/')})", f"- [청약 캘린더]({full('/calendar/')})",
             f"- [나에게 맞는 공공주택 찾기]({full('/check/')})", f"- [유형별 가이드]({full('/guide/')})", "", "## 진행 중 공고 (마감 순)"]
    for n in op[:100]:
        tot = G.supply_total(supply.get(n["id"]))
        lines.append(f"- [{n['name']}]({full('/notice/' + n['id'] + '/')}): {G.REGION_NAME[n['region']]} · {G.TYPE_NAME[n['type']]} · 마감 {n.get('close') or '-'}"
                     + (f" · 공급 {tot}" if tot else ""))
    G.write("llms.txt", "\n".join(lines) + "\n")
