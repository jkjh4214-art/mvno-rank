# 실체감가랩 — 알뜰폰 실체감가 순위표

알뜰폰 요금제를 **표시요금**이 아니라 **유지기간 동안 실제로 내는 월평균(실체감가)** 으로 비교하는 정적 웹 도구입니다.

- 라이브: https://jkjh4214-art.github.io/mvno-rank/
- 데이터: KTOA **스마트초이스**(smartchoice.or.kr) 공개 요금제 비교 데이터 (로그인·API키 불필요)
- 수집: 2026-12-17 02:49 KST · 요금제 888건 (SKT 126 · KT 412 · LGU+ 350) · 사업자 20곳 · 프로모션 문구 포착 73건(정상가 전환 57건)

## 무엇을 하나

| 기능 | 설명 |
| --- | --- |
| 실체감가 계산 | 유지기간 6·12·24개월 선택 → `(할인가 × 할인개월 + 정상가 × 잔여개월) ÷ 유지개월` |
| 정상가 전환 표시 | “7개월 10원 → 8개월차 28,600원” 같은 프로모션 함정을 배지로 노출 |
| 필터 | 통신망(SKT·KT·LGU+), 데이터 구간(QoS 5/3/1Mbps·400Kbps·100GB·15GB·7GB·라이트), 통화·문자 무제한, 유심, 키워드 |
| 정렬 | 실체감가·정상가·표시요금·할인 총액·데이터량 |
| 출처 표기 | “KTOA 스마트초이스 공개 데이터 기준 · {수집일시 KST} 갱신” 배지 |
| 개인정보 | 서버 전송 없음. 모든 계산은 브라우저 안에서. 익명 통계(GA4 `G-3ELPQWRYY4`)만 |

## 데이터 원칙

- 스마트초이스가 실제로 준 필드만 사용합니다: `TEL_NAME`(사업자), `MVNO_NETWORK_NAME`(망), `PLAN_NAME`, `PLAN_PRICE`(표시 월요금), `PLAN_DISPLAY_DATA/VOICE/SMS`, `MVNO_GOODS_TYPE_NAME`, 상세 API(`/smc/mobile/getDA_Display.do`)의 `PLAN_FREE_DATA`(MB)·`DATA_LIMIT_SPEED`(QoS)·`PLAN_FREE_VOICE`·`PLAN_FREE_SMS`·`PLAN_URL`·`PLAN_PUBLIC`(사업자 안내 문구).
- **프로모션(할인가·할인개월·정상가)은 상세 문구에 적힌 경우에만** 채웁니다. 없는 요금제는 추정하지 않고 “프로모션 정보 없음”으로 표시하며, 표시요금을 유지 요금으로 계산합니다.
- 유심비·가입비·사은품은 공개 데이터에 없어 계산에서 제외합니다.
- 스마트초이스 API 제약(실측): 한 조회 200건 상한, 전체 조회 700건에서 절단, **SK망 + 3만원 이상 구간은 서버가 500 예외**를 반환합니다. 그래서 요금구간 × 통신망 버킷으로 나눠 수집하며, 선언 928건 중 888건을 받았습니다(미수집 40건은 전부 SK망 3만원 이상 구간).

## 파일

| 파일 | 역할 |
| --- | --- |
| `index.html` | 화면·설명·FAQ·SEO 메타(canonical, OG/Twitter, JSON-LD 2종, GA4, 구글·네이버 소유확인) |
| `engine.js` | 실체감가 계산 엔진(의존성 없음, 브라우저/Node 공용) |
| `app.js` | 화면 렌더·필터·정렬 |
| `styles.css` | 디자인(다크 모드, 390px 대응) |
| `plans.json` | 수집 데이터 + 메타(수집일시·건수·통신망별) |
| `robots.txt` · `sitemap.xml` · `site.webmanifest` · `favicon.svg` · `og-cover.png` | 검색·설치·미리보기 |
| `mobile-check.html` | 390px 가로 넘침 측정용(noindex) |

테스트 도구는 저장소에 올리지 않고 로컬 작업 폴더(`handoffs/📱-알뜰폰-실체감가-자동-순위표-제작-배포/`)에 둡니다.

| 로컬 파일 | 역할 |
| --- | --- |
| `scripts/fetch_plans.py` | 스마트초이스 목록·상세 수집기(이어받기·재시도) |
| `scripts/build_data.py` | 원본 → `plans.json` 변환 + 프로모션 문구 파서 |
| `tests/engine.test.js` | 엔진 단위 테스트 91건 |
| `tests/expected-values.md` | 교차 검증용 대표 시나리오 기대값 |
| `tools/run-tests-quickjs.py` | Node 없는 환경용 테스트 러너 |
| `tools/cross-check.py` | 독립 파이썬 산식 대조 2,664건 + 데이터 검증 |
