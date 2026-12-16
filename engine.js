/* MVNO 실체감가 계산 엔진 (의존성 없음 · 브라우저/Node 공용)
 *
 * 핵심 개념
 *  - 표시요금(price): 스마트초이스에 지금 표시되는 월 요금(프로모션가일 수 있음)
 *  - 프로모션(promo): 상세 문구에 적힌 할인가·할인개월·정상가. 없으면 null
 *  - 실체감가(monthlyAvg): 유지기간(months) 동안 실제로 내는 총액을 개월수로 나눈 월평균
 *      총액 = 할인가 × min(할인개월, 유지기간) + 정상가 × max(0, 유지기간 − 할인개월)
 *      프로모션 정보가 없으면 표시요금 × 유지기간
 */
(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.MvnoEngine = api;
})(typeof globalThis !== 'undefined' ? globalThis : (typeof self !== 'undefined' ? self : this), function () {
  'use strict';

  var HORIZONS = [6, 12, 24];

  /** 정상가(프로모션 종료 후 월 요금). 문구에 없으면 표시요금. */
  function regularPriceOf(plan) {
    if (plan.promo && plan.promo.regularPrice) return plan.promo.regularPrice;
    if (plan.regularPrice) return plan.regularPrice;
    return plan.price;
  }

  /** 지금 적용 중인 월 요금. */
  function currentPriceOf(plan) {
    if (plan.promo && plan.promo.promoPrice) return plan.promo.promoPrice;
    return plan.price;
  }

  /**
   * 유지기간 months 개월을 유지했을 때의 실제 지출.
   * @returns {{months:number,total:number,monthlyAvg:number,regularPrice:number,
   *            currentPrice:number,promoMonths:number|null,discountTotal:number,
   *            postPromoMonthly:number|null,rises:boolean}}
   */
  function computeCost(plan, months) {
    if (!(months > 0)) throw new Error('months must be > 0');
    var price = currentPriceOf(plan);
    var regular = regularPriceOf(plan);
    var promoMonths = plan.promo ? plan.promo.promoMonths : null; // null = 만료 없음(평생) 또는 정보 없음
    var hasDatedPromo = !!(plan.promo && plan.promo.promoMonths && regular > price);
    var discounted = hasDatedPromo ? Math.min(promoMonths, months) : months;
    var full = months - discounted;
    var total = price * discounted + regular * full;
    var risesAfter = hasDatedPromo && promoMonths < months;
    return {
      months: months,
      total: total,
      monthlyAvg: Math.round(total / months),
      regularPrice: regular,
      currentPrice: price,
      promoMonths: hasDatedPromo ? promoMonths : null,
      discountTotal: Math.max(0, regular * months - total),
      postPromoMonthly: risesAfter ? regular : null,
      rises: risesAfter,
      // 유지기간 안에 정상가로 전환되는가
    };
  }

  var DATA_BANDS = [
    { key: 'all', label: '데이터 전체' },
    { key: 'qos5', label: 'QoS 5Mbps 이상' },
    { key: 'qos3', label: 'QoS 3Mbps 이상' },
    { key: 'qos1', label: 'QoS 1Mbps 이상' },
    { key: 'qos04', label: 'QoS 400Kbps' },
    { key: 'gb100', label: '100GB 이상' },
    { key: 'gb15', label: '15GB 이상' },
    { key: 'gb7', label: '7GB 이상' },
    { key: 'lite', label: '라이트 (7GB 미만)' }
  ];

  function dataMBOf(plan) {
    if (typeof plan.dataMB === 'number' && plan.dataMB > 0) return plan.dataMB;
    return 0;
  }

  function matchesDataBand(plan, band) {
    var mb = dataMBOf(plan);
    var qos = plan.qosMbps || 0;
    switch (band) {
      case 'qos5': return qos >= 5;
      case 'qos3': return qos >= 3;
      case 'qos1': return qos >= 1;
      case 'qos04': return qos > 0 && qos < 1;
      case 'gb100': return mb >= 100 * 1024;
      case 'gb15': return mb >= 15 * 1024;
      case 'gb7': return mb >= 7 * 1024;
      case 'lite': return mb < 7 * 1024;
      default: return true;
    }
  }

  function normText(s) {
    return (s || '').toString().toLowerCase().replace(/\s+/g, '');
  }

  /**
   * @param {Array} plans data/plans.json 의 plans 배열
   * @param {Object} opt {months, network, dataBand, voiceUnlimited, smsUnlimited, keyword, sort, hidePromoRise, limit}
   */
  function search(plans, opt) {
    opt = opt || {};
    var months = HORIZONS.indexOf(opt.months) >= 0 ? opt.months : 12;
    var kw = normText(opt.keyword);
    var out = [];
    for (var i = 0; i < plans.length; i++) {
      var p = plans[i];
      if (opt.network && opt.network !== 'all' && p.network !== opt.network) continue;
      if (opt.dataBand && !matchesDataBand(p, opt.dataBand)) continue;
      if (opt.voiceUnlimited && p.voiceMin !== -1) continue;
      if (opt.smsUnlimited && p.smsFree !== -1) continue;
      if (opt.goods && opt.goods !== 'all' && (p.goods || '').indexOf(opt.goods) < 0) continue;
      if (kw) {
        var hay = normText(p.telName + ' ' + p.name + ' ' + p.dataText + ' ' + p.benefits.join(' '));
        if (hay.indexOf(kw) < 0) continue;
      }
      var cost = computeCost(p, months);
      if (opt.hidePromoRise && cost.rises) continue;
      out.push({ plan: p, cost: cost });
    }
    var sort = opt.sort || 'effective';
    out.sort(function (a, b) {
      if (sort === 'effective') return a.cost.monthlyAvg - b.cost.monthlyAvg || a.plan.price - b.plan.price;
      if (sort === 'regular') return a.cost.regularPrice - b.cost.regularPrice || a.cost.monthlyAvg - b.cost.monthlyAvg;
      if (sort === 'price') return a.plan.price - b.plan.price || a.plan.price - b.plan.price;
      if (sort === 'discount') return b.cost.discountTotal - a.cost.discountTotal || a.cost.monthlyAvg - b.cost.monthlyAvg;
      if (sort === 'data') return dataMBOf(b.plan) - dataMBOf(a.plan) || a.cost.monthlyAvg - b.cost.monthlyAvg;
      return 0;
    });
    var total = out.length;
    if (opt.limit && out.length > opt.limit) out = out.slice(0, opt.limit);
    return { months: months, total: total, rows: out };
  }

  /** 화면 요약용 통계 */
  function summarize(plans) {
    var networks = {};
    var promo = 0, promoRise = 0, minPrice = null;
    for (var i = 0; i < plans.length; i++) {
      var p = plans[i];
      networks[p.network] = (networks[p.network] || 0) + 1;
      if (p.promo) promo++;
      if (p.promo && p.promo.promoMonths && regularPriceOf(p) > currentPriceOf(p)) promoRise++;
      var c = computeCost(p, 12).monthlyAvg;
      if (minPrice === null || c < minPrice) minPrice = c;
    }
    return { count: plans.length, networks: networks, promo: promo, promoRise: promoRise, min12: minPrice };
  }

  return {
    HORIZONS: HORIZONS,
    DATA_BANDS: DATA_BANDS,
    computeCost: computeCost,
    currentPriceOf: currentPriceOf,
    regularPriceOf: regularPriceOf,
    matchesDataBand: matchesDataBand,
    search: search,
    summarize: summarize
  };
});
