# -*- coding: utf-8 -*-
"""LH 외 공급기관 공고 수집
- SH(서울주택도시공사): 서울주거포털(housing.seoul.go.kr) 임대·분양 공고 목록 (서울시 공식, 공고명·유형·게시일·모집상태)
- GH(경기주택도시공사): GH 청약센터 첫 화면의 최근 공고 목록(유형·공고명·신청기간·상태)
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

def _nocomment(h):
    return re.sub(r"(?s)<!--.*?-->", " ", h or "")

def _txt(s):
    s = _nocomment(s)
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
            rows = re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", _nocomment(h))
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
                ann = cells[4] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", cells[4] or "") else ""
                out.append({"PAN_ID": f"SH{m.group(1)}", "PAN_NM": name, "UPP_AIS_TP_NM": f"SH {kind}", "AIS_TP_CD_NM": ctype,
                            "CNP_CD_NM": "서울특별시", "PAN_NT_ST_DT": date, "CLSG_DT": "", "PAN_SS": status,
                            "DTL_URL": _html.unescape(sh or view), "UPP_AIS_TP_CD": "05" if kind == "분양" else "06",
                            "AGENCY": "SH", "ANN_DT": ann})
                got += 1
            if got == 0: break
            time.sleep(1.0)
    print("SH 공고 수집:", len(out), "건")
    return out

GH_MAIN = "https://apply.gh.or.kr/co/coa/selectMainView.do"
GH_DETAIL = {"06": "/sb/sr/sr7155/selectPbancDetailView.do", "07": "/sb/sr/sr7170/selectPbancDetailView.do"}

def fetch_gh(G):
    """GH 청약센터 첫 화면의 최근 공고 목록 (매일 쌓이므로 시간이 지나면 목록이 늘어남)"""
    h = _get(GH_MAIN)
    _probe(G, "gh_main", h)
    out, seen = [], set()
    for m in re.finditer(r'(?is)<a[^>]*data-pbancNo="(\d+)"[^>]*>(.*?)</a>', _nocomment(h)):
        tag = m.group(0); no = m.group(1)
        if no in seen: continue
        seen.add(no)
        attr = lambda k: (re.search(k + r'="([^"]*)"', tag) or [None, ""])[1]
        biz_nm, biz_cd, knd = attr("data-bizTyNm"), attr("data-bizTyCd"), attr("data-pbancKndCd")
        if "상가" in biz_nm: continue                                        # 상가 제외
        title = _txt((re.search(r"(?is)<p[^>]*line-clamp[^>]*>(.*?)</p>", tag) or [None, ""])[1]) or _txt(tag)
        per = re.search(r"(\d{4}-\d{2}-\d{2})\s*~\s*(\d{4}-\d{2}-\d{2})", _txt(tag))
        st = re.search(r"status-\w+[^>]*>\s*([^<]+?)\s*<", tag)
        city = (re.match(r"\(([^)]{2,6})\)", title) or [None, ""])[1]
        url = "https://apply.gh.or.kr" + GH_DETAIL.get(biz_cd, "/sb/sr/sr7150/selectPbancDetailView.do") + f"?pbancNo={no}&pbancKndCd={knd}&previewYn=N"
        out.append({"PAN_ID": f"GH{no}", "PAN_NM": title, "UPP_AIS_TP_NM": "GH " + ("분양" if "분양" in biz_nm else "임대"),
                    "AIS_TP_CD_NM": biz_nm, "CNP_CD_NM": "경기도" + (" " + city if city else ""), "PAN_NT_ST_DT": "",
                    "CLSG_DT": per.group(2) if per else "", "PAN_SS": st.group(1).strip() if st else "",
                    "DTL_URL": url, "UPP_AIS_TP_CD": "05" if "분양" in biz_nm else "06", "AGENCY": "GH",
                    "APLY_PRD": f"{per.group(1)} ~ {per.group(2)}" if per else ""})
    print("GH 공고 수집:", len(out), "건")
    return out
