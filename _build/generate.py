# -*- coding: utf-8 -*-
"""
집있다 공고 페이지 자동 생성기
- 실행: python _build/generate.py                               (환경변수 APPLYHOME_KEY 필요, LH API 호출)
        python _build/generate.py --sample _build/sample.json --out <폴더>   (샘플 미리보기, API 호출 없음)
- 생성: /, /notice/<공고ID>/, /list/, /deadline/, /type/…, /region/…, /target/…, /guide/…, /calendar/, /check/,
        /saved/, /news/, /about/, /privacy/, sitemap.xml, robots.txt, 404.html, llms.txt, data/list.json
- 저장: data/notices.json (공고 누적 — 마감된 공고 페이지도 계속 유지), data/supply.json (공급정보 캐시)
"""
import os, sys, json, re, time, datetime as dt, urllib.request, urllib.parse, urllib.error
sys.path.insert(0, os.path.dirname(__file__))
from tpl import page, esc, u, full
from config import SITE, BASE, INDEX, NAME, SLOGAN, CONTACT
import config as C

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if "--out" in sys.argv:   # 미리보기용 출력 폴더 (저장소를 더럽히지 않음)
    ROOT = os.path.abspath(sys.argv[sys.argv.index("--out") + 1])
KST = dt.timezone(dt.timedelta(hours=9))
NOW = dt.datetime.now(KST)
TODAY = NOW.date()
UPDATED = NOW.strftime("%Y-%m-%d %H:%M")

NOTICE_URL = "https://apis.data.go.kr/B552555/lhLeaseNoticeInfo1/lhLeaseNoticeInfo1"
SUPPLY_URL = "https://apis.data.go.kr/B552555/lhLeaseNoticeSplInfo1/getLeaseNoticeSplInfo1"
UPP_CODES = ["05", "06", "13", "39"]          # 분양주택·임대주택·주거복지·신혼희망타운 (토지 01, 상가 22 제외)
LOOKBACK_DAYS = int(os.environ.get("LOOKBACK_DAYS", "180"))
SUPPLY_LIMIT = int(os.environ.get("SUPPLY_LIMIT", "400"))   # 한 번 실행에 공급정보 호출 최대 횟수

DATA = os.path.join(ROOT, "data")
NOTICES_PATH = os.path.join(DATA, "notices.json")
SUPPLY_PATH = os.path.join(DATA, "supply.json")

def jload(p, default):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return default

def jsave(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=0, sort_keys=True)

# ───────────────────────── 분류 기준 ─────────────────────────
REGIONS = [  # (slug, 표시명, 찾을 단어들)
    ("seoul", "서울", ["서울"]), ("gyeonggi", "경기", ["경기"]), ("incheon", "인천", ["인천"]),
    ("busan", "부산", ["부산"]), ("daegu", "대구", ["대구"]), ("jeonnam-gwangju", "전남·광주", ["전남광주", "광주", "전라남도", "전남"]),
    ("daejeon", "대전", ["대전"]), ("ulsan", "울산", ["울산"]), ("sejong", "세종", ["세종"]),
    ("gangwon", "강원", ["강원"]), ("chungbuk", "충북", ["충청북도", "충북"]), ("chungnam", "충남", ["충청남도", "충남"]),
    ("jeonbuk", "전북", ["전북", "전라북도"]), ("gyeongbuk", "경북", ["경상북도", "경북"]), ("gyeongnam", "경남", ["경상남도", "경남"]),
    ("jeju", "제주", ["제주"]), ("nationwide", "전국", ["전국"]),
]
REGION_NAME = {s: n for s, n, _ in REGIONS}

TYPES = [  # (slug, 표시명, 찾을 단어들, 한 줄 설명) — 위에서부터 먼저 맞는 것
    ("newhope", "신혼희망타운", ["신혼희망"], "신혼부부·예비신혼부부·한부모가족을 위한 공공분양(일부 임대)입니다. 시세보다 낮은 분양가와 전용 모기지가 특징입니다."),
    ("happy", "행복주택", ["행복주택"], "청년·신혼부부·고령자 등을 위한 임대주택입니다. 주변 시세의 60~80% 수준 임대료로, 역세권·직주근접 입지가 많습니다."),
    ("integrated", "통합공공임대", ["통합공공"], "영구·국민·행복주택을 하나로 합친 새 유형입니다. 소득 구간에 따라 임대료가 달라집니다."),
    ("national", "국민임대", ["국민임대"], "무주택 저소득 가구를 위한 장기 임대주택으로, 최장 30년까지 거주할 수 있습니다."),
    ("permanent", "영구임대", ["영구임대"], "생계·의료급여 수급자 등 주거 취약계층을 위한 임대주택으로, 시세의 30% 안팎 임대료입니다."),
    ("longjeonse", "장기전세", ["장기전세"], "보증금만 내고 월세 없이 최장 20년 거주하는 전세형 공공임대입니다."),
    ("buy", "매입임대", ["매입임대", "매입", "기숙사형", "집주인", "다가구"], "LH가 기존 주택을 사들여 청년·신혼부부·다자녀 가구 등에 시세보다 싸게 빌려주는 주택입니다."),
    ("jeonse", "전세임대", ["전세임대"], "입주자가 고른 집을 LH가 집주인과 전세계약한 뒤 다시 빌려주는 방식입니다."),
    ("publicrent", "공공임대(분양전환)", ["10년", "5년", "분납", "50년", "공공임대", "분양전환"], "일정 기간 임대로 살다가 분양으로 전환할 수 있는 공공임대(5·10년, 분납)와 50년 공공임대입니다."),
    ("sale", "공공분양", ["분양주택", "공공분양", "뉴홈", "분양"], "LH가 공급하는 공공분양 주택(뉴홈 포함)입니다. 청년·신혼부부·생애최초 특별공급 비중이 큽니다."),
    ("etc", "기타 공공주택", [], "그 밖의 공공주택 공고입니다."),
]
TYPE_NAME = {s: n for s, n, _, _ in TYPES}
TYPE_DESC = {s: d for s, _, _, d in TYPES}

TARGETS = [  # (slug, 표시명, 찾을 단어들, 유형 slug 중 자동 포함)
    ("youth", "청년", ["청년", "대학생", "사회초년", "취업준비", "기숙사"], ["happy"]),
    ("newlywed", "신혼부부", ["신혼", "신생아", "예비신혼", "한부모"], ["happy", "newhope"]),
    ("senior", "고령자", ["고령자", "주거약자", "어르신"], []),
    ("family", "다자녀", ["다자녀"], []),
]
TARGET_NAME = {s: n for s, n, _, _ in TARGETS}

def region_of(name):
    for slug, _, words in REGIONS:
        if any(w in (name or "") for w in words):
            return slug
    return "nationwide"

def type_of(n):
    text = " ".join([n.get("type_nm", ""), n.get("upp_nm", ""), n.get("name", "")])
    if n.get("upp_cd") == "39": return "newhope"
    for slug, _, words, _ in TYPES:
        if words and any(w in text for w in words):
            return slug
    if n.get("upp_cd") == "05": return "sale"
    return "etc"

def targets_of(n):
    text = " ".join([n.get("type_nm", ""), n.get("name", "")])
    out = []
    for slug, _, words, auto in TARGETS:
        if any(w in text for w in words) or n["type"] in auto:
            out.append(slug)
    return out

# ───────────────────────── 날짜 ─────────────────────────
def pdate(s):
    s = re.sub(r"[^0-9]", "", str(s or ""))
    if len(s) >= 8:
        try: return dt.date(int(s[:4]), int(s[4:6]), int(s[6:8]))
        except ValueError: return None
    return None

def kdate(d):
    if not d: return "-"
    return f"{d.year}.{d.month:02d}.{d.day:02d}({'월화수목금토일'[d.weekday()]})"

def iso(d): return d.isoformat() if d else ""

# ───────────────────────── 데이터 수집 ─────────────────────────
AUTH_FAIL = []   # 인증 오류(401/403)가 나면 더 호출하지 않고 바로 멈춤

def call(url, params):
    if AUTH_FAIL: return None
    key = (os.environ.get("APPLYHOME_KEY") or "").strip()
    if not key:
        print("APPLYHOME_KEY 가 비어 있습니다. 저장소 Settings > Secrets and variables > Actions 에 넣어 주세요."); sys.exit(1)
    q = urllib.parse.urlencode({"serviceKey": key, **params})
    last = ""
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url + "?" + q, timeout=25) as r:
                raw = r.read().decode("utf-8", "replace")
            try:
                data = json.loads(raw)
            except ValueError:
                last = raw[:300]; print("응답이 JSON 아님:", last); time.sleep(2 + attempt * 3); continue
            merged = {}
            for el in (data if isinstance(data, list) else [data]):
                if isinstance(el, dict): merged.update(el)
            return merged
        except urllib.error.HTTPError as e:
            body = ""
            try: body = e.read().decode("utf-8", "replace")
            except Exception: pass
            body = re.sub(r"\s+", " ", body).replace(key, "***")[:400]
            print(f"HTTP {e.code} 응답:", body or "(내용 없음)")
            if e.code in (401, 403):
                AUTH_FAIL.append(e.code)
                print("인증 오류입니다. 1) APPLYHOME_KEY 값이 공공데이터포털 '일반 인증키(Decoding)'와 같은지 "
                      "2) 이 API(LH 분양임대공고문 조회) 활용신청이 '승인' 상태인지 확인하세요. 더 호출하지 않고 멈춥니다.")
                return None
            last = str(e); time.sleep(2 + attempt * 3)
        except Exception as e:
            last = str(e); print("재시도", attempt + 1, e); time.sleep(2 + attempt * 3)
    print("호출 실패:", url, last)
    return None

def fetch_notices():
    rows = []
    end = TODAY
    start_all = TODAY - dt.timedelta(days=LOOKBACK_DAYS)
    chunks, s = [], start_all          # 게시일 기간을 60일씩 나눠서 조회
    while s <= end:
        e = min(s + dt.timedelta(days=59), end)
        chunks.append((s, e)); s = e + dt.timedelta(days=1)
    for upp in UPP_CODES:
        for s, e in chunks:
            pg = 1
            while pg <= 30:
                r = call(NOTICE_URL, {"PG_SZ": 100, "PAGE": pg, "UPP_AIS_TP_CD": upp,
                                      "PAN_ST_DT": s.strftime("%Y%m%d"), "PAN_ED_DT": e.strftime("%Y%m%d")})
                lst = (r or {}).get("dsList") or []
                rows += lst
                total = int((lst[0].get("ALL_CNT") if lst else 0) or 0)
                if len(lst) < 100 or pg * 100 >= total: break
                pg += 1; time.sleep(0.05)
            time.sleep(0.05)
    print("공고 수집:", len(rows), "건")
    return rows

def fetch_supply(n):
    p = {"SPL_INF_TP_CD": n["spl"], "CCR_CNNT_SYS_DS_CD": n["ccr"], "PAN_ID": n["id"], "UPP_AIS_TP_CD": n["upp_cd"]}
    if n.get("ais_cd"): p["AIS_TP_CD"] = n["ais_cd"]
    r = call(SUPPLY_URL, p)
    if r is None: return None
    return parse_supply(r)

def parse_supply(r):
    lists = []
    for k in sorted(r.keys()):
        m = re.fullmatch(r"dsList(\d*)", k)
        if not m or not isinstance(r[k], list): continue
        cols = {}
        nm = r.get(k + "Nm")
        if isinstance(nm, list) and nm: cols = nm[0]
        rows = [x for x in r[k] if isinstance(x, dict)]
        if rows: lists.append({"cols": cols, "rows": rows})
    return {"lists": lists}

def norm(raw, first_seen):
    g = lambda k: str(raw.get(k) or "").strip()
    return {"id": g("PAN_ID"), "name": re.sub(r"\s+", " ", g("PAN_NM")), "upp_nm": g("UPP_AIS_TP_NM"), "type_nm": g("AIS_TP_CD_NM"),
            "region_nm": g("CNP_CD_NM"), "post": iso(pdate(g("PAN_NT_ST_DT")) or pdate(g("PAN_DT"))), "close": iso(pdate(g("CLSG_DT"))),
            "status": g("PAN_SS"), "url": g("DTL_URL"), "url_m": g("DTL_URL_MOB"), "spl": g("SPL_INF_TP_CD"),
            "ccr": g("CCR_CNNT_SYS_DS_CD"), "upp_cd": g("UPP_AIS_TP_CD"), "ais_cd": g("AIS_TP_CD"),
            "agency": g("AGENCY") or "LH", "aply": g("APLY_PRD"), "ann": iso(pdate(g("ANN_DT"))), "first_seen": first_seen, "last_seen": TODAY.isoformat()}

# ───────────────────────── 계산 ─────────────────────────
def close_d(n): return pdate(n.get("close"))
def post_d(n): return pdate(n.get("post"))

def is_open(n):
    c = close_d(n)
    if c and c < TODAY: return False
    if "마감" in (n.get("status") or ""): return False
    if not c and n.get("agency", "LH") != "LH":        # 마감일 모르는 SH·GH 공고: 게시 45일 지나면 마감으로 봄
        p = post_d(n) or pdate(n.get("first_seen"))
        return bool(p and (TODAY - p).days <= 45)
    return True

AGENCY = {"LH": ("LH 한국토지주택공사", "LH청약플러스(apply.lh.or.kr)", "LH"),
          "SH": ("SH 서울주택도시공사", "SH 인터넷청약시스템(i-sh.co.kr)", "SH"),
          "GH": ("GH 경기주택도시공사", "GH 청약센터(apply.gh.or.kr)", "GH")}
def agency(n): return AGENCY.get(n.get("agency", "LH"), AGENCY["LH"])

def dday(n):
    c = close_d(n)
    if not c or not is_open(n): return None
    return (c - TODAY).days

def dday_txt(n):
    d = dday(n)
    if d is None: return "마감" if not is_open(n) else ""
    return "오늘 마감" if d == 0 else f"D-{d}"

def status_txt(n):
    if not is_open(n): return "접수마감"
    return n.get("status") or "공고중"

def num(v):
    s = str(v or "").replace(",", "").strip()
    return int(float(s)) if re.fullmatch(r"\d+(\.\d+)?", s) else None

SUM_KEYS = [("NOW_HSH_CNT", "세대"), ("HSH_CNT", "세대"), ("GNR_SPL_RMNO", "호"), ("LTR_SPL_RMNO", "호"), ("QUP_CNT", "명")]

def supply_total(sp):
    if not sp: return None
    for key, unit in SUM_KEYS:
        tot, seen = 0, False
        for L in sp.get("lists", []):
            for r in L["rows"]:
                v = num(r.get(key))
                if v is not None: tot += v; seen = True
        if seen and tot > 0:
            return f"{tot:,}{unit}"
    return None

def sort_key(n):
    d = dday(n)
    return (0 if d is not None else 1, d if d is not None else 0, -(post_d(n) or dt.date(2000, 1, 1)).toordinal())

# ───────────────────────── HTML 조각 ─────────────────────────
def badge(n):
    d = dday(n)
    if d is None: cls = "b-off"
    elif d <= 3: cls = "b-hot"
    elif d <= 7: cls = "b-warn"
    else: cls = "b-on"
    return f'<span class="dd {cls}">{esc(dday_txt(n) or status_txt(n))}</span>'

def card(n, sp=None):
    tot = supply_total(sp) if sp else None
    meta = " · ".join(x for x in [REGION_NAME[n["region"]], TYPE_NAME[n["type"]], ("마감 " + kdate(close_d(n))) if close_d(n) else "", tot] if x)
    return (f'<li class="card{" closed" if not is_open(n) else ""}" data-r="{n["region"]}" data-t="{n["type"]}" data-g="{" ".join(n["targets"])}" data-o="{1 if is_open(n) else 0}"><a href="{u("/notice/" + n["id"] + "/")}">{badge(n)}'
            f'<b>{esc(n["name"])}</b><span class="meta">{esc(meta)}</span></a></li>')

def card_list(items, supply, empty="현재 진행 중인 공고가 없습니다.", cols=""):
    import ui
    return ui.card_list(sys.modules[__name__], items, supply, empty, cols)

def split_open(items):
    op = sorted([n for n in items if is_open(n)], key=sort_key)
    cl = sorted([n for n in items if not is_open(n)], key=lambda n: -(close_d(n) or post_d(n) or dt.date(2000, 1, 1)).toordinal())
    return op, cl

MONEY = ("보증금", "임대료", "금액", "가격", "분양가", "계약금", "잔금", "중도금")

def cell(label, v):
    s = "" if v is None else str(v).strip()
    if any(m in (label or "") for m in MONEY):
        x = num(s)
        if x is not None and x >= 1000: return f"{x:,}"
    return s

def supply_html(sp):
    if not sp or not sp.get("lists"):
        return '<p class="note">공급 상세(주택형·세대수·임대료)는 아직 공개되지 않았거나 공고문에서만 확인할 수 있습니다. 아래 원문 링크를 확인하세요.</p>'
    out = []
    for L in sp["lists"]:
        rows = L["rows"]
        cols = list(L["cols"].keys()) or [k for k in rows[0].keys()]
        ORDER = ("단지", "지자체", "주택정보", "주소", "주택형", "주택유형", "전용", "공급면적", "세대수", "금회", "공급호수", "모집", "보증금", "임대료", "월")
        rank = lambda c: next((i for i, w in enumerate(ORDER) if w in L["cols"].get(c, c)), 99)
        cols = sorted(cols, key=rank)
        cols = [c for c in cols if any(str(r.get(c) or "").strip() for r in rows)]
        head = "".join(f"<th>{esc(L['cols'].get(c, c))}</th>" for c in cols)
        body = ""
        for r in rows[:300]:
            body += "<tr>" + "".join(f"<td>{esc(cell(L['cols'].get(c, c), r.get(c)))}</td>" for c in cols) + "</tr>"
        more = f'<p class="note">전체 {len(rows):,}건 중 300건만 표시합니다. 나머지는 공고 원문에서 확인하세요.</p>' if len(rows) > 300 else ""
        out.append(f'<div class="tbl"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>{more}')
    return "".join(out) + '<p class="note">“공고문 참조”로 표시된 값은 LH가 데이터로 제공하지 않은 항목입니다. 금액 단위는 원입니다.</p>'

def itemlist_ld(name, items):
    return {"@context": "https://schema.org", "@type": "ItemList", "name": name, "numberOfItems": len(items),
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": full("/notice/" + n["id"] + "/"), "name": n["name"]}
                                for i, n in enumerate(items[:50])]}

def faq_ld(qas):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qas]}

def faq_html(qas):
    return '<section class="sec"><h2>자주 묻는 질문</h2><div class="faq">' + "".join(
        f"<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>" for q, a in qas) + "</div></section>"

# ───────────────────────── 페이지 ─────────────────────────
def notice_page(n, sp, all_n, supply, pts=None):
    import ui
    c, p = close_d(n), post_d(n)
    tname, rname = TYPE_NAME[n["type"]], REGION_NAME[n["region"]]
    tot = supply_total(sp)
    nm_ = n["name"]                               # 제목 고정: D-day·건수는 제목에 넣지 않음
    title = f'{nm_} 일정·임대료·자격' if re.search(r"모집\s*(공고)?(\(.*\))?$", nm_) else f'{nm_} 모집 일정·임대료·자격'
    if DUP_NAMES.get(nm_, 0) > 1 and p:          # 같은 이름으로 다시 나온 공고는 게시일로 구분
        same_day = DUP_NAMES.get((nm_, n.get("post")), 0) > 1
        title = f'{nm_} ({p.year % 100}.{p.month:02d}.{p.day:02d} 게시{" #" + n["id"][-4:] if same_day else ""}) 일정·임대료·자격'
    ag_name, ag_site, ag = agency(n)
    desc = (f'{ag} {rname} {tname}' + (f' · 접수 마감 {c.month}.{c.day}({"월화수목금토일"[c.weekday()]})' if c else '') +
            (f' · 공급 {tot}' if tot else '') + f'. 주택형별 보증금·월세, 신청 자격, 신청 방법과 {ag} 공고 원문을 확인하세요.')
    dep = ui.money_range(sp, ("보증금",)); rent = ui.money_range(sp, ("월임대료", "임대료(월", "월세"))
    sale = ui.money_range(sp, ("분양가", "공급금액", "공급가"))
    d = dday(n)
    boxes = [("접수 마감", kdate(c) if c else "공고문 참조", dday_txt(n) if d is not None else status_txt(n)), ("공급 규모", tot or "공고문 참조", tname)]
    if dep or rent:
        boxes.append(("임대보증금", dep or "공고문 참조", "주택형별 범위"))
        boxes.append(("월 임대료", rent or "공고문 참조", "주택형별 범위"))
    elif sale:
        boxes.append(("분양가", sale, "주택형별 범위"))
    if n.get("aply"): boxes.insert(1, ("신청 기간", n["aply"].replace("-", ".").replace("2026.", "").replace("2027.", ""), "인터넷·모바일 접수"))
    if n.get("ann"): boxes.append(("발표일", kdate(pdate(n["ann"])), "당첨·서류심사 발표"))
    boxes.append(("지역", n.get("region_nm") or rname, f"공급기관 {ag}"))
    box_html = '<div class="kbox">' + "".join(f'<div><span>{esc(a)}</span><b>{esc(b)}</b><small>{esc(cc)}</small></div>' for a, b, cc in boxes) + "</div>"
    prog = ""
    if p and c and c >= p:
        span = max((c - p).days, 1); done = min(max((TODAY - p).days, 0), span)
        prog = (f'<div class="tline"><div class="tbar"><i style="width:{done * 100 // span}%"></i></div>'
                f'<div class="tlab"><span>게시 {p.month}.{p.day}</span><span>{"오늘" if is_open(n) else "마감됨"}</span><span>마감 {c.month}.{c.day}</span></div></div>')
    tg = "".join(f'<a class="tag" href="{u("/target/" + t + "/")}">{esc(TARGET_NAME[t])}</a>' for t in n["targets"])
    link = n.get("url") or "https://apply.lh.or.kr/"
    qas = [
        (f'{n["name"]} 신청은 어디서 하나요?', f"{ag_site}에서 인터넷·모바일로 신청합니다. 고령자 등 정보취약계층은 공고문에 안내된 현장 접수가 가능한 경우가 있습니다."),
        (f'{n["name"]} 접수 마감일은 언제인가요?', (f"{ag} 데이터 기준 접수 마감일은 {kdate(c)}입니다." if c else "접수 일정은 공고 원문에서 확인하세요.") + " 일정은 정정공고로 바뀔 수 있으니 신청 전 원문을 꼭 확인하세요."),
        ("소득·자산 등 자격 조건은 어디서 확인하나요?", f"{tname}의 소득·자산·무주택 기준과 우선순위는 공고마다 다르며 공고문(PDF)에 자세히 나와 있습니다. {NAME}의 유형 안내와 함께 {ag} 공고 원문을 확인하세요."),
    ]
    same_r = sorted([x for x in all_n if x["region"] == n["region"] and x["id"] != n["id"] and is_open(x)], key=sort_key)[:6]
    same_t = sorted([x for x in all_n if x["type"] == n["type"] and x["id"] != n["id"] and is_open(x)], key=sort_key)[:6]
    mp = ""
    if pts:
        mp = f'<section class="sec"><h2>위치 <small>{len(pts)}곳</small></h2>{ui.map_box(pts=[{"y": q["y"], "x": q["x"], "a": q["a"], "t": n["type"]} for q in pts[:200]], height=340)}</section>'
    body = f"""
<article class="notice" style="--tc:{ui.tcolor(n['type'])}">
<div class="nhead"><span class="ti big">{ui.ticon(n['type'])}</span>{badge(n)}<span class="chip">{esc(tname)}</span><span class="chip">{esc(rname)}</span>{tg}</div>
<h1>{esc(n["name"])}</h1>
<p class="lead">{esc(ag)}가 공급하는 {esc(rname)} 지역 {esc(tname)} 공고입니다. {("접수 마감은 <b>" + esc(kdate(c)) + "</b>" + ((" (" + esc(dday_txt(n)) + ")") if d is not None else "") + "이며, ") if c else ""}신청은 {esc(ag_site)}에서 합니다.</p>
{box_html}{prog}
<p class="go"><a class="btn" href="{esc(link)}" target="_blank" rel="noopener">{esc(ag)} 공고 원문 보기 · 신청하기</a> <button type="button" class="btn ghost save" data-save="{esc(n["id"])}">☆ 관심 공고 저장</button></p>
<section class="sec"><h2>공급 정보</h2>{supply_html(sp)}</section>
{mp}
<section class="sec"><h2>{esc(tname)}란?</h2><p>{esc(TYPE_DESC[n["type"]])}</p><p><a href="{u("/guide/" + n["type"] + "/")}">{esc(tname)} 자격·소득·신청 방법 가이드 →</a><br><a href="{u("/type/" + n["type"] + "/")}">{esc(tname)} 공고 모두 보기 →</a></p></section>
{faq_html(qas)}
{('<section class="sec"><h2>' + esc(rname) + ' 다른 공고</h2>' + card_list(same_r, supply) + '</section>') if same_r else ''}
{('<section class="sec"><h2>다른 ' + esc(tname) + ' 공고</h2>' + card_list(same_t, supply) + '</section>') if same_t else ''}
<p class="note">이 페이지는 {esc(ag)} 공개 자료를 자동으로 정리한 것입니다. 실제 신청 자격과 일정은 반드시 공고 원문을 기준으로 확인하세요. 데이터 기준 {UPDATED}.</p>
</article>"""
    page(ROOT, f'/notice/{n["id"]}/', title, desc, body,
         [(tname, f'/type/{n["type"]}/'), (n["name"], f'/notice/{n["id"]}/')], [faq_ld(qas)], updated=UPDATED,
         head=ui.map_head() if pts else "")

def list_page(path, title, desc, intro, items, supply, crumbs, extra=""):
    op, cl = split_open(items)
    body = (f'<h1>{esc(title)}</h1><p class="lead">{esc(intro)}</p>{extra}'
            f'<section class="sec"><h2>진행 중인 공고 <small>{len(op)}건</small></h2>{card_list(op, supply)}</section>')
    if cl:
        body += f'<section class="sec"><h2>최근 마감된 공고</h2>{card_list(cl[:30], supply)}</section>'
    page(ROOT, path, title, desc, body, crumbs, [itemlist_ld(title, op or cl[:30])], og_type="website", updated=UPDATED)

def hub_page(path, title, desc, intro, links, crumbs):
    body = (f'<h1>{esc(title)}</h1><p class="lead">{esc(intro)}</p><ul class="grid">' +
            "".join(f'<li><a href="{u(h)}"><b>{esc(n)}</b><span>{esc(s)}</span></a></li>' for n, h, s in links) + "</ul>")
    page(ROOT, path, title, desc, body, crumbs, og_type="website", updated=UPDATED)

def home_page(all_n, supply, type_counts, region_counts, top_news=()):
    import ui
    op = sorted([n for n in all_n if is_open(n)], key=sort_key)
    soon = [n for n in op if dday(n) is not None and dday(n) <= 7][:6]
    new = sorted([n for n in all_n if is_open(n)], key=lambda n: -(post_d(n) or dt.date(2000, 1, 1)).toordinal())[:6]
    tg = "".join(f'<a class="qchip" href="{u("/target/" + s + "/")}">{esc(nm)} <b>{sum(1 for n in op if s in n["targets"])}</b></a>' for s, nm, _, _ in TARGETS if any(s in n["targets"] for n in op))
    rq = "".join(f'<a class="qchip" href="{u("/region/" + s + "/")}">{esc(REGION_NAME[s])} <b>{c}</b></a>' for s, c in region_counts[:4] if c)
    title = f"{NAME} | 행복주택·매입임대·공공임대 공고 모아보기"
    desc = "LH 행복주택·국민임대·청년 매입임대·전세임대·공공분양·신혼희망타운 공고를 매일 모았습니다. 지역별·대상별 공고와 마감일, 임대료, 신청 자격을 한눈에 확인하세요."
    body = f"""
<section class="hero2">
<div class="hl">
<p class="eyebrow">{esc(SLOGAN)}</p>
<h1>청년·신혼부부를 위한<br>공공임대·공공분양 공고, 한곳에</h1>
<form class="hsearch" action="{u('/list/')}" method="get"><input name="q" type="search" placeholder="단지명·지역으로 공고 찾기 (예: 행복주택, 수원, 매입임대)" aria-label="공고 검색"><button type="submit">검색</button></form>
<p class="qchips">{tg}{rq}</p>
</div>
{ui.stats(sys.modules[__name__], all_n, supply)}
</section>
<section class="sec"><div class="sh"><h2>마감 임박 <small>7일 이내</small></h2><a href="{u('/deadline/')}">전체 보기 →</a></div>{ui.card_list(sys.modules[__name__], soon, supply, "7일 안에 마감되는 공고가 없습니다.", "g3")}</section>
<section class="sec two">
<div><div class="sh"><h2>📅 이번 달 청약 캘린더</h2><a href="{u('/calendar/')}">자세히 →</a></div>{ui.mini_calendar(sys.modules[__name__], all_n)}</div>
<div><div class="sh"><h2>🗺️ 공공주택 지도</h2><a href="{u('/map/')}">크게 보기 →</a></div>{ui.map_box(src="/data/map.json", height=380, link=False)}</div>
</section>
<section class="sec"><div class="sh"><h2>새로 올라온 공고</h2><a href="{u('/list/')}">전체 공고 →</a></div>{ui.card_list(sys.modules[__name__], new, supply, cols="g3")}</section>
{('<section class="sec"><div class="sh"><h2>📰 오늘의 공공주택 뉴스</h2><a href="' + u('/news/') + '">뉴스 더 보기 →</a></div><ul class="hnews">' + "".join(f'<li><a href="{esc(x["url"])}" target="_blank" rel="noopener nofollow"><b>{esc(x["title"])}</b><span>{esc(x.get("desc", "")[:90])}</span><small>{esc(x["src"])} · {esc(x["date"][:10])}</small></a></li>' for x in top_news) + '</ul></section>') if top_news else ''}
<section class="sec"><h2>유형별 공고</h2>{ui.type_tiles(sys.modules[__name__], type_counts)}</section>
<section class="sec"><h2>지역별 공고</h2>{ui.region_tiles(sys.modules[__name__], region_counts)}</section>
<section class="sec tools"><h2>도움이 되는 도구</h2><ul class="grid">
<li><a href="{u('/check/')}"><b>🔍 나에게 맞는 공공주택 찾기</b><span>4가지만 고르면 유형과 공고 추천</span></a></li>
<li><a href="{u('/소득기준-계산기/')}"><b>🧮 소득기준 계산기</b><span>중위소득 몇 %인지 바로 계산</span></a></li>
<li><a href="{u('/guide/')}"><b>📘 유형별·절차 가이드</b><span>자격·서류·신청 순서 정리</span></a></li>
<li><a href="{u('/report/')}"><b>📰 주간 리포트</b><span>이번 주 새 공고·다음 주 마감</span></a></li>
<li><a href="{u('/glossary/')}"><b>📖 공공주택 용어사전</b><span>공고문 용어 쉽게 풀기</span></a></li>
<li><a href="{u('/saved/')}"><b>★ 관심 공고 저장함</b><span>로그인 없이 저장</span></a></li>
</ul></section>
"""
    org = {"@context": "https://schema.org", "@type": "Organization", "name": NAME, "url": full("/"),
           "description": "청년·신혼부부를 위한 공공임대·공공분양 공고 모아보기 서비스", "sameAs": [C.KAKAO_CH]}
    web = {"@context": "https://schema.org", "@type": "WebSite", "name": NAME, "alternateName": ["jibitda", "집있다 공공임대"], "url": full("/"), "inLanguage": "ko-KR"}
    page(ROOT, "/", title, desc, body, [], [org, web], og_type="website", updated=UPDATED, home=True, head=ui.map_head())

def static_pages():
    about = f"""<h1>{NAME} 서비스 소개</h1>
<p class="lead">{SLOGAN}. {NAME}은 청년·신혼부부·사회초년생이 공공임대와 공공분양 공고를 놓치지 않도록 돕는 정보 서비스입니다.</p>
<section class="sec"><h2>무엇을 하나요?</h2><ul class="list">
<li>LH 한국토지주택공사가 공공데이터포털로 공개하는 분양·임대 공고와 공급정보를 하루 두 번 자동으로 모읍니다.</li>
<li>공고를 지역·유형(행복주택, 매입임대, 전세임대, 공공분양 등)·대상(청년, 신혼부부 등)별로 정리하고, 마감 임박 공고를 따로 보여줍니다.</li>
<li>신청은 대신하지 않습니다. 모든 공고에는 LH 공고 원문 링크가 있으며, 신청은 각 기관 청약 사이트에서만 가능합니다.</li>
</ul></section>
<section class="sec"><h2>데이터 출처</h2><p>한국토지주택공사 분양임대공고문 조회 서비스, 분양임대공고별 공급정보 조회 서비스 (공공데이터포털), 서울주거포털(서울시) SH 임대·분양 공고 목록. GH 등 다른 기관 공고는 순차적으로 추가할 예정입니다.</p></section>
<section class="sec"><h2>운영자</h2><p>제이에이치기획 · 대표 하진훈 · 사업자등록번호 504-28-48757</p></section>"""
    page(ROOT, "/about/", f"{NAME} 서비스 소개", f"{NAME}은 LH 공공임대·공공분양 공고를 지역·유형·대상별로 모아 보여주는 정보 서비스입니다.", about,
         [("서비스 소개", "/about/")], updated=UPDATED)
    contact = f"개인정보 관련 문의: {esc(CONTACT)}" if CONTACT else "개인정보 관련 문의처는 곧 안내합니다. 운영자 정보는 서비스 소개를 참고하세요."
    privacy = f"""<h1>개인정보처리방침</h1>
<p class="lead">{NAME}(운영: 제이에이치기획)은 현재 회원가입·문의 등으로 개인정보를 수집하지 않습니다.</p>
<section class="sec"><h2>1. 수집하는 개인정보</h2><p>현재 수집하는 개인정보가 없습니다. 추후 카카오 간편가입·알림 서비스를 시작할 때 수집 항목, 이용 목적, 보유 기간을 이 페이지에 먼저 고지하고 동의를 받습니다.</p></section>
<section class="sec"><h2>2. 브라우저 저장</h2><p>관심 공고 저장 기능은 이용자 기기의 브라우저(localStorage)에만 공고 번호를 저장하며, 서버로 전송하지 않습니다.</p></section>
<section class="sec"><h2>3. 접속 기록</h2><p>사이트는 GitHub Pages에서 제공되며, 서비스 제공 과정에서 호스팅 업체가 접속 기록(IP 주소 등)을 처리할 수 있습니다.</p></section>
<section class="sec"><h2>4. 문의</h2><p>{contact}</p></section>
<p class="note">시행일: 2026년 12월</p>"""
    page(ROOT, "/privacy/", "개인정보처리방침", f"{NAME} 개인정보처리방침", privacy, [("개인정보처리방침", "/privacy/")], updated=UPDATED)

def write(path, text):
    p = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f: f.write(text)

LASTMOD = {}    # 주소별 실제 수정일 (없으면 오늘)
DUP_NAMES = {}  # 같은 공고명 개수

def finish(paths):
    urls = "".join(f"<url><loc>{full(p)}</loc><lastmod>{LASTMOD.get(p, TODAY.isoformat())}</lastmod></url>\n" for p in sorted(set(paths)))
    write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n')
    write("robots.txt", "User-agent: *\nAllow: /\n\nSitemap: " + full("/sitemap.xml") + "\n")
    write("404.html", f'<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex"><title>페이지를 찾을 수 없습니다 | {NAME}</title><link rel="stylesheet" href="{u("/assets/site.css")}"></head><body><main class="wrap pw"><h1>페이지를 찾을 수 없습니다</h1><p class="lead">주소가 바뀌었거나 없는 페이지입니다.</p><p class="go"><a class="btn" href="{u("/")}">{NAME} 홈으로</a> <a class="btn ghost" href="{u("/list/")}">전체 공고</a></p></main></body></html>')

# ───────────────────────── 실행 ─────────────────────────
def main():
    sample = None
    if "--sample" in sys.argv:
        sample = json.load(open(sys.argv[sys.argv.index("--sample") + 1], encoding="utf-8"))
    store = jload(NOTICES_PATH, {})
    supply = jload(SUPPLY_PATH, {})

    raw = sample["notices"] if sample else fetch_notices()
    if not sample:
        import sources
        try: raw += sources.fetch_sh(sys.modules[__name__])
        except Exception as e: print("SH 수집 오류:", e)
        try: raw += sources.fetch_gh(sys.modules[__name__])
        except Exception as e: print("GH 수집 오류:", e)
    if not sample and not raw and not store:
        print("공고를 하나도 받지 못했습니다. 인증키(APPLYHOME_KEY)와 LH API 활용신청을 확인하세요."); sys.exit(1)
    for r in raw:
        pid = str(r.get("PAN_ID") or "").strip()
        if not pid or str(r.get("UPP_AIS_TP_CD") or "") in ("01", "22"): continue
        if re.search(r"어린이집|상가|점포", str(r.get("AIS_TP_CD_NM") or "") + str(r.get("PAN_NM") or "")): store.pop(pid, None); continue
        old = store.get(pid, {})
        store[pid] = norm(r, old.get("first_seen") or TODAY.isoformat())

    # 공급정보: 처음 보는 공고 + 진행 중인데 3일 넘게 지난 캐시만 다시 조회
    calls, fails, t0 = 0, 0, time.time()
    for pid, n in sorted(store.items(), key=lambda kv: kv[1].get("post", ""), reverse=True):
        if sample:
            if pid in sample.get("supply", {}): supply[pid] = {**parse_supply(sample["supply"][pid]), "fetched": TODAY.isoformat()}
            continue
        c = supply.get(pid)
        fd = pdate((c or {}).get("fetched"))
        stale = (not c) or (not fd) or (is_open(n) and (TODAY - fd).days >= 3)
        if not stale or calls >= SUPPLY_LIMIT or not n.get("spl") or fails >= 10 or time.time() - t0 > 480: continue
        sp = fetch_supply(n); calls += 1; time.sleep(0.05)
        if sp is not None: supply[pid] = {**sp, "fetched": TODAY.isoformat()}; fails = 0
        else: fails += 1
    print("공급정보 조회:", calls, "건")

    if not sample:
        jsave(NOTICES_PATH, store); jsave(SUPPLY_PATH, supply)

    all_n = [n for n in store.values() if not re.search(r"어린이집|상가|점포", n.get("type_nm", "") + n.get("name", ""))]
    for n in all_n:
        n["region"] = region_of(n.get("region_nm"))
        n["type"] = type_of(n)
        n["targets"] = targets_of(n)

    import extras as X, extras2 as X2
    geo = X.geocode(supply) if not sample else X._load("geo.json", {})
    if not sample: geo = X2.geocode_danji(all_n, supply)
    rows = X.export_list(all_n, supply)
    pts_by = X2.map_data(all_n, supply, geo, rows)

    for n in all_n:
        DUP_NAMES[n["name"]] = DUP_NAMES.get(n["name"], 0) + 1
        DUP_NAMES[(n["name"], n.get("post"))] = DUP_NAMES.get((n["name"], n.get("post")), 0) + 1
    paths = ["/", "/about/", "/privacy/"]
    for n in all_n:
        if not is_open(n):
            LASTMOD[f'/notice/{n["id"]}/'] = (close_d(n) or post_d(n) or TODAY).isoformat()
        notice_page(n, supply.get(n["id"]), all_n, supply, pts_by.get(n["id"])); paths.append(f'/notice/{n["id"]}/')

    filt = ('<div class="filters" id="flt"><input id="fq" class="fq" type="search" placeholder="공고명·단지명·지역으로 검색" aria-label="공고 검색">'
            '<div class="chips" data-k="r"><button type="button" class="on" data-v="">전체 지역</button>' +
            "".join(f'<button type="button" data-v="{s}">{esc(nm)}</button>' for s, nm, _ in REGIONS if any(n["region"] == s for n in all_n)) + '</div>'
            '<div class="chips" data-k="t"><button type="button" class="on" data-v="">전체 유형</button>' +
            "".join(f'<button type="button" data-v="{s}">{esc(nm)}</button>' for s, nm, _, _ in TYPES if any(n["type"] == s for n in all_n)) + '</div>'
            '<div class="chips" data-k="g"><button type="button" class="on" data-v="">전체 대상</button>' +
            "".join(f'<button type="button" data-v="{s}">{esc(nm)}</button>' for s, nm, _, _ in TARGETS) + '</div>'
            '<p class="fcnt"><b id="fcnt"></b></p></div>')
    list_page("/list/", "전체 공공임대·공공분양 공고", "LH 행복주택·국민임대·매입임대·전세임대·공공분양·신혼희망타운 등 진행 중인 공고 전체를 마감일 순으로 확인하세요.",
              "진행 중인 공고를 마감이 가까운 순서로 정리했습니다. 지역·유형·대상을 눌러 골라 보세요.", all_n, supply, [("전체 공고", "/list/")], extra=filt); paths.append("/list/")
    soon = [n for n in all_n if dday(n) is not None and dday(n) <= 14]
    list_page("/deadline/", "마감 임박 공공임대·공공분양 공고", "접수 마감이 14일 이내로 다가온 LH 공공임대·공공분양 공고입니다. D-day 순으로 확인하고 놓치지 마세요.",
              "접수 마감이 14일 안으로 남은 공고입니다. 신청 전 공고 원문에서 일정과 자격을 꼭 확인하세요.", soon, supply, [("마감 임박", "/deadline/")]); paths.append("/deadline/")

    type_counts, tlinks = [], []
    for slug, nm, _, d in TYPES:
        items = [n for n in all_n if n["type"] == slug]
        if not items: continue
        opn = sum(1 for n in items if is_open(n))
        list_page(f"/type/{slug}/", f"{nm} 공고 모음 · 전국 모집 일정", f"전국 LH {nm} 입주자 모집 공고. 진행 중 {opn}건을 마감일 순으로 정리하고 지역별 공고와 자격 가이드를 제공합니다.",
                  d, items, supply, [("유형별", "/type/"), (nm, f"/type/{slug}/")]); paths.append(f"/type/{slug}/")
        type_counts.append((slug, opn)); tlinks.append((nm, f"/type/{slug}/", f"{opn}건 진행 중"))
    hub_page("/type/", "유형별 공공주택 공고", "행복주택·국민임대·매입임대·전세임대·공공분양·신혼희망타운 등 유형별 공고 모음.",
             "공공임대와 공공분양은 유형마다 대상과 조건이 다릅니다. 유형을 골라 공고를 확인하세요.", tlinks, [("유형별", "/type/")]); paths.append("/type/")

    region_counts, rlinks = [], []
    for slug, nm, _ in REGIONS:
        items = [n for n in all_n if n["region"] == slug]
        if not items: continue
        opn = sum(1 for n in items if is_open(n))
        list_page(f"/region/{slug}/", f"{nm} 공공임대 공고 (행복주택·매입임대·공공분양)", f"{nm} 지역 LH 행복주택·매입임대·전세임대·공공분양 공고 모음. 진행 중 {opn}건을 마감일 순으로 정리했습니다.",
                  f"{nm} 지역에서 진행 중인 공공임대·공공분양 공고입니다.", items, supply, [("지역별", "/region/"), (nm, f"/region/{slug}/")]); paths.append(f"/region/{slug}/")
        region_counts.append((slug, opn)); rlinks.append((nm, f"/region/{slug}/", f"{opn}건 진행 중"))
    hub_page("/region/", "지역별 공공주택 공고", "서울·경기·인천 등 시도별 공공임대·공공분양 공고 모음.",
             "사는 곳이나 일하는 곳 기준으로 지역을 골라 보세요. 지역 거주 요건이 있는 공고가 많습니다.", rlinks, [("지역별", "/region/")]); paths.append("/region/")

    for slug, nm, _, _ in TARGETS:
        items = [n for n in all_n if slug in n["targets"]]
        if not items: continue
        list_page(f"/target/{slug}/", f"{nm} 임대주택 공고 (행복주택·매입임대·전세임대)", f"{nm}이 신청할 수 있는 LH 공공임대·공공분양 공고 모음. 행복주택·매입임대·전세임대 공고의 마감일과 자격을 한눈에 확인하세요.",
                  f"공고명과 유형을 기준으로 {nm} 대상 공고를 골랐습니다. 세부 자격은 공고 원문에서 확인하세요.", items, supply,
                  [(nm, f"/target/{slug}/")]); paths.append(f"/target/{slug}/")

    paths.append(X.calendar_page(all_n, supply))
    paths += X2.howto_pages()
    paths += X.guide_pages(all_n, supply, X2.howto_links())
    paths.append(X.check_page())
    X.saved_page()
    np_, top_news = X.news_page(offline=bool(sample), all_n=all_n, supply=supply)
    paths.append(np_)
    policy = X2.fetch_policy(offline=bool(sample))
    paths += X2.policy_pages(policy)
    paths += X2.weekly_reports(all_n, supply, policy)
    paths += X2.keyword_pages(all_n, supply)
    paths += X2.month_pages(all_n, supply)
    paths += X2.glossary_pages(all_n, supply)
    paths.append(X2.calc_page())
    paths.append(X2.map_page())
    X.llms(all_n, supply)

    home_page(all_n, supply, type_counts, sorted(region_counts, key=lambda x: -x[1]), top_news)
    static_pages()
    finish(paths)
    print("페이지 생성:", len(paths), "개 · 공고", len(all_n), "건 · 진행 중", sum(1 for n in all_n if is_open(n)), "건")

if __name__ == "__main__":
    main()
