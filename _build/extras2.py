# -*- coding: utf-8 -*-
"""집있다 2차 기능: 한글 키워드 페이지, 월별 공고, 용어사전, 절차 가이드, 소득기준 계산기,
공공주택 지도, 정책브리핑 소식, 주간 리포트"""
import os, re, json, time, html as _html, datetime as dt, urllib.parse
import xml.etree.ElementTree as ET
import generate as G
import extras as X
from tpl import page, esc, u, full
from config import NAME, KAKAO_JS
from content2 import GLOSSARY, HOWTO, MEDIAN, CHECKED2

# ───────────── 공통 ─────────────
TYPE_KO = {"happy": "행복주택", "integrated": "통합공공임대", "national": "국민임대", "permanent": "영구임대", "longjeonse": "장기전세",
           "buy": "매입임대", "jeonse": "전세임대", "publicrent": "공공임대", "sale": "공공분양", "newhope": "신혼희망타운"}
REGION_KO = {"seoul": "서울", "gyeonggi": "경기", "incheon": "인천", "busan": "부산", "daegu": "대구", "jeonnam-gwangju": "전남광주",
             "daejeon": "대전", "ulsan": "울산", "sejong": "세종", "gangwon": "강원", "chungbuk": "충북", "chungnam": "충남",
             "jeonbuk": "전북", "gyeongbuk": "경북", "gyeongnam": "경남", "jeju": "제주"}
TARGET_KO = {"youth": "청년-임대주택", "newlywed": "신혼부부-임대주택", "senior": "고령자-임대주택", "family": "다자녀-임대주택"}

def stats_line(items, supply):
    op, _ = G.split_open(items)
    first = next((n for n in op if G.dday(n) is not None), None)
    parts = [f"진행 중 {len(op)}건"]
    if first: parts.append(f"가장 빠른 마감 {G.kdate(G.close_d(first))}")
    return op, " · ".join(parts)

def kw_page(path, title, desc, intro, items, nationwide, supply, crumbs, chips):
    op, line = stats_line(items, supply)
    _, cl = G.split_open(items)
    nw_op, _ = G.split_open(nationwide)
    chip_html = "".join(f'<a class="tag" href="{u(h)}">{esc(n)}</a>' for n, h in chips)
    tq = title.split(" (")[0]
    qas = [(f"{tq}는 어디서 신청하나요?", "공고마다 LH청약플러스에서 인터넷·모바일로 신청합니다. 각 공고 페이지의 'LH 공고 원문 보기' 버튼으로 이동하세요."),
           (f"{tq}는 지금 몇 건 진행 중인가요?", f"{G.UPDATED} 기준 {len(op)}건이 접수 중이거나 공고 중입니다. 하루 두 번 자동으로 갱신됩니다.")]
    body = (f'<h1>{esc(title.split(" (")[0])}</h1><p class="lead">{esc(intro)}</p><p class="kstat">{esc(line)} · 데이터 기준 {G.UPDATED}</p>'
            f'<section class="sec"><h2>진행 중인 공고 <small>{len(op)}건</small></h2>{G.card_list(op, supply)}</section>'
            + (f'<section class="sec"><h2>전국 대상 공고 <small>이 지역에서도 신청 가능</small></h2>{G.card_list(nw_op[:10], supply)}</section>' if nw_op else "")
            + (f'<section class="sec"><h2>최근 마감된 공고</h2>{G.card_list(cl[:20], supply)}</section>' if cl else "")
            + (f'<section class="sec"><h2>함께 찾는 공고</h2><p class="tags">{chip_html}</p></section>' if chips else "")
            + G.faq_html(qas))
    page(G.ROOT, path, title, desc, body, crumbs, [G.itemlist_ld(title, op or cl[:20]), G.faq_ld(qas)], og_type="website", updated=G.UPDATED)
    return path

# ───────────── 1) 한글 키워드 페이지 ─────────────
def keyword_pages(all_n, supply):
    paths = []
    nw = [n for n in all_n if n["region"] == "nationwide"]
    have = {}
    for n in all_n:
        if n["region"] in REGION_KO and n["type"] in TYPE_KO:
            have.setdefault((n["type"], n["region"]), []).append(n)
    # 유형 × 지역
    for (t, r), items in sorted(have.items()):
        tk, rk = TYPE_KO[t], REGION_KO[r]
        rn = G.REGION_NAME[r]
        chips = [(f"{G.REGION_NAME[r2]} {tk}", f"/{tk}/{REGION_KO[r2]}/") for (t2, r2) in have if t2 == t and r2 != r][:12]
        chips += [(f"{rn} {TYPE_KO[t2]}", f"/{TYPE_KO[t2]}/{rk}/") for (t2, r2) in have if r2 == r and t2 != t][:10]
        nwt = [n for n in nw if n["type"] == t]
        op_, line_ = stats_line(items, supply)
        paths.append(kw_page(f"/{tk}/{rk}/", f"{rn} {tk} 공고 (진행 중 공고·마감일)", f"{rn} {tk} 모집 공고 모음. {line_}. 단지별 임대료와 신청 자격을 한눈에 확인하세요.",
                             f"{rn} 지역에서 나온 LH {tk} 공고를 마감이 가까운 순서로 모았습니다. {G.TYPE_DESC[t]}", items, nwt, supply,
                             [(f"{tk}", f"/type/{t}/"), (f"{rn} {tk}", f"/{tk}/{rk}/")], chips))
    # 대상 × 지역
    tg_have = {}
    for n in all_n:
        if n["region"] in REGION_KO:
            for g in n["targets"]:
                tg_have.setdefault((g, n["region"]), []).append(n)
    for (g, r), items in sorted(tg_have.items()):
        gk, rk, rn, gn = TARGET_KO[g], REGION_KO[r], G.REGION_NAME[r], G.TARGET_NAME[g]
        chips = [(f"{G.REGION_NAME[r2]} {gn} 임대주택", f"/{gk}/{REGION_KO[r2]}/") for (g2, r2) in tg_have if g2 == g and r2 != r][:12]
        nwg = [n for n in nw if g in n["targets"]]
        op_, line_ = stats_line(items, supply)
        paths.append(kw_page(f"/{gk}/{rk}/", f"{rn} {gn} 임대주택 공고 (행복주택·매입임대)", f"{rn}에서 {gn}이 신청할 수 있는 공공임대·공공분양 공고. {line_}. 마감일과 자격을 한눈에 확인하세요.",
                             f"{rn}에서 {gn}이 신청할 수 있는 LH 공공임대·공공분양 공고입니다. 세부 자격은 공고 원문에서 확인하세요.", items, nwg, supply,
                             [(f"{gn}", f"/target/{g}/"), (f"{rn} {gn}", f"/{gk}/{rk}/")], chips))
    return paths

# ───────────── 2) 월별 공고 ─────────────
def month_pages(all_n, supply):
    by = {}
    for n in all_n:
        for d in (G.post_d(n), G.close_d(n)):
            if d: by.setdefault((d.year, d.month), {})[n["id"]] = n
    paths, links = [], []
    for (y, m), mp in sorted(by.items(), reverse=True):
        items = list(mp.values())
        path = f"/공공임대-공고/{y}년-{m}월/"
        posted = [n for n in items if G.post_d(n) and (G.post_d(n).year, G.post_d(n).month) == (y, m)]
        closing = [n for n in items if G.close_d(n) and (G.close_d(n).year, G.close_d(n).month) == (y, m)]
        cnt = {}
        for n in posted: cnt[n["type"]] = cnt.get(n["type"], 0) + 1
        summary = ", ".join(f"{G.TYPE_NAME[t]} {c}건" for t, c in sorted(cnt.items(), key=lambda kv: -kv[1])[:5])
        body = (f'<h1>{y}년 {m}월 공공임대·공공분양 공고</h1><p class="lead">{y}년 {m}월에 게시되었거나 접수가 마감되는 LH 공공임대·공공분양 공고를 정리했습니다.'
                + (f' 이달 게시 공고는 {summary}입니다.' if summary else "") + '</p>'
                f'<section class="sec"><h2>{m}월에 게시된 공고 <small>{len(posted)}건</small></h2>{G.card_list(sorted(posted, key=G.sort_key), supply, "이 달에 게시된 공고가 없습니다.")}</section>'
                f'<section class="sec"><h2>{m}월에 마감되는 공고 <small>{len(closing)}건</small></h2>{G.card_list(sorted(closing, key=lambda n: G.close_d(n)), supply, "이 달에 마감되는 공고가 없습니다.")}</section>'
                f'<p class="more"><a href="{u("/calendar/")}">청약 캘린더로 보기 →</a></p>')
        page(G.ROOT, path, f"{y}년 {m}월 공공임대·공공분양 공고", f"{y}년 {m}월 LH 행복주택·매입임대·전세임대·공공분양 공고 일정 모음. 이달 게시 {len(posted)}건, 마감 {len(closing)}건.",
             body, [("월별 공고", "/공공임대-공고/"), (f"{y}년 {m}월", path)], [G.itemlist_ld(f"{y}년 {m}월 공고", posted or closing)], og_type="website", updated=G.UPDATED)
        paths.append(path); links.append((f"{y}년 {m}월", path, f"게시 {len(posted)}건 · 마감 {len(closing)}건"))
    G.hub_page("/공공임대-공고/", "월별 공공임대·공공분양 공고", "월별 LH 공공임대·공공분양 공고 일정 모음.",
               "달별로 게시·마감된 공고를 모았습니다. 이번 달과 다음 달 일정은 청약 캘린더에서도 볼 수 있습니다.", links, [("월별 공고", "/공공임대-공고/")])
    return paths + ["/공공임대-공고/"]

# ───────────── 3) 용어사전 ─────────────
def glossary_pages(all_n, supply):
    paths, lis = [], ""
    names = {s: t for s, t, _, _, _ in GLOSSARY}
    for i, (slug, term, short, detail, types) in enumerate(GLOSSARY):
        rel_terms = [GLOSSARY[(i + k) % len(GLOSSARY)] for k in (1, 2, 3)]
        tlinks = "".join(f'<a class="tag" href="{u("/guide/" + t + "/")}">{esc(G.TYPE_NAME[t])} 가이드</a>' for t in types)
        ops = [n for n in sorted(all_n, key=G.sort_key) if G.is_open(n) and n["type"] in types][:5]
        body = (f'<article class="guide"><p class="cat">공공주택 용어사전</p><h1>{esc(term)}</h1><p class="lead"><b>{esc(short)}</b></p>'
                f'<p>{esc(detail)}</p><p class="tags">{tlinks}</p>'
                + (f'<section class="sec"><h2>관련 진행 중 공고</h2>{G.card_list(ops, supply)}</section>' if ops else "")
                + '<section class="sec"><h2>다른 용어</h2><p class="tags">' + "".join(f'<a class="tag" href="{u("/glossary/" + s + "/")}">{esc(t)}</a>' for s, t, _, _, _ in rel_terms)
                + f'</p><p class="more"><a href="{u("/glossary/")}">용어사전 전체 →</a></p></section>'
                f'<p class="note">최종 확인 {CHECKED2}. 세부 기준은 공고마다 다르니 신청 공고문을 확인하세요.</p></article>')
        ld = {"@context": "https://schema.org", "@type": "DefinedTerm", "name": term, "description": short,
              "inDefinedTermSet": {"@type": "DefinedTermSet", "name": f"{NAME} 공공주택 용어사전", "url": full("/glossary/")}, "url": full(f"/glossary/{slug}/")}
        page(G.ROOT, f"/glossary/{slug}/", f"{term} 뜻 — 공공주택 용어사전", f"{term}: {short} {detail[:60]}", body,
             [("용어사전", "/glossary/"), (term, f"/glossary/{slug}/")], [ld], updated=G.UPDATED)
        paths.append(f"/glossary/{slug}/")
        lis += f'<li><a href="{u("/glossary/" + slug + "/")}"><b>{esc(term)}</b><span>{esc(short)}</span></a></li>'
    body = (f'<h1>공공주택 용어사전</h1><p class="lead">공공임대·공공분양 공고문에 자주 나오는 말을 쉽게 풀었습니다. ({len(GLOSSARY)}개)</p>'
            f'<ul class="grid gls">{lis}</ul>')
    page(G.ROOT, "/glossary/", "공공주택 용어사전 — 공고문 용어 쉽게 풀기", "무주택세대구성원, 기준 중위소득, 예비입주자, 전환보증금 등 공공임대·공공분양 공고문 용어를 쉽게 정리했습니다.",
         body, [("용어사전", "/glossary/")], [{"@context": "https://schema.org", "@type": "DefinedTermSet", "name": f"{NAME} 공공주택 용어사전", "url": full("/glossary/")}],
         og_type="website", updated=G.UPDATED)
    return paths + ["/glossary/"]

# ───────────── 4) 절차 가이드 ─────────────
def howto_pages():
    paths = []
    names = {s: t for s, t, _, _, _ in GLOSSARY}
    for slug, title, summary, secs, terms in HOWTO:
        sec = "".join(f'<section class="sec"><h2>{esc(h)}</h2>' + "".join(f"<p>{esc(p)}</p>" for p in ps) + "</section>" for h, ps in secs)
        tl = "".join(f'<a class="tag" href="{u("/glossary/" + t + "/")}">{esc(names[t])}</a>' for t in terms if t in names)
        others = "".join(f'<li><a href="{u("/guide/" + s + "/")}">{esc(t)}</a></li>' for s, t, _, _, _ in HOWTO if s != slug)
        body = (f'<article class="guide"><h1>{esc(title)}</h1><p class="lead">{esc(summary)}</p><p class="note">최종 확인 {CHECKED2}</p>{sec}'
                f'<section class="sec"><h2>관련 용어</h2><p class="tags">{tl}</p></section>'
                f'<section class="sec"><h2>다른 가이드</h2><ul class="list">{others}</ul></section></article>')
        art = {"@context": "https://schema.org", "@type": "Article", "headline": title, "description": summary, "dateModified": CHECKED2,
               "inLanguage": "ko-KR", "author": {"@type": "Organization", "name": NAME}, "publisher": {"@type": "Organization", "name": NAME},
               "mainEntityOfPage": full(f"/guide/{slug}/")}
        page(G.ROOT, f"/guide/{slug}/", title, summary, body, [("가이드", "/guide/"), (title.split(" (")[0], f"/guide/{slug}/")], [art], updated=G.UPDATED)
        paths.append(f"/guide/{slug}/")
    return paths

def howto_links():
    return [(t, f"/guide/{s}/", "절차 가이드") for s, t, _, _, _ in HOWTO]

# ───────────── 5) 소득기준 계산기 ─────────────
def calc_page():
    path = "/소득기준-계산기/"
    data = json.dumps({str(k): v for k, v in MEDIAN.items()})
    years = sorted(MEDIAN)
    cur = G.TODAY.year if G.TODAY.year in MEDIAN else years[-1]
    rows = ""
    for y in years:
        rows += "<tr><th>" + str(y) + "년</th>" + "".join(f"<td>{v:,}</td>" for v in MEDIAN[y]) + ("<td>-</td>" * (7 - len(MEDIAN[y]))) + "</tr>"
    opts = "".join(f'<option value="{y}"{" selected" if y == cur else ""}>{y}년 기준</option>' for y in years)
    body = f"""<h1>공공임대 소득기준 계산기 (기준 중위소득 %)</h1>
<p class="lead">가구원 수와 세전 월소득 합계를 넣으면 기준 중위소득의 몇 %인지 계산하고, 통합공공임대·주거급여 등 소득 기준에 해당하는지 알려드립니다. 입력값은 저장하거나 전송하지 않습니다.</p>
<form id="ic" class="ck">
<label class="rg">기준 연도 <select name="y">{opts}</select></label>
<label class="rg">가구원 수 <select name="n">{''.join(f'<option value="{i}">{i}인</option>' for i in range(1, 8))}</select></label>
<label class="rg">세전 월소득 합계 <input name="m" type="number" min="0" step="1" placeholder="예: 300" inputmode="numeric"> 만원</label>
<button type="submit" class="btn">계산하기</button>
</form>
<div id="icr" class="ckr"></div>
<section class="sec"><h2>기준 중위소득 표 (원/월)</h2><div class="tbl"><table><thead><tr><th>연도</th><th>1인</th><th>2인</th><th>3인</th><th>4인</th><th>5인</th><th>6인</th><th>7인</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="note">출처: 보건복지부 기준 중위소득 고시(2026년), 2026.7.28 중앙생활보장위원회 의결(2027년, 1월 1일부터 적용). 최종 확인 {CHECKED2}.</p></section>
<section class="sec"><h2>계산할 때 알아둘 점</h2><ul class="list">
<li>통합공공임대는 기준 중위소득 150% 이하(우선공급 100% 이하)이며, 1인 가구는 20%p, 2인 가구는 10%p를 더해 적용하는 기준이 안내되고 있습니다.</li>
<li>행복주택·국민임대·매입임대 등은 '도시근로자 월평균소득'을 쓰므로 이 계산 결과와 다를 수 있습니다. 공고문의 금액표를 확인하세요.</li>
<li>실제 심사는 사회보장정보시스템으로 조회한 세대원 전원의 소득으로 합니다. 이 계산기는 대략적인 확인용입니다.</li>
</ul><p class="more"><a href="{u('/guide/income-check/')}">내 소득 기준 확인하는 법 →</a> · <a href="{u('/glossary/gijun-jungwi-sodeuk/')}">기준 중위소득 뜻 →</a></p></section>
<script>window.MEDIAN={data};</script>"""
    qas = [("통합공공임대 소득 기준은 얼마인가요?", "기준 중위소득 150% 이하(우선공급 100% 이하)입니다. 가구원 수별 금액은 이 페이지 표와 계산기로 확인할 수 있습니다."),
           ("2027년 기준 중위소득은 얼마인가요?", f"4인 가구 월 {MEDIAN[2027][3]:,}원, 1인 가구 월 {MEDIAN[2027][0]:,}원입니다. 2027년 1월 1일부터 적용됩니다.")]
    page(G.ROOT, path, "공공임대 소득기준 계산기 · 중위소득 몇 % 계산", "가구원 수와 월소득을 넣으면 기준 중위소득 몇 %인지 바로 계산. 통합공공임대 150%·100%, 주거급여 48% 기준 해당 여부와 2026·2027년 기준 중위소득 표.",
         body + G.faq_html(qas), [("소득기준 계산기", path)], [G.faq_ld(qas)], og_type="website", updated=G.UPDATED)
    return path

# ───────────── 6) 공공주택 지도 ─────────────
def map_data(all_n, supply, geo, rows):
    pts = []
    for n in all_n:
        sp = supply.get(n["id"]) or {}
        seen = set()
        for L in sp.get("lists", []):
            for r in L["rows"]:
                for k in X.ADDR_KEYS:
                    a = str(r.get(k) or "").strip()
                    c = geo.get(a)
                    if a and c and a not in seen:
                        seen.add(a); pts.append({"id": n["id"], "y": c[0], "x": c[1], "a": a, "k": "h"})
                nm = str(r.get("SBD_LGO_NM") or "").strip()
                key = f"K:{n.get('region_nm', '')} {nm}"
                c = geo.get(key)
                if nm and c and key not in seen:
                    seen.add(key); pts.append({"id": n["id"], "y": c[0], "x": c[1], "a": nm, "k": "d"})
    G.write("data/map.json", json.dumps({"items": rows, "pts": pts}, ensure_ascii=False, separators=(",", ":")))
    by = {}
    for p in pts: by.setdefault(p["id"], []).append(p)
    return by

def map_page():
    body = f"""<h1>공공주택 지도</h1>
<p class="lead">행복주택·국민임대 단지와 매입임대 주택 위치를 지도에서 찾아보세요. 마커를 누르면 공고로 이동할 수 있습니다.</p>
<div class="chips" id="mty"><button type="button" class="on" data-v="">전체 유형</button>{''.join(f'<button type="button" data-v="{s}">{esc(n)}</button>' for s, n in G.TYPE_NAME.items() if s != 'etc')}</div>
<label class="mopen"><input type="checkbox" id="mop" checked> 진행 중 공고만</label>
<div class="mapwrap"><div id="map"></div><aside class="mside"><p class="mcnt"><b id="mcnt">0</b>곳 <small>지도 화면 안</small></p><ul id="mlist"></ul></aside></div>
<p class="note">위치는 LH가 공개한 주소·단지명을 기준으로 자동 변환한 것이라 실제와 다를 수 있습니다. 정확한 위치는 공고 원문을 확인하세요.</p>"""
    head = f'<script src="https://dapi.kakao.com/v2/maps/sdk.js?appkey={KAKAO_JS}&autoload=false&libraries=clusterer"></script><script src="{u("/assets/map.js")}" defer></script>'
    page(G.ROOT, "/map/", "공공주택 지도 — 행복주택·매입임대 위치", "행복주택·국민임대 단지와 청년·신혼 매입임대 주택 위치를 카카오 지도에서 한눈에 확인하세요.",
         body, [("공공주택 지도", "/map/")], og_type="website", updated=G.UPDATED, head=head)
    return "/map/"

def geocode_danji(all_n, supply, limit=200):
    """행복주택·국민임대 등 단지명을 '지역 + 단지명'으로 좌표 변환"""
    key = os.environ.get("KAKAO_REST_KEY")
    geo = X._load("geo.json", {})
    if not key: return geo
    calls = 0
    for n in sorted(all_n, key=G.sort_key):
        if n["type"] in ("buy", "jeonse"): continue
        for L in (supply.get(n["id"]) or {}).get("lists", []):
            for r in L["rows"]:
                nm = str(r.get("SBD_LGO_NM") or "").strip()
                k = f"K:{n.get('region_nm', '')} {nm}"
                if not nm or k in geo or calls >= limit or X.FAILS.get("dapi.kakao.com", 0) >= 5 or time.time() > X.DEADLINE: continue
                t = X._get("https://dapi.kakao.com/v2/local/search/keyword.json?" + urllib.parse.urlencode({"query": k[2:], "size": 1}),
                           {"Authorization": "KakaoAK " + key})
                hit = None
                try:
                    docs = json.loads(t).get("documents") or []
                    if docs: hit = [round(float(docs[0]["y"]), 6), round(float(docs[0]["x"]), 6)]
                except Exception: pass
                geo[k] = hit; calls += 1; time.sleep(0.03)
    if calls: X._save("geo.json", geo)
    print("단지 좌표 변환:", calls, "건")
    return geo

# ───────────── 7) 정책브리핑 공공주택 소식 ─────────────
POLICY = "https://apis.data.go.kr/1371000/policyNewsService2/policyNewsList2"
POL_RE = re.compile(r"공공임대|공공주택|임대주택|행복주택|매입임대|전세임대|신혼희망|뉴홈|공공분양|주거급여|주거복지|청년주택|청년 주거|청년주거|든든전세|LH|주거지원|무주택")
def _plain(htm, n=160):
    t = re.sub(r"<[^>]+>", " ", htm or ""); t = _html.unescape(re.sub(r"\s+", " ", t)).strip()
    return t[:n] + ("…" if len(t) > n else "")
def _clean(htm):
    htm = re.sub(r"(?is)<(script|style|iframe)[^>]*>.*?</\1>", "", htm or "")
    htm = re.sub(r"(?is)<img[^>]*>", "", htm)
    htm = re.sub(r"(?is)<(?!/?(p|br|b|strong|ul|ol|li|table|tr|td|th|thead|tbody|h3|h4)\b)[^>]+>", "", htm)
    htm = re.sub(r'(?i)\s(style|class|id|width|height|align)="[^"]*"', "", htm)
    return re.sub(r"(<br\s*/?>\s*){2,}", "<br>", htm).strip()

def fetch_policy(offline=False):
    db = X._load("policy.json", {})
    key = os.environ.get("APPLYHOME_KEY")
    if key and not offline:
        for back in (0, 3, 6):
            e = G.TODAY - dt.timedelta(days=back); s = e - dt.timedelta(days=2)
            t = X._get(POLICY + "?" + urllib.parse.urlencode({"serviceKey": key, "startDate": s.strftime("%Y%m%d"), "endDate": e.strftime("%Y%m%d")}))
            try: root = ET.fromstring(t)
            except Exception: continue
            for it in root.iter("NewsItem"):
                g = lambda k: (it.findtext(k) or "").strip()
                nid, title = g("NewsItemId"), g("Title")
                if not nid or nid in db or not POL_RE.search(title + " " + g("SubTitle1")): continue
                m = re.match(r"(\d{2})/(\d{2})/(\d{4})", g("ApproveDate"))
                date = f"{m.group(3)}-{m.group(1)}-{m.group(2)}" if m else G.TODAY.isoformat()
                db[nid] = dict(id=nid, title=title, sub=g("SubTitle1"), body=g("DataContents"), min=g("MinisterCode"), date=date,
                               url=g("OriginalUrl"), kogl=g("KoglType"))
            time.sleep(0.2)
        db = dict(sorted(db.items(), key=lambda kv: kv[1]["date"], reverse=True)[:300])
        X._save("policy.json", db)
    return sorted(db.values(), key=lambda x: (x["date"], x["id"]), reverse=True)

def policy_pages(items):
    sub = "/news/policy/"
    paths = []
    lis = "".join(f'<li><a href="{u(sub + p["id"] + "/")}">{esc(p["title"])}</a><span class="meta">{p["date"]} · {esc(p["min"])}</span></li>' for p in items[:120])
    body = (f'<h1>공공주택 정책 소식</h1><p class="lead">공공임대·공공분양·청년 주거 지원 관련 정부 정책 소식을 대한민국 정책브리핑에서 매일 모아 정리합니다.</p>'
            + (f'<ul class="news">{lis}</ul>' if lis else '<p class="empty">정책 소식을 모으는 중입니다. 다음 업데이트 때 표시됩니다.</p>')
            + '<p class="note">출처: 대한민국 정책브리핑(www.korea.kr) · 공공누리 제1유형(출처표시) 자료는 본문을 함께 게재합니다.</p>')
    page(G.ROOT, sub, "공공주택 정책 소식", "공공임대·공공분양·청년 주거 지원 관련 정부 정책 소식 모음. 출처 정책브리핑.", body,
         [("뉴스", "/news/"), ("정책 소식", sub)], og_type="website", updated=G.UPDATED)
    paths.append(sub)
    for p in items[:150]:
        path = f"{sub}{p['id']}/"
        full_ok = p.get("kogl") in ("1", "제1유형")
        content = _clean(p["body"]) if full_ok else f'<p>{esc(_plain(p["body"], 400))}</p>'
        body = (f'<article class="guide"><p class="cat">정책 소식 · {esc(p["min"])}</p><h1>{esc(p["title"])}</h1><p class="note">{p["date"]} · 출처 정책브리핑</p>'
                + (f'<p class="lead">{esc(_plain(p["sub"], 300))}</p>' if p["sub"] else "")
                + f'<div class="polbody">{content}</div>'
                f'<p class="note">이 글은 대한민국 정책브리핑(www.korea.kr) 자료{"를 공공누리 제1유형(출처표시)에 따라 게재했습니다" if full_ok else "의 요약입니다"}. '
                f'<a href="{esc(p["url"])}" target="_blank" rel="noopener">원문 보기 →</a></p>'
                f'<p class="more"><a href="{u(sub)}">← 정책 소식 목록</a> · <a href="{u("/list/")}">진행 중인 공고 보기 →</a></p></article>')
        ld = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": p["title"][:110], "datePublished": p["date"], "inLanguage": "ko-KR",
              "isBasedOn": p["url"], "publisher": {"@type": "Organization", "name": NAME}}
        G.LASTMOD[path] = p["date"]
        page(G.ROOT, path, p["title"], _plain(p["sub"] or p["body"], 150), body, [("뉴스", "/news/"), ("정책 소식", sub), (p["title"][:20], path)], [ld], updated=G.UPDATED)
        paths.append(path)
    return paths

# ───────────── 8) 주간 리포트 ─────────────
def weekly_reports(all_n, supply, policy):
    weeks = {}
    for n in all_n:
        fs = G.pdate(n.get("first_seen")) or G.post_d(n)
        d = G.post_d(n) or fs
        if d: weeks.setdefault(d.isocalendar()[:2], []).append(n)
    cur = G.TODAY.isocalendar()[:2]
    weeks.setdefault(cur, [])
    paths, links = [], []
    for (y, w), posted in sorted(weeks.items(), reverse=True):
        mon = dt.date.fromisocalendar(y, w, 1); sun = mon + dt.timedelta(days=6)
        nxt_e = sun + dt.timedelta(days=7)
        closing = sorted([n for n in all_n if G.close_d(n) and sun < G.close_d(n) <= nxt_e], key=lambda n: G.close_d(n))
        cnt_t, cnt_r = {}, {}
        for n in posted:
            cnt_t[n["type"]] = cnt_t.get(n["type"], 0) + 1; cnt_r[n["region"]] = cnt_r.get(n["region"], 0) + 1
        tline = ", ".join(f"{G.TYPE_NAME[t]} {c}건" for t, c in sorted(cnt_t.items(), key=lambda kv: -kv[1]))
        rline = ", ".join(f"{G.REGION_NAME[r]} {c}건" for r, c in sorted(cnt_r.items(), key=lambda kv: -kv[1])[:6])
        pol = [p for p in policy if mon.isoformat() <= p["date"] <= sun.isoformat()][:8]
        path = f"/report/{y}-w{w:02d}/"
        label = f"{y}년 {mon.month}월 {mon.day}일~{sun.month}월 {sun.day}일"
        body = (f'<h1>공공임대 주간 리포트 ({label})</h1>'
                f'<p class="lead">이번 주 새로 게시된 LH 공공임대·공공분양 공고는 <b>{len(posted)}건</b>입니다.' + (f' 유형별로는 {tline}, 지역별로는 {rline}입니다.' if posted else "") + '</p>'
                f'<section class="sec"><h2>이번 주 새 공고 <small>{len(posted)}건</small></h2>{G.card_list(sorted(posted, key=G.sort_key), supply, "이번 주 새로 게시된 공고가 없습니다.")}</section>'
                f'<section class="sec"><h2>다음 주 마감 공고 <small>{len(closing)}건</small></h2>{G.card_list(closing, supply, "다음 주에 마감되는 공고가 없습니다.")}</section>'
                + (('<section class="sec"><h2>이번 주 정책 소식</h2><ul class="news">' + "".join(f'<li><a href="{u("/news/policy/" + p["id"] + "/")}">{esc(p["title"])}</a><span class="meta">{p["date"]}</span></li>' for p in pol) + '</ul></section>') if pol else "")
                + f'<p class="more"><a href="{u("/report/")}">주간 리포트 전체 →</a></p>')
        ld = {"@context": "https://schema.org", "@type": "Article", "headline": f"공공임대 주간 리포트 ({label})", "datePublished": mon.isoformat(),
              "dateModified": min(sun, G.TODAY).isoformat(), "inLanguage": "ko-KR", "author": {"@type": "Organization", "name": NAME},
              "publisher": {"@type": "Organization", "name": NAME}, "mainEntityOfPage": full(path)}
        if sun < G.TODAY: G.LASTMOD[path] = sun.isoformat()
        page(G.ROOT, path, f"공공임대 주간 리포트 {y}년 {w}주차", f"{label} 새로 나온 LH 공공임대·공공분양 공고 {len(posted)}건과 다음 주 마감 공고 {len(closing)}건 정리.",
             body, [("주간 리포트", "/report/"), (f"{y}년 {w}주차", path)], [ld], updated=G.UPDATED)
        paths.append(path); links.append((label, path, f"새 공고 {len(posted)}건"))
    G.hub_page("/report/", "공공임대 주간 리포트", "매주 새로 나온 LH 공공임대·공공분양 공고와 다음 주 마감 공고를 정리한 주간 리포트.",
               "매주 월요일~일요일 기준으로 새 공고와 다음 주 마감 공고를 정리합니다.", links, [("주간 리포트", "/report/")])
    return paths + ["/report/"]
