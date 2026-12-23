#!/usr/bin/env python3
"""로컬 서버를 잠깐 띄워 화면 미리보기 스크린샷과 GIF를 만든다.

- Flask 앱을 임시 포트로 띄우고 Playwright(Chromium headless)로 접속해
  첫 화면(데스크톱·모바일), 고대비 모드, 질문·사기 주의보 화면을 찍어 저장한다.
- 접근성 모드 전환(preview-accessibility.gif)과 화면 이동(preview-flow.gif)을
  움직이는 GIF로 저장한다. (Pillow 사용)
- 실행: python scripts/screenshot_preview.py
"""
from __future__ import annotations

import io
import os
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Linux에서 Chromium이 필요한 공유 라이브러리를 찾을 수 있게 도와준다.
_SYSLIBS = Path("/workspace/syslibs/root/usr/lib/x86_64-linux-gnu")
if _SYSLIBS.is_dir():
    _prev = os.environ.get("LD_LIBRARY_PATH", "")
    if str(_SYSLIBS) not in _prev:
        os.environ["LD_LIBRARY_PATH"] = str(_SYSLIBS) + ((":" + _prev) if _prev else "")

from werkzeug.serving import make_server  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
from PIL import Image  # noqa: E402

import app as app_module  # noqa: E402

PORT = 5057
BASE = f"http://127.0.0.1:{PORT}"
GIF_SIZE = (390, 844)


def check_mobile_layout(page, label: str) -> dict:
    """390px 화면에서 가로 넘침 0px과 네비·글자 크기 버튼 정렬을 확인한다."""
    info = page.evaluate(
        """() => {
          const de = document.documentElement;
          const nav = [...document.querySelectorAll('.nav-inner > a')].map(a => {
            const r = a.getBoundingClientRect();
            return { text: a.textContent.trim(), x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) };
          });
          const fonts = [...document.querySelectorAll('.a11y-font')].map(b => {
            const r = b.getBoundingClientRect();
            return { y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) };
          });
          const news = document.querySelector('#news-h');
          const lead = document.querySelector('.news-lead h3');
          return {
            scrollWidth: de.scrollWidth,
            innerWidth: window.innerWidth,
            navRows: new Set(nav.map(n => n.y)).size,
            fontCount: fonts.length,
            fontRows: new Set(fonts.map(f => f.y)).size,
            fontSameHeight: fonts.length ? Math.max(...fonts.map(f => f.h)) - Math.min(...fonts.map(f => f.h)) <= 1 : null,
            newsTop: news ? Math.round(news.getBoundingClientRect().top) : null,
            leadTitleBottom: lead ? Math.round(lead.getBoundingClientRect().bottom) : null,
          };
        }"""
    )
    overflow = info["scrollWidth"] - info["innerWidth"]
    print(
        f"[390px] {label}: 가로 넘침 {overflow}px · 메뉴 줄 {info['navRows']} · "
        f"글자 크기 버튼 줄 {info['fontRows']} (높이 같음: {info['fontSameHeight']}) · "
        f"'오늘 꼭 조심하세요' 위치 {info['newsTop']}px · 대표 뉴스 제목 끝 {info['leadTitleBottom']}px"
    )
    info["overflow"] = overflow
    return info


def check_mobile_font_modes(page, label: str) -> dict:
    """390px 화면에서 보통·크게·아주 크게 3단계 모두 가로 넘침 0px과 정렬을 확인한다."""
    results = {}
    for mode in ("normal", "large", "xlarge"):
        page.evaluate(
            "(m) => { const b = document.querySelector('[data-font-set=\"' + m + '\"]'); if (b) b.click(); }",
            mode,
        )
        page.wait_for_timeout(150)
        info = check_mobile_layout(page, f"{label} · 글자 {mode}")
        assert info["overflow"] == 0, f"390px {label} ({mode}) 가로 넘침 {info['overflow']}px"
        assert info["navRows"] == 1, f"390px {label} ({mode}) 메뉴가 한 줄이 아님"
        if info["fontCount"]:
            assert info["fontRows"] == 1 and info["fontSameHeight"], f"390px {label} ({mode}) 글자 크기 버튼이 한 줄 3등분이 아님"
        results[mode] = info
    page.evaluate("() => { const b = document.querySelector('[data-font-set=\"normal\"]'); if (b) b.click(); }")
    page.wait_for_timeout(120)
    return results


def _img(page, **kwargs) -> Image.Image:
    return Image.open(io.BytesIO(page.screenshot(**kwargs))).convert("RGB")


def _hold(frames: list, durations: list, img: Image.Image, ms: int):
    frames.append(img)
    durations.append(ms)


def save_gif(frames: list, durations: list, path: Path):
    if not frames:
        return
    """GIF 저장 — 프레임 수와 색 수를 줄여 2~4MB 안에 들어오게 한다."""
    colors = 128 if len(frames) > 30 else 160
    pal = []
    for f in frames:
        im = f.convert("RGB")
        if im.size != GIF_SIZE:
            im = im.resize(GIF_SIZE, Image.LANCZOS)
        pal.append(im.convert("P", palette=Image.ADAPTIVE, colors=colors))
    pal[0].save(path, save_all=True, append_images=pal[1:], duration=durations, loop=0, optimize=True, disposal=2)
    print(f"GIF {path.name} -> {path.stat().st_size / (1024 * 1024):.2f} MB / {len(pal)} frames")


def make_accessibility_gif(browser) -> Path:
    """기본 화면 → 큰 글씨(아주 크게 28px) → 고대비 모드 전환."""
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.goto(BASE + "/", wait_until="networkidle")
    frames, durations = [], []

    normal = _img(page)
    _hold(frames, durations, normal, 1500)

    page.click('[data-font-set="large"]')
    page.wait_for_timeout(350)
    _hold(frames, durations, _img(page), 1300)

    page.click('[data-font-set="xlarge"]')
    page.wait_for_timeout(350)
    _hold(frames, durations, _img(page), 1600)

    page.click("#contrast-toggle")
    page.wait_for_timeout(350)
    _hold(frames, durations, _img(page), 2200)

    ctx.close()
    out = ROOT / "preview-accessibility.gif"
    save_gif(frames, durations, out)
    return out


def make_flow_gif(browser) -> Path:
    """메인 → 사기 주의보 → 질문 답변(쉬운 말 + 원래 말) 이동."""
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    frames, durations = [], []

    page.goto(BASE + "/", wait_until="networkidle")
    home_top = _img(page)
    _hold(frames, durations, home_top, 1300)

    # ② 오늘 꼭 조심하세요 아래 사기 주의보 3종 요약으로 스크롤
    page.locator('a[href="/scam-guide"].btn-warn').scroll_into_view_if_needed()
    page.wait_for_timeout(250)
    _hold(frames, durations, _img(page), 1200)

    # 사기 주의보 화면
    page.goto(BASE + "/scam-guide", wait_until="networkidle")
    _hold(frames, durations, _img(page), 1500)

    # 사기 유형 1 카드 — ‘이런 모습이면 의심해요’와 확인·신고 전화
    page.locator(".scam-detail").first.scroll_into_view_if_needed()
    page.wait_for_timeout(250)
    _hold(frames, durations, _img(page), 1500)

    # 질문 화면 — AI 6곳의 답변을 쉬운 말로 풀어 놓은 화면
    page.goto(BASE + "/question/telecom-best-general-5", wait_until="networkidle")
    _hold(frames, durations, _img(page), 1200)

    # 첫 AI 답변 카드 — 쉬운 말 문장 + ‘AI가 한 원래 말’
    page.locator(".answer-card").first.scroll_into_view_if_needed()
    page.wait_for_timeout(250)
    _hold(frames, durations, _img(page), 2000)

    ctx.close()
    out = ROOT / "preview-flow.gif"
    save_gif(frames, durations, out)
    return out


def main():
    server = make_server("127.0.0.1", PORT, app_module.app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    shots = []
    browser = None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # 1) 데스크톱 첫 화면 (전체)
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            page = ctx.new_page()
            resp = page.goto(BASE + "/", wait_until="networkidle")
            print("GET / ->", resp.status)
            page.screenshot(path=str(ROOT / "preview.png"), full_page=True)
            shots.append("preview.png")

            # 1-b) 고대비 + 큰 글씨 모드 첫 화면 (접근성 모드 확인)
            page.click("#contrast-toggle")
            page.click('[data-font-set="large"]')
            page.wait_for_timeout(300)
            contrast_on = page.get_attribute("html", "data-contrast")
            font_now = page.get_attribute("html", "data-font")
            print("contrast mode ->", contrast_on, "/ font ->", font_now)
            page.screenshot(path=str(ROOT / "preview-contrast.png"), full_page=False)
            shots.append("preview-contrast.png")
            page.click("#contrast-toggle")
            page.click('[data-font-set="normal"]')

            # 1-c) 질문 화면 (데스크톱 첫 화면) + AI 답변 카드
            resp = page.goto(BASE + "/question/telecom-best-general-5", wait_until="networkidle")
            print("GET /question/telecom-best-general-5 ->", resp.status)
            page.screenshot(path=str(ROOT / "preview-question-desktop-top.png"), full_page=False)
            shots.append("preview-question-desktop-top.png")
            card = page.locator(".answer-card").first
            card.scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            card.screenshot(path=str(ROOT / "preview-answer-card.png"))
            shots.append("preview-answer-card.png")
            ctx.close()

            # 2) 모바일 첫 화면 (390x844, 첫 화면 + 전체)
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            page = ctx.new_page()
            resp = page.goto(BASE + "/", wait_until="networkidle")
            print("GET / (mobile) ->", resp.status)
            mobile_home = check_mobile_layout(page, "/")
            assert mobile_home["overflow"] == 0, "390px 첫 화면 가로 넘침"
            assert mobile_home["navRows"] == 1, "모바일 메뉴가 한 줄이 아님"
            assert mobile_home["fontRows"] == 1 and mobile_home["fontSameHeight"], "글자 크기 버튼이 한 줄 3등분이 아님"
            check_mobile_font_modes(page, "/")
            page.screenshot(path=str(ROOT / "preview-mobile-top.png"), full_page=False)
            shots.append("preview-mobile-top.png")
            page.screenshot(path=str(ROOT / "preview-mobile.png"), full_page=True)
            shots.append("preview-mobile.png")

            # 3) 질문 화면 (쉬운 말 풀이) — 모바일
            resp = page.goto(BASE + "/question/telecom-best-general-5", wait_until="networkidle")
            print("GET /question/telecom-best-general-5 ->", resp.status)
            assert check_mobile_layout(page, "/question/...")["overflow"] == 0, "390px 질문 화면 가로 넘침"
            check_mobile_font_modes(page, "/question/...")
            page.screenshot(path=str(ROOT / "preview-question-top.png"), full_page=False)
            shots.append("preview-question-top.png")
            page.screenshot(path=str(ROOT / "preview-question-mobile.png"), full_page=True)
            shots.append("preview-question-mobile.png")

            # 4) 사기 주의보 — 모바일
            resp = page.goto(BASE + "/scam-guide", wait_until="networkidle")
            print("GET /scam-guide ->", resp.status)
            assert check_mobile_layout(page, "/scam-guide")["overflow"] == 0, "390px 사기 주의보 가로 넘침"
            check_mobile_font_modes(page, "/scam-guide")
            page.screenshot(path=str(ROOT / "preview-scam-top.png"), full_page=False)
            shots.append("preview-scam-top.png")
            page.screenshot(path=str(ROOT / "preview-scam-mobile.png"), full_page=True)
            shots.append("preview-scam-mobile.png")
            ctx.close()

            # 4-b) 그 밖의 화면도 390px 가로 넘침 0px 확인
            for extra in ["/category/services-financial-banks", "/brand/카카오뱅크", "/glossary", "/about", "/search?q=알뜰폰"]:
                ctx_extra = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True, has_touch=True)
                p_extra = ctx_extra.new_page()
                p_extra.goto(BASE + extra, wait_until="networkidle")
                assert check_mobile_layout(p_extra, extra)["overflow"] == 0, f"390px {extra} 가로 넘침"
                check_mobile_font_modes(p_extra, extra)
                ctx_extra.close()

            # 5) 움직이는 GIF 2종
            shots.append(make_accessibility_gif(browser).name)
            shots.append(make_flow_gif(browser).name)

            browser.close()
    finally:
        if browser is not None:
            try:
                browser.close()
            except Exception:
                pass
        server.shutdown()
        thread.join(timeout=3)

    print("저장한 미리보기:", ", ".join(shots))


if __name__ == "__main__":
    main()
