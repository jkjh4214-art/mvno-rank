# 알뜰폰 요금제 순위표 (mvno-rank) v2

사업자 **공식 직영몰**에서 직접 받아 온 알뜰폰 요금제를
**평생요금제 / 기간할인 / 정가**로 나눠, 유지기간(6·12·24개월) **월평균**으로 정렬하는 무인 웹툴입니다.

- 라이브: https://jkjh4214-art.github.io/mvno-rank/
- 이전 버전(v1)은 KTOA 스마트초이스 공개 데이터를 썼고, 사업자 실제 판매가와 최대 260배 차이가 났습니다.
  v2는 KTOA를 **전면 폐기**하고 사업자 직영몰만 씁니다.

## 수집 대상 (2026-12-17 기준 659건)

| 사업자 | 수집 경로 | 건수 |
|---|---|---|
| 프리티 | `api.freet.co.kr/plan/v1/list` + `/detail` (기본료·현재가·기간할인 개월·평생할인액) | 187 |
| 모빙 | `www.mobing.co.kr/api/product/getPlanList` (정가·현재가·평생할인액·기간할인 개월) | 206 |
| LG헬로모바일 | `direct.lghellovision.net/fund/ajaxRateList.do` (정가·직영몰가·`평생요금`/`N개월 후 X원`) | 150 |
| SK세븐모바일 | `www.sk7mobile.com/prod/data/callingPlanList.do` + 요금제 상세(기본료·프로모션 할인 후 기본료·`해지 전까지 평생 적용`) | 116 |

- **넣지 않은 곳**: 할인기간을 사업자 화면에서 확정할 수 없는 곳(KT엠모바일·U+유모바일은 상세 화면에 할인 종료 시점 표기가 없음)은
  “무리하게 추정하지 않는다” 원칙에 따라 비웠습니다. 할인기간 표기가 확인되면 추가합니다.
- **제외 기준**: 자동이체·제휴 조건을 충족해야 나오는 가격(예: 프리티 하나은행·NH올원뱅크 요금제), 해외 본인인증 전용,
  사업자가 할인기간을 표기하지 않은 요금제.

## 값의 원칙

- 금액·할인 개월·할인 뒤 요금은 **사업자가 표시한 값 그대로**입니다. 추정해서 채우지 않습니다.
- 제휴카드·결합할인은 넣지 않습니다(상단에 명시).
- 판매 목록에 없는 요금제는 수집 대상에 없으므로 단종 상품이 순위에 오르지 않습니다.

## 분류 규칙

| 분류 | 판정 |
|---|---|
| 평생요금제 | 사업자가 할인 종료 시점을 정하지 않음 (프리티 `foreverDiscAmt`, 헬로모바일 `평생요금`, SK세븐 `해지 전까지 평생 적용`) |
| 기간할인 | `N개월 후 X원` 표기가 있어 요금이 오르는 요금제 |
| 정가 | 할인 없음 |

- 기간할인 중 할인 뒤에도 평생할인이 남는 상품(프리티·모빙)은 “기간할인 뒤에도 평생할인 유지”로 표시하고 **기간할인**으로 분류합니다(요금이 오르므로).

## 파일

```
index.html  app.js  engine.js  styles.css  plans.json
scripts/fetch_direct.py   # 사업자 4곳 직접 수집 (fail-closed)
scripts/parsers.py        # 원본 → 표준 레코드
scripts/build_data.py     # 표준 레코드 → plans.json (월평균 6/12/24)
tools/cross-check.py      # 원본 대조 + 독립 월평균 재계산 (전수)
tools/run-tests-quickjs.py tests/engine.test.js   # 엔진 단위 테스트
tools/make-og.py          # OG 이미지
data/raw/                 # 사업자 원본 응답 보관
```

## 갱신

```bash
python3 scripts/fetch_direct.py      # 4곳 수집 (약 5분)
python3 scripts/build_data.py        # plans.json 생성
python3 tools/cross-check.py         # 전수 대조
python3 tools/run-tests-quickjs.py   # 엔진 테스트
```

**Fail-closed**: 한 사업자의 결과가 0건이거나 직전 정상 건수의 80% 미만이면 그 사업자의 기존 정상 데이터를 덮어쓰지 않고
유지하며, `plans.json` 의 `meta.operators[].status` 에 `stale` 로 남깁니다. 사업자별 마지막 확인 시각도 함께 기록합니다.

## 데이터 한계

- 유심비·배송비·사은품·페이백은 월 요금에 넣지 않았습니다.
- 사업자 페이지가 JS로 그려지는 곳(프리티·모빙)은 표 값이 사업자 API 응답과 같습니다. 화면 캡처 대조는 서버 렌더링 사업자(LG헬로모바일·SK세븐모바일)에서 수행했습니다.
- 요금·이벤트는 사업자 사정으로 수시로 바뀝니다. 가입 전 사업자 페이지에서 최종 확인하세요.
