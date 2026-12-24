"""손주처럼 쉬운 AI 안내소 — 기본 검증 테스트 (unittest).

실행: python -m unittest discover -s tests -v
"""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app as app_module  # noqa: E402
import easy  # noqa: E402
import knowledge  # noqa: E402

SNAP = json.loads((ROOT / "data" / "genrank-snapshot.json").read_text(encoding="utf-8"))
KB = knowledge.load_knowledge()


class PageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app_module.app.testing = True
        cls.client = app_module.app.test_client()

    def get(self, path):
        return self.client.get(path)

    # --- 첫 화면 -----------------------------------------------------------
    def test_home(self):
        r = self.get("/")
        html = r.get_data(as_text=True)
        self.assertEqual(r.status_code, 200)
        self.assertIn("손주처럼 쉬운 AI 안내소", html)
        self.assertIn('property="og:image"', html)
        self.assertIn("/static/og-image.png?v=20261224", html)
        self.assertIn("/static/og-image.png?v=20261224", html.split('name="twitter:image"')[1][:120])
        self.assertIn("application/ld+json", html)
        self.assertIn('<link rel="canonical"', html)
        self.assertIn("측정 주", html)
        self.assertIn("출처: GenRank.com", html)
        self.assertIn("이 화면 소리로 듣기", html)
        self.assertIn("고대비 켜기", html)
        self.assertIn("data-font-set=\"xlarge\"", html)
        self.assertIn("AI 시대, 요즘 유행하는 사기 주의보", html)

    def test_home_order_and_accessibility_bar(self):
        html = self.get("/").get_data(as_text=True)
        # ① 접근성 바 → ② 최신 사기 뉴스 → ③ AI 사기 주의보 → ④ AI 추천 쉬운 말 확인
        i_bar = html.index("a11y-bar")
        i_news = html.index("news-section")
        i_scam = html.index('id="scam-h"')
        i_quick = html.index('id="quick-h"')
        self.assertLess(i_bar, i_news)
        self.assertLess(i_news, i_scam)
        self.assertLess(i_scam, i_quick)
        self.assertIn("글씨가 작거나 화면이 어두우면 여기를 눌러 주세요", html)
        self.assertIn('id="contrast-toggle"', html)
        self.assertIn('id="tts-page"', html)
        # 첫 화면에서는 머리말의 작은 도구 버튼을 빼고 큰 바 하나만 보여 준다
        self.assertNotIn('class="tools"', html)

    def test_home_scam_news(self):
        html = self.get("/").get_data(as_text=True)
        self.assertIn("오늘 꼭 조심하세요", html)
        self.assertIn("한국신용카드결제 해킹", html)
        self.assertIn("2026.12.23", html)
        self.assertIn(app_module.relative_day_label("2026-12-23"), html)
        self.assertIn(app_module.relative_day_label("2026-12-22"), html)
        self.assertIn("이렇게 하세요 (3가지)", html)
        self.assertEqual(html.count("이렇게 하세요 (3가지)"), 4)  # 첫 화면에 크게 보여 주는 4건
        self.assertIn("https://www.yna.co.kr/view/AKR20261223165100017", html)
        self.assertIn("그 밖의 최근 소식", html)

    def test_home_quick_links_three(self):
        html = self.get("/").get_data(as_text=True)
        for label in ["은행·금융", "통신·알뜰폰", "간편결제"]:
            self.assertIn(label, html)
        for href in ["/category/services-financial-banks", "/category/services-telecom-mvno", "/category/services-financial-payments"]:
            self.assertIn(f'href="{href}"', html)
        self.assertEqual(html.count('class="quick-card"'), 3)
        self.assertIn('action="/search"', html)
        # 사기 주의보 3종 요약과 /scam-guide 연결
        self.assertIn("AI로 만든 가짜 사진·영상 광고", html)
        self.assertIn("AI 목소리 사칭", html)
        self.assertIn("AI 추천 1위 사칭 스미싱", html)
        self.assertIn('href="/scam-guide"', html)

    def test_home_removed_old_sections(self):
        html = self.get("/").get_data(as_text=True)
        self.assertNotIn("분야별로 보기", html)
        self.assertNotIn("지금 자주 묻는 질문", html)
        self.assertNotIn("이 안내소는 이렇게 일해요", html)
        self.assertNotIn('class="cat-grid"', html)
        self.assertNotIn('class="q-list"', html)

    # --- 카테고리 ---------------------------------------------------------
    def test_all_categories(self):
        for key in SNAP["categories"]:
            r = self.get(f"/category/{key}")
            html = r.get_data(as_text=True)
            self.assertEqual(r.status_code, 200, key)
            self.assertIn(SNAP["categories"][key]["easy_name"], html)
            self.assertIn("GenRank.com", html)
            self.assertIn("가족에게 확인 부탁하기", html)

    def test_category_unknown_is_404(self):
        r = self.get("/category/no-such-category")
        self.assertEqual(r.status_code, 404)
        self.assertIn("찾으시는 화면을 찾지 못했어요", r.get_data(as_text=True))

    # --- 질문 -------------------------------------------------------------
    def test_all_questions(self):
        for slug, q in SNAP["questions"].items():
            r = self.get(f"/question/{slug}")
            html = r.get_data(as_text=True)
            self.assertEqual(r.status_code, 200, slug)
            self.assertIn("쉬운 말로 풀었어요", html)
            self.assertIn("이 답변 듣기", html)
            self.assertIn("AI가 한 원래 말", html)
            self.assertIn("가족에게 확인 부탁하기", html)
            self.assertIn("GenRank.com", html)

    def test_question_unknown_is_404(self):
        self.assertEqual(self.get("/question/nope").status_code, 404)

    def test_question_has_phone_links_and_source_link(self):
        r = self.get("/question/telecom-best-general-5")
        html = r.get_data(as_text=True)
        self.assertIn("tel:18995000", html)  # KT M모바일 1899-5000
        self.assertIn("tel:15990999", html)  # SK 7모바일 1599-0999
        self.assertIn("https://www.genrank.com/ko-kr/q/telecom-best-general-5", html)
        self.assertIn("측정 주", html)

    def test_scam_related_question_note(self):
        r = self.get("/question/financial-payments-best-general-2")
        html = r.get_data(as_text=True)
        self.assertIn("먼저 읽어 주세요", html)
        self.assertIn("가게 주인", html)

    # --- 브랜드 -----------------------------------------------------------
    def test_brand_pages(self):
        for slug in ["카카오뱅크", "naver-pay", "신한카드-mr-life", "서울아산병원", "kb-리브모바일"]:
            r = self.get(f"/brand/{slug}")
            html = r.get_data(as_text=True)
            self.assertEqual(r.status_code, 200, slug)
            self.assertIn("사기·주의 포인트", html)
            self.assertIn("GenRank.com", html)
        html = self.get("/brand/카카오뱅크").get_data(as_text=True)
        self.assertIn("tel:15993333", html)  # 카카오뱅크 1599-3333
        self.assertIn("1599-3333", html)

    def test_brand_unknown_is_404(self):
        self.assertEqual(self.get("/brand/없는브랜드").status_code, 404)

    # --- 사기 주의보 ------------------------------------------------------
    def test_scam_guide(self):
        r = self.get("/scam-guide")
        html = r.get_data(as_text=True)
        self.assertEqual(r.status_code, 200)
        self.assertIn("AI로 만든 가짜 사진·영상 광고", html)
        self.assertIn("AI 목소리 사칭", html)
        self.assertIn("AI 추천 1위 사칭 스미싱", html)
        self.assertIn("이렇게 확인하세요 (딱 3줄)", html)
        self.assertIn("절대 하지 마세요", html)
        self.assertIn('href="tel:112"', html)
        self.assertIn('href="tel:1332"', html)
        self.assertIn('href="tel:118"', html)
        # 문자·카톡 링크 클릭 주의와 가짜 앱·원격제어 앱 설치 유도 경고
        self.assertIn("문자(SMS)·카톡으로 온 파란 인터넷 주소(링크)는 먼저 누르지 마세요.", html)
        self.assertIn("짧은 주소(bit.ly 등)", html)
        self.assertIn("원격제어 앱", html)
        self.assertIn("100% 사기일 수 있어요", html)
        # 토글 없이 ‘이런 모습이면 의심해요’가 처음부터 보인다
        self.assertIn("이런 모습이면 의심해요", html)
        self.assertNotIn("<details", html)
        self.assertNotIn("<summary", html)
        # 번호가 두 번 찍히지 않는다
        for n in ["112", "1332", "118", "119", "129", "1397", "109", "1339"]:
            self.assertNotIn(f"{n} {n}", html)
            self.assertNotIn(f"{n}</strong> {n}", html)
        self.assertIn(">☎ 경찰 <strong>112</strong></a>", html)

    def test_no_details_or_summary_toggles_anywhere(self):
        paths = [
            "/", "/scam-guide", "/glossary", "/about",
            "/category/services-financial-banks", "/category/services-telecom-mvno",
            "/question/telecom-best-general-5",
            "/question/financial-payments-best-general-2",
            "/brand/카카오뱅크", "/brand/119", "/brand/응급의료포털",
        ]
        for path in paths:
            html = self.get(path).get_data(as_text=True)
            self.assertNotIn("<details", html, path)
            self.assertNotIn("<summary", html, path)

    def test_phone_numbers_never_duplicated(self):
        # ‘119’처럼 이름이 곧 번호인 경우에도 ‘119 119’로 찍히지 않는다
        for path in ["/brand/119", "/brand/응급의료포털"]:
            html = self.get(path).get_data(as_text=True)
            self.assertNotIn("119 119", html, path)
            self.assertIn("tel:119", html, path)
        # 모든 주요 화면에서 같은 번호가 바로 이어서 두 번 나오지 않는다
        for path in ["/scam-guide", "/category/services-financial-banks", "/question/telecom-best-general-5"]:
            html = self.get(path).get_data(as_text=True)
            text = re.sub(r"<[^>]+>", " ", html)
            self.assertIsNone(re.search(r"(?<!\d)(\d{2,4})\s+\1(?!\d)", text), path)

    def test_link_warning_on_key_pages(self):
        paths = [
            ("/", "home"),
            ("/scam-guide", "scam"),
            ("/category/services-financial-banks", "category"),
            ("/question/financial-payments-best-general-2", "question"),
            ("/brand/카카오뱅크", "brand"),
        ]
        for path, anchor in paths:
            html = self.get(path).get_data(as_text=True)
            self.assertIn(f'id="link-warning-h-{anchor}"', html, path)
            self.assertIn("문자(SMS)·카톡으로 온 파란 인터넷 주소(링크)는 먼저 누르지 마세요.", html, path)
            self.assertIn("‘새 앱을 깔아라’", html, path)
            self.assertIn("궁금하면 링크를 누르지 말고, 아래 공식 고객센터 전화나 가족에게 먼저 물어보세요.", html, path)

    # --- 검색 -------------------------------------------------------------
    def test_search(self):
        r = self.get("/search?q=" + "알뜰폰")
        html = r.get_data(as_text=True)
        self.assertEqual(r.status_code, 200)
        self.assertIn("알뜰폰", html)
        self.assertIn("질문", html)

    def test_search_empty_state(self):
        r = self.get("/search?q=zzzzqqqq")
        html = r.get_data(as_text=True)
        self.assertEqual(r.status_code, 200)
        self.assertIn("결과를 찾지 못했어요", html)
        self.assertIn("홈으로 돌아가기", html)

    # --- 그 밖의 화면 -----------------------------------------------------
    def test_glossary(self):
        r = self.get("/glossary")
        html = r.get_data(as_text=True)
        self.assertEqual(r.status_code, 200)
        for term in ["비대면", "핀테크", "앱테크", "약정", "오픈뱅킹", "실손", "공인인증서"]:
            self.assertIn(term, html)

    def test_about(self):
        r = self.get("/about")
        html = r.get_data(as_text=True)
        self.assertEqual(r.status_code, 200)
        self.assertIn("/categories/{key}/rankings", html)
        self.assertIn("/questions/{slug}/results", html)
        self.assertIn("출처: GenRank.com", html)
        self.assertIn("data/scam-news.json", html)
        self.assertIn("fetch_scam_news.py", html)

    def test_robots_sitemap_healthz(self):
        r = self.get("/robots.txt")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Sitemap:", r.get_data(as_text=True))
        r = self.get("/sitemap.xml")
        xml = r.get_data(as_text=True)
        self.assertEqual(r.status_code, 200)
        self.assertIn("<urlset", xml)
        self.assertIn("/category/services-financial-banks", xml)
        self.assertIn("/question/telecom-best-general-5", xml)
        r = self.get("/healthz")
        self.assertEqual(r.status_code, 200)
        payload = json.loads(r.get_data(as_text=True))
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["categories"], 11)

    def test_slow_state_demo(self):
        r = self.get("/?slow=1")
        self.assertEqual(r.status_code, 200)
        self.assertIn("응답이 조금 늦었어요", r.get_data(as_text=True))


class IllustrationAndNewsImageTests(unittest.TestCase):
    """이해를 돕는 AI 일러스트 4종과 뉴스 카드 이미지(직접 지정 또는 kind별 기본값)."""

    @classmethod
    def setUpClass(cls):
        app_module.app.testing = True
        cls.client = app_module.app.test_client()

    def test_guide_illustrations_exist_and_are_served(self):
        for name in ["guide-hero.png", "scam-fake-ad.png", "scam-sms-link.png", "scam-voice.png",
                     "comic-fake-ad.png", "comic-sms-link.png", "comic-voice.png"]:
            p = ROOT / "static" / "img" / name
            self.assertTrue(p.is_file(), name)
            data = p.read_bytes()
            self.assertGreater(len(data), 10_000, name)
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n", name)
            r = self.client.get(f"/static/img/{name}")
            try:
                self.assertEqual(r.status_code, 200, name)
                self.assertEqual(r.mimetype, "image/png", name)
            finally:
                r.close()

    def test_comic_images_are_256_color_palette_png(self):
        for name in ["comic-fake-ad.png", "comic-sms-link.png", "comic-voice.png"]:
            data = (ROOT / "static" / "img" / name).read_bytes()
            # PNG IHDR 색상 유형 바이트(25번째 바이트): 3 = indexed-color palette (256색 이하)
            self.assertEqual(data[25], 3, name)

    def test_news_cards_exist_linked_and_are_256_color_palette_png(self):
        data = json.loads((ROOT / "data" / "scam-news.json").read_text(encoding="utf-8"))
        html = self.client.get("/").get_data(as_text=True)
        for idx, it in enumerate(data["items"]):
            src = f"/static/img/news-{it['id']}.png"
            self.assertEqual(it.get("image"), src, it["id"])
            self.assertTrue((it.get("image_alt") or "").strip(), it["id"])
            p = ROOT / src.lstrip("/")
            self.assertTrue(p.is_file(), src)
            raw = p.read_bytes()
            self.assertGreater(len(raw), 10_000, src)
            self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n", src)
            self.assertEqual(raw[25], 3, src)
            # 첫 화면에는 대표 1건 + 카드 3건(앞 4건) 이미지가 실린다.
            if idx < 4:
                self.assertIn(src, html)

    def test_illustrations_are_placed_on_pages(self):
        home = self.client.get("/").get_data(as_text=True)
        scam = self.client.get("/scam-guide").get_data(as_text=True)
        question = self.client.get("/question/telecom-best-general-5").get_data(as_text=True)
        category = self.client.get("/category/services-financial-banks").get_data(as_text=True)
        # 사기 주의보 3종 카드: 4칸 만화
        for name in ["comic-fake-ad.png", "comic-sms-link.png", "comic-voice.png"]:
            self.assertIn(f"/static/img/{name}", home)
            self.assertIn(f"/static/img/{name}", scam)
        # 뉴스 카드: 뉴스마다 개별 카드 이미지(위 테스트에서 확인) + 메인 안내 그림
        self.assertIn("/static/img/guide-hero.png", home)
        self.assertIn("/static/img/guide-hero.png", question)
        self.assertIn("/static/img/guide-hero.png", category)

    def test_comic_captions_are_shown_under_comic(self):
        for path in ("/", "/scam-guide"):
            html = self.client.get(path).get_data(as_text=True)
            for num in ["①", "②", "③", "④"]:
                self.assertIn(f'<span class="comic-num" aria-hidden="true">{num}</span>', html, (path, num))
            self.assertIn("손주에게 직접 전화해 확인해요.", html)
            self.assertIn("손주나 112(경찰)에 직접 걸어 확인해요.", html)
            self.assertIn("누르지 않고 닫고, 가족과 상의해요.", html)

    def test_og_image_cache_version_with_empty_site_url(self):
        old = app_module.SITE_URL
        try:
            app_module.SITE_URL = ""
            html = self.client.get("/").get_data(as_text=True)
            self.assertIn('content="/static/og-image.png?v=20261224"', html)
            self.assertNotIn("//static/og-image.png", html)
        finally:
            app_module.SITE_URL = old

    def test_news_kind_fallback_images(self):
        self.assertEqual(app_module.news_image_fields({"kind": "스미싱"})[0], "/static/img/scam-sms-link.png")
        self.assertEqual(app_module.news_image_fields({"kind": "보이스피싱"})[0], "/static/img/scam-voice.png")
        self.assertEqual(app_module.news_image_fields({"kind": "개인정보유출"})[0], "/static/img/scam-fake-ad.png")
        self.assertEqual(app_module.news_image_fields({"kind": "기타"})[0], "/static/img/scam-fake-ad.png")
        self.assertEqual(app_module.news_image_fields({"kind": "스미싱", "image": "news-x.png"})[0], "/static/news-x.png")
        self.assertEqual(app_module.news_image_fields({"kind": "스미싱", "image": "/static/img/news-x.png"})[0], "/static/img/news-x.png")

    def test_news_item_custom_image_or_kind_fallback(self):
        old_path = app_module.SCAM_NEWS_PATH
        tmp = ROOT / "data" / "_tmp_news_image_test.json"
        sample = {
            "updated_at": "2026-12-23",
            "items": [
                {"id": "custom", "title": "새 뉴스", "kind": "스미싱", "date": "2026-12-23",
                 "summary": "요약", "actions": ["하나", "둘", "셋"],
                 "image": "/static/img/news-2026-12-23.png", "image_alt": "새 뉴스에 맞춘 그림",
                 "source": {"outlet": "연합뉴스", "title": "t", "url": "https://example.com/1", "published": "2026-12-23"}},
                {"id": "fallback", "title": "기본 그림 뉴스", "kind": "보이스피싱", "date": "2026-12-22",
                 "summary": "요약", "actions": ["하나", "둘", "셋"],
                 "source": {"outlet": "연합뉴스", "title": "t", "url": "https://example.com/2", "published": "2026-12-22"}},
            ],
        }
        try:
            tmp.write_text(json.dumps(sample, ensure_ascii=False), encoding="utf-8")
            app_module.SCAM_NEWS_PATH = tmp
            app_module._scam_news_cache.update({"mtime": None, "data": None})
            view = app_module.scam_news_view()
            self.assertEqual(view["lead"]["image"], "/static/img/news-2026-12-23.png")
            self.assertEqual(view["lead"]["image_alt"], "새 뉴스에 맞춘 그림")
            self.assertEqual(view["rest"][0]["image"], "/static/img/scam-voice.png")
            html = self.client.get("/").get_data(as_text=True)
            self.assertIn("/static/img/news-2026-12-23.png", html)
            self.assertIn("새 뉴스에 맞춘 그림", html)
            self.assertIn("/static/img/scam-voice.png", html)
        finally:
            app_module.SCAM_NEWS_PATH = old_path
            app_module._scam_news_cache.update({"mtime": None, "data": None})
            try:
                tmp.unlink()
            except FileNotFoundError:
                pass


class DataTests(unittest.TestCase):
    def test_scam_news_file(self):
        data = json.loads((ROOT / "data" / "scam-news.json").read_text(encoding="utf-8"))
        items = data["items"]
        self.assertGreaterEqual(len(items), 4)
        # 갱신일은 매일 아침 자동 갱신 때마다 바뀌므로 '최신 뉴스 날짜 이상'인지만 본다.
        self.assertRegex(data["updated_at"], r"^\d{4}-\d{2}-\d{2}T")
        self.assertGreaterEqual(data["updated_at"][:10], max(it["date"] for it in items))
        for it in items:
            self.assertEqual(len(it["actions"]), 3, it["id"])
            self.assertTrue(it["summary"], it["id"])
            self.assertRegex(it["date"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertTrue(it["source"]["url"].startswith("http"), it["id"])
            self.assertTrue(it["source"]["outlet"], it["id"])
        dates = [it["date"] for it in items]
        self.assertEqual(dates, sorted(dates, reverse=True))
        # 최신 뉴스 날짜는 매일 바뀌므로 갱신일과 크게 벌어지지 않는지만 본다.
        from datetime import date as _date
        self.assertTrue(0 <= (_date.fromisoformat(data["updated_at"][:10]) - _date.fromisoformat(dates[0])).days <= 7,
                        dates[0])
        kinds = {it["kind"] for it in items}
        self.assertTrue({"개인정보유출", "스미싱", "보이스피싱"} <= kinds, kinds)

    def test_relative_day_label(self):
        from datetime import date
        self.assertEqual(app_module.relative_day_label("2026-12-23", date(2026, 12, 23)), "2026.12.23 · 오늘")
        self.assertEqual(app_module.relative_day_label("2026-12-22", date(2026, 12, 23)), "2026.12.22 · 어제")
        self.assertEqual(app_module.relative_day_label("2026-12-13", date(2026, 12, 23)), "2026.12.13 · 10일 전")

    def test_scam_news_loader_missing_file(self):
        old = app_module.SCAM_NEWS_PATH
        try:
            app_module.SCAM_NEWS_PATH = ROOT / "data" / "no-such-scam-news.json"
            app_module._scam_news_cache.update({"mtime": None, "data": None})
            view = app_module.scam_news_view()
            self.assertIsNone(view["lead"])
            self.assertEqual(view["count"], 0)
        finally:
            app_module.SCAM_NEWS_PATH = old
            app_module._scam_news_cache.update({"mtime": None, "data": None})

    def test_healthz_reports_scam_news(self):
        app_module.app.testing = True
        payload = json.loads(app_module.app.test_client().get("/healthz").get_data(as_text=True))
        self.assertGreaterEqual(payload["scam_news"], 4)
        self.assertRegex(payload["scam_news_updated_at"], r"^\d{4}-\d{2}-\d{2}T")

    def test_scam_news_fetch_script_helpers(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import fetch_scam_news as fsn  # noqa: E402
        self.assertEqual(fsn.classify("택배·교통범칙금 사칭 스미싱 소비자경보"), "스미싱")
        self.assertEqual(fsn.classify("'셀프 감금' 보이스피싱 사례"), "보이스피싱")
        self.assertEqual(fsn.classify("한국신용카드결제 해킹으로 카드번호 유출"), "개인정보유출")
        self.assertEqual(fsn.clean_title("어떤 기사 - 연합뉴스", "연합뉴스"), "어떤 기사")
        self.assertEqual(len(fsn.ACTION_RULES["스미싱"]), 3)
        self.assertEqual(len(fsn.ACTION_RULES["보이스피싱"]), 3)
        self.assertEqual(len(fsn.ACTION_RULES["개인정보유출"]), 3)

    def test_snapshot_meta(self):
        meta = SNAP["meta"]
        self.assertEqual(meta["source"], "GenRank.com")
        self.assertEqual(meta["week_start"], "2026-12-20")
        self.assertEqual(meta["category_count"], 11)
        self.assertGreaterEqual(meta["question_count"], 70)
        self.assertEqual(meta["language"], "ko")

    def test_snapshot_categories_have_rankings_and_questions(self):
        for key, cat in SNAP["categories"].items():
            self.assertGreater(len(cat["rankings"]), 0, key)
            self.assertGreater(len(cat["questions"]), 0, key)
            self.assertEqual(cat["week_start"], "2026-12-20", key)
            self.assertTrue(cat["source_url"].startswith("https://www.genrank.com/ko-kr/c/"), key)

    def test_question_has_answers_and_attribution(self):
        for slug, q in SNAP["questions"].items():
            self.assertGreater(len(q["responses"]), 0, slug)
            self.assertEqual(q["week_start"], "2026-12-20", slug)
            self.assertTrue(q["source_url"].startswith("https://www.genrank.com/ko-kr/q/"), slug)

    def test_knowledge_phones_are_verified_shape(self):
        for slug, b in KB["brands"].items():
            for p in b.get("phones", []):
                digits = re.sub(r"\D", "", p["number"])
                self.assertTrue(2 <= len(digits) <= 12, (slug, p))
                self.assertTrue(p.get("source", "").startswith("http"), (slug, p))

    def test_known_phone_numbers(self):
        kb = KB["brands"]
        self.assertEqual(kb["카카오뱅크"]["phones"][0]["number"], "1599-3333")
        self.assertEqual(kb["토스뱅크"]["phones"][0]["number"], "1661-7654")
        self.assertEqual(kb["kb국민은행"]["phones"][0]["number"], "1588-9999")
        self.assertEqual(kb["케이뱅크"]["phones"][0]["number"], "1522-1000")
        self.assertEqual(kb["naver-pay"]["phones"][0]["number"], "1588-3819")
        self.assertEqual(kb["카카오페이"]["phones"][0]["number"], "1644-7405")
        self.assertEqual(kb["sk텔레콤"]["phones"][0]["number"], "1599-0011")
        self.assertEqual(kb["kt-m모바일"]["phones"][0]["number"], "1899-5000")
        self.assertEqual(kb["서울아산병원"]["phones"][0]["number"], "1688-7575")

    def test_brand_family_resolution(self):
        info, key = knowledge.resolve_brand(KB, "신한카드-mr-life", "신한카드 Mr.Life")
        self.assertEqual(key, "신한카드")
        self.assertEqual(info["phones"][0]["number"], "1544-7000")
        info, key = knowledge.resolve_brand(KB, "세브란스병원-연세의료원", "세브란스병원 (연세의료원)")
        self.assertEqual(info["phones"][0]["number"], "1599-1004")
        info, key = knowledge.resolve_brand(KB, "신한-sol트래블-체크", "신한 SOL트래블 체크")
        self.assertEqual(key, "신한카드")
        info, key = knowledge.resolve_brand(KB, "unknown-slug", "처음보는서비스")
        self.assertIsNone(info)

    def test_scam_types_have_three_checks_and_phones(self):
        self.assertEqual(len(KB["scam_types"]), 3)
        for s in KB["scam_types"]:
            self.assertEqual(len(s["check"]), 3, s["id"])
            self.assertGreaterEqual(len(s["never"]), 3, s["id"])
            for n in ["112", "1332", "118"]:
                self.assertIn(n, s["phones"], s["id"])
        # 세 유형 모두 링크 클릭 주의를 포함한다
        for s in KB["scam_types"]:
            joined = " ".join(s["signs"] + s["check"] + s["never"])
            self.assertIn("링크", joined, s["id"])
        lw = KB["link_warning"]
        self.assertGreaterEqual(len(lw["lines"]), 4)
        joined = " ".join(lw["lines"])
        for word in ["문자(SMS)", "카톡", "파란", "bit.ly", "새 앱", "원격제어 앱", "가족"]:
            self.assertIn(word, joined)

    def test_no_secret_key_in_tracked_files(self):
        """API 키(grk_...)가 .env 밖의 파일에 들어가면 안 된다."""
        offenders = []
        for p in ROOT.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(ROOT).as_posix()
            if rel == ".env" or rel.startswith("data/raw/") or rel.startswith("preview") or rel.endswith(".png"):
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            if "grk_" in text and "grk_발급받은_키" not in text:
                offenders.append(rel)
        self.assertEqual(offenders, [], offenders)

    def test_gitignore_has_env(self):
        self.assertIn(".env", (ROOT / ".gitignore").read_text(encoding="utf-8").split())


class EasyEngineTests(unittest.TestCase):
    def test_clean_text_removes_markdown(self):
        raw = "**굵게** [네이버페이](https://pay.naver.com) [1] _aqsma_abc_1\n| 이름 | 특징 |\n| --- | --- |\n| 네이버페이 | 포인트 |"
        out = easy.clean_text(raw)
        self.assertNotIn("**", out)
        self.assertNotIn("https://", out)
        self.assertNotIn("[1]", out)
        self.assertNotIn("---", out)
        self.assertIn("네이버페이", out)
        self.assertIn("포인트", out)

    def test_glossary_replacement_and_josa(self):
        gsorted = sorted(KB["glossary"], key=lambda g: len(g["term"]), reverse=True)
        out, terms = easy.simplify_sentence("비대면 진료 앱의 연회비를 확인합니다.", gsorted)
        self.assertIn("집에서 받는 진료", out)
        self.assertIn("카드 1년 사용료를", out)  # 바뀐 말에 맞춰 조사도 '를'로
        self.assertNotIn("연회비", out)
        self.assertTrue(any(t["term"] in ("비대면 진료", "연회비") for t in terms))
        self.assertIn("확인해요", out)

    def test_josa(self):
        self.assertEqual(easy.josa("카카오뱅크", "은는"), "는")
        self.assertEqual(easy.josa("알뜰폰", "은는"), "은")
        self.assertEqual(easy.josa("네이버 AI 탭", "은는"), "은")
        self.assertEqual(easy.fix_josa("요금 상품를 확인"), "요금 상품을 확인")

    def test_question_view(self):
        q = SNAP["questions"]["telecom-best-general-5"]
        view = easy.build_easy_question_view(q, KB["glossary"], KB.get("aliases"))
        self.assertEqual(view["total_models"], 6)
        self.assertEqual(len(view["models"]), 6)
        self.assertTrue(view["consensus"])
        self.assertEqual(view["consensus"][0]["model_count"], q["mention_summary"][0]["model_count"])
        for m in view["models"]:
            self.assertTrue(m["summary"])
            for s in m["sentences"]:
                self.assertTrue(s["easy"])
                self.assertLessEqual(len(s["easy"]), 100)


class ReadmeAndPhonePartsTests(unittest.TestCase):
    def test_readme_has_no_toggles_and_images_exist(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        lower = readme.lower()
        self.assertNotIn("<details", lower)
        self.assertNotIn("<summary", lower)
        imgs = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", readme)
        self.assertTrue(imgs)
        for src in imgs:
            self.assertTrue((ROOT / src).is_file(), src)
        self.assertIn("preview-accessibility.gif", readme)
        self.assertIn("preview-flow.gif", readme)

    def test_phone_parts_avoid_duplicate_number(self):
        p = knowledge.phone_parts("경찰 112", "112")
        self.assertEqual(p["name"], "경찰")
        self.assertEqual(p["number"], "112")
        p = knowledge.phone_parts("119", "119")
        self.assertEqual(p["name"], "")
        self.assertFalse(p["has_name"])
        p = knowledge.phone_parts("카카오뱅크 고객센터", "1599-3333")
        self.assertEqual(p["name"], "카카오뱅크 고객센터")
        self.assertEqual(knowledge.phone_display("SK 7모바일 고객센터", "1599-0999"), "SK 7모바일 고객센터 1599-0999")


class TtsApiAndDesignTests(unittest.TestCase):
    """아이폰 음성 버그 수정(서버 TTS 보조)과 새 디자인 토큰 검증."""

    @classmethod
    def setUpClass(cls):
        app_module.app.testing = True
        cls.client = app_module.app.test_client()

    def test_api_tts_rejects_empty_and_long_text(self):
        # GET /api/tts?text=... 도 지원한다. 글자가 없으면 400 JSON.
        r = self.client.get("/api/tts")
        self.assertEqual(r.status_code, 400)
        self.assertFalse(json.loads(r.get_data(as_text=True))["ok"])
        r = self.client.get("/api/tts?text=" + quote("   "))
        self.assertEqual(r.status_code, 400)
        r = self.client.get("/api/tts?text=" + quote("가" * (app_module.TTS_MAX_CHARS + 1)))
        self.assertEqual(r.status_code, 413)
        self.assertFalse(json.loads(r.get_data(as_text=True))["ok"])
        r = self.client.post("/api/tts", json={"text": "   "})
        self.assertEqual(r.status_code, 400)
        self.assertFalse(json.loads(r.get_data(as_text=True))["ok"])
        r = self.client.post("/api/tts", json={"text": "가" * (app_module.TTS_MAX_CHARS + 1)})
        self.assertEqual(r.status_code, 413)
        self.assertFalse(json.loads(r.get_data(as_text=True))["ok"])
        r = self.client.post("/api/tts", data="not json", content_type="text/plain")
        self.assertEqual(r.status_code, 400)

    def test_api_tts_synthesizes_audio_and_caches(self):
        calls = []
        old = app_module._tts_synthesize
        text = "테스트 문장이에요. 소리로 읽어 보세요."
        key = __import__("hashlib").sha1(text.encode("utf-8")).hexdigest()
        with app_module._TTS_LOCK:
            app_module._TTS_CACHE.pop(key, None)
        try:
            app_module._tts_synthesize = lambda t: (calls.append(t), b"ID3fake-mp3")[1]
            r1 = self.client.post("/api/tts", json={"text": text})
            r2 = self.client.post("/api/tts", json={"text": "  " + text + "  "})
        finally:
            app_module._tts_synthesize = old
            with app_module._TTS_LOCK:
                app_module._TTS_CACHE.pop(key, None)
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.mimetype, "audio/mpeg")
        self.assertEqual(r1.data, b"ID3fake-mp3")
        self.assertEqual(r1.headers.get("Cache-Control"), "no-store")
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.data, b"ID3fake-mp3")
        self.assertEqual(len(calls), 1)  # 같은 문장은 한 번만 합성

    def test_api_tts_get_synthesizes_audio_caches_and_supports_range(self):
        calls = []
        old = app_module._tts_synthesize
        text = "아이폰에서도 클릭하자마자 소리가 나요."
        key = __import__("hashlib").sha1(text.encode("utf-8")).hexdigest()
        with app_module._TTS_LOCK:
            app_module._TTS_CACHE.pop(key, None)
        try:
            app_module._tts_synthesize = lambda t: (calls.append(t), b"ID3fake-mp3-get")[1]
            r1 = self.client.get("/api/tts?text=" + quote(text))
            r2 = self.client.get("/api/tts?text=" + quote("  " + text + "  "))
            r3 = self.client.get("/api/tts?text=" + quote(text), headers={"Range": "bytes=0-3"})
        finally:
            app_module._tts_synthesize = old
            with app_module._TTS_LOCK:
                app_module._TTS_CACHE.pop(key, None)
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.mimetype, "audio/mpeg")
        self.assertEqual(r1.data, b"ID3fake-mp3-get")
        self.assertEqual(r1.headers.get("Cache-Control"), "public, max-age=86400")
        self.assertEqual(r1.headers.get("Accept-Ranges"), "bytes")
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.data, b"ID3fake-mp3-get")
        self.assertEqual(len(calls), 1)  # 같은 문장은 GET도 한 번만 합성
        # iOS Safari가 먼저 보내는 Range(bytes=0-1) 요청에 206으로 답한다
        self.assertEqual(r3.status_code, 206)
        self.assertEqual(r3.data, b"ID3f")
        self.assertEqual(r3.headers.get("Content-Range"), "bytes 0-3/15")

    def test_api_tts_returns_503_when_unavailable(self):
        old_g, old_e = app_module._GTTS, app_module._EDGE_TTS
        try:
            app_module._GTTS = None
            app_module._EDGE_TTS = None
            self.assertEqual(app_module.tts_engines(), [])
            r = self.client.post("/api/tts", json={"text": "안녕하세요"})
            r_get = self.client.get("/api/tts?text=" + quote("안녕하세요"))
        finally:
            app_module._GTTS = old_g
            app_module._EDGE_TTS = old_e
        self.assertEqual(r.status_code, 503)
        payload = json.loads(r.get_data(as_text=True))
        self.assertFalse(payload["ok"])
        self.assertIn("error", payload)
        self.assertEqual(r_get.status_code, 503)
        self.assertEqual(r_get.mimetype, "application/json")

    def test_tts_synthesize_falls_back_between_engines(self):
        class BrokenEdge:
            @staticmethod
            def Communicate(*_a, **_k):
                raise RuntimeError("edge down")

        class BrokenGtts:
            def __init__(self, *a, **k):
                pass

            def write_to_fp(self, _fp):
                raise RuntimeError("gtts 429")

        old_e, old_g = app_module._EDGE_TTS, app_module._GTTS
        old_synth = app_module._tts_synthesize
        try:
            app_module._EDGE_TTS = BrokenEdge
            app_module._GTTS = BrokenGtts
            with self.assertRaises(RuntimeError) as cm:
                old_synth("테스트")
            self.assertIn("edge-tts", str(cm.exception))
            self.assertIn("gTTS", str(cm.exception))
        finally:
            app_module._EDGE_TTS = old_e
            app_module._GTTS = old_g

    def test_tts_text_naturalizes_dates_and_keeps_phone_numbers(self):
        n = app_module.naturalize_tts_text
        self.assertEqual(n("개인정보유출 2026.12.23 · 오늘"), "개인정보유출 2026년 12월 23일, 오늘")
        self.assertEqual(n("2026-12-23 보도"), "2026년 12월 23일 보도")
        self.assertEqual(n("2026. 12. 23. 확인"), "2026년 12월 23일 확인")
        self.assertEqual(n("12/23 공지"), "12월 23일 공지")
        self.assertEqual(n("12.23. 공지"), "12월 23일 공지")
        self.assertEqual(n("소수 3.14와 1.5% 인상"), "소수 3.14와 1.5% 인상")
        for phone in ["1588-3333", "112", "1332", "118"]:
            self.assertIn(phone, n(f"전화 {phone} · 상담"))

    def test_api_tts_naturalizes_text_before_synthesis(self):
        calls = []
        old = app_module._tts_synthesize
        raw = "개인정보유출 2026.12.23 · 오늘 보도"
        expected = "개인정보유출 2026년 12월 23일, 오늘 보도"
        key = __import__("hashlib").sha1(expected.encode("utf-8")).hexdigest()
        with app_module._TTS_LOCK:
            app_module._TTS_CACHE.pop(key, None)
        try:
            app_module._tts_synthesize = lambda t: (calls.append(t), b"ID3native")[1]
            r = self.client.post("/api/tts", json={"text": raw})
        finally:
            app_module._tts_synthesize = old
            with app_module._TTS_LOCK:
                app_module._TTS_CACHE.pop(key, None)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(calls, [expected])

    def test_edge_tts_uses_news_anchor_voice_settings(self):
        seen = {}

        class FakeComm:
            def __init__(self, text, voice, **kwargs):
                seen.update({"text": text, "voice": voice})
                seen.update(kwargs)

            async def stream(self):
                yield {"type": "audio", "data": b"ID3"}

        class FakeEdge:
            Communicate = FakeComm

        old = app_module._EDGE_TTS
        try:
            app_module._EDGE_TTS = FakeEdge
            audio = app_module.asyncio.run(app_module._edge_tts_audio("테스트"))
        finally:
            app_module._EDGE_TTS = old
        self.assertEqual(audio, b"ID3")
        self.assertIn("SunHi", seen["voice"])
        self.assertEqual(seen["voice"], app_module.EDGE_TTS_VOICE)
        self.assertEqual(seen["rate"], app_module.EDGE_TTS_RATE)
        self.assertEqual(seen["pitch"], app_module.EDGE_TTS_PITCH)

    def test_healthz_reports_tts_server(self):
        payload = json.loads(self.client.get("/healthz").get_data(as_text=True))
        self.assertIn("tts_server", payload)
        self.assertIsInstance(payload["tts_server"], bool)
        self.assertIsInstance(payload["tts_engines"], list)
        self.assertEqual(payload["tts_max_chars"], app_module.TTS_MAX_CHARS)

    def test_robots_disallows_api(self):
        self.assertIn("Disallow: /api/", self.client.get("/robots.txt").get_data(as_text=True))

    def test_home_has_toast_and_ios_tts_script(self):
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn('id="tts-toast"', html)
        js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        for needle in [
            "buildSpeechChunks", "SPEECH_CHUNK_LEN", "ko-KR", "voiceschanged",
            "START_TIMEOUT_MS", "fallbackFromSpeech", "/api/tts?text=", "sharedAudio",
            "unlockSharedAudio", "isIosOrMobile", "SERVER_FIRST", "소리 준비 중", "소리 멈추기",
            "playing", "무음 모드", "사파리", "onerror", "onend",
            "naturalizeDates", "KOREAN_ORDINALS", "blockPause",
        ]:
            self.assertIn(needle, js)
        # 클릭 핸들러 안에서 동기적으로 src 설정 + play()를 호출하는지(앞에 fetch/setTimeout 없이)
        self.assertRegex(js, r'sharedAudio\.src\s*=\s*"/api/tts\?text="\s*\+\s*encodeURIComponent\(')
        self.assertIn("sharedAudio.play()", js)
        # 100자 안팎 청크인지
        chunk_len = int(re.search(r"SPEECH_CHUNK_LEN\s*=\s*(\d+)", js).group(1))
        self.assertGreaterEqual(chunk_len, 60)
        self.assertLessEqual(chunk_len, 120)

    def test_design_tokens_and_mobile_layout_rules(self):
        css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
        for token in ["#F8F9FA", "#FFFFFF", "#DCE1E7", "#15334E", "#1E6B4E", "#A63D2F", "--tap:", "--gap:", "--radius:"]:
            self.assertIn(token, css)
        # 터치 영역 48px 이상 · 모바일 4칸 메뉴 · 글자 크기 3등분
        self.assertIn("max(48px", css)
        self.assertIn("repeat(4, minmax(0, 1fr))", css)
        self.assertIn("repeat(3, minmax(0, 1fr))", css)
        self.assertNotIn("#FBF6EA", css)
        self.assertNotIn("#FFE500", css.split('html[data-contrast="high"]')[0])  # 밝은 모드에는 원색 노랑 없음
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn('name="theme-color" content="#F8F9FA"', html)

    def test_requirements_include_gtts(self):
        req = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
        self.assertIn("gtts", req)
        self.assertIn("edge-tts", req)
        self.assertIn("flask", req)
        self.assertIn("gunicorn", req)


if __name__ == "__main__":
    unittest.main()
