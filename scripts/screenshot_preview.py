#!/usr/bin/env python3
"""로컬 서버를 잠깐 띄워 화면 미리보기 스크린샷을 찍는다.

- Flask 앱을 임시 포트로 띄우고 Playwright(Chromium headless)로 접속해
  첫 화면(데스크톱 전체·모바일 첫 화면), 고대비 모드, 질문·사기 주의보 화면을 찍어 저장한다.
- 실행: python scripts/screenshot_preview.py
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from werkzeug.serving import make_server  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

import app as app_module  # noqa: E402

PORT = 5057
BASE = f"http://127.0.0.1:{PORT}"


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
            ctx.close()

            # 2) 모바일 첫 화면 (390x844, 첫 화면 + 전체)
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            page = ctx.new_page()
            resp = page.goto(BASE + "/", wait_until="networkidle")
            print("GET / (mobile) ->", resp.status)
            page.screenshot(path=str(ROOT / "preview-mobile-top.png"), full_page=False)
            shots.append("preview-mobile-top.png")
            page.screenshot(path=str(ROOT / "preview-mobile.png"), full_page=True)
            shots.append("preview-mobile.png")

            # 3) 질문 화면 (쉬운 말 풀이) — 모바일
            resp = page.goto(BASE + "/question/telecom-best-general-5", wait_until="networkidle")
            print("GET /question/telecom-best-general-5 ->", resp.status)
            page.screenshot(path=str(ROOT / "preview-question-mobile.png"), full_page=True)
            shots.append("preview-question-mobile.png")

            # 4) 사기 주의보 — 모바일
            resp = page.goto(BASE + "/scam-guide", wait_until="networkidle")
            print("GET /scam-guide ->", resp.status)
            page.screenshot(path=str(ROOT / "preview-scam-mobile.png"), full_page=True)
            shots.append("preview-scam-mobile.png")
            ctx.close()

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
