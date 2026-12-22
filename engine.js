/* 알뜰폰 순위표 계산 엔진 v2 (의존성 없음 · 브라우저/Node 공용)
 *
 * 값은 전부 사업자 직영몰이 표시한 숫자다. 엔진이 하는 일은 두 가지뿐이다.
 *  1) 유지기간(6·12·24개월) 동안의 월평균 계산
 *  2) 조건(탭·필터)으로 골라 정렬
 *
 * plan = {
 *   price      지금 내는 월 요금        afterPrice  할인 끝난 뒤 월 요금
 *   listPrice  사업자가 표시한 정가     promoMonths 할인 개월수(기간할인일 때)
 *   kind       'life' | 'term' | 'regular'
 *   dataMB, qosMbps, qosText, voiceUnlimited, smsUnlimited ...
 * }
 */
(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.MvnoEngine = api;
})(typeof globalThis !== 'undefined' ? globalThis : (typeof self !== 'undefined' ? self : this), function () {
  'use strict';

  var HORIZONS = [6, 12, 24];
  var DEFAULT_HORIZON = 24;

  /* 데이터를 다 쓴 뒤 속도 — 숫자와 생활어를 함께 쓴다 */
  var SPEEDS = [
    { key: 's10', mbps: 10, num: '10Mbps', easy: '초고화질·핫스팟 쾌적' },
    { key: 's5', mbps: 5, num: '5Mbps', easy: '유튜브 고화질(1080p) 쾌적' },
    { key: 's3', mbps: 3, num: '3Mbps', easy: '유튜브 HD(720p)·SNS 무난' },
    { key: 's1', mbps: 1, num: '1Mbps', easy: '카톡·웹·유튜브 저화질(480p)' },
    { key: 's04', mbps: 0.4, num: '400Kbps', easy: '카톡 글자만 · 사진 느림' }
  ];

  /* 쓰는 양 프리셋 — 일 제공량(매일 X GB)은 30일치로 환산한 effectiveDataMB 로 분류한다 */
  var PRESETS = [
    { key: 'wifi', label: '와이파이 위주', sub: '1~6GB', test: function (p) { var mb = effectiveDataMB(p); return mb >= 1024 && mb < 7 * 1024; } },
    { key: 'web', label: '웹서핑·카톡', sub: '7~15GB', test: function (p) { var mb = effectiveDataMB(p); return mb >= 7 * 1024 && mb < 20 * 1024; } },
    { key: 'video', label: '영상 하루 1시간', sub: '20~37GB', test: function (p) { var mb = effectiveDataMB(p); return mb >= 20 * 1024 && mb < 50 * 1024; } },
    { key: 'mid', label: '영상 넉넉', sub: '50~99GB', test: function (p) { var mb = effectiveDataMB(p); return mb >= 50 * 1024 && mb < 100 * 1024; } },
    { key: '100gb', label: '데이터 대용량', sub: '100GB 이상', test: function (p) { return effectiveDataMB(p) >= 100 * 1024; } },
    { key: 'unlimited', label: '무제한', sub: '다 쓰면 1Mbps 이상', test: function (p) { return p.qosMbps >= 1; } }
  ];

  var KIND_LABEL = { life: '평생요금제', term: '기간할인', regular: '정가' };

  /* ------------------------------------------------------------ 계산 */

  /** 할인 끝난 뒤 월 요금 */
  function afterPriceOf(p) {
    return typeof p.afterPrice === 'number' ? p.afterPrice : p.price;
  }

  /** 유지기간 h 개월 총액 (tiers 가 있으면 단계별 요금을 순서대로 적용) */
  function totalCost(p, h) {
    if (!(h > 0)) throw new Error('h must be > 0');
    if (p.tiers && p.tiers.length) {
      var sum = 0, rem = h;
      for (var i = 0; i < p.tiers.length && rem > 0; i++) {
        var t = p.tiers[i];
        var n = (t.months == null) ? rem : Math.min(t.months, rem);
        sum += t.price * n;
        rem -= n;
      }
      if (rem > 0) sum += afterPriceOf(p) * rem;
      return sum;
    }
    if (p.kind === 'term' && p.promoMonths) {
      var m = Math.min(p.promoMonths, h);
      return p.price * m + afterPriceOf(p) * (h - m);
    }
    return p.price * h;
  }

  /** 유지기간 h 개월 월평균 */
  function monthlyAvg(p, h) {
    return Math.round(totalCost(p, h) / h);
  }

  /** 유지기간 안에 요금이 오르는가 */
  function risesWithin(p, h) {
    if (p.tiers && p.tiers.length) {
      var start = 1;
      for (var i = 1; i < p.tiers.length; i++) {
        var prev = p.tiers[i - 1];
        if (prev.months != null) start += prev.months;
        if (start <= h && p.tiers[i].price > prev.price) return true;
      }
      return false;
    }
    return !!(p.kind === 'term' && p.promoMonths && p.promoMonths < h);
  }

  /* ------------------------------------------------------------ 일 제공량 환산 */

  /** dataText 에서 하루 제공량(MB)을 읽는다. '매일2GB' · '13/일 2GB' · '월11GB+매일2GB' → 2048 */
  function dailyDataMB(p) {
    var t = (p.dataText || '').toString().replace(/\s+/g, '');
    if (!t) return 0;
    var m = /(?:매일|\/일)([\d.]+)(GB|G|MB)/i.exec(t);
    if (!m) return 0;
    var v = parseFloat(m[1]);
    if (!(v > 0)) return 0;
    var unit = m[2].toUpperCase();
    return Math.round(v * (unit === 'MB' ? 1 : 1024));
  }

  /** 체감 데이터량(MB): 매일 제공량은 30일치로 환산한다. dataMB 에 이미 들어 있는 1일치를 빼고 30일치를 더한다 */
  function effectiveDataMB(p) {
    var mb = p.dataMB || 0;
    var d = dailyDataMB(p);
    if (!d) return mb;
    return Math.max(0, mb - d) + d * 30;
  }

  /* ------------------------------------------------------------ 필터 */

  function kindOf(p) {
    return p.kind || 'regular';
  }

  function matchesTab(p, tab) {
    if (!tab || tab === 'all') return true;
    return kindOf(p) === tab;
  }

  /** 할인기간 세부 필터: life / ge12 / 6to12 / 1to6 / none */
  function matchesPeriod(p, key) {
    if (!key || key === 'all') return true;
    var k = kindOf(p);
    if (key === 'life') return k === 'life';
    if (key === 'none') return k === 'regular';
    if (k !== 'term' || !p.promoMonths) return false;
    if (key === 'ge12') return p.promoMonths >= 12;
    if (key === '6to12') return p.promoMonths >= 6 && p.promoMonths < 12;
    if (key === '1to6') return p.promoMonths > 0 && p.promoMonths < 6;
    return true;
  }

  function matchesPreset(p, key) {
    if (!key || key === 'all') return true;
    for (var i = 0; i < PRESETS.length; i++) {
      if (PRESETS[i].key === key) return PRESETS[i].test(p);
    }
    return true;
  }

  /** 속도 필터: 'min1' 'min3' 'min5' 'only04' 'charged'(다 쓰면 추가요금) */
  function matchesSpeed(p, key) {
    if (!key || key === 'all') return true;
    var q = p.qosMbps || 0;
    if (key === 'min1') return q >= 1;
    if (key === 'min3') return q >= 3;
    if (key === 'min5') return q >= 5;
    if (key === 'only04') return q > 0 && q < 1;
    if (key === 'charged') return !q;
    return true;
  }

  /** 가격대 필터: 첫 달 요금이 아니라 유지기간 월평균 기준 */
  function matchesPrice(p, key, months) {
    if (!key || key === 'all') return true;
    var h = HORIZONS.indexOf(months) >= 0 ? months : DEFAULT_HORIZON;
    var avg = monthlyAvg(p, h);
    if (key === 'under10000') return avg <= 10000;
    if (key === 'under20000') return avg <= 20000;
    if (key === 'under30000') return avg <= 30000;
    return true;
  }

  /** 요금 방식: 'postpaid' 후불만 · 'prepaid' 선불만 · 'all' 전체 */
  function matchesPayType(p, key) {
    if (!key || key === 'all') return true;
    if (key === 'prepaid') return p.payType === '선불';
    if (key === 'postpaid') return p.payType !== '선불';
    return true;
  }

  function norm(s) {
    return (s || '').toString().toLowerCase().replace(/\s+/g, '');
  }

  /**
   * @param {Array} plans
   * @param {Object} opt {tab, period, preset, speed, price, network, operator, payType,
   *                      voiceUnlimited, smsUnlimited, keyword, includeRestricted,
   *                      months, sort, limit}
   */
  function search(plans, opt) {
    opt = opt || {};
    var months = HORIZONS.indexOf(opt.months) >= 0 ? opt.months : DEFAULT_HORIZON;
    var kw = norm(opt.keyword);
    var out = [];
    for (var i = 0; i < plans.length; i++) {
      var p = plans[i];
      if (!opt.includeRestricted && p.eligibility && p.eligibility !== 'all') continue;
      if (!matchesTab(p, opt.tab)) continue;
      if (!matchesPeriod(p, opt.period)) continue;
      if (!matchesPreset(p, opt.preset)) continue;
      if (!matchesSpeed(p, opt.speed)) continue;
      if (!matchesPrice(p, opt.price, months)) continue;
      if (opt.network && opt.network !== 'all' && p.network !== opt.network) continue;
      if (opt.operator && opt.operator !== 'all' && p.operator !== opt.operator) continue;
      if (!matchesPayType(p, opt.payType)) continue;
      if (opt.voiceUnlimited && !p.voiceUnlimited) continue;
      if (opt.smsUnlimited && !p.smsUnlimited) continue;
      if (kw) {
        var hay = norm(p.name + ' ' + p.operatorName + ' ' + p.dataText + ' ' + (p.qosText || ''));
        if (hay.indexOf(kw) < 0) continue;
      }
      out.push({ plan: p, avg: monthlyAvg(p, months), total: totalCost(p, months), rises: risesWithin(p, months) });
    }
    var sort = opt.sort || 'avg';
    out.sort(function (a, b) {
      if (sort === 'avg') return a.avg - b.avg || a.plan.price - b.plan.price;
      if (sort === 'first') return a.plan.price - b.plan.price || a.avg - b.avg;
      if (sort === 'data') return effectiveDataMB(b.plan) - effectiveDataMB(a.plan) || a.avg - b.avg;
      if (sort === 'list') return (a.plan.listPrice || 0) - (b.plan.listPrice || 0) || a.avg - b.avg;
      return 0;
    });
    var total = out.length;
    if (opt.limit && out.length > opt.limit) out = out.slice(0, opt.limit);
    return { months: months, total: total, rows: out };
  }

  function summarize(plans) {
    var kinds = { life: 0, term: 0, regular: 0 };
    var ops = {};
    for (var i = 0; i < plans.length; i++) {
      kinds[kindOf(plans[i])] = (kinds[kindOf(plans[i])] || 0) + 1;
      ops[plans[i].operatorName] = (ops[plans[i].operatorName] || 0) + 1;
    }
    return { count: plans.length, kinds: kinds, operators: ops };
  }

  /* ------------------------------------------------------------ 표기 */

  function won(n) {
    return (n == null || isNaN(n)) ? '-' : Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  }

  function mbText(mb) {
    if (!mb) return '0';
    if (mb < 1024) return Math.round(mb) + 'MB';
    var g = mb / 1024;
    return (Math.round(g) === g ? g : Math.round(g * 10) / 10) + 'GB';
  }

  /** 데이터 표기: 7GB / 500MB · 일 제공량이 있으면 '월 11GB + 매일 2GB' 처럼 원문을 살린다 */
  function dataLabel(p) {
    var mb = p.dataMB || 0;
    var d = dailyDataMB(p);
    if (d > 0) {
      var base = Math.max(0, mb - d);
      var daily = (d % 1024 === 0 ? (d / 1024) : d) + (d % 1024 === 0 ? 'GB' : 'MB');
      return (base > 0 ? '월 ' + mbText(base) + ' + ' : '') + '매일 ' + daily;
    }
    if (!mb) return '데이터 없음';
    return mbText(mb);
  }

  /** 다 쓴 뒤 속도 생활어 */
  function speedLabel(qosMbps, qosText) {
    if (!qosMbps) return '다 쓰면 추가요금';
    for (var i = 0; i < SPEEDS.length; i++) {
      var s = SPEEDS[i];
      if (Math.abs(s.mbps - qosMbps) < 0.01) return s.num + ' · ' + s.easy;
    }
    return (qosText || (qosMbps + 'Mbps')) + ' 계속';
  }

  /** 카드 큰 숫자 줄 */
  function priceLine(p) {
    if (p.tiers && p.tiers.length) {
      var parts = ['월 ' + won(p.tiers[0].price) + '원'];
      var m = 0;
      for (var i = 1; i < p.tiers.length; i++) {
        if (p.tiers[i - 1].months != null) m += p.tiers[i - 1].months;
        parts.push((m + 1) + '개월 후 ' + won(p.tiers[i].price) + '원');
      }
      return parts.join(' → ');
    }
    if (p.kind === 'term' && p.promoMonths) {
      return '월 ' + won(p.price) + '원 → ' + p.promoMonths + '개월 후 ' + won(afterPriceOf(p)) + '원';
    }
    return '월 ' + won(p.price) + '원';
  }

  function priceNote(p, h) {
    var H = h || DEFAULT_HORIZON;
    if (p.kind === 'term' && p.promoMonths) {
      return H + '개월 월평균 ' + won(monthlyAvg(p, H)) + '원 · ' + H + '개월 총 ' + won(totalCost(p, H)) + '원';
    }
    if (p.kind === 'life') {
      return '계속 같은 요금 · ' + H + '개월 총 ' + won(totalCost(p, H)) + '원';
    }
    return '할인 없음(정가) · ' + H + '개월 총 ' + won(totalCost(p, H)) + '원';
  }

  return {
    HORIZONS: HORIZONS,
    DEFAULT_HORIZON: DEFAULT_HORIZON,
    SPEEDS: SPEEDS,
    PRESETS: PRESETS,
    KIND_LABEL: KIND_LABEL,
    afterPriceOf: afterPriceOf,
    totalCost: totalCost,
    monthlyAvg: monthlyAvg,
    risesWithin: risesWithin,
    dailyDataMB: dailyDataMB,
    effectiveDataMB: effectiveDataMB,
    kindOf: kindOf,
    matchesTab: matchesTab,
    matchesPeriod: matchesPeriod,
    matchesPreset: matchesPreset,
    matchesSpeed: matchesSpeed,
    matchesPrice: matchesPrice,
    matchesPayType: matchesPayType,
    search: search,
    summarize: summarize,
    won: won,
    dataLabel: dataLabel,
    speedLabel: speedLabel,
    priceLine: priceLine,
    priceNote: priceNote
  };
});
