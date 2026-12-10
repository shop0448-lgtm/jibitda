# -*- coding: utf-8 -*-
"""LH 외 공급기관 공고 수집
- SH(서울주택도시공사): 서울주거포털(housing.seoul.go.kr) 임대·분양 공고 목록 (서울시 공식, 공고명·유형·게시일·모집상태)
- GH(경기주택도시공사): 아직 구조 확인 중 → 첫 화면을 data/probe/ 에 저장만 함(다음 단계에서 파서 작성)
하루 2번, 목록 몇 쪽만 읽음. 실패해도 사이트 생성은 계속됨.
"""
import os, re, json, time, html as _html, urllib.request, urllib.error

UA = "Mozilla/5.0 (compatible; jibitda-bot/1.0; +https://jibitda.com/about/)"

def _get(url, timeout=25):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            enc = r.headers.get_content_charset() or "utf-8"
        return raw.decode(enc, "replace")
    except urllib.error.HTTPError as e:
        print("수집 HTTP", e.code, url)
    except Exception as e:
        print("수집 실패", url, e)
    return ""

def _txt(s):
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()

def _probe(G, name, html):
    if not html: return
    p = os.path.join(G.DATA, "probe"); os.makedirs(p, exist_ok=True)
    with open(os.path.join(p, name + ".html"), "w", encoding="utf-8") as f:
        f.write(html[:300000])

SH_LISTS = [
    ("임대", "https://housing.seoul.go.kr/site/main/sh/publicLease/list?cp={p}&supplyType=publicLease"),
    ("분양", "https://housing.seoul.go.kr/site/main/sh/publicSale/01/list?cp={p}&supplyType=publicSale&splyCd=01"),
]

def fetch_sh(G, pages=3):
    out = []
    for kind, tpl in SH_LISTS:
        for p in range(1, pages + 1):
            h = _get(tpl.format(p=p))
            if p == 1: _probe(G, f"sh_{'lease' if kind == '임대' else 'sale'}", h)
            if not h: break
            rows = re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", h)
            got = 0
            for row in rows:
                tds = re.findall(r"(?is)<td[^>]*>(.*?)</td>", row)
                if len(tds) < 6: continue
                cells = [_txt(t) for t in tds]
                hrefs = re.findall(r'href="([^"]+)"', row)
                sh = next((x for x in hrefs if "i-sh.co.kr" in x), "")
                view = next((x for x in hrefs if "housing.seoul.go.kr" in x or x.startswith("/site/")), "")
                m = re.search(r"seq=(\d+)", sh or view)
                date = next((c for c in cells if re.fullmatch(r"\d{4}-\d{2}-\d{2}", c)), "")
                if not m or not date: continue
                # 열: 번호, 청약유형, 공고명, 공고게시일, 발표일, (모집상태), 담당부서, 링크
                ctype, name = cells[1], cells[2]
                status = ""
                if kind == "임대" and len(cells) >= 8: status = cells[5]
                out.append({"PAN_ID": f"SH{m.group(1)}", "PAN_NM": name, "UPP_AIS_TP_NM": f"SH {kind}", "AIS_TP_CD_NM": ctype,
                            "CNP_CD_NM": "서울특별시", "PAN_NT_ST_DT": date, "CLSG_DT": "", "PAN_SS": status,
                            "DTL_URL": _html.unescape(sh or view), "UPP_AIS_TP_CD": "05" if kind == "분양" else "06",
                            "AGENCY": "SH"})
                got += 1
            if got == 0: break
            time.sleep(1.0)
    print("SH 공고 수집:", len(out), "건")
    return out

def probe_gh(G):
    for name, url in (("gh_main", "https://apply.gh.or.kr/co/coa/selectMainView.do"),):
        _probe(G, name, _get(url))
    print("GH 화면 저장(구조 확인용)")
