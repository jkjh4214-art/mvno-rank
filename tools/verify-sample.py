#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""라이브 표본 실물 대조 (v2)

배포된 순위표(전체·평생요금제·기간할인) 상위 10건씩을 골라,
지금 이 순간 사업자 페이지가 표시하는 값과 한 건씩 대조한다.

사용: python3 tools/verify-sample.py
"""
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

LIVE = 'https://jkjh4214-art.github.io/mvno-rank/plans.json'
KST = timezone(timedelta(hours=9))
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def http(url, data=None, headers=None, timeout=30):
    h = {'User-Agent': UA, 'Accept-Language': 'ko-KR,ko;q=0.9'}
    if headers:
        h.update(headers)
    body = data.encode('utf-8') if isinstance(data, str) else data
    req = urllib.request.Request(url, data=body, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'replace')


def won(n):
    return '{:,}'.format(int(n))


def live_freet(code):
    d = json.loads(http('https://api.freet.co.kr/plan/v1/detail?svcCd=%s' % code,
                        headers={'Referer': 'https://www.freet.co.kr/'}))['data']
    basic = int(d['basicFee'])
    price = int(d['monthlyFee'])
    months = int(d.get('periodDiscMonth') or 0)
    forever = int(d.get('foreverDiscAmt') or 0)
    return dict(price=price, listPrice=basic, after=basic - forever,
                months=months or None, raw='%s원 / %s원 / 기간 %s개월 / 평생 %s원' % (
                    won(basic), won(price), months, won(forever)),
                page='https://www.freet.co.kr/plan/ratePlan/detail?svcCd=%s' % code)


def live_mobing(plan_id, promo_seq=''):
    url = 'https://www.mobing.co.kr/api/product/getPlanInfo?planID=%s' % plan_id
    if promo_seq:
        url += '&promoSeq=%s' % promo_seq
    d = json.loads(http(url))['entity']
    basic = int(d['amountMon'])
    total = int(d['totalAmountMon'])
    ps = (d.get('promoSaleList') or [{}])[0]
    lt = int(ps.get('ltSaleAmount') or 0)
    pr = int(ps.get('prSaleAmount') or 0)
    terms = sorted({int(s['termMonth']) for s in (ps.get('saleList') or [])})
    months = max([t for t in terms if 0 < t < 1200] or [0]) or None
    return dict(price=total, listPrice=basic, after=basic - lt, months=months,
                raw='%s원 / %s원 / 평생할인 %s원 / 기간할인 %s원 / 개월 %s' % (
                    won(basic), won(total), won(lt), won(pr), terms),
                page='https://www.mobing.co.kr/product/plan/view?planID=%s&promoSeq=%s' % (
                    plan_id, d.get('promoSeq') or ''))


_HELLO_CACHE = {}


def hello_all():
    if _HELLO_CACHE:
        return _HELLO_CACHE
    form = ('reqRateType=U&reqTelecom=&reqOrder=S1&mktList=&reqDataSum=&reqUsimType='
            '&reqDepleRateList=&reqCalls=&reqPriceGubunList=&reqMin=0&reqMax=1000000&reqText=')
    raw = http('https://direct.lghellovision.net/fund/ajaxRateList.do', data=form, headers={
        'Referer': 'https://direct.lghellovision.net/rate/rateViewUsim.do',
        'X-Requested-With': 'XMLHttpRequest',
        'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'})
    for it in (json.loads(raw) or {}).get('list') or []:
        _HELLO_CACHE[it['paymentcode']] = it
    return _HELLO_CACHE


def live_hello(code):
    it = hello_all().get(code)
    if not it:
        return None
    price = int(it['directPromotionDirectmallPrice'])
    basic = int(it['defaultPrice'])
    info = (it.get('directPromotionInfotext') or '').strip()
    months = int(it.get('directPromotionAfterMonthChk') or 0)
    after = price if info == 'A' else int(it.get('directPromotionAfterPrice') or 0)
    label = '평생요금' if info == 'A' else '%d개월 후 %s원' % (months, won(after))
    return dict(price=price, listPrice=basic, after=after, months=None if info == 'A' else months,
                raw='%s원 / %s원 / %s' % (won(basic), won(price), label),
                page='https://direct.lghellovision.net/rate/rateViewUsim.do?searchText=' + it['salesName'])


def live_sk7(code):
    html = http('https://www.sk7mobile.com/prod/data/callingPlanView.do'
                '?prodCd=%s&refCode=USIM&refer=callingPlanList' % code)
    m1 = re.search(r'<em>기본료</em>\s*<p><b>([\d,]+)</b>', html)
    m2 = re.search(r'(?:프로모션 할인 후 기본료|프로모션 할인 기본료)\s*</em>\s*<p><b>([\d,]+)</b>', html)
    basic = int(m1.group(1).replace(',', ''))
    price = int(m2.group(1).replace(',', ''))
    life = '해지 전까지 평생 적용' in html
    m = re.search(r'(\d+)\s*개월간\s*([\d,]+)\s*원,\s*\d+\s*개월차부터\s*([\d,]+)\s*원', html)
    if life:
        months, after, label = None, price, '평생 적용'
    elif m:
        months, after, label = int(m.group(1)), int(m.group(3).replace(',', '')), m.group(0)
    else:
        months, after, label = None, basic, '할인 문구 없음'
    return dict(price=price, listPrice=basic, after=after, months=months,
                raw='%s원 / %s원 / %s' % (won(basic), won(price), label),
                page='https://www.sk7mobile.com/prod/data/callingPlanView.do?prodCd=%s&refCode=USIM&refer=callingPlanList' % code)


def fetch_live(plan):
    key = plan['id'].split('-', 1)[1]
    op = plan['operator']
    if op == 'freet':
        return live_freet(key)
    if op == 'mobing':
        m = re.search(r'promoSeq=([0-9]+)', plan.get('url') or '')
        return live_mobing(key, m.group(1) if m else '')
    if op == 'hello':
        return live_hello(key)
    if op == 'sk7':
        return live_sk7(key)
    return None


def main():
    data = json.loads(http(LIVE))
    plans = data['plans']
    print('라이브 plans.json: %d건 · %s KST' % (len(plans), data['meta']['generatedLabel']))

    groups = [
        ('전체', sorted(plans, key=lambda p: (p['avg24'], p['price']))[:10]),
        ('평생요금제', sorted([p for p in plans if p['kind'] == 'life' and p['eligibility'] == 'all'], key=lambda p: p['avg24'])[:10]),
        ('기간할인', sorted([p for p in plans if p['kind'] == 'term' and p['eligibility'] == 'all'], key=lambda p: p['avg24'])[:10]),
    ]
    seen, rows, fail = set(), [], 0
    for gname, group in groups:
        for p in group:
            if p['id'] in seen:
                continue
            seen.add(p['id'])
            try:
                live = fetch_live(p)
            except Exception as e:
                live = None
                err = str(e)
            if not live:
                rows.append((gname, p, None, '조회 실패'))
                fail += 1
                continue
            same = (live['price'] == p['price'] and live['after'] == p['afterPrice']
                    and (live['months'] or None) == (p['promoMonths'] or None))
            if not same:
                fail += 1
            rows.append((gname, p, live, '일치' if same else '불일치'))
            time.sleep(0.2)

    print('\n| 구분 | 사업자 | 요금제 | 순위표(지금/할인후/개월) | 사업자 화면·API | 판정 |')
    print('|---|---|---|---|---|---|')
    for gname, p, live, verdict in rows:
        board = '%s원 / %s원 / %s' % (won(p['price']), won(p['afterPrice']),
                                      (str(p['promoMonths']) + '개월') if p['promoMonths'] else ('평생' if p['kind'] == 'life' else '정가'))
        live_txt = live['raw'] if live else '-'
        print('| %s | %s | %s | %s | %s | %s |' % (gname, p['operatorName'], p['name'], board, live_txt, verdict))

    print('\n대조 %d건 · 불일치/실패 %d건' % (len(rows), fail))
    with open(os.path.join(ROOT, 'data', 'sample-check.json'), 'w', encoding='utf-8') as f:
        json.dump([{'group': r[0], 'plan': r[1], 'live': r[2], 'verdict': r[3]} for r in rows],
                  f, ensure_ascii=False, indent=1)
    sys.exit(1 if fail else 0)


if __name__ == '__main__':
    main()
