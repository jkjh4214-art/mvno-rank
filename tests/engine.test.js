/* 알뜰폰 순위표 엔진 테스트 v2 — 손계산 기대값 기준 */
(function () {
  'use strict';
  var E = (typeof MvnoEngine !== 'undefined') ? MvnoEngine
    : (typeof module === 'object' ? require('../engine.js') : null);
  var pass = 0, fail = 0, msgs = [];

  function ok(cond, name, extra) {
    if (cond) { pass++; }
    else { fail++; msgs.push('FAIL ' + name + (extra ? ' :: ' + extra : '')); }
  }
  function eq(a, b, name) { ok(a === b, name, 'got ' + JSON.stringify(a) + ' want ' + JSON.stringify(b)); }

  /* ---------- 1. 월평균 계산 (손계산) ---------- */
  var term = { kind: 'term', price: 10, afterPrice: 5500, promoMonths: 10, listPrice: 28600 };
  eq(E.totalCost(term, 6), 60, 'term 6개월 총액 10×6=60');
  eq(E.monthlyAvg(term, 6), 10, 'term 6개월 월평균 10');
  eq(E.totalCost(term, 12), 11100, 'term 12개월 총액 10×10+5500×2=11,100');
  eq(E.monthlyAvg(term, 12), 925, 'term 12개월 월평균 925');
  eq(E.totalCost(term, 24), 77100, 'term 24개월 총액 10×10+5500×14=77,100');
  eq(E.monthlyAvg(term, 24), 3213, 'term 24개월 월평균 3,213 (3,212.5 반올림)');

  var life = { kind: 'life', price: 1900, afterPrice: 1900, listPrice: 6490 };
  eq(E.monthlyAvg(life, 6), 1900, 'life 6개월');
  eq(E.monthlyAvg(life, 24), 1900, 'life 24개월');
  eq(E.totalCost(life, 24), 45600, 'life 24개월 총액 45,600');

  var regular = { kind: 'regular', price: 28600, afterPrice: 28600, listPrice: 28600 };
  eq(E.monthlyAvg(regular, 12), 28600, 'regular 12개월');

  var longTerm = { kind: 'term', price: 1000, afterPrice: 30000, promoMonths: 24 };
  eq(E.monthlyAvg(longTerm, 6), 1000, '할인 24개월 > 유지 6개월이면 전부 할인가');
  eq(E.monthlyAvg(longTerm, 24), 1000, '할인 24개월 = 유지 24개월이면 전부 할인가');

  /* 3단계 요금: 2개월 무료 → 3~6개월 9,900원 → 7개월부터 32,945원 */
  var tiers3 = { kind: 'term', price: 0, afterPrice: 32945, promoMonths: 6, listPrice: 63195,
    tiers: [ { months: 2, price: 0 }, { months: 4, price: 9900 }, { months: null, price: 32945 } ] };
  eq(E.totalCost(tiers3, 6), 39600, '3단계 6개월 총액 9,900×4=39,600');
  eq(E.monthlyAvg(tiers3, 6), 6600, '3단계 6개월 월평균 6,600');
  eq(E.totalCost(tiers3, 12), 237270, '3단계 12개월 총액 39,600+32,945×6=237,270');
  eq(E.monthlyAvg(tiers3, 12), 19773, '3단계 12개월 월평균 19,773');
  eq(E.totalCost(tiers3, 24), 632610, '3단계 24개월 총액 632,610');
  eq(E.monthlyAvg(tiers3, 24), 26359, '3단계 24개월 월평균 26,359');
  eq(E.priceLine(tiers3), '월 0원 → 3개월 후 9,900원 → 7개월 후 32,945원', '3단계 priceLine');
  eq(E.risesWithin(tiers3, 2), false, '3단계 2개월엔 인상 없음');
  eq(E.risesWithin(tiers3, 3), true, '3단계 3개월에 인상');

  eq(E.risesWithin(term, 6), false, '6개월엔 인상 없음');
  eq(E.risesWithin(term, 12), true, '12개월엔 인상');
  eq(E.risesWithin(life, 24), false, '평생요금제는 인상 없음');
  eq(E.risesWithin(regular, 24), false, '정가는 인상 없음');

  /* ---------- 2. 표기 ---------- */
  eq(E.won(1900), '1,900', 'won 1900');
  eq(E.won(77100), '77,100', 'won 77100');
  eq(E.dataLabel({ dataMB: 7168 }), '7GB', 'dataLabel 7GB');
  eq(E.dataLabel({ dataMB: 512 }), '512MB', 'dataLabel 512MB');
  eq(E.dataLabel({ dataMB: 0 }), '데이터 없음', 'dataLabel 없음');
  eq(E.dataLabel({ dataMB: 30720 }), '30GB', 'dataLabel 30GB');

  /* 일 제공량 표기·환산 */
  eq(E.dailyDataMB({ dataText: '월11GB+매일2GB' }), 2048, 'dailyDataMB 월11GB+매일2GB = 2GB');
  eq(E.dailyDataMB({ dataText: '13/일 2GB' }), 2048, 'dailyDataMB 13/일 2GB = 2GB');
  eq(E.dailyDataMB({ dataText: '매일5GB' }), 5120, 'dailyDataMB 매일5GB = 5GB');
  eq(E.dailyDataMB({ dataText: '월7GB+추가10GB' }), 0, 'dailyDataMB 추가데이터만 있으면 0');
  eq(E.effectiveDataMB({ dataMB: 13312, dataText: '월11GB+매일2GB' }), 72704, 'effectiveDataMB 11GB+매일2GB = 71GB');
  eq(E.effectiveDataMB({ dataMB: 5120, dataText: '매일5GB' }), 153600, 'effectiveDataMB 매일5GB = 150GB');
  eq(E.effectiveDataMB({ dataMB: 17408, dataText: '월7GB+추가10GB' }), 17408, 'effectiveDataMB 추가데이터만 있으면 그대로');
  eq(E.dataLabel({ dataMB: 13312, dataText: '월11GB+매일2GB' }), '월 11GB + 매일 2GB', 'dataLabel 월11GB+매일2GB');
  eq(E.dataLabel({ dataMB: 12288, dataText: '월10GB+매일2GB' }), '월 10GB + 매일 2GB', 'dataLabel 월10GB+매일2GB');
  eq(E.dataLabel({ dataMB: 5120, dataText: '매일5GB' }), '매일 5GB', 'dataLabel 매일5GB');
  eq(E.dataLabel({ dataMB: 13312, dataText: '13/일 2GB' }), '월 11GB + 매일 2GB', 'dataLabel 13/일 2GB');
  eq(E.dataLabel({ dataMB: 17408, dataText: '17/일 2G' }), '월 15GB + 매일 2GB', 'dataLabel 17/일 2G');
  eq(E.speedLabel(0.4, '400Kbps'), '400Kbps · 카톡 글자만 · 사진 느림', 'speedLabel 400Kbps');
  eq(E.speedLabel(1, '1Mbps'), '1Mbps · 카톡·웹·유튜브 저화질(480p)', 'speedLabel 1Mbps');
  eq(E.speedLabel(3, '3Mbps'), '3Mbps · 유튜브 HD(720p)·SNS 무난', 'speedLabel 3Mbps');
  eq(E.speedLabel(5, '5Mbps'), '5Mbps · 유튜브 고화질(1080p) 쾌적', 'speedLabel 5Mbps');
  eq(E.speedLabel(10, '10Mbps'), '10Mbps · 초고화질·핫스팟 쾌적', 'speedLabel 10Mbps');
  eq(E.speedLabel(null, null), '다 쓰면 추가요금', 'speedLabel 추가요금');
  eq(E.priceLine(term), '월 10원 → 10개월 후 5,500원', 'priceLine 기간할인');
  eq(E.priceLine(life), '월 1,900원', 'priceLine 평생');
  eq(E.priceNote(term, 24).indexOf('24개월 월평균 3,213원') === 0, true, 'priceNote 월평균 문구');

  /* ---------- 3. 필터 ---------- */
  eq(E.matchesTab(term, 'term'), true, '탭 기간할인');
  eq(E.matchesTab(term, 'life'), false, '탭 평생요금제');
  eq(E.matchesTab(regular, 'regular'), true, '탭 정가');
  eq(E.matchesTab(term, 'all'), true, '탭 전체');

  eq(E.matchesPeriod({ kind: 'term', promoMonths: 24 }, 'ge12'), true, '기간 12개월 이상');
  eq(E.matchesPeriod({ kind: 'term', promoMonths: 12 }, 'ge12'), true, '기간 12개월 경계');
  eq(E.matchesPeriod({ kind: 'term', promoMonths: 7 }, '6to12'), true, '기간 6~12');
  eq(E.matchesPeriod({ kind: 'term', promoMonths: 6 }, '6to12'), true, '기간 6~12 경계');
  eq(E.matchesPeriod({ kind: 'term', promoMonths: 5 }, '1to6'), true, '기간 1~6');
  eq(E.matchesPeriod({ kind: 'life' }, 'life'), true, '기간 평생할인');
  eq(E.matchesPeriod({ kind: 'regular' }, 'none'), true, '기간 할인 없음');
  eq(E.matchesPeriod({ kind: 'term', promoMonths: 7 }, 'life'), false, '기간할인은 평생 아님');

  eq(E.matchesPreset({ dataMB: 1024 }, 'wifi'), true, '프리셋 와이파이 1GB 경계');
  eq(E.matchesPreset({ dataMB: 6144 }, 'wifi'), true, '프리셋 와이파이 6GB');
  eq(E.matchesPreset({ dataMB: 7168 }, 'wifi'), false, '프리셋 와이파이 7GB 제외');
  eq(E.matchesPreset({ dataMB: 7168 }, 'web'), true, '프리셋 웹 7GB');
  eq(E.matchesPreset({ dataMB: 20480 }, 'web'), false, '프리셋 웹 20GB 제외');
  eq(E.matchesPreset({ dataMB: 20480 }, 'video'), true, '프리셋 영상 20GB');
  eq(E.matchesPreset({ dataMB: 37888 }, 'video'), true, '프리셋 영상 37GB');
  eq(E.matchesPreset({ dataMB: 51200 }, 'video'), false, '프리셋 영상 50GB 제외');
  eq(E.matchesPreset({ dataMB: 102400 }, '100gb'), true, '프리셋 대용량 100GB 경계');
  eq(E.matchesPreset({ dataMB: 153600 }, '100gb'), true, '프리셋 대용량 150GB');
  eq(E.matchesPreset({ dataMB: 101376 }, '100gb'), false, '프리셋 대용량 99GB 제외');
  eq(E.matchesPreset({ dataMB: 97280 }, '100gb'), false, '프리셋 대용량 95GB 제외');
  eq(E.matchesPreset({ dataMB: null }, '100gb'), false, '프리셋 대용량 데이터 없음 제외');
  eq(E.matchesPreset({ dataMB: 102400, kind: 'life' }, '100gb'), true, '프리셋 대용량 평생요금제 포함');
  eq(E.matchesPreset({ dataMB: 10240, qosMbps: 3 }, 'unlimited'), true, '프리셋 무제한 3Mbps');
  eq(E.matchesPreset({ dataMB: 10240, qosMbps: null }, 'unlimited'), false, '프리셋 무제한 추가요금 제외');
  eq(E.matchesPreset({ dataMB: 10240, qosMbps: 10 }, 'unlimited'), true, '프리셋 무제한 10Mbps 포함');
  eq(E.matchesPreset({ dataMB: 10240, qosMbps: 1 }, 'unlimited'), true, '프리셋 무제한 1Mbps 경계');
  eq(E.matchesPreset({ dataMB: 10240, qosMbps: 0.4 }, 'unlimited'), false, '프리셋 무제한 400Kbps 제외');
  eq(E.matchesPreset({ dataMB: 13312, dataText: '월11GB+매일2GB' }, 'web'), false, '프리셋 웹에 매일 2GB(71GB) 오분류 없음');
  eq(E.matchesPreset({ dataMB: 13312, dataText: '월11GB+매일2GB' }, 'wifi'), false, '프리셋 와이파이에 매일 2GB 오분류 없음');
  eq(E.matchesPreset({ dataMB: 13312, dataText: '월11GB+매일2GB' }, 'mid'), true, '프리셋 50~99GB에 월11GB+매일2GB');
  eq(E.matchesPreset({ dataMB: 13312, dataText: '13/일 2GB' }, 'mid'), true, '프리셋 50~99GB에 13/일 2GB');
  eq(E.matchesPreset({ dataMB: 5120, dataText: '매일5GB' }, '100gb'), true, '프리셋 100GB 이상에 매일5GB(150GB)');
  eq(E.matchesPreset({ dataMB: 5120, dataText: '매일5GB' }, 'mid'), false, '매일5GB는 50~99GB 아님');
  eq(E.matchesPreset({ dataMB: 51200 }, 'mid'), true, '프리셋 50~99GB 50GB 경계');
  eq(E.matchesPreset({ dataMB: 101376 }, 'mid'), true, '프리셋 50~99GB 99GB 경계');
  eq(E.matchesPreset({ dataMB: 102400 }, 'mid'), false, '프리셋 50~99GB 100GB 제외');

  eq(E.matchesSpeed({ qosMbps: 0.4 }, 'only04'), true, '속도 400Kbps');
  eq(E.matchesSpeed({ qosMbps: 1 }, 'min1'), true, '속도 1Mbps 이상');
  eq(E.matchesSpeed({ qosMbps: 0.4 }, 'min1'), false, '속도 400Kbps는 1Mbps 미만');
  eq(E.matchesSpeed({ qosMbps: null }, 'charged'), true, '속도 추가요금');
  eq(E.matchesSpeed({ qosMbps: 3 }, 'charged'), false, '속도 3Mbps는 추가요금 아님');

  eq(E.matchesPrice({ price: 10000 }, 'under10000'), true, '가격 1만원 이하 경계');
  eq(E.matchesPrice({ price: 10900 }, 'under10000'), false, '가격 1만원 초과');
  eq(E.matchesPrice({ kind: 'term', price: 5940, afterPrice: 29700, promoMonths: 7 }, 'under10000', 24), false, '가격 필터 24개월 월평균 22,770은 1만원 초과 제외');
  eq(E.matchesPrice({ kind: 'term', price: 5940, afterPrice: 29700, promoMonths: 7 }, 'under10000', 6), true, '가격 필터 6개월(전부 할인) 월평균 5,940은 포함');
  eq(E.matchesPrice({ kind: 'term', price: 5940, afterPrice: 29700, promoMonths: 7 }, 'under20000', 12), true, '가격 필터 12개월 월평균 15,840은 2만원 이하');
  eq(E.matchesPrice({ kind: 'term', price: 10, afterPrice: 5500, promoMonths: 10 }, 'under10000', 24), true, '가격 필터 월평균 3,213은 1만원 이하');
  eq(E.matchesPayType({ payType: '선불' }, 'postpaid'), false, 'matchesPayType 선불은 후불만에서 제외');
  eq(E.matchesPayType({ payType: '후불' }, 'prepaid'), false, 'matchesPayType 후불은 선불만에서 제외');
  eq(E.matchesPayType({ payType: '선불' }, 'prepaid'), true, 'matchesPayType 선불만');
  eq(E.matchesPayType({ payType: '선불' }, 'all'), true, 'matchesPayType 전체');

  /* ---------- 4. 검색·정렬 ---------- */
  var sample = [
    { name: 'A 평생', operator: 'freet', operatorName: '프리티', network: 'SKT', kind: 'life', price: 1900, afterPrice: 1900, dataMB: 512, qosMbps: null, voiceUnlimited: false, smsUnlimited: false, eligibility: 'all' },
    { name: 'B 기간', operator: 'mobing', operatorName: '모빙', network: 'KT', kind: 'term', price: 10, afterPrice: 5500, promoMonths: 10, dataMB: 5120, qosMbps: 1, voiceUnlimited: true, smsUnlimited: true, eligibility: 'all' },
    { name: 'C 정가', operator: 'hello', operatorName: 'LG헬로모바일', network: 'LGU+', kind: 'regular', price: 28600, afterPrice: 28600, dataMB: 30720, qosMbps: 5, voiceUnlimited: true, smsUnlimited: true, eligibility: 'all' },
    { name: 'D 시니어', operator: 'sk7', operatorName: 'SK세븐모바일', network: 'SKT', kind: 'life', price: 3900, afterPrice: 3900, dataMB: 1024, qosMbps: null, voiceUnlimited: false, smsUnlimited: false, eligibility: 'senior' }
  ];
  var r1 = E.search(sample, { months: 24 });
  eq(r1.total, 3, '기본 검색은 가입대상 제한 제외');
  eq(r1.rows[0].plan.name, 'A 평생', '월평균 낮은 순 1위 A');
  eq(r1.rows[1].avg, 3213, '2위 B 월평균 3,213');
  eq(r1.rows[2].plan.name, 'C 정가', '3위 C');
  var r2 = E.search(sample, { months: 6 });
  eq(r2.rows[0].avg, 10, '6개월이면 B가 10원');
  eq(r2.rows[0].plan.name, 'B 기간', '6개월 기준 1위 B');
  eq(r2.rows[1].plan.name, 'A 평생', '6개월 기준 2위 A');
  var r3 = E.search(sample, { includeRestricted: true });
  eq(r3.total, 4, '대상 제한 포함하면 4건');
  var r4 = E.search(sample, { tab: 'life', includeRestricted: true });
  eq(r4.total, 2, '평생 탭 2건(대상 제한 포함)');
  eq(E.search(sample, { tab: 'life' }).total, 1, '평생 탭 기본은 대상 제한 제외');
  var r5 = E.search(sample, { network: 'KT' });
  eq(r5.total, 1, 'KT망 1건');
  var r6 = E.search(sample, { operator: 'sk7', includeRestricted: true });
  eq(r6.total, 1, '통신사 필터');
  var r7 = E.search(sample, { voiceUnlimited: true });
  eq(r7.total, 2, '통화 무제한 2건');
  var r8 = E.search(sample, { keyword: '평생' });
  eq(r8.total, 1, '키워드 검색');
  var r9 = E.search(sample, { sort: 'first' });
  eq(r9.rows[0].plan.price, 10, '첫 달 요금 정렬');
  var r10 = E.search(sample, { sort: 'data' });
  eq(r10.rows[0].plan.dataMB, 30720, '데이터 많은 순');
  var r11 = E.search(sample, { limit: 2 });
  eq(r11.rows.length, 2, 'limit 잘라내기');
  eq(r11.total, 3, 'limit 와도 total은 전체 건수');
  var r12 = E.search(sample, { period: 'none' });
  eq(r12.total, 1, '할인 없음 필터');

  var termPrice = { name: 'E 기간', operator: 'freet', operatorName: '프리티', network: 'SKT', kind: 'term', price: 5940, afterPrice: 29700, promoMonths: 7, dataMB: 15360, qosMbps: 3, voiceUnlimited: true, smsUnlimited: true, eligibility: 'all', payType: '후불' };
  var prepaidPlan = { name: 'F 선불', operator: 'freet', operatorName: '프리티', network: 'SKT', kind: 'regular', price: 9900, afterPrice: 9900, dataMB: 3072, qosMbps: 1, voiceUnlimited: true, smsUnlimited: true, eligibility: 'all', payType: '선불' };
  eq(E.search([termPrice], { price: 'under10000', months: 24 }).total, 0, '검색 가격 필터 24개월 월평균 22,770 제외');
  eq(E.search([termPrice], { price: 'under10000', months: 6 }).total, 1, '검색 가격 필터 6개월 월평균 5,940 포함');
  eq(E.search([termPrice], { payType: 'postpaid' }).total, 1, '검색 후불만 포함');
  eq(E.search([termPrice], { payType: 'prepaid' }).total, 0, '검색 선불만에서 후불 제외');
  eq(E.search([termPrice, prepaidPlan], { payType: 'prepaid' }).total, 1, '검색 선불만 1건');
  eq(E.search([termPrice, prepaidPlan], { payType: 'postpaid' }).total, 1, '검색 후불만은 선불 제외');
  eq(E.search([termPrice, prepaidPlan], {}).total, 2, 'payType 미지정이면 전체');

  var sum = E.summarize(sample);
  eq(sum.count, 4, 'summarize count');
  eq(sum.kinds.life, 2, 'summarize life');
  eq(sum.kinds.term, 1, 'summarize term');

  /* ---------- 5. 실제 데이터 불변식 ---------- */
  if (typeof MVNO_DATA !== 'undefined') {
    var plans = MVNO_DATA.plans || [];
    ok(plans.length > 600, '실데이터 600건 이상', plans.length);
    var bad = 0, termBad = 0, lifeBad = 0, avgBad = 0, urlBad = 0;
    for (var i = 0; i < plans.length; i++) {
      var p = plans[i];
      if (!p.url || p.url.indexOf('https://') !== 0) urlBad++;
      if (!p.network || !p.operator || !p.name) bad++;
      if (p.kind === 'term') {
        if (!(p.promoMonths > 0) || !(p.afterPrice > p.price)) termBad++;
      } else if (p.kind === 'life') {
        if (p.afterPrice !== p.price) lifeBad++;
      }
      var a6 = E.monthlyAvg(p, 6), a12 = E.monthlyAvg(p, 12), a24 = E.monthlyAvg(p, 24);
      if (p.avg6 !== undefined && (a6 !== p.avg6 || a12 !== p.avg12 || a24 !== p.avg24)) avgBad++;
      if (p.kind === 'term' && a6 > a24 + 1 && p.promoMonths >= 6) avgBad++;
    }
    eq(bad, 0, '필수 필드 누락 0건');
    eq(urlBad, 0, 'https 직링크 0건 누락');
    eq(termBad, 0, '기간할인 정합성(개월수>0, 인상) 0건 위반');
    eq(lifeBad, 0, '평생요금제 정합성(가격 불변) 0건 위반');
    eq(avgBad, 0, 'build_data 월평균과 엔진 계산 불일치 0건');
    var kinds = E.summarize(plans).kinds;
    ok(kinds.life > 200, '평생요금제 200건 이상', kinds.life);
    ok(kinds.term > 200, '기간할인 200건 이상', kinds.term);

    /* 일 제공량 요금제: 표기에 '매일'이 살아 있고 체감 구간이 50GB 이상이어야 한다 */
    var dailyPlans = plans.filter(function (p) { return E.dailyDataMB(p) > 0; });
    ok(dailyPlans.length > 0, '실데이터 일 제공량 요금제 존재', dailyPlans.length);
    var dailyBad = 0;
    dailyPlans.forEach(function (p) {
      if (E.dataLabel(p).indexOf('매일') < 0) dailyBad++;
      if (E.effectiveDataMB(p) < 50 * 1024) dailyBad++;
      if (E.matchesPreset(p, 'web') || E.matchesPreset(p, 'wifi')) dailyBad++;
    });
    eq(dailyBad, 0, '실데이터 일 제공량 표기·구간 오류 0건');

    /* 가격대 1만원 이하(24개월 월평균) 결과에 월평균 1만원 초과가 섞이면 안 된다 */
    var under = E.search(plans, { price: 'under10000', months: 24, includeRestricted: true, payType: 'all' });
    var priceBad = 0;
    for (var ui = 0; ui < under.rows.length; ui++) if (under.rows[ui].avg > 10000) priceBad++;
    eq(priceBad, 0, '가격대 1만원 이하 24개월 월평균 1만원 초과 0건');
    ok(under.total > 50, '가격대 1만원 이하 결과 50건 이상', under.total);
    /* ---------- 6. 확장 사업자 표본(사업자 화면 값과 대조한 값) ---------- */
    var byId = {};
    plans.forEach(function (p) { byId[p.id] = p; });
    function spot(id, price, after, kind, months, label) {
      var p = byId[id];
      ok(!!p, label + ' 존재', id);
      if (!p) return;
      eq(p.price, price, label + ' 월 요금');
      eq(p.afterPrice, after, label + ' 할인 뒤 요금');
      eq(p.kind, kind, label + ' 분류');
      eq(p.promoMonths, months, label + ' 할인개월');
    }
    spot('bizinm-100011', 24000, 24000, 'life', null, '비즈인 [평생]100GB+5Mbps');
    spot('bizinm-100016', 0, 32945, 'term', 6, '비즈인 11GB+일2GB+3Mbps 3단계');
    if (byId['bizinm-100016']) {
      eq(byId['bizinm-100016'].avg24, 26359, 'bizinm-100016 24개월 월평균 26,359');
      eq(E.priceLine(byId['bizinm-100016']), '월 0원 → 3개월 후 9,900원 → 7개월 후 32,945원', 'bizinm-100016 3단계 표기');
    }
    spot('bizinm-100012', 45100, 45100, 'life', null, '비즈인 [평생]100GB+5Mbps(네이버페이)');
    spot('bizinm-100018', 21000, 66855, 'term', 24, '비즈인 100GB+5Mbps(밀리의서재)');
    spot('bizinm-100022', 9000, 16000, 'term', 12, '비즈인 7GB+1Mbps(밀리의서재)');
    spot('eyes-10693', 26000, 26000, 'life', null, '아이즈 [L]5G 아이즈팩 150GB+');
    spot('chance-LPZ1004190', 10500, 45760, 'term', 7, '찬스 100GB+5Mbps');
    spot('amo-82190', 8900, 46200, 'term', 7, 'A모바일 올라잇 100GB+ 밀리의서재');
    spot('sky-pl244n949', 39400, 39400, 'life', null, '스카이라이프 모두 충분 100GB+(CU)');
    spot('shake-PL2584118_7', 25900, 25900, 'life', null, '쉐이크 100GB+_모아진 무제한');
    spot('shake-PL23AO887_55', 11000, 45100, 'term', 7, '쉐이크딜 100GB+ 7개월');

    var opCount = {};
    plans.forEach(function (p) { opCount[p.operatorName] = (opCount[p.operatorName] || 0) + 1; });
    ok(Object.keys(opCount).length >= 10, '사업자 10곳 이상 수집', Object.keys(opCount).length);
    ['비즈인모바일', '쉐이크모바일', '아이즈모바일', 'A모바일', 'KT스카이라이프', '찬스모바일'].forEach(function (nm) {
      ok((opCount[nm] || 0) > 0, nm + ' 데이터 존재', opCount[nm]);
    });

    /* 평생요금제 + 100GB 이상 1위는 비즈인 24,000원 */
    var lifeBig = E.search(plans, { tab: 'life', preset: '100gb', months: 24, includeRestricted: true, payType: 'all', sort: 'avg' });
    ok(lifeBig.total > 10, '평생+100GB 이상 10건 이상', lifeBig.total);
    if (lifeBig.rows.length) {
      eq(lifeBig.rows[0].plan.price, 24000, '평생+100GB 1위 24,000원');
      eq(lifeBig.rows[0].plan.operatorName, '비즈인모바일', '평생+100GB 1위 사업자');
    }
  } else {
    msgs.push('NOTE 실제 데이터(MVNO_DATA) 없이 엔진 테스트만 실행');
  }

  console.log(msgs.join('\n'));
  console.log('RESULT pass=' + pass + ' fail=' + fail);
  if (typeof process !== 'undefined' && process.exit) process.exit(fail ? 1 : 0);
})();
