#!/usr/bin/env python3
"""손주처럼 쉬운 AI 안내소 — Flask 서버 사이드 렌더링 앱.

GenRank.com API v2에서 받아 둔 스냅샷(data/genrank-snapshot.json)과
손으로 검증한 쉬운 말 사전·사기 주의 지식(data/knowledge.json)을 합쳐
어르신·저시력자도 읽기 쉬운 화면을 서버에서 바로 그려 준다.

실행: python app.py  (기본 http://127.0.0.1:5000)
"""
from __future__ import annotations

import asyncio
import hashlib
import io
import json
import os
import re
import threading
import time
from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlencode

from flask import Flask, Response, abort, render_template, request, send_file

import easy
import knowledge

try:  # 서버 TTS 보조(선택 의존성). 없어도 앱은 그대로 동작한다.
    from gtts import gTTS as _GTTS
    _GTTS_IMPORT_ERROR = None
except Exception as _exc:  # pragma: no cover - 설치 환경에 따라 달라짐
    _GTTS = None
    _GTTS_IMPORT_ERROR = str(_exc)

try:  # 마이크로소프트 읽어 주기 음성(무료, 키 없음). Render 공유 IP에서 gTTS 429가 나와 보조로 둔다.
    import edge_tts as _EDGE_TTS
except Exception:  # pragma: no cover - 설치 환경에 따라 달라짐
    _EDGE_TTS = None

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
SNAPSHOT_PATH = DATA_DIR / "genrank-snapshot.json"
SCAM_NEWS_PATH = DATA_DIR / "scam-news.json"
FETCH_LOG_PATH = DATA_DIR / "raw" / "fetch-log.json"
KST = timezone(timedelta(hours=9))

TTS_MAX_CHARS = 400
TTS_CACHE_MAX = 24
# 실제 뉴스 앵커처럼 차분하고 또렷한 톤: 선히(SunHi) 목소리를 조금 느리게(-8%),
# 조금 낮게(-2Hz) 읽어 제목·날짜·본문이 또박또박 들리게 한다.
EDGE_TTS_VOICE = "ko-KR-SunHiNeural"
EDGE_TTS_RATE = "-8%"
EDGE_TTS_PITCH = "-2Hz"
EDGE_TTS_VOLUME = "+0%"
_TTS_CACHE: "OrderedDict[str, bytes]" = OrderedDict()
_TTS_LOCK = threading.Lock()

SITE_NAME = "손주처럼 쉬운 AI 안내소"
SITE_TAGLINE = "AI가 추천한 은행·통신·보험·병원, 어려운 말은 쉽게 풀고 사기 주의까지 알려드려요"
SITE_URL = os.environ.get("SITE_URL", "http://localhost:5000").rstrip("/")
GENRANK_SITE = "https://www.genrank.com"

FEATURED_QUESTIONS = [
    "telecom-best-general-5",
    "financial-banks-best-general",
    "digital-payment-services-ko",
    "health-ophthalmology-best-presbyopia",
    "financial-loans-best-general-3",
    "financial-payments-best-general-2",
    "health-checkup-best-general",
    "financial-insurance-best-general-3",
]

# 첫 화면 'AI 추천 쉬운 말 확인'에 크게 놓는 핵심 3개 버튼(분야 key)
QUICK_LINKS = [
    {"key": "services-financial-banks", "label": "은행·금융", "desc": "통장·예금·대출, AI가 추천한 은행 보기"},
    {"key": "services-telecom-mvno", "label": "통신·알뜰폰", "desc": "요금 아끼는 알뜰폰 통신사 보기"},
    {"key": "services-financial-payments", "label": "간편결제", "desc": "카카오페이·네이버페이 같은 결제 서비스 보기"},
]

# 사기 유형별 4칸 만화 (static/img/comic-*.png · 따뜻한 한국 신문 수채화 2x2)
SCAM_IMAGES = {
    "ai-fake-ad": ("img/comic-fake-ad.png", "스마트폰의 번쩍이는 가짜 광고를 돋보기로 살펴보고 가족과 상의하는 4칸 만화"),
    "ai-voice": ("img/comic-voice.png", "수상한 전화를 끊고 빨간 통화 종료 버튼을 누른 뒤 손주에게 확인 전화를 거는 4칸 만화"),
    "ai-sms": ("img/comic-sms-link.png", "문자 속 파란 링크를 누르려다 멈추고 손주에게 직접 전화해 확인하는 4칸 만화"),
}

# 4칸 만화 바로 아래에 붙이는 ①②③④ 짧은 한글 자막 (각 칸 순서)
SCAM_COMIC_CAPTIONS = {
    "ai-fake-ad": [
        "스마트폰에 번쩍이는 광고가 떠요.",
        "너무 좋아 보여서 돋보기로 자세히 봐요.",
        "알고 보니 가짜! 빨간 X가 보여요.",
        "누르지 않고 닫고, 가족과 상의해요.",
    ],
    "ai-voice": [
        "집에 전화가 와서 받아요.",
        "전화기 너머 수상하고 다급한 목소리!",
        "일단 끊고 빨간 통화 종료를 눌러요.",
        "손주나 112(경찰)에 직접 걸어 확인해요.",
    ],
    "ai-sms": [
        "모르는 문자와 파란 링크가 와요.",
        "링크를 누르려는 순간, 잠깐 멈춰요!",
        "누르지 말고, 왜 그런지 생각해 봐요.",
        "손주에게 직접 전화해 확인해요.",
    ],
}


def scam_with_image(s: dict | None) -> dict | None:
    """사기 유형 dict에 화면에 띄울 만화 경로·대체 글자·4줄 자막을 붙인다."""
    if not s:
        return s
    sid = s.get("id") or ""
    hit = SCAM_IMAGES.get(sid)
    if not hit:
        return s
    return {**s, "image": hit[0], "image_alt": hit[1], "comic_captions": SCAM_COMIC_CAPTIONS.get(sid, [])}


# 매일 아침 새 뉴스에 맞는 일러스트가 data/scam-news.json의 items[].image로 들어온다.
# 아직 이미지가 없는 항목은 kind에 맞는 기본 사기 예방 일러스트를 보여 준다.
NEWS_KIND_IMAGES = {
    "스미싱": ("/static/img/scam-sms-link.png", "문자 속 파란 링크를 누르려는 손을 멈추게 하는 경고 그림"),
    "보이스피싱": ("/static/img/scam-voice.png", "수상한 전화를 끊고 가족·경찰에게 확인 전화를 거는 그림"),
    "개인정보유출": ("/static/img/scam-fake-ad.png", "가짜 광고 화면 앞에 빨간 경고 방패가 떠 있는 그림"),
}
NEWS_DEFAULT_IMAGE = ("/static/img/scam-fake-ad.png", "사기 예방 안내 그림")


def news_image_fields(item: dict) -> tuple[str, str]:
    """뉴스 항목의 image가 있으면 그 경로를, 없으면 kind에 맞는 기본 일러스트를 고른다."""
    raw = str(item.get("image") or "").strip()
    fallback = NEWS_KIND_IMAGES.get(item.get("kind") or "", NEWS_DEFAULT_IMAGE)
    if not raw:
        return fallback
    src = raw if raw.startswith(("http://", "https://", "/")) else "/static/" + raw.lstrip("/")
    alt = str(item.get("image_alt") or "").strip() or fallback[1]
    return src, alt

app = Flask(__name__)
app.config["JSON_AS_ASCII"] = False
app.jinja_env.trim_blocks = True
app.jinja_env.lstrip_blocks = True
app.jinja_env.globals["phone_parts"] = knowledge.phone_parts

_snapshot_cache: dict = {"mtime": None, "data": None}
_scam_news_cache: dict = {"mtime": None, "data": None}
_index_cache: dict = {"key": None, "items": None}


# ---------------------------------------------------------------------------
# 자료 불러오기
# ---------------------------------------------------------------------------
def load_snapshot() -> dict | None:
    try:
        st = SNAPSHOT_PATH.stat()
    except FileNotFoundError:
        return None
    if _snapshot_cache["mtime"] != st.st_mtime:
        try:
            _snapshot_cache["data"] = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
            _snapshot_cache["mtime"] = st.st_mtime
        except Exception:
            return None
    return _snapshot_cache["data"]


def load_scam_news() -> dict:
    """data/scam-news.json (최신 사기·해킹·개인정보유출 뉴스)을 읽는다."""
    try:
        st = SCAM_NEWS_PATH.stat()
    except FileNotFoundError:
        return {"updated_at": None, "items": []}
    if _scam_news_cache["mtime"] != st.st_mtime:
        try:
            _scam_news_cache["data"] = json.loads(SCAM_NEWS_PATH.read_text(encoding="utf-8"))
            _scam_news_cache["mtime"] = st.st_mtime
        except Exception:
            return {"updated_at": None, "items": []}
    return _scam_news_cache["data"] or {"updated_at": None, "items": []}


def fetch_log_tail(n: int = 30) -> list[dict]:
    try:
        rows = json.loads(FETCH_LOG_PATH.read_text(encoding="utf-8"))
        return rows[-n:]
    except Exception:
        return []


def data_status() -> dict:
    """화면 위에 띄울 자료 상태 안내(지연·오류·오래된 자료)."""
    snap = load_snapshot()
    if snap is None:
        return {"ok": False, "stale": False, "age_days": None, "last_error": None, "week_start": None}
    week_start = (snap.get("meta") or {}).get("week_start")
    age_days = None
    if week_start:
        try:
            age_days = (datetime.now(KST).date() - date.fromisoformat(week_start)).days
        except ValueError:
            age_days = None
    last_error = None
    now = datetime.now(KST)
    for row in reversed(fetch_log_tail(60)):
        if row.get("status", 200) >= 400 or row.get("status") == 0:
            try:
                at = datetime.fromisoformat(row.get("at", ""))
            except ValueError:
                at = None
            if at is not None and (now - at) < timedelta(hours=24):
                last_error = row
            break
    return {
        "ok": True,
        "stale": bool(age_days is not None and age_days > 14),
        "age_days": age_days,
        "last_error": last_error,
        "week_start": week_start,
    }


# ---------------------------------------------------------------------------
# 화면 도우미
# ---------------------------------------------------------------------------
def fmt_date_ko(iso: str | None) -> str:
    if not iso:
        return ""
    try:
        d = date.fromisoformat(iso[:10])
        return f"{d.year}년 {d.month}월 {d.day}일"
    except ValueError:
        return iso


def week_label(week_start: str | None) -> str:
    if not week_start:
        return ""
    d = fmt_date_ko(week_start)
    return f"{d}(일) 시작 주" if d else week_start


def fmt_dot_date(iso: str | None) -> str:
    """2026-12-23 → 2026.12.23"""
    try:
        d = date.fromisoformat((iso or "")[:10])
        return f"{d.year}.{d.month:02d}.{d.day:02d}"
    except ValueError:
        return iso or ""


def relative_day_label(iso: str | None, today: date | None = None) -> str:
    """'2026.12.23 · 오늘', '2026.12.22 · 어제', '2026.12.13 · 10일 전'."""
    d = None
    try:
        d = date.fromisoformat((iso or "")[:10])
    except ValueError:
        return fmt_dot_date(iso)
    today = today or datetime.now(KST).date()
    delta = (today - d).days
    if delta <= 0:
        when = "오늘"
    elif delta == 1:
        when = "어제"
    else:
        when = f"{delta}일 전"
    return f"{fmt_dot_date(iso)} · {when}"


def scam_news_view(main_count: int = 4) -> dict:
    """첫 화면에 띄울 최신 사기 뉴스: 맨 앞 1건(대표) + 다음 3건 + 나머지(접어 둔 더 보기)."""
    data = load_scam_news()
    items = []
    for i, n in enumerate(data.get("items") or []):
        if not isinstance(n, dict) or not n.get("title"):
            continue
        src = n.get("source") or {}
        item = dict(n)
        item["id"] = n.get("id") or f"news-{i}"
        item["date"] = n.get("date") or ""
        item["date_label"] = relative_day_label(n.get("date"))
        item["kind"] = n.get("kind") or "사기 주의"
        item["image"], item["image_alt"] = news_image_fields(item)
        item["actions"] = [str(a) for a in (n.get("actions") or [])[:3]]
        item["source"] = {
            "outlet": src.get("outlet") or "출처",
            "title": src.get("title") or n.get("title") or "",
            "url": src.get("url") or "",
            "published": src.get("published") or item["date"],
        }
        items.append(item)
    items.sort(key=lambda x: x["date"], reverse=True)
    updated = data.get("updated_at")
    updated_label = f"{fmt_dot_date(updated)} 확인" if updated else ""
    return {
        "updated_at": updated,
        "updated_label": updated_label,
        "lead": items[0] if items else None,
        "rest": items[1:main_count],
        "more": items[main_count:],
        "count": len(items),
    }


def categories_list(snap: dict) -> list[dict]:
    out = []
    for key, c in (snap.get("categories") or {}).items():
        leaders = [r for r in c.get("rankings", [])[:3]]
        active_q = [q for q in c.get("questions", []) if q.get("status") == "active"]
        item = dict(c)
        item["leaders"] = leaders
        item["active_question_count"] = len(active_q)
        out.append(item)
    return out


def get_category(snap: dict, key: str) -> dict | None:
    return (snap.get("categories") or {}).get(key)


def question_with_preview(snap: dict, q: dict) -> dict:
    item = dict(q)
    res = (snap.get("questions") or {}).get(q["slug"])
    if res:
        item["top_names"] = [m["name"] for m in res.get("mention_summary", [])[:3]]
        item["has_result"] = True
    else:
        item["top_names"] = []
        item["has_result"] = False
    return item


def brand_public_url(slug: str) -> str:
    return f"{GENRANK_SITE}/ko-kr/e/{quote(slug)}"


def safe_digits(number: str) -> str:
    return "".join(ch for ch in (number or "") if ch.isdigit() or ch == "+")


def sms_href(text: str) -> str:
    return "sms:?" + urlencode({"body": text})


LINK_CAUTION_LINE = "문자(SMS)·카톡으로 온 파란 링크는 누르지 말고, 공식 번호나 가족에게 먼저 확인해 주세요."


def family_text_for_question(q: dict, view: dict, guide: dict) -> str:
    lines = ["[가족에게 확인 부탁]", f'질문: "{q["text"]}"']
    top = view.get("consensus", [])[:3]
    if top:
        lines.append("AI가 많이 말한 곳: " + ", ".join(f"{m['name']}({m['model_count']}곳)" for m in top))
    cautions = guide.get("cautions") or []
    if cautions:
        lines.append("꼭 확인할 것: " + cautions[0])
    lines.append("처음 보는 번호·링크로 돈을 보내지 말고, 공식 번호로 다시 확인해 주세요.")
    lines.append(LINK_CAUTION_LINE)
    lines.append(f"출처: GenRank.com (측정 주 {q.get('week_start') or ''})")
    return "\n".join(lines)


def family_text_for_category(cat: dict, guide: dict, phones: list[dict]) -> str:
    lines = ["[가족에게 확인 부탁]", f'{cat["easy_name"]} — AI가 많이 말한 곳: ' + ", ".join(r["name"] for r in cat.get("leaders", [])[:3])]
    cautions = guide.get("cautions") or []
    if cautions:
        lines.append("꼭 확인할 것: " + cautions[0])
    if phones:
        lines.append("공식 번호: " + " · ".join(knowledge.phone_display(p['label'], p['number']) for p in phones[:3]))
    lines.append("계약·결제 전에 꼭 가족과 함께 확인해 주세요.")
    lines.append(LINK_CAUTION_LINE)
    lines.append(f"출처: GenRank.com (측정 주 {cat.get('week_start') or ''})")
    return "\n".join(lines)


def family_text_for_brand(brand: dict, guide: dict) -> str:
    lines = ["[가족에게 확인 부탁]", f"서비스: {brand['name']}"]
    if guide.get("one_line"):
        lines.append(guide["one_line"])
    if guide.get("cautions"):
        lines.append("꼭 확인할 것: " + guide["cautions"][0])
    if guide.get("phones"):
        lines.append("공식 번호: " + " · ".join(knowledge.phone_display(p['label'], p['number']) for p in guide["phones"]))
    lines.append(LINK_CAUTION_LINE)
    lines.append(f"출처: GenRank.com (측정 주 {brand.get('week_start') or ''})")
    return "\n".join(lines)


def brand_guide_cards(snap: dict, names: list[dict], category_key: str | None) -> list[dict]:
    """질문·카테고리 화면에 띄울 브랜드 주의 카드 목록."""
    k = knowledge.load_knowledge()
    cards = []
    for m in names:
        guide = knowledge.brand_guide(k, m["slug"], m["name"], category_key)
        cards.append({"slug": m["slug"], "name": m["name"], "guide": guide, "model_count": m.get("model_count")})
    return cards


def collect_phones(cards: list[dict]) -> list[dict]:
    out = []
    seen = set()
    for c in cards:
        for p in c["guide"].get("phones", []):
            key = safe_digits(p["number"])
            if key in seen:
                continue
            seen.add(key)
            out.append({"label": f"{p['label']}", "number": p["number"], "tel": key,
                        "note": p.get("note", ""), "source": p.get("source", ""), "brand": c["name"], "slug": c["slug"]})
    return out


# ---------------------------------------------------------------------------
# 검색
# ---------------------------------------------------------------------------
def search_index(snap: dict) -> list[dict]:
    key = snap.get("meta", {}).get("generated_at")
    if _index_cache["key"] == key and _index_cache["items"] is not None:
        return _index_cache["items"]
    items: list[dict] = []
    for cat in categories_list(snap):
        items.append({
            "type": "category", "title": cat["easy_name"], "sub": cat.get("name_ko") or "",
            "url": f"/category/{cat['key']}",
            "hay": " ".join([cat["easy_name"], cat.get("name_ko") or "", cat.get("easy_desc") or "", cat["key"]]).lower(),
        })
    for slug, q in (snap.get("questions") or {}).items():
        cat = get_category(snap, (q.get("categories") or [""])[0]) or {}
        items.append({
            "type": "question", "title": q["text"], "sub": cat.get("easy_name") or "",
            "url": f"/question/{slug}",
            "hay": " ".join([q["text"], slug, cat.get("easy_name") or ""]).lower(),
        })
    for slug, b in (snap.get("brands") or {}).items():
        items.append({
            "type": "brand", "title": b["name"], "sub": "서비스·브랜드",
            "url": f"/brand/{slug}",
            "hay": " ".join([b["name"], slug]).lower(),
        })
    _index_cache["key"] = key
    _index_cache["items"] = items
    return items


def do_search(snap: dict, query: str) -> list[dict]:
    q = (query or "").strip().lower()
    if not q:
        return []
    tokens = [t for t in q.split() if t]
    scored = []
    for it in search_index(snap):
        hay = it["hay"]
        title = it["title"].lower()
        if not all(t in hay for t in tokens):
            continue
        score = 0
        if title == q:
            score += 10
        if title.startswith(q):
            score += 5
        if q in title:
            score += 3
        score += sum(hay.count(t) for t in tokens) * 0.1
        if it["type"] == "category":
            score += 1.5
        scored.append((score, it))
    scored.sort(key=lambda x: (-x[0], x[1]["title"]))
    return [it for _, it in scored[:30]]


# ---------------------------------------------------------------------------
# 공통 템플릿 값
# ---------------------------------------------------------------------------
@app.context_processor
def inject_globals():
    snap = load_snapshot()
    k = knowledge.load_knowledge()
    status = data_status()
    meta = (snap or {}).get("meta") or {}
    path = request.path
    canonical = SITE_URL + path
    og_image_path = "/static/og-image.png"
    og_image_base = (SITE_URL + og_image_path) if SITE_URL else og_image_path
    return {
        "SITE_NAME": SITE_NAME,
        "SITE_TAGLINE": SITE_TAGLINE,
        "SITE_URL": SITE_URL,
        "canonical_url": canonical,
        "og_image_url": og_image_base + "?v=20261224",
        "snap": snap,
        "meta": meta,
        "categories_nav": categories_list(snap) if snap else [],
        "week_label": week_label(meta.get("week_start")),
        "week_start": meta.get("week_start"),
        "data_status": status,
        "knowledge": k,
        "active_path": path,
        "year": datetime.now(KST).year,
    }


@app.before_request
def _start_timer():
    request.environ["app.start"] = time.perf_counter()


@app.after_request
def _finish_headers(resp: Response):
    start = request.environ.get("app.start")
    if start:
        ms = int((time.perf_counter() - start) * 1000)
        resp.headers["X-Render-Time-Ms"] = str(ms)
        if ms > 800:
            resp.headers["X-Slow-Response"] = "1"
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    return resp


def _slow_demo() -> bool:
    """?slow=1 이면 느린 응답 상태를 일부러 보여 준다(프로토타입 시연용)."""
    if request.args.get("slow") == "1":
        time.sleep(1.2)
        return True
    return False


def _require_snapshot():
    snap = load_snapshot()
    if snap is None or not snap.get("categories"):
        abort(503)
    return snap


# ---------------------------------------------------------------------------
# 라우트
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    snap = _require_snapshot()
    slow = _slow_demo()
    quick_links = []
    for q in QUICK_LINKS:
        cat = get_category(snap, q["key"])
        if not cat:
            continue
        quick_links.append({**q, "easy_name": cat["easy_name"], "url": f"/category/{q['key']}"})
    return render_template(
        "index.html",
        page_title=f"{SITE_NAME} — 오늘의 사기·해킹 소식과 AI 추천 쉬운 말",
        page_description="오늘 꼭 조심해야 할 보이스피싱·스미싱·해킹·개인정보유출 소식과 AI가 추천한 은행·통신·간편결제를 어르신 눈높이로 쉬운 말 안내해요. 출처: GenRank.com",
        scam_types=[scam_with_image(s) for s in knowledge.load_knowledge()["scam_types"]],
        scam_news=scam_news_view(main_count=4),
        quick_links=quick_links,
        slow_state=slow,
        hide_header_tools=True,
    )


@app.route("/category/<key>")
def category(key: str):
    snap = _require_snapshot()
    slow = _slow_demo()
    cat = get_category(snap, key)
    if not cat:
        abort(404)
    k = knowledge.load_knowledge()
    guide = knowledge.category_guide(k, key)
    qs = [question_with_preview(snap, q) for q in cat.get("questions", [])]
    qs.sort(key=lambda q: (0 if q.get("status") == "active" else 1, -(q.get("weeks_measured") or 0)))
    top3 = cat.get("rankings", [])[:3]
    top3_names = [{"slug": r["slug"], "name": r["name"], "model_count": None} for r in top3]
    cards = brand_guide_cards(snap, top3_names, key)
    phones = collect_phones(cards)
    fam = family_text_for_category(cat, guide, phones)
    scam = scam_with_image(knowledge.scam_type_by_id(k, guide.get("scam_type")))
    return render_template(
        "category.html",
        page_title=f"{cat['easy_name']} AI 추천 — 쉬운 말로 | {SITE_NAME}",
        page_description=f"{cat['easy_name']}: {cat.get('easy_desc', '')} GenRank.com 측정 주 {cat.get('week_start', '')} · 출처: GenRank.com",
        cat=cat, qs=qs, guide=guide, scam=scam, top_cards=cards, phones=phones,
        family_text=fam, sms_link=sms_href(fam),
        all_questions=cat.get("questions", []), slow_state=slow,
    )


@app.route("/question/<slug>")
def question(slug: str):
    snap = _require_snapshot()
    slow = _slow_demo()
    q = (snap.get("questions") or {}).get(slug)
    if not q:
        abort(404)
    k = knowledge.load_knowledge()
    view = easy.build_easy_question_view(q, k["glossary"], k.get("aliases"))
    cat_key = (q.get("categories") or [None])[0]
    cat = get_category(snap, cat_key) or {}
    guide = knowledge.category_guide(k, cat_key)
    cats = [get_category(snap, c) for c in q.get("categories", []) if get_category(snap, c)]
    top_consensus = view["consensus"][:5]
    cards = brand_guide_cards(snap, top_consensus, cat_key)
    phones = collect_phones(cards)
    note = (k.get("question_notes") or {}).get(slug)
    scam = scam_with_image(knowledge.scam_type_by_id(k, guide.get("scam_type")))
    fam = family_text_for_question(q, view, guide)
    n_models = view["total_models"]
    return render_template(
        "question.html",
        page_title=f"{q['text']} — AI 추천 쉬운 말 풀이 | {SITE_NAME}",
        page_description=f"'{q['text']}'에 대해 AI {n_models}곳이 추천한 곳을 쉬운 말로 풀고, 사기 주의와 공식 번호를 알려드려요. 출처: GenRank.com ({q.get('week_start','')})",
        q=q, view=view, cat=cat, cats=cats, guide=guide, cards=cards, phones=phones,
        note=note, scam=scam, family_text=fam, sms_link=sms_href(fam), slow_state=slow,
    )


@app.route("/brand/<slug>")
def brand(slug: str):
    snap = _require_snapshot()
    slow = _slow_demo()
    b = (snap.get("brands") or {}).get(slug)
    if not b:
        abort(404)
    k = knowledge.load_knowledge()
    rankings = []
    for r in b.get("rankings", []):
        c = get_category(snap, r["category"])
        if not c:
            continue
        rankings.append({
            "category": r["category"], "category_name": c.get("name_ko"), "easy_name": c["easy_name"],
            "rank": r["rank"], "previous_rank": r.get("previous_rank"), "total": r.get("total"),
        })
    rankings.sort(key=lambda r: (r["rank"] or 999))
    q_rows = []
    seen = set()
    for r in b.get("questions", []):
        if r["slug"] in seen:
            continue
        seen.add(r["slug"])
        c = get_category(snap, r.get("category") or "")
        q_rows.append({
            "slug": r["slug"], "text": r.get("text"), "model_count": r.get("model_count"),
            "best_rank": r.get("best_rank"), "easy_name": (c or {}).get("easy_name") or "",
            "category": r.get("category"),
        })
    q_rows.sort(key=lambda r: (-(r["model_count"] or 0), r.get("best_rank") or 99))
    primary = rankings[0]["category"] if rankings else (q_rows[0]["category"] if q_rows else None)
    guide = knowledge.brand_guide(k, slug, b["name"], primary)
    scam = scam_with_image(knowledge.scam_type_by_id(k, guide.get("scam_type")))
    fam = family_text_for_brand(b, guide)
    return render_template(
        "brand.html",
        page_title=f"{b['name']} — 사기 주의와 공식 번호 | {SITE_NAME}",
        page_description=f"{b['name']}의 AI 추천 순위, 사기·주의 포인트, 공식 고객센터 번호를 쉬운 말로 안내해요. 출처: GenRank.com",
        b=b, rankings=rankings, q_rows=q_rows, guide=guide, scam=scam,
        family_text=fam, sms_link=sms_href(fam), genrank_url=brand_public_url(slug),
        primary_category=primary, slow_state=slow,
    )


@app.route("/scam-guide")
def scam_guide():
    k = knowledge.load_knowledge()
    snap = load_snapshot() or {}
    scams = []
    for s in k["scam_types"]:
        phones = []
        for n in s.get("phones", []):
            p = knowledge.public_phone_by_number(k, n)
            if p:
                phones.append({**p, "tel": safe_digits(p["number"])})
        rq = (snap.get("questions") or {}).get(s.get("related_question") or "")
        scams.append(scam_with_image({**s, "phone_objs": phones, "related_question_text": rq["text"] if rq else None}))
    fam_lines = ["[가족에게 확인 부탁]", "요즘 AI로 만든 가짜 영상·가짜 목소리·가짜 문자 사기가 많아요.",
                 "문자(SMS)·카톡으로 온 파란 링크는 먼저 누르지 말고, ‘새 앱·원격제어 앱’을 깔아 달라고 해도 거절해 주세요.",
                 "돈을 보내기 전에 꼭 저에게 먼저 물어봐 주세요.",
                 "확인·신고 전화: 경찰 112 · 금융감독원 1332 · 한국인터넷진흥원 118"]
    fam = "\n".join(fam_lines)
    return render_template(
        "scam_guide.html",
        page_title=f"AI 시대 요즘 유행하는 사기 주의보 | {SITE_NAME}",
        page_description="AI 가짜 영상 광고, AI 목소리 보이스피싱, AI 추천 1위 사칭 스미싱. 이렇게 확인하세요 3줄과 절대 하지 말 것, 확인·신고 전화 112·1332·118을 쉬운 말로 안내해요.",
        scams=scams, public_phones=k["public_phones"], family_text=fam, sms_link=sms_href(fam), slow_state=_slow_demo(),
    )


@app.route("/glossary")
def glossary():
    k = knowledge.load_knowledge()
    terms = sorted(k["glossary"], key=lambda g: g["term"])
    return render_template(
        "glossary.html",
        page_title=f"쉬운 말 사전 — 어려운 금융·IT 용어 풀이 | {SITE_NAME}",
        page_description="비대면, 핀테크, 약정, 오픈뱅킹, 실손, 공인인증처럼 어려운 말을 어르신 눈높이로 풀어 드려요.",
        terms=terms,
    )


@app.route("/search")
def search():
    snap = load_snapshot()
    query = (request.args.get("q") or "").strip()
    results = do_search(snap, query) if snap else []
    feats = []
    if snap:
        for slug in FEATURED_QUESTIONS[:5]:
            q = (snap.get("questions") or {}).get(slug)
            if q:
                feats.append({"slug": slug, "text": q["text"]})
    return render_template(
        "search.html",
        page_title=(f"'{query}' 검색 결과 | {SITE_NAME}" if query else f"찾아보기 | {SITE_NAME}"),
        page_description="AI 추천 질문, 카테고리, 서비스를 찾아보세요.",
        query=query, results=results, feats=feats, no_index=True,
    )


@app.route("/about")
def about():
    snap = load_snapshot() or {}
    meta = snap.get("meta") or {}
    stats = {
        "categories": meta.get("category_count", 0),
        "questions": meta.get("question_count", 0),
        "brands": meta.get("brand_count", 0),
        "week_start": meta.get("week_start"),
        "methodology_version": meta.get("methodology_version"),
        "generated_at": meta.get("generated_at"),
    }
    api_paths = [
        ("GET /runs?language=ko&weeks=4", "측정 주(주간 에디션) 상태 확인 — 완료된 최신 주를 고릅니다."),
        ("GET /categories/{key}/rankings?language=ko&limit=50", "카테고리별 AI 추천 순위 상위 50개(순위·지난주 순위·점수)."),
        ("GET /categories/{key}/questions?language=ko&limit=200", "카테고리(하위 포함)의 질문 목록."),
        ("GET /questions/{slug}/results?language=ko", "질문별 AI 6곳의 답변 원문·언급 브랜드·인용 출처."),
    ]
    return render_template(
        "about.html",
        page_title=f"자료 안내 — GenRank.com API로 만든 서비스 | {SITE_NAME}",
        page_description="이 서비스가 쓰는 GenRank.com API v2 경로, 측정 주, 출처 표기, 한계를 정직하게 안내해요.",
        stats=stats, api_paths=api_paths, status=data_status(),
        scam_news_updated=(load_scam_news().get("updated_at") or "")[:10],
        scam_news_count=len(load_scam_news().get("items") or []),
    )


# ---------------------------------------------------------------------------
# 서버 TTS 보조 경로 (아이폰 speechSynthesis가 무음으로 멈출 때 쓰는 오디오)
# ---------------------------------------------------------------------------
def tts_engines() -> list[str]:
    engines = []
    if _EDGE_TTS is not None:
        engines.append("edge-tts")
    if _GTTS is not None:
        engines.append("gTTS")
    return engines


def naturalize_tts_text(text: str) -> str:
    """읽어 주기용 글자를 한국어 뉴스 낭독에 맞게 다듬는다.

    - 2026-12-23 / 2026.12.23 / 2026. 12. 23. → "2026년 12월 23일"
    - 12/23, 12.23 → "12월 23일" (소수 1.5 처럼 월·일이 모두 한 자리인 표기는 그대로)
    - 가운뎃점(·)은 짧게 쉬어 읽도록 쉼표로 바꾼다.
    - 1588-3333, 112, 1332 같은 전화번호는 건드리지 않는다.
    """
    s = text or ""

    def _ymd(m: re.Match) -> str:
        y, mo, d = int(m.group(2)), int(m.group(3)), int(m.group(4))
        try:
            date(y, mo, d)
        except ValueError:
            return m.group(0)
        return f"{m.group(1)}{y}년 {mo}월 {d}일"

    s = re.sub(r"(^|[^\d])(\d{4})\s*[.\-/]\s*(\d{1,2})\s*[.\-/]\s*(\d{1,2})(?!\d)\.?", _ymd, s)

    def _md(m: re.Match) -> str:
        mo, d = int(m.group(2)), int(m.group(3))
        if not (1 <= mo <= 12 and 1 <= d <= 31):
            return m.group(0)
        return f"{m.group(1)}{mo}월 {d}일"

    # 12/23 같은 월/일 표기와 12.23. 처럼 마침표로 닫은 표기만 바꾼다(소수 3.14는 그대로).
    s = re.sub(r"(^|[^\d])(\d{1,2})\s*/\s*(\d{1,2})(?!\d)(?!\s*%)(?!\s*\.\d)", _md, s)
    s = re.sub(r"(^|[^\d])(\d{1,2})\.(\d{1,2})\.(?!\d)", _md, s)
    s = re.sub(r"\s*[·•]\s*", ", ", s)
    s = re.sub(r"\s*,\s*", ", ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


async def _edge_tts_audio(text: str) -> bytes:
    comm = _EDGE_TTS.Communicate(
        text,
        EDGE_TTS_VOICE,
        rate=EDGE_TTS_RATE,
        pitch=EDGE_TTS_PITCH,
        volume=EDGE_TTS_VOLUME,
    )
    buf = bytearray()
    async for chunk in comm.stream():
        if isinstance(chunk, dict) and chunk.get("type") == "audio" and chunk.get("data"):
            buf.extend(chunk["data"])
    return bytes(buf)


def _tts_synthesize(text: str) -> bytes:
    """한국어 텍스트를 MP3 바이트로 합성한다. (테스트에서 바꿔 끼울 수 있게 분리)"""
    errors = []
    if _EDGE_TTS is not None:
        try:
            audio = asyncio.run(asyncio.wait_for(_edge_tts_audio(text), timeout=12))
            if audio:
                return audio
            errors.append("edge-tts: 빈 응답")
        except Exception as exc:  # 외부 음성 서비스 오류 → 다음 보조로 넘어간다
            errors.append(f"edge-tts: {exc}")
    if _GTTS is not None:
        try:
            buf = io.BytesIO()
            _GTTS(text=text, lang="ko").write_to_fp(buf)
            audio = buf.getvalue()
            if audio:
                return audio
            errors.append("gTTS: 빈 응답")
        except Exception as exc:
            errors.append(f"gTTS: {exc}")
    raise RuntimeError("; ".join(errors) or "사용할 수 있는 서버 TTS가 없습니다.")


def _tts_json(message: str, status: int) -> Response:
    resp = Response(
        json.dumps({"ok": False, "error": message}, ensure_ascii=False),
        mimetype="application/json",
        status=status,
    )
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _tts_text_from_request() -> str:
    """GET ?text=... 또는 POST JSON {"text": ...}에서 읽을 글자를 꺼내 다듬는다."""
    if request.method == "GET":
        raw = request.args.get("text")
    else:
        payload = request.get_json(silent=True)
        raw = payload.get("text") if isinstance(payload, dict) else None
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", str(raw or ""))
    return re.sub(r"\s+", " ", text).strip()


@app.route("/api/tts", methods=["GET", "POST"])
def api_tts():
    """speechSynthesis가 아이폰에서 안 나올 때 브라우저가 부르는 서버 소리 읽기.

    GET /api/tts?text=... 는 iOS <audio>가 클릭 순간 바로 재생할 수 있게 하고
    브라우저 캐시(Cache-Control: public, max-age=86400)를 허용한다.
    POST JSON({"text": ...})도 같은 400자 제한·메모리 캐시로 지원한다.
    """
    raw_text = _tts_text_from_request()
    if not raw_text:
        return _tts_json("읽을 내용이 없어요.", 400)
    if len(raw_text) > TTS_MAX_CHARS:
        return _tts_json(f"한 번에 {TTS_MAX_CHARS}자까지 읽을 수 있어요.", 413)
    if not tts_engines():
        return _tts_json("지금은 서버 소리 읽기를 쓸 수 없어요.", 503)

    text = naturalize_tts_text(raw_text)
    if not text:
        return _tts_json("읽을 내용이 없어요.", 400)
    key = hashlib.sha1(text.encode("utf-8")).hexdigest()
    with _TTS_LOCK:
        audio = _TTS_CACHE.get(key)
        if audio is not None:
            _TTS_CACHE.move_to_end(key)
    if audio is None:
        try:
            audio = _tts_synthesize(text)
        except Exception as exc:  # 네트워크·외부 서비스 오류 → 브라우저가 안내 토스트를 띄운다
            app.logger.warning("서버 TTS 합성 실패: %s", exc)
            return _tts_json("지금은 서버 소리 읽기를 쓸 수 없어요.", 503)
        if not audio:
            return _tts_json("지금은 서버 소리 읽기를 쓸 수 없어요.", 503)
        with _TTS_LOCK:
            _TTS_CACHE[key] = audio
            while len(_TTS_CACHE) > TTS_CACHE_MAX:
                _TTS_CACHE.popitem(last=False)

    # iOS Safari는 <audio>를 재생할 때 Range(bytes=0-1) 요청을 먼저 보낸다.
    # send_file(conditional=True)로 byte-range(206)를 지원해야 바로 재생된다.
    resp = send_file(io.BytesIO(audio), mimetype="audio/mpeg", conditional=True)
    resp.headers["Cache-Control"] = "public, max-age=86400" if request.method == "GET" else "no-store"
    return resp


@app.route("/healthz")
def healthz():
    snap = load_snapshot()
    status = data_status()
    payload = {
        "ok": snap is not None,
        "week_start": status.get("week_start"),
        "age_days": status.get("age_days"),
        "stale": status.get("stale"),
        "categories": len((snap or {}).get("categories") or {}),
        "questions": len((snap or {}).get("questions") or {}),
        "scam_news": len(load_scam_news().get("items") or []),
        "scam_news_updated_at": load_scam_news().get("updated_at"),
        "tts_server": bool(tts_engines()),
        "tts_engines": tts_engines(),
        "tts_max_chars": TTS_MAX_CHARS,
    }
    return Response(json.dumps(payload, ensure_ascii=False), mimetype="application/json",
                    status=200 if snap is not None else 503)


@app.route("/robots.txt")
def robots():
    body = "User-agent: *\nAllow: /\nDisallow: /api/\n\nSitemap: " + SITE_URL + "/sitemap.xml\n"
    return Response(body, mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap():
    snap = load_snapshot() or {}
    urls: list[tuple[str, str]] = [("/", "1.0"), ("/scam-guide", "0.9"), ("/glossary", "0.6"), ("/about", "0.5")]
    for key, c in (snap.get("categories") or {}).items():
        urls.append((f"/category/{key}", "0.9"))
    for slug, q in (snap.get("questions") or {}).items():
        if q.get("status") == "active":
            urls.append((f"/question/{slug}", "0.8"))
    for slug in (snap.get("brands") or {}):
        urls.append((f"/brand/{quote(slug)}", "0.5"))
    lastmod = (snap.get("meta") or {}).get("week_start") or date.today().isoformat()
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for path, prio in urls:
        parts.append(f"  <url><loc>{SITE_URL}{path}</loc><lastmod>{lastmod}</lastmod><priority>{prio}</priority></url>")
    parts.append("</urlset>")
    return Response("\n".join(parts), mimetype="application/xml")


# ---------------------------------------------------------------------------
# 오류 화면
# ---------------------------------------------------------------------------
@app.errorhandler(404)
def not_found(_e):
    return render_template(
        "error.html", page_title=f"찾을 수 없어요 | {SITE_NAME}", no_index=True,
        code=404, heading="찾으시는 화면을 찾지 못했어요",
        message="주소가 바뀌었거나 없는 이름이에요. 아래에서 다시 찾아보세요.",
        hint="검색 창에 궁금한 말을 적거나, 홈으로 돌아가 분류를 골라 주세요.",
    ), 404


@app.errorhandler(500)
def server_error(_e):
    return render_template(
        "error.html", page_title=f"잠시 문제가 생겼어요 | {SITE_NAME}", no_index=True,
        code=500, heading="잠시 문제가 생겼어요",
        message="화면을 그리는 중에 문제가 생겼어요. 잠시 뒤에 다시 눌러 주세요.",
        hint="문제가 계속되면 홈으로 돌아가 다시 시도해 주세요.",
    ), 500


@app.errorhandler(503)
def service_unavailable(_e):
    return render_template(
        "error.html", page_title=f"자료를 불러오지 못했어요 | {SITE_NAME}", no_index=True,
        code=503, heading="자료를 불러오지 못했어요",
        message="GenRank.com 자료 파일을 읽지 못했어요. 서버에 data/genrank-snapshot.json이 있는지 확인해 주세요.",
        hint="관리자: python scripts/fetch_genrank.py 를 실행하면 자료를 다시 받아 옵니다.",
    ), 503


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    host = os.environ.get("HOST", "127.0.0.1")
    app.run(host=host, port=port, debug=bool(os.environ.get("FLASK_DEBUG")))
