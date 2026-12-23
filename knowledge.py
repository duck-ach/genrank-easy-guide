"""쉬운 말 사전·사기 주의 지식(knowledge.json)을 읽어 쓰는 도우미."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KNOWLEDGE_PATH = ROOT / "data" / "knowledge.json"

_cache: dict | None = None


def load_knowledge() -> dict:
    global _cache
    if _cache is None:
        _cache = json.loads(KNOWLEDGE_PATH.read_text(encoding="utf-8"))
    return _cache


def scam_type_by_id(k: dict, sid: str | None) -> dict | None:
    if not sid:
        return None
    for s in k.get("scam_types", []):
        if s["id"] == sid:
            return s
    return None


def public_phone_by_number(k: dict, number: str) -> dict | None:
    digits = "".join(c for c in number if c.isdigit())
    for p in k.get("public_phones", []):
        if "".join(c for c in p["number"] if c.isdigit()) == digits:
            return p
    return None


def phone_parts(label: str | None, number: str | None) -> dict:
    """전화 버튼에 쓸 이름과 번호. label에 번호가 이미 들어 있으면(예: ‘경찰 112’)
    이름에서 번호를 떼어 내 ‘경찰 112’처럼 번호가 한 번만 찍히게 한다."""
    label = (label or "").strip()
    number = (number or "").strip()
    digits = "".join(c for c in number if c.isdigit())
    compact = "".join(c for c in label if c.isalnum()).lower()
    if digits and digits in compact:
        name = label.replace(number, " ").strip() if number else label
        if digits in "".join(c for c in name if c.isdigit()):
            name = name.replace(digits, " ").strip()
        name = name.strip(" -·:/")
        return {"name": name, "number": number, "has_name": bool(name)}
    return {"name": label, "number": number, "has_name": bool(label)}


def phone_display(label: str | None, number: str | None) -> str:
    """텍스트용 전화 표기 — 번호가 한 번만 나오게 한다."""
    p = phone_parts(label, number)
    return f"{p['name']} {p['number']}".strip()


def category_guide(k: dict, key: str | None) -> dict:
    base = (k.get("categories") or {}).get(key or "", {})
    return {
        "cautions": base.get("cautions", []),
        "check": base.get("check", []),
        "never": base.get("never", []),
        "scam_type": base.get("scam_type"),
    }


def _norm(s: str) -> str:
    return (s or "").strip().lower().replace(" ", "")


def resolve_brand(k: dict, slug: str, name: str | None = None) -> tuple[dict | None, str | None]:
    """브랜드 KB 찾기: slug 정확히 → 이름/슬러그 접두 규칙(가족) 순.

    반환: (정보 dict, KB 키) 또는 (None, None).
    """
    brands = k.get("brands", {})
    if slug in brands:
        return brands[slug], slug
    candidates = [_norm(name or ""), _norm(slug)]
    for fam in k.get("families", []):
        target = fam.get("target")
        if target not in brands:
            continue
        for prefix in fam.get("prefixes", []):
            p = _norm(prefix)
            for c in candidates:
                if c and c.startswith(p):
                    return brands[target], target
    return None, None


def brand_guide(k: dict, slug: str, name: str | None, category_key: str | None) -> dict:
    """브랜드 페이지에 보여 줄 주의 정보를 브랜드 KB + 카테고리 기본값으로 합친다."""
    info, matched_key = resolve_brand(k, slug, name)
    cat = category_guide(k, category_key)
    out = {
        "has_entry": info is not None,
        "matched_key": matched_key,
        "display_name": (info or {}).get("name") or name or slug,
        "kind": (info or {}).get("kind"),
        "one_line": (info or {}).get("one_line"),
        "phones": list((info or {}).get("phones", [])),
        "cautions": list((info or {}).get("cautions", [])) or list(cat["cautions"]),
        "check": list((info or {}).get("check", [])) or list(cat["check"]),
        "never": list((info or {}).get("never", [])) or list(cat["never"]),
        "scam_type": cat["scam_type"],
    }
    return out


def all_phones_for_numbers(k: dict, numbers: list[str]) -> list[dict]:
    out = []
    for n in numbers:
        p = public_phone_by_number(k, n)
        if p:
            out.append(p)
    return out
