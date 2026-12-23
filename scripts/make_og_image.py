#!/usr/bin/env python3
"""공유 미리보기(og:image) 이미지 1200x630 PNG를 만든다."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "og-image.png"
FONT_REG = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
FONT_SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf"

PAPER = "#F8F9FA"
INK = "#16212C"
NAVY = "#15334E"
GREEN = "#1E6B4E"
WARN = "#A63D2F"
CARD = "#FFFFFF"
LINE = "#DCE1E7"
MUTED = "#5B6976"


def font(path, size):
    return ImageFont.truetype(path, size)


def main():
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    # 부드러운 경계선
    d.rectangle([24, 24, W - 24, H - 24], outline=LINE, width=4)

    # 왼쪽 위 '손' 배지
    d.rounded_rectangle([70, 66, 190, 186], radius=24, fill=NAVY, outline=NAVY, width=4)
    badge = font(FONT_REG, 84)
    d.text((130, 124), "손", font=badge, fill="#FFFFFF", anchor="mm")

    # 제목
    title = font(FONT_REG, 84)
    d.text((222, 66), "손주처럼 쉬운", font=title, fill=INK)
    d.text((222, 160), "AI 안내소", font=title, fill=NAVY)

    # 부제
    sub = font(FONT_REG, 42)
    d.text((72, 250), "AI가 추천한 은행·통신·보험·병원,", font=sub, fill=INK)
    d.text((72, 306), "어려운 말은 쉽게 풀고 사기 주의까지", font=sub, fill=INK)

    # 강조 띠 (왼쪽) + AI 추천 배지 (오른쪽) — 간격·여백 여유 있게
    d.rounded_rectangle([72, 392, 766, 470], radius=18, fill=CARD, outline=WARN, width=3)
    d.text((419, 431), "쉬운 말 풀이 · 소리 듣기 · 공식 전화 · 가족 확인", font=font(FONT_REG, 27), fill=WARN, anchor="mm")

    # 오른쪽 아래 숫자 카드
    d.rounded_rectangle([792, 392, 1128, 470], radius=18, fill=GREEN, outline=GREEN, width=3)
    d.text((960, 431), "AI 6곳 추천 순위", font=font(FONT_REG, 34), fill="#FFFFFF", anchor="mm")

    # 아래 출처
    small = font(FONT_REG, 30)
    d.text((72, 520), "자료 출처: GenRank.com  ·  측정 주 2026-12-20  ·  방법론 v7.2", font=small, fill=INK)
    d.text((72, 560), "genrank.com  |  어르신·저시력자 친화 프로토타입", font=font(FONT_REG, 26), fill=MUTED)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT, "PNG")
    print("saved", OUT)


if __name__ == "__main__":
    main()
