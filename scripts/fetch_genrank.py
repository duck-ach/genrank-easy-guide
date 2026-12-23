#!/usr/bin/env python3
"""GenRank.com API v2 스냅샷 수집 스크립트.

'손주처럼 쉬운 AI 안내소' 프로토타입이 화면에 보여 줄 자료를 GenRank.com API v2에서
받아 와 data/genrank-snapshot.json 에 저장합니다.

- API 키는 환경변수 GENRANK_API_KEY 또는 프로젝트 루트의 .env 파일에서만 읽습니다.
  (소스코드, HTML, README, 커밋 대상 파일에는 절대 쓰지 않습니다.)
- 하루 호출 한도가 있으므로, 이미 받아 둔 응답은 data/raw/ 에 캐시하고 ETag(If-None-Match)를
  보내 바뀐 것만 다시 받습니다. 429(RATE_LIMITED / QUOTA_EXCEEDED)는 Retry-After 만큼 기다립니다.
- 사용법:
    python scripts/fetch_genrank.py            # 없는 것만 받고 스냅샷을 다시 만듦
    python scripts/fetch_genrank.py --build   # API 호출 없이 스냅샷만 다시 만듦
    python scripts/fetch_genrank.py --force   # 캐시가 있어도 다시 확인(ETag -> 304 가능)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
SNAPSHOT_PATH = ROOT / "data" / "genrank-snapshot.json"
ETAG_PATH = RAW_DIR / "etag.json"
LOG_PATH = RAW_DIR / "fetch-log.json"

API_BASE = "https://www.genrank.com/api/v2"
SITE_BASE = "https://www.genrank.com"
KST = timezone(timedelta(hours=9))

# ---------------------------------------------------------------------------
# 보여 줄 카테고리(생활 밀착 11개)와 질문 선택
# ---------------------------------------------------------------------------
CATEGORIES = [
    {
        "key": "services-financial-banks",
        "group": "money",
        "group_label": "돈",
        "easy_name": "은행·뱅킹",
        "easy_desc": "통장, 예금·적금, 모임통장을 만들 때 AI가 먼저 말하는 은행이에요.",
    },
    {
        "key": "services-financial-payments",
        "group": "money",
        "group_label": "돈",
        "easy_name": "간편결제",
        "easy_desc": "휴대폰으로 돈을 보내거나 물건값을 낼 때 쓰는 서비스예요.",
    },
    {
        "key": "services-financial-creditcards",
        "group": "money",
        "group_label": "돈",
        "easy_name": "신용·체크카드",
        "easy_desc": "카드를 고를 때 AI가 추천하는 카드와 혜택이에요.",
    },
    {
        "key": "services-financial-insurance",
        "group": "money",
        "group_label": "돈",
        "easy_name": "보험",
        "easy_desc": "암보험, 자동차보험, 실손보험 같은 보험사를 고를 때의 AI 추천이에요.",
    },
    {
        "key": "services-financial-loans",
        "group": "money",
        "group_label": "돈",
        "easy_name": "대출",
        "easy_desc": "은행 대출, 전세대출, 주택담보대출을 알아볼 때 AI가 말하는 곳이에요.",
    },
    {
        "key": "services-telecom-mobile",
        "group": "telecom",
        "group_label": "통신",
        "easy_name": "이동통신",
        "easy_desc": "SK텔레콤·KT·LG유플러스 같은 통신사를 고를 때의 AI 추천이에요.",
    },
    {
        "key": "services-telecom-mvno",
        "group": "telecom",
        "group_label": "통신",
        "easy_name": "알뜰폰",
        "easy_desc": "요금이 더 싼 알뜰폰 통신사를 고를 때의 AI 추천이에요.",
    },
    {
        "key": "services-telecom-internet",
        "group": "telecom",
        "group_label": "통신",
        "easy_name": "인터넷·IPTV",
        "easy_desc": "집 인터넷과 TV(IPTV)를 설치할 때 AI가 말하는 통신사예요.",
    },
    {
        "key": "software-health-telemedicine",
        "group": "health",
        "group_label": "건강",
        "easy_name": "비대면 진료·병원 예약",
        "easy_desc": "집에서 진료받거나 병원 예약·접수를 할 때 쓰는 앱이에요.",
    },
    {
        "key": "services-health-checkup",
        "group": "health",
        "group_label": "건강",
        "easy_name": "건강검진",
        "easy_desc": "건강검진을 받을 곳을 고를 때 AI가 추천하는 검진센터예요.",
    },
    {
        "key": "services-health",
        "group": "health",
        "group_label": "건강",
        "easy_name": "병원·의료 서비스",
        "easy_desc": "노안·백내장·무릎·전립선처럼 어르신이 자주 찾는 진료과를 중심으로 모았어요.",
        "question_filter": [
            "health-ophthalmology-best-presbyopia",
            "eye-clinics-cataract-surgery-ko",
            "health-ophthalmology-best-retina-glaucoma",
            "health-ent-best-general-4",
            "health-orthopedics-best-joint-treatment",
            "health-orthopedics-best-fracture-rehabilitation",
            "health-urology-best-general",
            "health-dental-best-implant-3",
            "healthcare-best-cerebrovascular",
            "healthcare-best-heart",
            "healthcare-best-university-hospital",
            "health-mental-best-depression-anxiety-3",
        ],
    },
]

REQUESTS = [
    ("runs", "/runs", {"language": "ko", "weeks": 4}),
]


def load_api_key() -> str:
    """환경변수 우선, 없으면 프로젝트 루트 .env 에서 읽는다."""
    key = os.environ.get("GENRANK_API_KEY", "").strip()
    if key:
        return key
    env_path = ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == "GENRANK_API_KEY":
                return v.strip().strip('"').strip("'")
    return ""


class Client:
    def __init__(self, key: str, min_interval: float = 2.2, quiet: bool = False):
        self.key = key
        self.min_interval = min_interval
        self.quiet = quiet
        self.last_call = 0.0
        self.calls = 0
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        self.etags = json.loads(ETAG_PATH.read_text()) if ETAG_PATH.exists() else {}
        self.log = json.loads(LOG_PATH.read_text()) if LOG_PATH.exists() else []
        self.quota = {}

    def _save_state(self):
        ETAG_PATH.write_text(json.dumps(self.etags, ensure_ascii=False, indent=0))
        LOG_PATH.write_text(json.dumps(self.log, ensure_ascii=False, indent=1))

    def get(self, path: str, params: dict | None = None):
        """GET 요청. 캐시 파일명·ETag는 경로+파라미터로 정해진다. 304면 None."""
        params = params or {}
        cache_key = path + "?" + urllib.parse.urlencode(sorted(params.items()))
        cache_file = RAW_DIR / (cache_key.replace("/", "_").replace("?", "__").replace("&", "_").replace("=", "-") + ".json")
        url = API_BASE + path + "?" + urllib.parse.urlencode(params)

        # 분당 한도(30회)를 넘지 않도록 간격을 둔다.
        wait = self.min_interval - (time.time() - self.last_call)
        if wait > 0:
            time.sleep(wait)

        headers = {
            "Authorization": f"Bearer {self.key}",
            "User-Agent": "GenRankContestPrototype/1.0 (easy-ai-guide; contact: contest entry 0568)",
            "Accept": "application/json",
        }
        if cache_file.exists() and self.etags.get(cache_key):
            headers["If-None-Match"] = self.etags[cache_key]

        attempt = 0
        while True:
            attempt += 1
            req = urllib.request.Request(url, headers=headers)
            self.last_call = time.time()
            self.calls += 1
            try:
                with urllib.request.urlopen(req, timeout=40) as resp:
                    body = resp.read()
                    self.quota = {
                        "minute_limit": resp.headers.get("X-RateLimit-Limit"),
                        "minute_remaining": resp.headers.get("X-RateLimit-Remaining"),
                        "day_limit": resp.headers.get("X-Quota-Limit"),
                        "day_remaining": resp.headers.get("X-Quota-Remaining"),
                        "month_limit": resp.headers.get("X-Quota-Month-Limit"),
                        "month_remaining": resp.headers.get("X-Quota-Month-Remaining"),
                    }
                    data = json.loads(body)
                    cache_file.write_bytes(body)
                    etag = resp.headers.get("ETag")
                    if etag:
                        self.etags[cache_key] = etag
                    self.log.append({"at": datetime.now(KST).isoformat(timespec="seconds"), "path": url, "status": 200,
                                     "day_remaining": self.quota.get("day_remaining")})
                    self._save_state()
                    if not self.quiet:
                        print(f"  [200] {path} {params} (day left {self.quota.get('day_remaining')})")
                    return data
            except urllib.error.HTTPError as e:
                status = e.code
                body_text = e.read().decode("utf-8", "replace")
                if status == 304 and cache_file.exists():
                    self.log.append({"at": datetime.now(KST).isoformat(timespec="seconds"), "path": url, "status": 304})
                    self._save_state()
                    if not self.quiet:
                        print(f"  [304] {path} {params} (바뀐 것 없음)")
                    return None
                retry_after = 0
                try:
                    err = json.loads(body_text)
                    retry_after = int(err.get("retry_after_seconds") or e.headers.get("Retry-After") or 0)
                    code = err.get("code")
                except Exception:
                    code = None
                self.log.append({"at": datetime.now(KST).isoformat(timespec="seconds"), "path": url, "status": status, "code": code})
                self._save_state()
                if status == 429 and attempt <= 2:
                    wait_s = max(retry_after, 5) + 1
                    if code == "QUOTA_EXCEEDED":
                        print(f"  [429 QUOTA_EXCEEDED] 한도가 다 써서 더 받을 수 없습니다: {body_text[:200]}")
                        raise SystemExit(2)
                    print(f"  [429 {code}] {wait_s}초 쉬었다 다시 시도합니다.")
                    time.sleep(wait_s)
                    continue
                if status == 503 and attempt <= 2:
                    wait_s = max(retry_after, 5) + 1
                    print(f"  [503] {wait_s}초 쉬었다 다시 시도합니다.")
                    time.sleep(wait_s)
                    continue
                print(f"  [{status}] {path} {params}: {body_text[:300]}")
                return None
            except Exception as e:  # 네트워크 오류
                if attempt <= 2:
                    print(f"  [net error] {e!r}. 5초 뒤 다시 시도합니다.")
                    time.sleep(5)
                    continue
                self.log.append({"at": datetime.now(KST).isoformat(timespec="seconds"), "path": url, "status": 0, "error": repr(e)})
                self._save_state()
                print(f"  [net error] {path}: {e!r}")
                return None


def cache_file_for(path: str, params: dict) -> Path:
    cache_key = path + "?" + urllib.parse.urlencode(sorted(params.items()))
    return RAW_DIR / (cache_key.replace("/", "_").replace("?", "__").replace("&", "_").replace("=", "-") + ".json")


def load_cached(path: str, params: dict):
    f = cache_file_for(path, params)
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def fetch_all(client: Client | None, force: bool = False, build_only: bool = False):
    """필요한 API를 모두 부른다. client 가 None 이면 --build 모드(캐시만 사용)."""
    # 1) runs
    runs_params = {"language": "ko", "weeks": 4}
    if client and (force or not cache_file_for("/runs", runs_params).exists()):
        client.get("/runs", runs_params)

    # 2) 카테고리별 순위 + 질문
    for cat in CATEGORIES:
        key = cat["key"]
        r_params = {"language": "ko", "limit": 50}
        q_params = {"language": "ko", "limit": 200}
        if client and (force or not cache_file_for(f"/categories/{key}/rankings", r_params).exists()):
            client.get(f"/categories/{key}/rankings", r_params)
        if client and (force or not cache_file_for(f"/categories/{key}/questions", q_params).exists()):
            client.get(f"/categories/{key}/questions", q_params)

    # 3) 질문별 결과
    for cat in CATEGORIES:
        key = cat["key"]
        q_data = load_cached(f"/categories/{key}/questions", {"language": "ko", "limit": 200})
        if not q_data:
            continue
        slugs = [q["slug"] for q in q_data.get("questions", []) if q.get("status") == "active"]
        if cat.get("question_filter"):
            wanted = set(cat["question_filter"])
            slugs = [s for s in slugs if s in wanted] + [s for s in cat["question_filter"] if s not in slugs]
        for slug in slugs:
            params = {"language": "ko"}
            if client and (force or not cache_file_for(f"/questions/{slug}/results", params).exists()):
                client.get(f"/questions/{slug}/results", params)

    if client and client.calls and not client.quiet:
        print(f"이번 실행에서 API를 {client.calls}번 불렀습니다. 남은 일일 한도: {client.quota.get('day_remaining')}")


def build_snapshot():
    runs = load_cached("/runs", {"language": "ko", "weeks": 4}) or {}
    run_list = runs.get("runs", [])
    latest_completed = None
    for r in run_list:
        if r.get("status") == "completed" and r.get("scope") == "national":
            latest_completed = r
            break
    if latest_completed is None and run_list:
        latest_completed = run_list[0]

    categories = {}
    questions = {}
    brand_index = {}

    for cat in CATEGORIES:
        key = cat["key"]
        rankings = load_cached(f"/categories/{key}/rankings", {"language": "ko", "limit": 50})
        qlist = load_cached(f"/categories/{key}/questions", {"language": "ko", "limit": 200})
        if not rankings or not qlist:
            print(f"  ! {key}: 캐시가 없어 건너뜁니다.")
            continue

        rows = []
        for r in rankings.get("rankings", []):
            rows.append({
                "id": r.get("id"), "slug": r.get("slug"), "name": r.get("name"),
                "rank": r.get("rank"), "previous_rank": r.get("previous_rank"), "score": r.get("score"),
            })
            b = brand_index.setdefault(r["slug"], {"slug": r["slug"], "name": r["name"], "id": r.get("id"), "rankings": [], "questions": []})
            b["rankings"].append({"category": key, "rank": r.get("rank"), "previous_rank": r.get("previous_rank"), "total": rankings.get("total")})

        q_rows = []
        for q in qlist.get("questions", []):
            if cat.get("question_filter") and q["slug"] not in cat["question_filter"]:
                continue
            q_rows.append({
                "slug": q["slug"], "text": q.get("text"), "status": q.get("status"),
                "intent": q.get("intent"), "topic": q.get("topic"),
                "weeks_measured": q.get("weeks_measured"), "first_measured_week": q.get("first_measured_week"),
                "score": (q.get("rank") or {}).get("score"),
                "replaced_by": q.get("replaced_by"),
            })
            # 질문 결과 캐시가 있으면 합친다.
            res = load_cached(f"/questions/{q['slug']}/results", {"language": "ko"})
            if res and res.get("responses"):
                models = {m["model_id"]: m for m in res.get("models", [])}
                responses = []
                mention = {}
                for rp in res.get("responses", []):
                    m = models.get(rp.get("model_id"), {})
                    text = rp.get("response_text") or ""
                    responses.append({
                        "model_id": rp.get("model_id"),
                        "model_name": m.get("name") or rp.get("model_id"),
                        "provider": m.get("provider"),
                        "status": rp.get("status"),
                        "measured_at": rp.get("measured_at"),
                        "response_text": text[:12000],
                        "entities": [{"slug": e.get("slug"), "name": e.get("name"), "rank": e.get("rank")} for e in (rp.get("entities") or [])],
                        "citations": [{"url": c.get("url"), "domain": c.get("domain"), "title": c.get("title")} for c in (rp.get("citations") or [])][:8],
                    })
                    for e in (rp.get("entities") or []):
                        ent = mention.setdefault(e.get("slug"), {"slug": e.get("slug"), "name": e.get("name"), "models": [], "ranks": []})
                        ent["models"].append(m.get("name") or rp.get("model_id"))
                        ent["ranks"].append(e.get("rank"))
                mention_list = []
                for slug, ent in mention.items():
                    ranks = [x for x in ent["ranks"] if isinstance(x, (int, float))]
                    mention_list.append({
                        "slug": slug, "name": ent["name"],
                        "model_count": len(set(ent["models"])),
                        "models": sorted(set(ent["models"])),
                        "best_rank": min(ranks) if ranks else None,
                        "avg_rank": round(sum(ranks) / len(ranks), 2) if ranks else None,
                        "mentioned_by": len(set(ent["models"])),
                    })
                    b = brand_index.setdefault(slug, {"slug": slug, "name": ent["name"], "id": None, "rankings": [], "questions": []})
                    b["questions"].append({"slug": q["slug"], "text": q.get("text"), "category": key,
                                           "model_count": len(set(ent["models"])), "best_rank": min(ranks) if ranks else None})
                mention_list.sort(key=lambda x: (-x["model_count"], x["best_rank"] if x["best_rank"] else 99, x["avg_rank"] if x["avg_rank"] else 99))
                questions[q["slug"]] = {
                    "slug": q["slug"], "text": q.get("text"), "status": q.get("status"),
                    "intent": q.get("intent"), "topic": q.get("topic"),
                    "categories": [key],
                    "week_start": res.get("week_start"),
                    "methodology_version": res.get("methodology_version"),
                    "models": res.get("models", []),
                    "responses": responses,
                    "entities": res.get("entities", []),
                    "mention_summary": mention_list,
                    "cells_window": {"from_week": (res.get("cells_4w") or {}).get("from_week"), "to_week": (res.get("cells_4w") or {}).get("to_week")},
                    "source_url": f"{SITE_BASE}/ko-kr/q/{q['slug']}",
                }

        categories[key] = {
            "key": key,
            "name_ko": rankings.get("category", {}).get("name_ko") or qlist.get("category", {}).get("name_ko"),
            "name_en": rankings.get("category", {}).get("name_en"),
            "group": cat["group"], "group_label": cat["group_label"],
            "easy_name": cat["easy_name"], "easy_desc": cat["easy_desc"],
            "week_start": rankings.get("week_start"),
            "previous_week": rankings.get("previous_week"),
            "methodology_version": rankings.get("methodology_version"),
            "total_brands": rankings.get("total"),
            "rankings": rows,
            "questions": q_rows,
            "total_questions_in_api": qlist.get("total"),
            "source_url": f"{SITE_BASE}/ko-kr/c/{key}",
        }

    snapshot = {
        "meta": {
            "service": "손주처럼 쉬운 AI 안내소",
            "source": "GenRank.com",
            "source_url": SITE_BASE,
            "api_base": API_BASE,
            "api_docs": "https://www.genrank.com/api/v2/docs.md",
            "language": "ko",
            "generated_at": datetime.now(KST).isoformat(timespec="seconds"),
            "week_start": latest_completed.get("week_start") if latest_completed else None,
            "run": latest_completed,
            "runs": run_list,
            "methodology_version": ((runs.get("meta") or {}).get("methodology_version")
                                    or next((c.get("methodology_version") for c in categories.values() if c.get("methodology_version")), None)),
            "category_count": len(categories),
            "question_count": len(questions),
            "brand_count": len(brand_index),
            "attribution": "출처: GenRank.com (측정 주 · 주간 에디션 기준)",
        },
        "categories": categories,
        "questions": questions,
        "brands": brand_index,
    }
    SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_PATH.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1))
    print(f"스냅샷 저장: {SNAPSHOT_PATH} (카테고리 {len(categories)}개, 질문 {len(questions)}개, 브랜드 {len(brand_index)}개)")
    print(f"측정 주: {snapshot['meta']['week_start']} / 방법론 v{snapshot['meta']['methodology_version']}")
    return snapshot


def main():
    ap = argparse.ArgumentParser(description="GenRank.com API v2 스냅샷 수집")
    ap.add_argument("--build", action="store_true", help="API를 부르지 않고 캐시로 스냅샷만 다시 만듦")
    ap.add_argument("--force", action="store_true", help="캐시가 있어도 ETag로 다시 확인")
    ap.add_argument("--interval", type=float, default=float(os.environ.get("GENRANK_MIN_INTERVAL", "2.2")),
                    help="API 호출 사이 최소 간격(초). 기본 2.2초(분당 30회 한도 보호)")
    args = ap.parse_args()

    if args.build:
        build_snapshot()
        return

    key = load_api_key()
    if not key:
        print("GENRANK_API_KEY가 없습니다. 환경변수나 프로젝트 루트의 .env 파일에 넣어 주세요(.env.example 참고).")
        sys.exit(1)
    client = Client(key, min_interval=args.interval)
    fetch_all(client, force=args.force)
    build_snapshot()


if __name__ == "__main__":
    main()
