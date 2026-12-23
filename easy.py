"""AI 답변을 어르신이 읽기 쉬운 한국어로 다듬는 규칙 기반 엔진.

- 마크다운·링크·표를 걷어내고,
- 어려운 용어를 쉬운 말로 바꾸고(용어사전), 조사를 맞춰 주고,
- 추천·주의가 담긴 핵심 문장만 골라 짧은 문장으로 보여 준다.
외부 LLM을 부르지 않고 서버 안에서 규칙만으로 동작한다.
"""
from __future__ import annotations

import re

# 문장이 아닌 안내문·질문 꼬리표는 버린다.
DROP_PATTERNS = [
    "알려주시겠어요", "알려주세요", "알려 주시겠어요", "궁금하신", "문의해 주세요", "문의해주세요",
    "더 정확한 추천", "아래 정보를", "아래 정보가", "어떤 정보를", "선호하는", "주로 이용하시는",
    "이용 중이신", "어떤 점이", "무엇을 도와드릴까요", "추가로 궁금한", "더 구체적으로",
]

CONNECTOR_REPLACE = [
    ("따라서", "그래서"), ("그러나", "하지만"), ("또한", "또"), ("즉,", "다시 말해"),
]

ENDINGS = [
    ("해 주시기 바랍니다", "해 주세요"), ("하시기 바랍니다", "하세요"), ("주시기 바랍니다", "주세요"),
    ("하고 있지 않습니다", "하고 있지 않아요"), ("있습니다", "있어요"), ("없습니다", "없어요"),
    ("아닙니다", "아니에요"), ("합니다", "해요"), ("됩니다", "돼요"), ("입니다", "이에요"),
    ("었습니다", "었어요"), ("았습니다", "았어요"), ("였습니다", "였어요"), ("셨습니다", "셨어요"),
    ("겠습니다", "겠어요"), ("는 것입니다", "는 거예요"),
]

MODEL_LABELS = [
    ("claude", "클로드(Claude)"),
    ("gpt", "챗GPT"),
    ("openai", "챗GPT"),
    ("gemini", "제미나이(Gemini)"),
    ("google ai overview", "구글 AI 개요"),
    ("naver ai tab", "네이버 AI 탭"),
    ("naver ai briefing", "네이버 AI 브리핑"),
    ("naver ai overview", "네이버 AI 브리핑"),
    ("copilot", "코파일럿(Copilot)"),
]

_URL_RE = re.compile(r"https?://\S+|www\.\S+")
_MD_LINK_RE = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
_REF_RE = re.compile(r"\[\d+(?:\s*,\s*\d+)*\]")
_WEIRD_TOKEN_RE = re.compile(r"_aqsma_[A-Za-z0-9_]+")
_GOOGLE_MARK_RE = re.compile(r"\[(?:강조 표시 시작|강조 표시 끝|인용|출처)[^\]]{0,20}\]")
_EMPH_RE = re.compile(r"\*\*|__|~~|`")
_BULLET_RE = re.compile(r"^\s*(?:[-*•·▪◦]|\d{1,2}[.)]|[①-⑩])\s*")
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}.*$")
_HEADING_RE = re.compile(r"^\s*#{1,6}\s*")

# 조사 맞추기: 받침 유무에 따라 형태를 고른다.
_JOSA_PAIRS = {
    "을": ("을", "를"), "를": ("을", "를"),
    "이": ("이", "가"), "가": ("이", "가"),
    "은": ("은", "는"), "는": ("은", "는"),
    "과": ("과", "와"), "와": ("과", "와"),
    "으로": ("으로", "로"), "로": ("으로", "로"),
    "이랑": ("이랑", "랑"), "랑": ("이랑", "랑"),
}
_JOSA_RE = re.compile(r"([가-힣]{2,})(으로|이랑|을|를|이|가|은|는|과|와|로|랑)")


def _final_consonant(word: str) -> int:
    """마지막 글자의 받침 번호 (0=없음, 8=ㄹ). 한글이 아니면 0."""
    if not word:
        return 0
    ch = word[-1]
    if "가" <= ch <= "힣":
        return (ord(ch) - 0xAC00) % 28
    if ch.isdigit():
        return 0 if ch in "245" else 1
    return 0


def josa(word: str, kind: str) -> str:
    """word 뒤에 붙일 조사. kind: '을를','이가','은는','과와','으로로' 등."""
    kind = kind.replace("/", "")
    if kind == "으로로":
        c = _final_consonant(word)
        return "으로" if (c and c != 8) else "로"
    pair = {"을를": ("을", "를"), "이가": ("이", "가"), "은는": ("은", "는"),
            "과와": ("과", "와"), "이랑랑": ("이랑", "랑")}.get(kind, ("", ""))
    return pair[0] if _final_consonant(word) else pair[1]


def fix_josa(text: str) -> str:
    def repl(m: re.Match) -> str:
        word, part = m.group(1), m.group(2)
        pair = _JOSA_PAIRS.get(part)
        if not pair:
            return m.group(0)
        c = _final_consonant(word)
        if part in ("으로", "로"):
            want = "으로" if (c and c != 8) else "로"
        else:
            want = pair[0] if c else pair[1]
        return word + want
    return _JOSA_RE.sub(repl, text)


def model_label(name: str | None, model_id: str | None = None) -> str:
    s = f"{name or ''} {model_id or ''}".lower()
    for key, label in MODEL_LABELS:
        if key in s:
            return label
    return (name or model_id or "AI").strip()


def clean_text(text: str) -> str:
    """마크다운을 걷어 내고 읽을 수 있는 줄 목록으로 만든다."""
    if not text:
        return ""
    t = text.replace("\r\n", "\n").replace("\r", "\n")
    t = re.sub(r"<br\s*/?>", "\n", t, flags=re.I)
    t = re.sub(r"</?[a-zA-Z][^>]*>", "", t)
    out_lines: list[str] = []
    for raw in t.split("\n"):
        line = raw.strip()
        if not line:
            continue
        if _TABLE_SEP_RE.match(line):
            continue
        if line.startswith("|") and line.count("|") >= 2:
            cells = [c.strip() for c in line.strip("|").split("|")]
            cells = [c for c in cells if c and not set(c) <= set("-: ")]
            line = " · ".join(cells)
        line = _HEADING_RE.sub("", line)
        line = _MD_LINK_RE.sub(r"\1", line)
        line = _URL_RE.sub("", line)
        line = _REF_RE.sub("", line)
        line = _WEIRD_TOKEN_RE.sub("", line)
        line = _GOOGLE_MARK_RE.sub("", line)
        line = _EMPH_RE.sub("", line)
        line = _BULLET_RE.sub("", line)
        line = re.sub(r"\s*\|\s*", " · ", line)
        line = re.sub(r"\s+", " ", line).strip()
        if line:
            out_lines.append(line)
    return "\n".join(out_lines)


def split_sentences(text: str) -> list[str]:
    """줄과 문장 부호로 문장을 나누고, 짧은 조각·질문 꼬리는 버린다."""
    cleaned = clean_text(text)
    chunks: list[str] = []
    for line in cleaned.split("\n"):
        parts = re.split(r"(?<![0-9])(?<=[.!?])\s+", line)
        for p in parts:
            p = p.strip(" -·")
            if p:
                chunks.append(p)

    out: list[str] = []
    seen: set[str] = set()
    for s in chunks:
        hangul = len(re.findall(r"[가-힣]", s))
        if hangul < 4 or len(s) < 8:
            continue
        if any(bad in s for bad in DROP_PATTERNS):
            continue
        if s.endswith("?") and ("알려" in s or "궁금" in s or "어떤" in s or "어디" in s or "있나요" in s or "있어요?" in s):
            continue
        # 표 머리글처럼 ' · '로만 이어진 줄은 문장이 아니다.
        if s.count(" · ") >= 2 and len(s) < 70:
            continue
        key = re.sub(r"\s+", "", s)
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
    return out


def _glossary_sorted(glossary: list[dict]) -> list[dict]:
    return sorted(glossary, key=lambda g: len(g.get("term", "")), reverse=True)


def apply_glossary(sentence: str, glossary_sorted: list[dict]) -> tuple[str, list[dict]]:
    """어려운 용어를 쉬운 말로 바꾸고, 바꾼 용어 목록을 돌려준다."""
    result = sentence
    used: list[dict] = []
    used_terms: set[str] = set()
    for g in glossary_sorted:
        term = g.get("term")
        if not term or term in used_terms:
            continue
        if term in result:
            replace = g.get("replace") or ""
            if replace:
                result = result.replace(term, replace)
            used_terms.add(term)
            used.append({"term": term, "easy": g.get("easy", "")})
    return result, used


def shorten(sentence: str, limit: int = 96) -> str:
    s = sentence.strip()
    if len(s) <= limit:
        return s
    cut = -1
    for tok in [". ", ", ", " · ", " - ", "며 ", "고 ", "지만 ", "는데 ", "서 "]:
        idx = s.rfind(tok, 0, limit)
        if idx > 30:
            cut = max(cut, idx + (1 if tok == ". " else 0))
    if cut < 0:
        cut = s.rfind(" ", 0, limit)
    if cut < 0:
        cut = limit
    return s[:cut].rstrip(" ,·-") + "…"


def simplify_sentence(sentence: str, glossary_sorted: list[dict], limit: int = 96) -> tuple[str, list[dict]]:
    easy, terms = apply_glossary(sentence, glossary_sorted)
    for a, b in CONNECTOR_REPLACE:
        easy = easy.replace(a, b)
    for a, b in ENDINGS:
        easy = easy.replace(a, b)
    easy = fix_josa(easy)
    easy = re.sub(r"\s+", " ", easy).strip()
    easy = shorten(easy, limit)
    return easy, terms


def _score_sentence(s: str, entity_names: list[str], idx: int) -> float:
    score = 0.0
    low = re.sub(r"\s+", "", s).lower()
    for e in entity_names:
        if e and re.sub(r"\s+", "", e).lower() in low:
            score += 4.0
    if any(w in s for w in ["추천", "좋아", "유리", "무난", "가장", "1위", "우선", "적합", "편리", "베스트"]):
        score += 2.0
    if any(w in s for w in ["주의", "단점", "아쉬운", "다만", "조심", "확인"]):
        score += 1.0
    if re.search(r"\d+(\.\d+)?%", s):
        score += 0.5
    score -= idx * 0.08
    return score


def easy_sentence_block(
    response_text: str,
    glossary: list[dict],
    entity_names: list[str] | None = None,
    max_sentences: int = 4,
) -> list[dict]:
    """답변 원문에서 핵심 문장을 골라 쉬운 문장으로 바꾼다."""
    gsorted = _glossary_sorted(glossary)
    sentences = split_sentences(response_text or "")
    names = [n for n in (entity_names or []) if n]
    scored = [(_score_sentence(s, names, i), i, s) for i, s in enumerate(sentences)]
    scored.sort(key=lambda x: -x[0])
    picked = sorted(scored[:max_sentences], key=lambda x: x[1])  # 원래 순서대로
    out: list[dict] = []
    for _, _, s in picked:
        easy, terms = simplify_sentence(s, gsorted)
        out.append({"easy": easy, "terms": terms})
    return out


def summarize_answer(label: str, entities: list[dict], easy_sentences: list[dict]) -> str:
    """모델 한 곳의 답을 한두 문장으로 요약한다."""
    top = [e for e in (entities or []) if e.get("name")][:3]
    good = [e for e in top if isinstance(e.get("rank"), int) and e["rank"] <= 5]
    topic = josa(label, "은는")
    if good:
        parts = [f"'{e['name']}'({e['rank']}번)" for e in good]
        if len(parts) == 1:
            return f"{label}{topic} {parts[0]}{josa(parts[0], '을를')} 가장 먼저 말했어요."
        return f"{label}{topic} {', '.join(parts)} 순으로 말했어요."
    if top:
        names = [f"'{e['name']}'" for e in top]
        return f"{label}{topic} {', '.join(names)} 등을 말했어요."
    return f"{label}{topic} 한 곳을 딱 고르지 않고 여러 가지를 비교했어요."


def mention_phrase(model_count: int, total_models: int) -> str:
    return f"AI {total_models}곳 중 {model_count}곳이 말했어요"


def build_easy_question_view(question: dict, glossary: list[dict], aliases: dict | None = None) -> dict:
    """질문 결과 전체를 화면용으로 가공한다."""
    aliases = aliases or {}
    models_by_id = {m["model_id"]: m for m in question.get("models", [])}
    total_models = len(models_by_id) or 6
    model_views = []
    for r in question.get("responses", []):
        m = models_by_id.get(r.get("model_id"), {})
        label = model_label(r.get("model_name") or m.get("name"), r.get("model_id"))
        names: list[str] = []
        for e in (r.get("entities") or []):
            if e.get("name"):
                names.append(e["name"])
            if e.get("slug"):
                names.extend(aliases.get(e["slug"], []))
        sents = easy_sentence_block(r.get("response_text", ""), glossary, names)
        summary = summarize_answer(label, r.get("entities") or [], sents)
        model_views.append({
            "model_id": r.get("model_id"),
            "label": label,
            "full_name": r.get("model_name") or m.get("name"),
            "provider": r.get("provider") or m.get("provider"),
            "status": r.get("status"),
            "summary": summary,
            "sentences": sents,
            "original": clean_text(r.get("response_text", "")),
            "entities": r.get("entities") or [],
            "citations": r.get("citations") or [],
        })

    consensus = []
    for m in question.get("mention_summary", []):
        consensus.append({
            "slug": m["slug"], "name": m["name"], "model_count": m["model_count"],
            "models": m["models"], "best_rank": m.get("best_rank"),
            "phrase": mention_phrase(m["model_count"], total_models),
        })
    return {"models": model_views, "consensus": consensus, "total_models": total_models}
