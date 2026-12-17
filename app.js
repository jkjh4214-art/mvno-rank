/* 알뜰폰 순위표 화면 (v2) */
(function () {
  'use strict';
  var E = window.MvnoEngine;
  var PAGE = 30;

  var state = {
    tab: 'all', period: 'all', preset: 'all', speed: 'all', price: 'all',
    network: 'all', operator: 'all', payType: 'postpaid', sort: 'avg', months: E.DEFAULT_HORIZON,
    keyword: '', voiceUnlimited: false, smsUnlimited: false,
    includeRestricted: false, limit: PAGE
  };
  var all = [];
  var meta = {};

  var $ = function (id) { return document.getElementById(id); };
  var esc = function (s) {
    return (s == null ? '' : String(s)).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  };

  function timeLabel(iso) {
    if (!iso) return '';
    var d = new Date(iso);
    if (isNaN(d)) return '';
    var mm = ('0' + (d.getMonth() + 1)).slice(-2);
    var dd = ('0' + d.getDate()).slice(-2);
    var hh = ('0' + d.getHours()).slice(-2);
    var mi = ('0' + d.getMinutes()).slice(-2);
    return mm + '/' + dd + ' ' + hh + ':' + mi;
  }

  function kindBadge(p) {
    if (p.kind === 'life') return '<span class="tag tag-life">평생요금제</span>';
    if (p.kind === 'term') return '<span class="tag tag-term">' + (p.promoMonths || 0) + '개월 할인</span>';
    return '<span class="tag tag-plain">정가</span>';
  }

  function eligibilityBadge(p) {
    var m = { senior: '만 65세 이상', youth: '청소년', welfare: '복지 대상', foreign: '외국인·해외용' };
    if (!p.eligibility || p.eligibility === 'all') return '';
    return '<span class="tag tag-warn">' + esc(m[p.eligibility] || '가입 대상 제한') + '</span>';
  }

  function card(row) {
    var p = row.plan;
    var dataTxt = E.dataLabel(p);
    var speed = E.speedLabel(p.qosMbps, p.qosText);
    var speedTxt = p.qosMbps ? ('다 쓰면 ' + speed) : speed;
    var after = (p.kind === 'term' && p.promoMonths)
      ? '<span class="after">' + p.promoMonths + '개월 후 <b>' + E.won(E.afterPriceOf(p)) + '원</b></span>'
      : (p.kind === 'life' ? '<span class="after after-life">계속 같은 요금</span>'
        : '<span class="after after-plain">할인 없음</span>');
    var checked = timeLabel(p.collectedAt || meta.generatedAt);
    return '' +
      '<li class="card" data-kind="' + esc(p.kind) + '">' +
        '<div class="card-top">' +
          '<span class="op">' + esc(p.operatorName) + '</span>' +
          '<span class="net">' + esc(p.network || '-') + '망 · ' + esc(p.tech || '-') + (p.payType === '선불' ? ' · 선불' : '') + '</span>' +
          '<span class="tags">' + kindBadge(p) + eligibilityBadge(p) + '</span>' +
        '</div>' +
        '<h3 class="name">' + esc(p.name) + '</h3>' +
        '<p class="spec"><b>' + esc(dataTxt) + '</b> · ' + esc(speedTxt) + '</p>' +
        '<p class="spec spec-sub">통화 ' + esc(p.voiceText || '-') + ' · 문자 ' + esc(p.smsText || '-') + '</p>' +
        '<div class="price">' +
          '<p class="price-main">' + esc(E.priceLine(p)) + '</p>' +
          after +
        '</div>' +
        '<p class="avg">' + esc(E.priceNote(p, state.months)) + '</p>' +
        '<div class="card-foot">' +
          '<a class="btn-visit" href="' + esc(p.url) + '" target="_blank" rel="noopener nofollow">공식 페이지 보기 ↗</a>' +
          '<span class="stamp">사업자 공식 페이지 확인 · ' + esc(checked) + '</span>' +
        '</div>' +
      '</li>';
  }

  function optLabel(id) {
    var el = $(id);
    if (!el || el.selectedIndex < 0) return '';
    return el.options[el.selectedIndex].textContent;
  }

  function render() {
    var res = E.search(all, state);
    $('rank').innerHTML = res.rows.slice(0, state.limit).map(card).join('');
    $('empty').hidden = res.total !== 0;
    $('moreBtn').style.display = res.total > state.limit ? '' : 'none';
    $('moreBtn').textContent = '더 보기 (' + Math.min(state.limit, res.total) + '/' + res.total + ')';

    var tabName = { all: '전체', life: '평생요금제', term: '기간할인', regular: '정가' }[state.tab];
    $('listTitle').textContent = tabName + ' · ' + state.months + '개월 월평균 순';
    var parts = [];
    parts.push('조건에 맞는 요금제 <b>' + res.total + '</b>건');
    if (state.preset !== 'all') {
      var pr = E.PRESETS.filter(function (x) { return x.key === state.preset; })[0];
      if (pr) parts.push('쓰는 양 ' + pr.label + '(' + pr.sub + ')');
    }
    if (state.period !== 'all') parts.push('할인기간 ' + optLabel('fPeriod'));
    if (state.speed !== 'all') parts.push('다 쓰면 속도 ' + optLabel('fSpeed'));
    if (state.price !== 'all') parts.push('가격대(유지기간 월평균) ' + optLabel('fPrice'));
    if (state.network !== 'all') parts.push('통신망 ' + optLabel('fNetwork'));
    if (state.operator !== 'all') parts.push('통신사 ' + optLabel('fOperator'));
    if (state.payType === 'postpaid') parts.push('후불 요금제만(선불 제외)');
    else if (state.payType === 'prepaid') parts.push('선불 요금제만');
    else parts.push('후불+선불 전체');
    if (state.voiceUnlimited) parts.push('통화 무제한');
    if (state.smsUnlimited) parts.push('문자 무제한');
    if (state.keyword && state.keyword.trim()) parts.push('검색어 "' + esc(state.keyword.trim()) + '"');
    parts.push(state.includeRestricted
      ? '청소년·시니어·복지 요금제 포함'
      : '<span class="muted">청소년·시니어·복지 요금제 제외</span>');
    $('summary').innerHTML = parts.join(' · ');
    $('listNote').textContent = state.months + '개월 유지 기준 · 월평균 낮은 순';
  }

  function shortStamp(s) {
    if (!s) return '-';
    var m = /^(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2})/.exec(s);
    return m ? (m[2] + '/' + m[3] + ' ' + m[4] + ':' + m[5]) : s;
  }

  function renderMeta() {
    var total = meta.totalCount || all.length;
    $('sourceBadge').textContent = '사업자 직영몰 직접 확인 · ' + (meta.generatedLabel || '') + ' 기준';
    var ops = meta.operators || [];
    var okCount = ops.filter(function (o) { return o.status === 'ok'; }).length;
    $('countBadge').textContent = total.toLocaleString() + '건 · 사업자 ' + okCount + '/' + ops.length + '곳';
    $('footStamp').textContent = '데이터 수집 ' + (meta.generatedLabel || '') + ' KST · ' + total + '건';
    var rows = ops.map(function (o) {
      return '<tr><td>' + esc(o.name) + '</td><td class="num">' + o.count + '건</td>' +
        '<td>' + (o.status === 'ok' ? '정상' : '직전 데이터 유지') + '</td>' +
        '<td class="num">' + esc(shortStamp(o.collectedAt)) + '</td>' +
        '<td class="num">' + (o.skippedCount ? o.skippedCount + '건 제외' : '-') + '</td></tr>';
    }).join('');
    $('opsTable').innerHTML =
      '<table><caption>사업자별 수집 결과</caption><thead><tr>' +
      '<th>사업자</th><th>판매 중 요금제</th><th>수집 상태</th><th>마지막 확인(KST)</th><th>제외</th>' +
      '</tr></thead><tbody>' + rows + '</tbody></table>';
  }

  function bind() {
    Array.prototype.forEach.call(document.querySelectorAll('.tab'), function (b) {
      b.addEventListener('click', function () {
        Array.prototype.forEach.call(document.querySelectorAll('.tab'), function (x) {
          x.classList.remove('is-on'); x.setAttribute('aria-selected', 'false');
        });
        b.classList.add('is-on'); b.setAttribute('aria-selected', 'true');
        state.tab = b.dataset.tab; state.limit = PAGE; render();
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll('.chip'), function (b) {
      b.addEventListener('click', function () {
        Array.prototype.forEach.call(document.querySelectorAll('.chip'), function (x) { x.classList.remove('is-on'); });
        b.classList.add('is-on');
        state.preset = b.dataset.preset; state.limit = PAGE; render();
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll('.seg'), function (b) {
      b.addEventListener('click', function () {
        Array.prototype.forEach.call(document.querySelectorAll('.seg'), function (x) { x.classList.remove('is-on'); });
        b.classList.add('is-on');
        state.months = parseInt(b.dataset.months, 10); state.limit = PAGE; render();
      });
    });
    var map = { fPeriod: 'period', fSpeed: 'speed', fNetwork: 'network', fOperator: 'operator', fPrice: 'price', fPayType: 'payType', fSort: 'sort' };
    Object.keys(map).forEach(function (id) {
      $(id).addEventListener('change', function () {
        state[map[id]] = this.value; state.limit = PAGE; render();
      });
    });
    $('fKeyword').addEventListener('input', function () {
      state.keyword = this.value; state.limit = PAGE; render();
    });
    $('fVoice').addEventListener('change', function () { state.voiceUnlimited = this.checked; state.limit = PAGE; render(); });
    $('fSms').addEventListener('change', function () { state.smsUnlimited = this.checked; state.limit = PAGE; render(); });
    $('fRestricted').addEventListener('change', function () { state.includeRestricted = this.checked; state.limit = PAGE; render(); });
    $('moreBtn').addEventListener('click', function () { state.limit += PAGE; render(); });
  }

  fetch('plans.json?v=20261217v7')
    .then(function (r) { return r.json(); })
    .then(function (data) {
      meta = data.meta || {};
      all = (data.plans || []).map(function (p) {
        p.collectedAt = p.collectedAt || operatorStamp(p.operator);
        return p;
      });
      function operatorStamp(op) {
        var o = (meta.operators || []).filter(function (x) { return x.key === op; })[0];
        return o ? o.fetchedAt : meta.generatedAt;
      }
      renderMeta();
      render();
      bind();
    })
    .catch(function (e) {
      $('summary').textContent = '데이터를 불러오지 못했습니다. 잠시 뒤 새로고침해 주세요.';
      console.error(e);
    });
})();
