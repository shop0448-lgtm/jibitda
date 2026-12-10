# -*- coding: utf-8 -*-
"""집있다 공통 페이지 템플릿"""
import html, json, os, urllib.parse
from config import SITE, BASE, INDEX, NAME, SLOGAN
import config as C

esc = lambda s: html.escape("" if s is None else str(s), quote=True)

def _q(path):
    """한글 주소는 퍼센트 인코딩 (canonical·sitemap·링크 모두 같은 형태)"""
    return urllib.parse.quote(path, safe="/-_.~#?=&")

def u(path):
    """사이트 내부 주소"""
    return BASE + _q(path)

def full(path):
    return SITE + BASE + _q(path)

def verify_meta():
    out = ""
    if getattr(C, "GOOGLE_VERIFY", ""): out += f'<meta name="google-site-verification" content="{esc(C.GOOGLE_VERIFY)}">\n'
    if getattr(C, "NAVER_VERIFY", ""): out += f'<meta name="naver-site-verification" content="{esc(C.NAVER_VERIFY)}">\n'
    if getattr(C, "BING_VERIFY", ""): out += f'<meta name="msvalidate.01" content="{esc(C.BING_VERIFY)}">\n'
    return out

MARK = ('<svg class="mk" viewBox="0 0 40 40" aria-hidden="true"><path d="M6 19 L20 7 L34 19 V34 H6 Z" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linejoin="round"/>'
        '<path d="M14 23 L19 28 L27 19" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/></svg>')

def NAV():
    return (f'<a href="{u("/list/")}">전체 공고</a><a href="{u("/deadline/")}">마감 임박</a><a href="{u("/calendar/")}">캘린더</a>'
            f'<a href="{u("/check/")}">맞춤 찾기</a><a href="{u("/target/youth/")}">청년</a><a href="{u("/target/newlywed/")}">신혼부부</a>'
            f'<a href="{u("/guide/")}">가이드</a><a href="{u("/map/")}">지도</a><a href="{u("/소득기준-계산기/")}">계산기</a><a href="{u("/news/")}">뉴스</a>'
            f'<a class="svl" href="{u("/saved/")}">★ 저장함 <span class="svc"></span></a>')

BIZ = ("상호 제이에이치기획 · 대표 하진훈 · 사업자등록번호 504-28-48757 · 통신판매업 신고 2021-진건퇴계원-278<br>"
       "경기도 남양주시 진건오남로105번길 6, 상가 303")

def page(root, path, title, desc, body, crumbs, jsonld=None, og_type="article", updated="", robots=None, home=False, head=""):
    url = full(path)
    if robots is None:
        robots = "index,follow,max-image-preview:large" if INDEX else "noindex,nofollow"
    allc = [("홈", "/")] + crumbs
    lds = list(jsonld or [])
    if crumbs:
        lds.insert(0, {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": full(h)} for i, (n, h) in enumerate(allc)]})
    crumb = "" if not crumbs else '<nav class="crumb" aria-label="현재 위치">' + " <span>›</span> ".join(
        f'<a href="{u(h)}">{esc(n)}</a>' if i < len(allc) - 1 else f'<span aria-current="page">{esc(n)}</span>'
        for i, (n, h) in enumerate(allc)) + "</nav>"
    t = f"{title} | {NAME}" if not home else title
    ld = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in lds)
    doc = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(t)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta name="robots" content="{robots}">
<meta name="theme-color" content="#0f766e">
<link rel="icon" href="{u('/favicon.svg')}" type="image/svg+xml">
<link rel="icon" href="{u('/favicon.ico')}" sizes="32x32">
<link rel="apple-touch-icon" href="{u('/apple-touch-icon.png')}">
<link rel="manifest" href="{u('/site.webmanifest')}">
{verify_meta()}
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:locale" content="ko_KR">
<meta property="og:image" content="{SITE}/img/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{u('/assets/site.css')}">
{ld}
{head}
</head>
<body>
<header class="hd"><div class="wrap">
<a class="logo" href="{u('/')}">{MARK}<b>{NAME}</b></a>
<nav class="nav" aria-label="주 메뉴">{NAV()}</nav>
</div></header>
<main class="wrap pw">
{crumb}
{body}
</main>
<section class="alarm"><div class="wrap">
<div><b>새 공고 소식, 카카오톡으로 받아보세요</b><p>집있다 카카오톡 채널을 추가하면 새 공고와 마감 임박 소식을 보내드려요. 지역·유형별 맞춤 알림도 곧 열려요.</p></div>
<a class="soon" href="{C.KAKAO_CH}/friend" target="_blank" rel="noopener" style="text-decoration:none;white-space:nowrap">카카오톡 채널 추가</a>
</div></section>
<footer class="ft"><div class="wrap">
<p class="ftl"><a class="logo" href="{u('/')}">{MARK}<b>{NAME}</b></a> <span>{SLOGAN} · 공공임대·공공분양 공고 모아보기</span></p>
<ul><li><a href="{u('/list/')}">전체 공고</a></li><li><a href="{u('/deadline/')}">마감 임박</a></li><li><a href="{u('/type/')}">유형별</a></li><li><a href="{u('/region/')}">지역별</a></li><li><a href="{u('/calendar/')}">청약 캘린더</a></li><li><a href="{u('/check/')}">맞춤 찾기</a></li><li><a href="{u('/guide/')}">가이드</a></li><li><a href="{u('/news/')}">뉴스</a></li><li><a href="{u('/map/')}">공공주택 지도</a></li><li><a href="{u('/소득기준-계산기/')}">소득기준 계산기</a></li><li><a href="{u('/glossary/')}">용어사전</a></li><li><a href="{u('/report/')}">주간 리포트</a></li><li><a href="{u('/about/')}">서비스 소개</a></li><li><a href="{u('/privacy/')}"><b>개인정보처리방침</b></a></li></ul>
<p class="disc">{BIZ}<br><br>공고 정보는 한국토지주택공사(LH) 공공데이터(공공데이터포털)를 바탕으로 자동 정리하며, 실제 신청 전에는 반드시 공고 원문을 확인하세요. {NAME}은 LH·SH·GH 등 공급기관의 공식 사이트가 아니며, 신청은 각 기관 청약 사이트에서만 가능합니다.{(" 데이터 기준 " + updated + ".") if updated else ""}</p>
</div></footer>
<script>window.JB="{BASE}";</script>
<script src="{u('/assets/app.js')}" defer></script>
</body>
</html>
"""
    out = os.path.join(root, path.strip("/"), "index.html") if path != "/" else os.path.join(root, "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(doc)
    return path
