#!/usr/bin/env python3
"""최신 사기·해킹·개인정보유출 뉴스 갱신 스크립트.

'손주처럼 쉬운 AI 안내소' 첫 화면에 띄우는 data/scam-news.json 을 갱신합니다.

- Google 뉴스 RSS(한국어)에서 최근 보이스피싱·스미싱·해킹·개인정보유출 기사를 모읍니다.
  (API 키 없이 공개 RSS만 씁니다. 서버가 직접 부르지 않고 이 스크립트로 파일만 갱신합니다.)
- 손으로 확인해 적은 항목(curated: true)은 그대로 두고, 새로 찾은 기사만
  '자동 수집' 항목(curated: false)으로 더합니다. 자동 항목에는 유형에 맞는
  '내 대처법 3줄'과 한 줄 요약을 규칙으로 붙입니다.
- 인터넷에 연결하지 못하면 기존 파일을 그대로 두고 안내만 합니다.

사용법:
    python3 scripts/fetch_scam_news.py             # RSS를 받아 data/scam-news.json 갱신
    python3 scripts/fetch_scam_news.py --dry-run   # 파일을 쓰지 않고 새 후보만 미리 보기
    python3 scripts/fetch_scam_news.py --offline   # 네트워크 없이 지금 파일만 점검
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NEWS_PATH = ROOT / "data" / "scam-news.json"
KST = timezone(timedelta(hours=9))

QUERIES = [
    '"보이스피싱" OR "스미싱" OR "개인정보 유출" when:{days}d',
    '"해킹" "개인정보" when:{days}d',
]

CORE_WORDS = ["보이스피싱", "스미싱", "피싱", "해킹", "유출", "침해"]
SKIP_WORDS = ["간담회", "캠페인", "교육", "기고", "협약", "송환", "현장점검", "예방 성과", "성과 나누"]

ACTION_RULES = {
    "스미싱": [
        "문자 속 링크는 누르지 말고, 택배·범칙금은 공식 앱이나 홈페이지에서 직접 확인하세요.",
        "문자로 연결된 가짜 결제창에 카드번호·보안코드(CVC)·인증번호를 입력하지 마세요.",
        "돈이 빠져나갔다면 바로 카드사에 전화해 카드를 멈추고, 112 또는 금감원 1332에 신고하세요.",
    ],
    "보이스피싱": [
        "검찰·경찰·금감원은 전화로 돈을 보내거나 현금·수표를 넘기라고 하지 않아요. 전화를 바로 끊으세요.",
        "“비밀로 하세요”, “숙박업소로 가 있으세요”라고 하면 100% 사기예요. 가족이나 112에 바로 알리세요.",
        "돈을 보냈다면 지체 없이 112와 은행에 알려 계좌 지급정지를 요청하세요.",
    ],
    "개인정보유출": [
        "내가 가입한 서비스인지 확인하고, 공식 앱·홈페이지에서 비밀번호를 바꾸세요.",
        "‘정산금·환불·보상금’을 말하며 보낸 링크는 누르지 말고 공식 고객센터에 전화해 확인하세요.",
        "모르는 결제나 출금이 있는지 통장·카드 내역을 확인하고, 있으면 112·1332에 신고하세요.",
    ],
    "사기 주의": [
        "모르는 번호나 문자의 링크는 누르지 말고, 공식 홈페이지·공식 고객센터에서 직접 확인하세요.",
        "돈을 보내거나 비밀번호·인증번호를 알려 달라는 말은 100% 사기로 생각하세요.",
        "이미 돈을 보냈다면 112와 은행에 바로 알려 계좌 지급정지를 요청하세요.",
    ],
}

KIND_SLUG = {"스미싱": "smishing", "보이스피싱": "voice-phishing", "개인정보유출": "leak", "사기 주의": "scam"}


# ---------------------------------------------------------------------------
# 도우미
# ---------------------------------------------------------------------------
def now_kst() -> datetime:
    return datetime.now(KST)


def parse_date(value: str | None) -> date | None:
    try:
        return date.fromisoformat((value or "")[:10])
    except ValueError:
        return None


def norm_title(title: str) -> str:
    t = (title or "").lower()
    t = re.sub(r"\(종합\)|\[종합\]|\[단독\]|\(1보\)|\(2보\)", "", t)
    t = re.sub(r"[^0-9a-z가-힣]", "", t)
    return t


def norm_url(url: str | None) -> str:
    return (url or "").strip().split("#")[0].split("?")[0].rstrip("/")


def classify(title: str) -> str:
    t = title or ""
    if "스미싱" in t:
        return "스미싱"
    if any(w in t for w in ("보이스피싱", "전화금융사기", "피싱")):
        return "보이스피싱"
    if any(w in t for w in ("유출", "해킹", "침해")):
        return "개인정보유출"
    return "사기 주의"


def clean_title(title: str, outlet: str) -> str:
    t = (title or "").strip()
    if outlet and t.endswith(" - " + outlet):
        t = t[: -(len(outlet) + 3)].strip()
    return t


def clean_outlet(source_text: str | None, raw_title: str) -> str:
    if source_text:
        return source_text.strip()
    if " - " in raw_title:
        return raw_title.rsplit(" - ", 1)[1].strip()
    return "언론 보도"


# ---------------------------------------------------------------------------
# RSS 받기
# ---------------------------------------------------------------------------
def build_rss_url(query: str) -> str:
    params = {"q": query, "hl": "ko", "gl": "KR", "ceid": "KR:ko"}
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode(params)


def fetch_query(query: str, timeout: int = 15) -> list[dict]:
    req = urllib.request.Request(build_rss_url(query), headers={
        "User-Agent": "Mozilla/5.0 (compatible; GenRankContestPrototype/1.0)",
        "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.8",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    root = ET.fromstring(data)
    out = []
    for it in root.findall("./channel/item"):
        raw_title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        pub = (it.findtext("pubDate") or "").strip()
        src_el = it.find("source")
        outlet = clean_outlet(src_el.text if src_el is not None else None, raw_title)
        title = clean_title(raw_title, outlet)
        try:
            dt = parsedate_to_datetime(pub)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            d = dt.astimezone(KST).date().isoformat()
        except (TypeError, ValueError):
            d = now_kst().date().isoformat()
        if not title or not link:
            continue
        out.append({"title": title, "outlet": outlet, "url": link, "date": d})
    return out


def gather_candidates(days: int, timeout: int = 15) -> list[dict]:
    seen = set()
    rows: list[dict] = []
    for tpl in QUERIES:
        q = tpl.format(days=days)
        try:
            fetched = fetch_query(q, timeout=timeout)
        except Exception as exc:  # 한 쿼리가 실패해도 나머지는 계속
            print(f"  ! RSS 요청 실패 ({q}): {type(exc).__name__}: {exc}", file=sys.stderr)
            continue
        for r in fetched:
            if not any(w in r["title"] for w in CORE_WORDS):
                continue
            if any(w in r["title"] for w in SKIP_WORDS):
                continue
            key = norm_title(r["title"])
            if not key or key in seen:
                continue
            seen.add(key)
            r["kind"] = classify(r["title"])
            rows.append(r)
    rows.sort(key=lambda r: r["date"], reverse=True)
    return rows


def make_auto_item(cand: dict) -> dict:
    kind = cand["kind"]
    digest = hashlib.sha1((cand["title"] + "|" + cand["url"]).encode("utf-8")).hexdigest()[:8]
    return {
        "id": f"auto-{KIND_SLUG.get(kind, 'scam')}-{cand['date'].replace('-', '')}-{digest}",
        "date": cand["date"],
        "kind": kind,
        "title": cand["title"],
        "summary": f"{cand['outlet']} 보도에 나온 최신 {kind} 소식이에요. 자세한 내용은 아래 출처 기사에서 확인하세요.",
        "actions": list(ACTION_RULES.get(kind, ACTION_RULES["사기 주의"])),
        "source": {
            "outlet": cand["outlet"],
            "title": cand["title"],
            "url": cand["url"],
            "published": cand["date"],
        },
        "curated": False,
    }


# ---------------------------------------------------------------------------
# 합치기·저장
# ---------------------------------------------------------------------------
def load_news() -> dict:
    if not NEWS_PATH.exists():
        return {"updated_at": None, "note": "", "items": []}
    return json.loads(NEWS_PATH.read_text(encoding="utf-8"))


def merge_items(existing: list[dict], candidates: list[dict], days: int, max_items: int, today: date) -> tuple[list[dict], list[dict]]:
    items = [dict(it) for it in existing if isinstance(it, dict)]
    urls = {norm_url((it.get("source") or {}).get("url")) for it in items}
    titles = [norm_title(it.get("title", "")) for it in items]
    added: list[dict] = []
    for c in candidates:
        u = norm_url(c["url"])
        nt = norm_title(c["title"])
        if u and u in urls:
            continue
        if nt and any(kt and (nt in kt or kt in nt) for kt in titles):
            continue
        item = make_auto_item(c)
        items.append(item)
        added.append(item)
        urls.add(u)
        titles.append(nt)

    cutoff = today - timedelta(days=days)
    kept = []
    for it in items:
        if it.get("curated"):
            kept.append(it)
            continue
        d = parse_date(it.get("date"))
        if d is None or d < cutoff:
            continue
        kept.append(it)

    kept.sort(key=lambda it: (it.get("date") or "", 1 if it.get("curated") else 0), reverse=True)
    curated = [it for it in kept if it.get("curated")]
    auto = [it for it in kept if not it.get("curated")]
    room = max(0, max_items - len(curated))
    final = sorted(curated + auto[:room], key=lambda it: it.get("date") or "", reverse=True)
    return final, added


def print_overview(data: dict) -> None:
    items = data.get("items") or []
    print(f"data/scam-news.json · 갱신 {data.get('updated_at') or '—'} · {len(items)}건")
    for it in items:
        flag = "직접 확인" if it.get("curated") else "자동 수집"
        print(f"  - {it.get('date')} [{it.get('kind')}] {it.get('title')} ({flag})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="최신 사기·해킹·개인정보유출 뉴스로 data/scam-news.json 갱신")
    parser.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 새 후보만 보여 줍니다")
    parser.add_argument("--offline", action="store_true", help="네트워크를 쓰지 않고 현재 파일만 보여 줍니다")
    parser.add_argument("--days", type=int, default=14, help="최근 며칠 기사까지 끌어올지 (기본 14)")
    parser.add_argument("--max", type=int, default=8, help="최대 보관 건수 (기본 8, 직접 확인 항목은 항상 유지)")
    parser.add_argument("--timeout", type=int, default=15, help="RSS 요청 제한 시간(초)")
    args = parser.parse_args(argv)

    data = load_news()
    if args.offline:
        print_overview(data)
        return 0

    print(f"Google 뉴스 RSS에서 최근 {args.days}일 사기·해킹·유출 기사를 찾는 중…")
    candidates = gather_candidates(args.days, timeout=args.timeout)
    if not candidates:
        print("새 소식을 받지 못했어요. 기존 data/scam-news.json을 그대로 둡니다.")
        return 1

    today = now_kst().date()
    final, added = merge_items(data.get("items") or [], candidates, args.days, args.max, today)
    print(f"찾은 기사 {len(candidates)}건 · 새로 더한 기사 {len(added)}건 · 최종 {len(final)}건")
    for it in added[:10]:
        print(f"  + {it['date']} [{it['kind']}] {it['title']} ({it['source']['outlet']})")

    if args.dry_run:
        print("(--dry-run) 파일은 바꾸지 않았어요.")
        return 0

    data["items"] = final
    data["updated_at"] = now_kst().isoformat(timespec="seconds")
    data.setdefault("note", "웹 검색으로 확인한 한국의 최신 보이스피싱·스미싱·해킹·개인정보유출 보도를 쉬운 말로 줄인 자료입니다. 갱신: python3 scripts/fetch_scam_news.py")
    NEWS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"저장했어요: {NEWS_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
