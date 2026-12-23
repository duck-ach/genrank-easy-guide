# 손주처럼 쉬운 AI 안내소

**GenRank 개발·영상 공모전 2027 (개발 트랙, 참가번호 0568) 출품용 웹 서비스 프로토타입**

> AI가 추천한 은행·통신·보험·병원, 어려운 말은 쉽게 풀고 사기 주의까지 알려드려요.

- **한 줄 소개**: ChatGPT·네이버 AI 등 AI 6곳이 추천한 순위·답변(GenRank.com 측정 결과)을 어르신 눈높이의 쉬운 한국어로 풀고, 서비스별 **사기·주의 포인트**, **검증한 공식 고객센터 전화번호(`tel:`)**, **가족에게 확인 부탁하는 문구**를 함께 보여 주는 웹 서비스예요.
- **해결하려는 문제**: AI가 은행·결제·보험·대출·통신 서비스를 추천할 때 ‘비대면, 핀테크, 앱테크, 약정, 오픈뱅킹, 실손, 공인인증’ 같은 어려운 말을 그대로 쓰고, 고령자가 당하기 쉬운 주의사항(창구 유무, 문자 링크 주의, 공식 고객센터 번호)을 빠뜨립니다.
- **누가 쓰나**: 스마트폰이 익숙하지 않은 어르신, 저시력자, 시각장애인, 그리고 어르신의 결정을 함께 확인하는 가족.
- **회원가입·로그인 없이** 링크만 열면 첫 화면에서 바로 쓸 수 있어요.

## 미리보기

| 파일 | 내용 |
| --- | --- |
| `preview.png` | 데스크톱 첫 화면 (전체) |
| `preview-mobile.png` / `preview-mobile-top.png` | 모바일 첫 화면 (390×844, 전체 / 첫 화면) |
| `preview-question-desktop-top.png` | 질문 화면 (데스크톱) |
| `preview-question-mobile.png` / `preview-question-top.png` | 질문 화면 (모바일) |
| `preview-answer-card.png` | AI 답변 한 곳의 ‘쉬운 말 풀이’ 카드 |
| `preview-scam-mobile.png` / `preview-scam-top.png` | AI 시대 사기 주의보 (모바일) |
| `preview-contrast.png` | 고대비 + 큰 글씨 모드 첫 화면 (접근성) |
| `static/og-image.png` | 공유 미리보기 이미지 (1200×630) |

스크린샷은 `python scripts/screenshot_preview.py`로 로컬 서버를 잠깐 띄워 Playwright(Chromium headless)로 다시 찍을 수 있어요. (Linux에서 Chromium 라이브러리가 따로 있으면 `LD_LIBRARY_PATH=/workspace/syslibs/root/usr/lib/x86_64-linux-gnu python3 scripts/screenshot_preview.py`처럼 실행해요.)

## 화면과 기능

| 주소 | 화면 | 핵심 내용 |
| --- | --- | --- |
| `/` | 첫 화면 | ① 큰 접근성 바(고대비·글자 크기 3단계·소리로 듣기) ② **오늘의 최신 사기·해킹·개인정보유출 뉴스**(발생 일자·출처·한 줄 요약·내 대처법 3줄) ③ AI 사기 주의보 3종 요약 ④ **AI 추천 쉬운 말 확인** 핵심 3버튼(은행·금융 / 통신·알뜰폰 / 간편결제) + 검색 |
| `/category/<key>` | 분야별 순위 | AI 6곳 추천 순위(상위 50곳, 지난주 대비 변화), 이 분야의 질문, 분야별 주의 사항, 공식 전화 |
| `/question/<slug>` | 질문·쉬운 말 풀이 | AI 6곳의 답변을 **한 문장씩 쉬운 말로** 풀이 + 원문 보기 + 답변별 소리 듣기, AI가 말한 곳, 사기·주의 포인트, 공식 번호, 가족 확인 문구 복사 |
| `/brand/<slug>` | 서비스 페이지 | AI 추천 순위, 이 서비스가 나온 질문, 사기·주의 포인트, 공식 고객센터 전화, 가족 확인 문구 |
| `/scam-guide` | **AI 시대 요즘 유행하는 사기 주의보** | ① AI 가짜 사진·영상 광고 ② AI 목소리 사칭(보이스피싱) ③ AI 추천 1위 사칭 스미싱 — 각각 ‘이렇게 확인하세요(딱 3줄)’, ‘절대 하지 마세요’, 확인·신고 전화(112·1332·118) |
| `/glossary` | 쉬운 말 사전 | 비대면·핀테크·앱테크·약정·오픈뱅킹·실손·공인인증 등 46개 용어를 쉬운 말로 (화면 내 거르기 지원) |
| `/search?q=` | 검색 | 질문·분야·서비스 검색. **빈 결과**일 때는 다른 질문을 권하는 안내 카드 |
| `/about` | 자료 안내 | 쓴 API 경로, 측정 주, 출처 표기, 한계, 상태 안내 |
| `/robots.txt`, `/sitemap.xml`, `/healthz` | 색인·상태 | 검색엔진 색인용, JSON 상태 점검 |

### 어르신·저시력자·시각장애인을 위한 화면
- **글자 크기 3단계**(보통 20px / 크게 24px / 아주 크게 28px) — 선택값 유지(`localStorage`)
- **고대비 모드** 토글(검은 바탕 + 노란 글씨) — 선택값 유지. 첫 화면 맨 위에 노란/검정 대비 아이콘 배지가 붙은 큰 ‘고대비 켜기’ 버튼을 따로 두었어요.
- **‘이 화면 소리로 듣기’** (Web Speech API, 한국어 음성) — 첫 화면의 큰 접근성 바와 다른 화면의 머리말에 있고, 답변별 ‘이 답변 듣기’ 버튼도 있어요.
- **‘가족에게 확인 부탁하기’** — 문구 원클릭 복사 + `sms:`로 문자 보내기
- **공식 전화 버튼(`tel:`)** — 눌러서 바로 전화
- 한 카드에 한 메시지, 큰 버튼(높이 3rem≈60px), 굵은 테두리, 진한 먹색, 그라데이션·유리 효과 없음
- 스크린리더용: `<html lang="ko">`, 건너뛰기 링크, 랜드마크(`header`/`nav`/`main`/`footer`), 제목 단계, `aria-label`·`aria-current`·`aria-pressed`, `aria-live` 상태 알림, 초점 테두리

### 첫 화면의 최신 사기·해킹·개인정보유출 뉴스 (`data/scam-news.json`)
- 2026-12-23 기준 웹 검색으로 확인한 한국의 실제 보도(연합뉴스 등) 7건을 쉬운 말로 줄여 넣었어요: ① 12.23 한국신용카드결제 해킹(카드번호·병원 환자 정보) ② 12.22 섹타나인 추가 유출 ③ 12.15 ‘셀프 감금’ 보이스피싱 ④ 12.13 금감원 택배비·교통범칙금 사칭 스미싱 주의보 ⑤ 12.12 풀무원 유출(공동현관 비밀번호) ⑥ 12.10 롯데온 714만명 유출 ⑦ 12.08 NHN페이코 570만명 유출.
- 각 항목은 **발생 일자(‘2026.12.23 · 오늘’처럼 오늘 기준 표시)·유형·한 줄 요약·내 대처법 3줄·출처 기사 제목/주소**를 가져요. 첫 화면에는 가장 최근 4건을 크게(1건 대표 + 3장), 나머지는 ‘그 밖의 최근 소식’에 접어 둬요.
- 갱신: `python3 scripts/fetch_scam_news.py` (Google 뉴스 RSS에서 최근 기사만 골라 더하고, 손으로 확인한 `curated: true` 항목은 그대로 둬요). `--dry-run`으로 미리 보기, `--offline`으로 현재 파일 점검.

### 안내하는 상태
- **빈 결과** — 검색 결과 없음(예: `/search?q=zzzzqqqq`), 추천 서비스 없음 안내
- **느린 응답** — 화면 넘어갈 때 0.9초 뒤 “화면을 불러오는 중이에요” 표시, `?slow=1`이면 1.2초 지연 후 “응답이 조금 늦었어요” 배너 (예: `/?slow=1`), 응답 헤더 `X-Render-Time-Ms`
- **API 오류·오래된 자료** — 스냅샷 파일이 없으면 503 안내 화면, 2주 넘게 오래됐거나 최근 수집이 실패했으면 화면 위 배너(마지막 성공 자료로 계속 보여 줌)

### 검색엔진·AI 색인
- 모든 페이지 **서버 사이드 렌더링**(Flask + Jinja2) — 첫 HTML에 실제 콘텐츠가 들어 있음
- 페이지마다 고유 `title`, `description`, `canonical`, Open Graph(`og:title/description/image/url`), Twitter 카드
- 고유 URL: `/category/<key>`, `/question/<slug>`, `/brand/<slug>`
- `/robots.txt`, `/sitemap.xml`(분야 11 + 활성 질문 + 브랜드)

## 로컬 실행 방법

```bash
cd /workspace/genrank-contest-app

# 1) (한 번) 의존성 — Flask만 필요. (스크린샷을 다시 찍을 때만 playwright 필요)
python3 -m pip install flask

# 2) GenRank.com API 키 설정 (커밋하지 마세요)
cp .env.example .env
#   .env 파일에 GENRANK_API_KEY=<발급받은 키> 를 적거나, 환경변수로 넘겨도 됩니다.
#   export GENRANK_API_KEY=<발급받은 키>

# 3) GenRank.com 자료 받기 (하루 호출 한도 보호: 이미 받은 응답은 캐시 / ETag 304 사용)
python3 scripts/fetch_genrank.py           # 없는 것만 받고 data/genrank-snapshot.json 생성
python3 scripts/fetch_genrank.py --build   # API 호출 없이 스냅샷만 다시 만들기

# 4) 서버 실행 → http://127.0.0.1:5000
python3 app.py
#   PORT=8080 HOST=0.0.0.0 python3 app.py 처럼 바꿀 수 있습니다.
#   배포 시 SITE_URL=https://내주소 를 주면 canonical·og:url·sitemap이 그 주소로 나갑니다.

# 5) 테스트
python3 -m unittest discover -s tests -v

# 6) (선택) 미리보기 스크린샷 다시 찍기
python3 scripts/screenshot_preview.py
```

> 지금 저장소에는 2026-12-23에 받아 둔 스냅샷(`data/genrank-snapshot.json`, 측정 주 **2026-12-20**, 방법론 v7.2)이 들어 있어, 키 없이도 화면을 바로 볼 수 있습니다.
> 새 주간 자료가 나오면 `python3 scripts/fetch_genrank.py --force`로 갱신하세요.

### 환경변수
| 이름 | 필수 | 설명 |
| --- | --- | --- |
| `GENRANK_API_KEY` | 자료 갱신 시 | GenRank.com API v2 키. `.env` 또는 환경변수로만 읽음 |
| `SITE_URL` | 배포 시 | canonical·og:url·sitemap·robots에 쓰는 공개 주소 (기본 `http://localhost:5000`) |
| `HOST`, `PORT` | 아니오 | Flask 바인딩 주소·포트 (기본 `127.0.0.1:5000`) |
| `GENRANK_MIN_INTERVAL` | 아니오 | API 호출 최소 간격(초). 기본 2.2초(분당 30회 한도 보호) |

## 사용한 GenRank.com API v2 경로

Base URL: `https://www.genrank.com/api/v2` · 헤더 `Authorization: Bearer $GENRANK_API_KEY` · 모든 요청에 `language=ko`
문서: <https://www.genrank.com/api/v2/docs.md> · 데이터 이용 표기: **Source: GenRank.com / 출처: GenRank.com**

| # | 경로 (실제 호출) | 쓰는 곳 |
| --- | --- | --- |
| 1 | `GET /runs?language=ko&weeks=4` | 최신 **완료(completed)** 국민 측정 주 확인 → 측정 주 `week_start` |
| 2 | `GET /categories/{key}/rankings?language=ko&limit=50` | 분야별 순위(순위·지난주 순위·점수) — 11개 분야 (`services-financial-banks`, `services-financial-payments`, `services-financial-creditcards`, `services-financial-insurance`, `services-financial-loans`, `services-telecom-mobile`, `services-telecom-mvno`, `services-telecom-internet`, `software-health-telemedicine`, `services-health-checkup`, `services-health`) |
| 3 | `GET /categories/{key}/questions?language=ko&limit=200` | 분야(하위 포함)의 질문 목록 — `services-health`는 233개 중 어르신이 자주 찾는 12개 질문을 골라 사용 |
| 4 | `GET /questions/{slug}/results?language=ko` | 질문별 AI 6곳의 **답변 원문**·언급 브랜드·인용 출처 — 활성 질문 72개 |

- 호출 기록: `data/raw/fetch-log.json` (시각·경로·상태·남은 일일 한도). 이번 수집에서 일일 한도 900개 남음(개발 트랙 키: 분당 30 / 하루 1,000 / 월 10,000).
- 응답은 `data/raw/`에 그대로 캐시하고, `ETag`/`If-None-Match`(304)로 바뀐 것만 다시 받습니다. 429(`RATE_LIMITED`/`QUOTA_EXCEEDED`)·503은 `Retry-After` 만큼 기다렸다 재시도합니다.
- 화면은 `data/genrank-snapshot.json`만 읽습니다(서버가 API를 직접 부르지 않음). 모든 데이터 옆에 **측정 주(`week_start`)** 와 **출처: GenRank.com**을 달고, 각 카테고리·질문·브랜드의 **GenRank.com 실제 페이지**(`https://www.genrank.com/ko-kr/c/<key>`, `/ko-kr/q/<slug>`, `/ko-kr/e/<slug>`)로 링크합니다.

## API 키 보안
- 키는 **`.env` 파일(또는 환경변수)** 에만 있습니다. `.gitignore`에 `.env`가 들어 있어 커밋되지 않습니다.
- 소스코드·템플릿·앱 스크립트·README·테스트 어디에도 키 문자열이 없습니다. (`tests/test_app.py::test_no_secret_key_in_tracked_files`가 .env 밖에서 키 접두 문자열을 검사)
- `.env.example`에는 자리표시자만 있습니다.
- 서버 코드는 `GENRANK_API_KEY`가 없으면 자료 수집만 건너뛰고, 캐시된 스냅샷으로 화면을 그립니다.

## 파일 구조

```
genrank-contest-app/
├── app.py                    # Flask 서버 사이드 렌더링 앱 (라우트·오류 화면·sitemap·robots·healthz)
├── easy.py                   # 쉬운 말 번역 엔진 (마크다운 정리 → 문장 나누기 → 용어 바꾸기 → 조사 맞추기 → 핵심 문장 고르기)
├── knowledge.py              # knowledge.json 로더 (용어사전·사기 유형·분야/브랜드 주의·공식 번호 찾기)
├── data/
│   ├── genrank-snapshot.json # 화면이 읽는 캐시 스냅샷 (분야 11 · 질문 72 · 브랜드 814)
│   ├── scam-news.json        # 첫 화면 최신 사기·해킹·개인정보유출 뉴스 7건 (2026-12-23 갱신)
│   ├── knowledge.json        # 손으로 검증한 쉬운 말 사전 46개 · 사기 유형 3개 · 분야 11개 · 서비스 77곳 · 질문 메모 8개
│   └── raw/                  # GenRank.com API 원본 응답 캐시 + ETag + 호출 기록
├── scripts/
│   ├── fetch_genrank.py      # API 호출·캐시·스냅샷 생성 (GENRANK_API_KEY를 .env/환경변수에서만 읽음)
│   ├── fetch_scam_news.py    # 최신 사기·해킹·유출 뉴스 RSS 수집 → data/scam-news.json 갱신
│   ├── make_og_image.py      # static/og-image.png 생성
│   └── screenshot_preview.py # 로컬 서버 + Playwright 미리보기 스크린샷
├── templates/                # base, index, category, question, brand, scam_guide, glossary, search, about, error, partials
├── static/                   # styles.css (글자 3단계·고대비), app.js (소리 듣기·복사·느린 응답 안내·용어 거르기), og-image.png
├── tests/test_app.py         # unittest 38개 (첫 화면 단순화·최신 뉴스·접근성 바·키 노출 검사 등)
├── preview*.png              # 미리보기 스크린샷
├── .env / .env.example / .gitignore
└── README.md
```

## 쉬운 말 풀이는 어떻게 동작하나요?
외부 LLM을 부르지 않고 **서버 안 규칙**으로 다듬습니다(`easy.py`).

1. 마크다운(굵게·표·링크·각주·출처 번호)을 걷어 내고 문장을 나눕니다.
2. 용어사전 46개로 어려운 말을 쉬운 말로 바꾸고, 받침에 맞춰 조사를 고칩니다(예: `연회비를` → `카드 1년 사용료를`).
3. `~합니다/~입니다/~습니다`를 `~해요/~이에요` 말투로 바꿉니다.
4. 브랜드 이름·추천 표현이 있는 문장을 골라 답변마다 최대 4문장으로 줄이고, 96자에서 자릅니다.
5. 답변마다 한 줄 요약을 만듭니다 — “챗GPT는 ‘KT M모바일’(1번), ‘유모바일’(4번) 순으로 말했어요.”
6. 바꾼 문장 옆에 `용어 = 뜻` 작은 딱지를 붙이고, ‘AI가 한 원래 말 보기’로 원문을 그대로 확인할 수 있습니다.

## 사기·주의 지식과 공식 전화번호
- `data/knowledge.json`의 모든 전화번호는 **2026-12-23에 각 기관·회사의 공식 안내(공식 홈페이지 등)에서 확인**했고, `phones[].source`에 확인한 주소와 `note`(운영 시간·어르신 전용 번호 등)를 함께 적었습니다. 예: 카카오뱅크 1599-3333, 토스뱅크 1661-7654, KB국민은행 1588-9999, 케이뱅크 1522-1000, 네이버페이 1588-3819, 카카오페이 1644-7405, SK텔레콤 1599-0011, KT M모바일 1899-5000, 서울아산병원 1688-7575, 국민건강보험공단 1577-1000.
- 확인한 번호가 없는 서비스는 **번호를 지어내지 않고** “공식 홈페이지나 카드 뒷면 번호로 확인하세요(전화번호 안내 114)”라고 안내합니다.
- 사기 주의보의 확인·신고 전화: **112(경찰) · 1332(금융감독원) · 118(한국인터넷진흥원)**, 그 밖에 119·129(보건복지상담센터)·1397(서민금융콜센터)·109(자살예방 상담).
- 분야별 기본 주의 사항(예: 인터넷은행은 창구가 없음, 문자 속 링크로 앱 설치 유도는 100% 사기, 대출 수수료 선입금은 100% 사기)을 모든 서비스 카드에 붙입니다.

## 출처 표기와 한계
- 순위·점수·답변 원문은 GenRank.com 측정 결과를 **그대로** 씁니다. 측정 주와 방법론 버전을 함께 적고, 데이터를 바꾸거나 다시 가중치를 매기지 않습니다. GenRank.com이 어떤 브랜드도 보증하는 것처럼 쓰지 않습니다.
- ‘쉬운 말 풀이’는 AI 답변 원문을 규칙으로 다듬은 **2차 가공**이며, 원문을 항상 함께 볼 수 있습니다.
- AI 답변과 순위는 틀릴 수 있고, 전화번호·운영 시간은 바뀔 수 있습니다. 화면 곳곳에 “공식 번호로 다시 확인하세요”라고 안내합니다.
- 이 프로토타입은 GenRank.com 공모전 출품용이며 GenRank.com의 공식 서비스가 아닙니다.

## GitHub 업로드·배포를 위해 남은 단계
1. **저장소 만들기**: GitHub에 새 저장소를 만들고 이 폴더에서 `git init && git add . && git commit`(확인: `git status`에 `.env`가 없어야 함 — `.gitignore`에 이미 포함).
2. **원격 연결·푸시**: `git remote add origin <URL> && git push -u origin main`.
3. **배포(예: Render/Railway/Fly.io 등)**: `pip install flask gunicorn` 후 실행 명령 `gunicorn app:app --bind 0.0.0.0:$PORT`, 환경변수 `SITE_URL=https://<배포주소>` 설정, `GENRANK_API_KEY`는 호스팅의 비밀(Secret)로 넣고 **저장소에는 넣지 않음**.
4. **주간 갱신**: 배포 환경에서 `python scripts/fetch_genrank.py`를 주 1회(일요일 밤~월요일) 돌리거나, 스냅샷을 갱신해 커밋. 이 프로토타입은 오래된 자료(14일 초과)와 최근 수집 실패(24시간 내 4xx/5xx)를 화면에 배너로 알려 줍니다.
5. **공모전 제출**: GenRank 공모전 페이지에 저장소 주소·배포 주소·소개 자료를 등록(마감 2027-01-11 23:59). 제출 전 `SITE_URL` 기준 `og:image`·`sitemap.xml`이 공개 주소로 나오는지 확인.
6. (선택) 배포 후 `/healthz`로 상태 점검, `python -m unittest discover -s tests` 통과 확인.
