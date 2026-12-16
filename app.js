/* 실체감가랩 — 화면 앱 (데이터: data/plans.json) */
(function () {
  'use strict';
  var E = window.MvnoEngine;
  var PAGE = 30;
  var state = {
    months: 12,
    network: 'all',
    dataBand: 'all',
    sort: 'effective',
    keyword: '',
    voiceUnlimited: false,
    smsUnlimited: false,
    hidePromoRise: false,
    goods: 'all',
    shown: PAGE,
    data: null
  };

  function $(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function num(n) { return (n == null ? '-' : Number(n).toLocaleString('ko-KR')); }

  function gbText(mb, dataText, qos) {
    if (dataText) {
      return qos ? dataText + ' · QoS ' + qos + 'Mbps' : dataText;
    }
    if (!mb) return '데이터 정보 없음';
    var gb = mb / 1024;
    return (gb >= 10 ? Math.round(gb) : Math.round(gb * 10) / 10) + 'GB' + (qos ? ' + ' + qos + 'Mbps' : '');
  }

  function voiceText(p) {
    if (p.voiceMin === -1) return '통화 무제한';
    if (p.voiceText) return '통화 ' + p.voiceText;
    if (p.voiceMin) return '통화 ' + p.voiceMin + '분';
    return '통화 정보 없음';
  }
  function smsText(p) {
    if (p.smsFree === -1) return '문자 무제한';
    if (p.smsText) return '문자 ' + p.smsText;
    if (p.smsFree) return '문자 ' + p.smsFree + '건';
    return '문자 정보 없음';
  }

  function renderCard(row, idx) {
    var p = row.plan, c = row.cost;
    var promo = p.promo;
    var promoHtml = '';
    if (promo && promo.promoMonths && promo.regularPrice) {
      promoHtml = '<span class="tag tag-promo">' + num(promo.promoMonths) + '개월 할인</span>';
    } else if (promo && promo.kind === 'life') {
      promoHtml = '<span class="tag tag-life">평생할인</span>';
    } else if (promo && promo.promoMonths && !promo.regularPrice) {
      promoHtml = '<span class="tag tag-promo">' + num(promo.promoMonths) + '개월 할인</span>';
    } else {
      promoHtml = '<span class="tag tag-muted">프로모션 정보 없음</span>';
    }
    var rise = c.rises
      ? '<span class="tag tag-rise">' + num(c.promoMonths) + '개월 후 ' + num(c.regularPrice) + '원</span>'
      : '';

    var priceLine = promo && promo.promoPrice && promo.promoPrice !== p.price
      ? '<span class="was">' + num(p.price) + '원</span> <strong>' + num(promo.promoPrice) + '원</strong>'
      : '<strong>' + num(p.price) + '원</strong>';

    var opLink = p.url
      ? '<a class="op-link" href="' + esc(p.url) + '" target="_blank" rel="nofollow noopener">사업자 페이지</a>'
      : '';

    return '' +
      '<li class="card">' +
        '<div class="c-top">' +
          '<span class="rank-no">' + (idx + 1) + '</span>' +
          '<div class="c-meta">' +
            '<span class="op">' + esc(p.telName) + '</span>' +
            '<span class="dot">·</span><span>' + esc(p.network) + '망</span>' +
            (p.tech ? '<span class="dot">·</span><span>' + esc(p.tech) + '</span>' : '') +
            (p.goods ? '<span class="dot">·</span><span>' + esc(p.goods) + '</span>' : '') +
            (p.payType === '선불' ? '<span class="tag tag-pre">선불</span>' : '') +
          '</div>' +
          '<div class="c-eff"><span class="eff-label">실체감가</span>' +
            '<strong>' + num(c.monthlyAvg) + '</strong><span class="won">원/월</span></div>' +
        '</div>' +
        '<h3 class="c-name">' + esc(p.name) + '</h3>' +
        '<div class="c-specs">' +
          '<span class="spec spec-data">' + esc(gbText(p.dataMB, p.dataText, p.qosMbps)) + '</span>' +
          '<span class="spec">' + esc(voiceText(p)) + '</span>' +
          '<span class="spec">' + esc(smsText(p)) + '</span>' +
        '</div>' +
        '<div class="c-tags">' + promoHtml + rise +
          '<span class="tag tag-soft">' + state.months + '개월 총 ' + num(c.total) + '원</span>' +
        '</div>' +
        '<div class="c-price">' +
          '<div><span class="k">표시요금</span>' + priceLine + '</div>' +
          '<div><span class="k">정상가</span><span class="v">' + num(c.regularPrice) + '원</span></div>' +
          '<div><span class="k">정상가 대비 절약</span><span class="v">' + num(c.discountTotal) + '원</span></div>' +
        '</div>' +
        (p.publicText && p.publicText !== ' ' ? '<p class="c-raw">' + esc(p.publicText) + '</p>' : '') +
        '<div class="c-foot">' + opLink + '<span class="src">스마트초이스 등록 정보</span></div>' +
      '</li>';
  }

  function render() {
    var res = E.search(state.data.plans, {
      months: state.months,
      network: state.network,
      dataBand: state.dataBand,
      sort: state.sort,
      keyword: state.keyword,
      voiceUnlimited: state.voiceUnlimited,
      smsUnlimited: state.smsUnlimited,
      hidePromoRise: state.hidePromoRise,
      goods: state.goods
    });
    var rows = res.rows.slice(0, state.shown);
    $('rank').innerHTML = rows.map(renderCard).join('');
    $('empty').hidden = res.rows.length > 0;
    $('moreBtn').hidden = res.rows.length <= state.shown;
    $('moreBtn').textContent = '더 보기 (' + Math.max(0, res.rows.length - state.shown) + '개 남음)';

    var s = E.summarize(res.rows.map(function (r) { return r.plan; }));
    $('summary').innerHTML =
      '<span>조건에 맞는 요금제 <strong>' + num(res.total) + '개</strong></span>' +
      (s.min12 != null ? '<span>이 중 12개월 실체감가 최저 <strong>' + num(s.min12) + '원</strong></span>' : '') +
      '<span>프로모션 포착 <strong>' + num(s.promo) + '개</strong> · 정상가 전환 <strong>' + num(s.promoRise) + '개</strong></span>';
    $('listNote').textContent = state.months + '개월 유지 기준 · ' + labelOfSort(state.sort);
  }

  function labelOfSort(v) {
    return ({ effective: '실체감가 낮은 순', regular: '정상가 낮은 순', price: '표시요금 낮은 순',
      discount: '할인 총액 큰 순', data: '데이터 많은 순' })[v] || '';
  }

  function bind() {
    document.querySelectorAll('.seg').forEach(function (b) {
      b.addEventListener('click', function () {
        document.querySelectorAll('.seg').forEach(function (x) { x.classList.remove('is-on'); });
        b.classList.add('is-on');
        state.months = Number(b.dataset.months);
        state.shown = PAGE;
        render();
      });
    });
    $('fNetwork').addEventListener('change', function (e) { state.network = e.target.value; state.shown = PAGE; render(); });
    $('fData').addEventListener('change', function (e) { state.dataBand = e.target.value; state.shown = PAGE; render(); });
    $('fSort').addEventListener('change', function (e) { state.sort = e.target.value; state.shown = PAGE; render(); });
    var kwTimer = null;
    $('fKeyword').addEventListener('input', function (e) {
      clearTimeout(kwTimer);
      var v = e.target.value;
      kwTimer = setTimeout(function () { state.keyword = v; state.shown = PAGE; render(); }, 180);
    });
    $('fVoice').addEventListener('change', function (e) { state.voiceUnlimited = e.target.checked; state.shown = PAGE; render(); });
    $('fSms').addEventListener('change', function (e) { state.smsUnlimited = e.target.checked; state.shown = PAGE; render(); });
    $('fRise').addEventListener('change', function (e) { state.hidePromoRise = e.target.checked; state.shown = PAGE; render(); });
    $('fUsim').addEventListener('change', function (e) { state.goods = e.target.checked ? '유심' : 'all'; state.shown = PAGE; render(); });
    $('moreBtn').addEventListener('click', function () { state.shown += PAGE; render(); });
  }

  function stamp(meta) {
    $('sourceBadge').textContent = 'KTOA 스마트초이스 공개 데이터 기준 · ' + meta.collectedAt + ' 갱신';
    var n = meta.byNetwork || {};
    $('countBadge').textContent = '수집 ' + num(meta.collectedCount) + '건 (SKT ' + num(n['SKT'] || 0) +
      ' · KT ' + num(n['KT'] || 0) + ' · LGU+ ' + num(n['LGU+'] || 0) + ')';
    $('srcDetail').textContent = '이번 수집 ' + meta.collectedAt + ' KST · 사업자 ' +
      Object.keys(meta.byTel || {}).length + '곳 · 프로모션 문구 포착 ' + num(meta.promoKnown) + '건.';
    $('footStamp').textContent = '데이터 갱신 ' + meta.collectedAt + ' KST';
    $('listTitle').textContent = '실체감가 순위 · ' + state.months + '개월 유지';
  }

  function fail(msg) {
    $('summary').innerHTML = '<span class="err">' + esc(msg) + '</span>';
    $('sourceBadge').textContent = '데이터를 불러오지 못했습니다';
  }

  function start() {
    bind();
    fetch('plans.json', { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) {
        state.data = d;
        stamp(d.meta);
        document.querySelectorAll('.seg').forEach(function (b) {
          b.classList.toggle('is-on', Number(b.dataset.months) === state.months);
        });
        render();
      })
      .catch(function (e) { fail('요금제 데이터를 불러오지 못했습니다 (' + e.message + ')'); });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
