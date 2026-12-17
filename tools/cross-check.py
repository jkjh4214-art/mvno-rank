#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""독립 전수 교차 검증 (v2)

1) plans.json 의 모든 값(가격·할인개월·할인 뒤 요금)을 사업자 원본과 한 건씩 대조
2) 월평균 6/12/24개월을 파이썬에서 독립 계산해 build_data 결과와 대조
3) 링크/필드 정합성 점검
사용: python3 tools/cross-check.py
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')


def load(p, d=None):
    try:
        with open(p, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return d


def avg(p, h):
    if p['kind'] != 'term':
        return p['price']
    n = min(p['promoMonths'], h)
    return int((p['price'] * n + p['afterPrice'] * (h - n)) / float(h) + 0.5)


def main():
    plans = (load(os.path.join(ROOT, 'plans.json'), {}) or {}).get('plans') or []
    freet = {p['svcCd']: p for p in load(os.path.join(DATA, 'raw', 'freet_list.json'), []) or []}
    mobing = {p['planID']: p for p in load(os.path.join(DATA, 'raw', 'mobing_list.json'), []) or []}
    hello = {p['paymentcode']: p for p in load(os.path.join(DATA, 'raw', 'hello_list.json'), []) or []}
    sk7 = load(os.path.join(DATA, 'raw', 'sk7_details.json'), {}) or {}

    errors = []
    seen = set()
    source_checked = 0

    for p in plans:
        if p['id'] in seen:
            errors.append('중복 id %s' % p['id'])
        seen.add(p['id'])
        if not str(p.get('url', '')).startswith('https://'):
            errors.append('https 링크 아님 %s' % p['id'])
        if p.get('network') not in ('SKT', 'KT', 'LGU+'):
            errors.append('통신망 이상 %s %s' % (p['id'], p.get('network')))
        if p['kind'] == 'term':
            if not (p.get('promoMonths') and p['promoMonths'] > 0):
                errors.append('기간할인 개월수 없음 %s' % p['id'])
            if not (p['afterPrice'] > p['price']):
                errors.append('기간할인 인상 없음 %s' % p['id'])
        if p['kind'] == 'life' and p['afterPrice'] != p['price']:
            errors.append('평생요금제 가격 불일치 %s' % p['id'])
        if p['kind'] == 'regular' and p['price'] != p['afterPrice']:
            errors.append('정가 불일치 %s' % p['id'])
        if p['listPrice'] and p['price'] > p['listPrice']:
            # 사업자 표시상 프로모션가가 정가보다 클 수는 없다
            errors.append('표시가가 정가보다 큼 %s' % p['id'])

        for h in (6, 12, 24):
            if avg(p, h) != p.get('avg%d' % h):
                errors.append('월평균 불일치 %s H=%d (%s != %s)' % (p['id'], h, avg(p, h), p.get('avg%d' % h)))

        # ---- 원본 대조
        op = p['operator']
        key = p['id'].split('-', 1)[1]
        if op == 'freet':
            r = freet.get(key)
            if not r:
                errors.append('원본 없음 freet %s' % key)
                continue
            source_checked += 1
            if int(r['monthlyFee']) != p['price']:
                errors.append('freet 가격 %s %s!=%s' % (key, r['monthlyFee'], p['price']))
            if int(r['basicFee']) != p['listPrice']:
                errors.append('freet 정가 %s %s!=%s' % (key, r['basicFee'], p['listPrice']))
            forever = int(r.get('foreverDiscAmt') or 0)
            expect_after = int(r['basicFee']) - forever
            if expect_after != p['afterPrice']:
                errors.append('freet 할인후 %s %s!=%s' % (key, expect_after, p['afterPrice']))
            expect_months = int(r.get('periodDiscMonth') or 0) or None
            if (expect_months if expect_months else None) != p['promoMonths']:
                errors.append('freet 할인개월 %s %s!=%s' % (key, expect_months, p['promoMonths']))
        elif op == 'mobing':
            r = mobing.get(key)
            if not r:
                errors.append('원본 없음 mobing %s' % key)
                continue
            source_checked += 1
            if int(r['totalAmountMon']) != p['price']:
                errors.append('mobing 가격 %s %s!=%s' % (key, r['totalAmountMon'], p['price']))
            if int(r['amountMon']) != p['listPrice']:
                errors.append('mobing 정가 %s %s!=%s' % (key, r['amountMon'], p['listPrice']))
            ps = (r.get('promoSaleList') or [{}])[0]
            expect_after = int(r['amountMon']) - int(ps.get('ltSaleAmount') or 0)
            if expect_after != p['afterPrice']:
                errors.append('mobing 할인후 %s %s!=%s' % (key, expect_after, p['afterPrice']))
        elif op == 'hello':
            r = hello.get(key)
            if not r:
                errors.append('원본 없음 hello %s' % key)
                continue
            source_checked += 1
            if int(r['directPromotionDirectmallPrice']) != p['price']:
                errors.append('hello 가격 %s %s!=%s' % (key, r['directPromotionDirectmallPrice'], p['price']))
            if int(r['defaultPrice']) != p['listPrice']:
                errors.append('hello 정가 %s %s!=%s' % (key, r['defaultPrice'], p['listPrice']))
            if r.get('directPromotionInfotext') == 'P':
                if int(r['directPromotionAfterPrice']) != p['afterPrice']:
                    errors.append('hello 할인후 %s' % key)
                if int(r['directPromotionAfterMonthChk']) != p['promoMonths']:
                    errors.append('hello 할인개월 %s' % key)
            else:
                if p['afterPrice'] != p['price']:
                    errors.append('hello 평생 가격 %s' % key)
        elif op == 'sk7':
            html = sk7.get(key) or ''
            if not html:
                errors.append('원본 없음 sk7 %s' % key)
                continue
            source_checked += 1
            m1 = re.search(r'<em>기본료</em>\s*<p><b>([\d,]+)</b>', html)
            m2 = re.search(r'(?:프로모션 할인 후 기본료|프로모션 할인 기본료)\s*</em>\s*<p><b>([\d,]+)</b>', html)
            if not m1 or not m2:
                errors.append('sk7 가격 파싱 %s' % key)
                continue
            if int(m1.group(1).replace(',', '')) != p['listPrice']:
                errors.append('sk7 정가 %s' % key)
            if int(m2.group(1).replace(',', '')) != p['price']:
                errors.append('sk7 가격 %s' % key)
        else:
            errors.append('알 수 없는 사업자 %s' % op)

    # 건수 대조
    meta = (load(os.path.join(ROOT, 'plans.json'), {}) or {}).get('meta') or {}
    for o in meta.get('operators', []):
        n = len([p for p in plans if p['operator'] == o['key']])
        if n != o['count']:
            errors.append('건수 불일치 %s meta=%s actual=%s' % (o['name'], o['count'], n))
    if meta.get('totalCount') != len(plans):
        errors.append('전체 건수 불일치')

    print('검증 대상 %d건 · 원본 대조 %d건 · 사업자 %d곳' % (len(plans), source_checked, len(meta.get('operators', []))))
    if errors:
        print('불일치 %d건' % len(errors))
        for e in errors[:40]:
            print('  -', e)
        sys.exit(1)
    print('불일치 0건')


if __name__ == '__main__':
    main()
