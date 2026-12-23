#!/usr/bin/env python3
"""사기·해킹 뉴스 카드 이미지(1200×900, 4:3)를 만든다.

배경 일러스트 위에 한글 정자 고딕(굵은 글씨)으로
  - 상단 헤더: 사건 유형 배지 + 매우 크고 굵은 회사/기관명
  - 하단 크림색 요약 박스: 핵심 1~2줄 요약 + '의심 연락 오면 바로 112 · 가족 확인!'
를 또박또박 합성해 256색 팔레트 PNG로 저장한다.

사용법:
    python3 scripts/make_news_card.py \\
        --art downloads/news-art-kocak-card-leak-20261223.png \\
        --out static/img/news-koces-card-leak-20261223.png \\
        --kind "해킹 · 카드정보 유출" \\
        --company "한국신용카드결제" \\
        --headline "신용카드번호·병원 환자 정보 유출" \\
        --header navy

- 회사명·요약은 한글 정자 고딕 굵은 폰트를 자동으로 찾아 쓴다.
  (--font / 환경변수 NEWS_CARD_FONT 로 직접 지정 가능. 굵은 폰트가 없으면
   시스템 Noto Sans CJK KR Regular에 획 두께를 더해 굵게 그린다.)
- --headline 에 줄바꿈(\\n)을 넣으면 그 위치에서 줄을 나눈다. 없으면 폭에 맞춰
  최대 2줄로 자동 줄바꿈하고 글자 크기를 자동으로 맞춘다.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
W, H = 1200, 900

# ── 색 (앱의 화이트·딥네이비·포레스트그린 팔레트 + 고대비 경고색) ───────────
NAVY = "#15334E"
RED = "#B71C1C"
CREAM = "#FFFDF8"
INK = "#16212C"
YELLOW = "#FFD54F"
WHITE = "#FFFFFF"

# 굵은 한글 정자 고딕 후보 (앞에서부터 실제 존재하는 것을 쓴다)
BOLD_FONT_CANDIDATES = [
    "/workspace/fonts/NotoSansCJKkr-Bold.otf",
    str(ROOT / "scripts" / "fonts" / "NotoSansCJKkr-Bold.otf"),
    "/usr/share/fonts/opentype/noto/NotoSansCJKkr-Bold.otf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJKkr-Bold.otf",
    "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
    "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Bold.otf",
]
REGULAR_FONT_CANDIDATES = [
    "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJKkr-Regular.otf",
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
]


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def find_font(explicit: str | None = None) -> tuple[str, bool]:
    """(폰트 경로, 진짜 굵은 폰트인지) 를 돌려준다."""
    cands: list[tuple[str, bool]] = []
    for p in [explicit, os.environ.get("NEWS_CARD_FONT")]:
        if p:
            cands.append((p, True))
    cands += [(p, True) for p in BOLD_FONT_CANDIDATES]
    cands += [(p, False) for p in REGULAR_FONT_CANDIDATES]
    for path, is_bold in cands:
        if path and Path(path).is_file():
            return path, is_bold
    raise SystemExit(
        "한글 폰트를 찾지 못했어요. --font 로 굵은 한글 폰트 경로를 지정해 주세요."
    )


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def draw_text_centered(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int] | str,
    stroke: int = 0,
    shadow: bool = False,
) -> tuple[int, int, int, int]:
    """글자 잉크 영역 기준으로 (cx, cy) 가운데 정렬해 그린다."""
    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=stroke)
    w = bbox[2] - bbox[0]
    h = bbox[3] - bbox[1]
    x = cx - w / 2 - bbox[0]
    y = cy - h / 2 - bbox[1]
    if shadow:
        draw.text((x, y + max(3, font.size // 26)), text, font=font, fill=(8, 20, 32, 110),
                  stroke_width=stroke, stroke_fill=(8, 20, 32, 110))
    draw.text((x, y), text, font=font, fill=fill, stroke_width=stroke, stroke_fill=fill)
    return x, y, x + w, y + h


def text_w(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, stroke: int = 0) -> int:
    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=stroke)
    return bbox[2] - bbox[0]


def wrap_two_lines(text: str, font: ImageFont.FreeTypeFont, draw: ImageDraw.ImageDraw,
                   max_width: int, stroke: int = 0) -> list[str]:
    """공백·가운뎃점(·) 기준으로 폭에 맞춰 최대한 2줄로 나눈다."""
    if "\n" in text:
        return [ln.strip() for ln in text.split("\n") if ln.strip()]
    if text_w(draw, text, font, stroke) <= max_width:
        return [text]
    # 토큰: 공백으로 나누되, '·' 뒤에서도 끊을 수 있게 한다.
    words = text.replace(" · ", " ·\u0000").split(" ")
    tokens: list[str] = []
    for w in words:
        if "\u0000" in w:
            parts = w.split("\u0000")
            for i, p in enumerate(parts):
                tokens.append(p + ("\u0000" if i < len(parts) - 1 else ""))
        else:
            tokens.append(w)

    lines: list[str] = []
    cur = ""
    for tok in tokens:
        piece = tok.replace("\u0000", "")
        sep = "" if (not cur or cur.endswith("·") or piece.startswith("·")) else " "
        trial = (cur + sep + piece).strip()
        if cur and text_w(draw, trial, font, stroke) > max_width:
            lines.append(cur)
            cur = piece
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def fit_headline(draw: ImageDraw.ImageDraw, font_path: str, is_bold: bool, text: str,
                 max_width: int, max_lines: int = 2) -> tuple[ImageFont.FreeTypeFont, list[str], int]:
    """폭에 맞는 가장 큰 글자 크기를 고른다 (64 → 40px, 1~2줄)."""
    for size in range(64, 38, -2):
        font = load_font(font_path, size)
        stroke = 0 if is_bold else max(1, size // 26)
        lines = wrap_two_lines(text, font, draw, max_width, stroke)
        if len(lines) <= max_lines and all(text_w(draw, ln, font, stroke) <= max_width for ln in lines):
            return font, lines, size
    # 마지막 보루: 40px 2줄
    font = load_font(font_path, 40)
    stroke = 0 if is_bold else 2
    lines = wrap_two_lines(text, font, draw, max_width, stroke)[:max_lines]
    return font, lines, 40


def make_card(art_path: Path, out_path: Path, kind: str, company: str, headline: str,
              tip: str, header: str, font_path: str, is_bold: bool) -> None:
    if not art_path.is_file():
        raise SystemExit(f"배경 일러스트가 없어요: {art_path}")

    # 1) 배경 일러스트를 1200×900에 꽉 차게 맞추고 200색으로 정리해 둔다.
    art = Image.open(art_path).convert("RGB")
    art = ImageOps.fit(art, (W, H), method=Image.LANCZOS, centering=(0.5, 0.5))
    bg = art.quantize(colors=200, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGBA")
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    canvas.alpha_composite(bg)
    draw = ImageDraw.Draw(canvas, "RGBA")

    # 2) 상단 헤더 바
    header_h = 200
    header_color = RED if header == "red" else NAVY
    accent = NAVY if header == "red" else RED
    draw.rectangle([0, 0, W, header_h], fill=header_color)
    draw.rectangle([0, header_h, W, header_h + 8], fill=accent)
    # 헤더 아래 옅은 그림자
    for i in range(14):
        a = int(64 * (1 - i / 14))
        draw.rectangle([0, header_h + 8 + i, W, header_h + 8 + i + 1], fill=(8, 20, 32, a))

    # 2-a) 사건 유형 배지 (노란 바탕 + 진한 남색 글씨)
    badge_font_size = 30
    badge_font = load_font(font_path, badge_font_size)
    badge_stroke = 0 if is_bold else 1
    bw = text_w(draw, kind, badge_font, badge_stroke) + 52
    bh = 56
    bx, by = 44, 24
    draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=bh // 2, fill=YELLOW)
    draw_text_centered(draw, bx + bw / 2, by + bh / 2 - 1, kind, badge_font,
                       NAVY, stroke=badge_stroke)

    # 2-b) 매우 크고 굵은 흰색 회사/기관명
    comp_size = 104
    comp_max_w = W - 96
    while comp_size > 54:
        comp_font = load_font(font_path, comp_size)
        comp_stroke = 0 if is_bold else max(1, comp_size // 26)
        if text_w(draw, company, comp_font, comp_stroke) <= comp_max_w:
            break
        comp_size -= 4
    comp_font = load_font(font_path, comp_size)
    comp_stroke = 0 if is_bold else max(1, comp_size // 26)
    draw_text_centered(draw, W / 2, 136, company, comp_font, WHITE,
                       stroke=comp_stroke, shadow=True)

    # 3) 하단 크림색 요약 박스 (좌우 20px 여백, 위쪽 모서리 둥글게)
    box_h = 288
    box_y = H - box_h  # 612
    box_left, box_right = 20, W - 20
    draw.rounded_rectangle([box_left, box_y, box_right, H + 80], radius=30,
                           fill=(255, 253, 248, 248),
                           outline=(21, 51, 78, 255), width=3)

    # 3-a) 핵심 요약 1~2줄
    pad_x = 52
    max_text_w = (box_right - box_left) - pad_x * 2
    head_font, lines, head_size = fit_headline(draw, font_path, is_bold, headline, max_text_w, 2)
    head_stroke = 0 if is_bold else max(1, head_size // 26)
    line_h = round(head_size * 1.26)
    block_h = line_h * len(lines)
    area_top = box_y + 20
    area_bottom = box_y + box_h - 96  # 아래 신고 띠 위까지
    cy0 = (area_top + area_bottom) / 2 - block_h / 2 + line_h / 2
    for i, ln in enumerate(lines):
        draw_text_centered(draw, W / 2, cy0 + i * line_h, ln, head_font, INK, stroke=head_stroke)

    # 3-b) 신고·확인 띠 (빨간 알약)
    tip_font_size = 40
    tip_font = load_font(font_path, tip_font_size)
    tip_stroke = 0 if is_bold else 2
    tw = text_w(draw, tip, tip_font, tip_stroke)
    pill_w = min((box_right - box_left) - 2 * 32, tw + 88)
    pill_h = 68
    px = (W - pill_w) / 2
    py = box_y + box_h - pill_h - 24
    draw.rounded_rectangle([px, py, px + pill_w, py + pill_h], radius=pill_h // 2, fill=RED)
    draw_text_centered(draw, W / 2, py + pill_h / 2 - 1, tip, tip_font, WHITE, stroke=tip_stroke)

    # 4) 256색 팔레트 PNG로 저장 (글자 획은 디더링 없이 또렷하게)
    rgb = canvas.convert("RGB")
    pal = rgb.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pal.save(out_path, "PNG", optimize=True)
    print(f"saved {out_path} ({out_path.stat().st_size / 1024:.0f} KB, {W}x{H}, palette)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="한글 정자 회사명·요약을 합성한 뉴스 카드 이미지 만들기")
    parser.add_argument("--art", required=True, help="배경 일러스트 이미지 경로")
    parser.add_argument("--out", required=True, help="저장할 카드 PNG 경로")
    parser.add_argument("--kind", required=True, help="사건 유형 배지 (예: 해킹 · 정보유출 의심)")
    parser.add_argument("--company", required=True, help="회사/기관명 (매우 크게 표시)")
    parser.add_argument("--headline", required=True, help="핵심 1~2줄 요약 (\\n 으로 줄 나눔 가능)")
    parser.add_argument("--tip", default="의심 연락 오면 바로 112 · 가족 확인!",
                        help="하단 빨간 띠 문구")
    parser.add_argument("--header", choices=("navy", "red"), default="navy",
                        help="상단 헤더 색: navy(#15334E) 또는 red(#B71C1C)")
    parser.add_argument("--font", default=None, help="굵은 한글 정자 고딕 폰트 경로(선택)")
    args = parser.parse_args(argv)

    font_path, is_bold = find_font(args.font)
    make_card(
        art_path=Path(args.art),
        out_path=Path(args.out),
        kind=args.kind,
        company=args.company,
        headline=args.headline.replace("\\n", "\n"),
        tip=args.tip,
        header=args.header,
        font_path=font_path,
        is_bold=is_bold,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
