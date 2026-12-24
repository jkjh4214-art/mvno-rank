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
    if p.get('tiers'):
        s, rem = 0, h
        for t in p['tiers']:
            if rem <= 0:
                break
            n = rem if t['months'] is None else min(t['months'], rem)
            s += t['price'] * n
            rem -= n
        if rem > 0:
            s += p['afterPrice'] * rem
        return int(s / float(h) + 0.5)
    n = min(p['promoMonths'], h)
    return int((p['price'] * n + p['afterPrice'] * (h - n)) / float(h) + 0.5)


def main():
    plans = (load(os.path.join(ROOT, 'plans.json'), {}) or {}).get('plans') or []
    freet = {p['svcCd']: p for p in load(os.path.join(DATA, 'raw', 'freet_list.json'), []) or []}
    mobing = {p['planID']: p for p in load(os.path.join(DATA, 'raw', 'mobing_list.json'), []) or []}
    hello = {p['paymentcode']: p for p in load(os.path.join(DATA, 'raw', 'hello_list.json'), []) or []}
    sk7 = load(os.path.join(DATA, 'raw', 'sk7_details.json'), {}) or {}
    bizinm = {r['GDCD']: r for r in load(os.path.join(DATA, 'raw', 'bizinm_list.json'), []) or []}
    shake = {(r.get('gdcd') or ''): r for r in load(os.path.join(DATA, 'raw', 'shake_list.json'), []) or []}
    shake_end = load(os.path.join(DATA, 'raw', 'shake_end_prices.json'), {}) or {}
    chance = {r['GDCD']: r for r in load(os.path.join(DATA, 'raw', 'chance_list.json'), []) or []}
    eyes_cards = {}
    eyes_total = 0
    for i in range(1, 40):
        f = os.path.join(DATA, 'raw', 'eyes_page_%02d.html' % i)
        if not os.path.exists(f):
            break
        html_text = open(f, encoding='utf-8').read()
        for seq, block in re.findall(r'<a href="/payplan/plan_info/(\d+)/C01" class="plan_card full">(.*?)</a>', html_text, re.S):
            eyes_cards[seq] = block
        eyes_total += len(re.findall(r'<a href="/payplan/plan_info/(\d+)/C01" class="plan_card full">', html_text))
    amo_rows = {}
    amo_path = os.path.join(DATA, 'raw', 'amo_plan.html')
    if os.path.exists(amo_path):
        amo_html = open(amo_path, encoding='utf-8').read()
        for chunk in re.split(r'<h3 id="ctl00_ContentPlaceHolder1_ListView2_ctrl\d+_groupName">', amo_html)[1:]:
            for row in re.findall(r'<tr>(.*?)</tr>', chunk, re.S):
                if 'plan_list_tit' not in row:
                    continue
                mm = re.search(r"href='/plan/(\d+)'", row)
                if mm:
                    amo_rows[mm.group(1)] = row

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
        elif op == 'bizinm':
            r = bizinm.get(key)
            if not r:
                errors.append('원본 없음 bizinm %s' % key)
                continue
            source_checked += 1
            if int(r['TT_AMT'].replace(',', '')) != p['listPrice']:
                errors.append('bizinm 정가 %s' % key)
            if p.get('tiers'):
                # EVNTTAGNM1~3 단계 표기를 독립적으로 다시 읽어 tiers 와 대조
                segs = []
                for i in (1, 2, 3):
                    if (r.get('EVNTTAGYN%d' % i) or '').strip() != '1':
                        continue
                    t = (r.get('EVNTTAGNM%d' % i) or '').strip()
                    mm = re.match(r'^(\d+)개월(?:\s*간)?\s*무료$', t)
                    if mm:
                        segs.append((1, int(mm.group(1)), 0)); continue
                    mm = re.match(r'^(\d+)개월\s*[~\-]\s*(\d+)개월\s*([\d,]+)원$', t)
                    if mm:
                        segs.append((int(mm.group(1)), int(mm.group(2)), int(mm.group(3).replace(',', '')))); continue
                    mm = re.match(r'^(\d+)개월\s*(?:부터|이후)\s*([\d,]+)원$', t)
                    if mm:
                        segs.append((int(mm.group(1)), None, int(mm.group(2).replace(',', ''))))
                exp = []
                ok_t = len(segs) >= 2 and segs[-1][1] is None and segs[0][0] == 1
                if ok_t:
                    for j, (a, b, pr) in enumerate(segs):
                        if j > 0 and a != (segs[j-1][1] or 0) + 1:
                            ok_t = False; break
                        exp.append({'months': None if b is None else b - a + 1, 'price': pr})
                if not ok_t or exp != p['tiers']:
                    errors.append('bizinm 단계 요금 %s' % key)
                elif p['price'] != exp[0]['price'] or p['afterPrice'] != exp[-1]['price']:
                    errors.append('bizinm 단계 가격 %s' % key)
                else:
                    pm = sum(t['months'] for t in exp[:-1])
                    if p['kind'] != 'term' or p['promoMonths'] != pm:
                        errors.append('bizinm 할인개월 %s' % key)
            else:
                if int(r['AMT_MONTHLY'].replace(',', '')) != p['price']:
                    errors.append('bizinm 가격 %s' % key)
                if int(r['AMT_DISCOUNT'].replace(',', '')) != p['afterPrice']:
                    errors.append('bizinm 할인후 %s' % key)
                per = (r.get('PERIOD') or '').strip()
                if per == '평생':
                    if p['kind'] != 'life':
                        errors.append('bizinm 분류 %s' % key)
                else:
                    m = re.match(r'(\d+)\s*개월\s*차부터', per)
                    if not m or (int(m.group(1)) - 1) != p['promoMonths'] or p['kind'] != 'term':
                        errors.append('bizinm 할인개월 %s' % key)
        elif op == 'shake':
            r = shake.get(key)
            if not r:
                errors.append('원본 없음 shake %s' % key)
                continue
            source_checked += 1
            if int(r['tt_AMT']) != p['price']:
                errors.append('shake 가격 %s' % key)
            if int(r['amt']) != p['listPrice']:
                errors.append('shake 정가 %s' % key)
            promo = int(r.get('promo_MM') or 0)
            if promo > 0:
                if p['kind'] != 'term' or p['promoMonths'] != promo:
                    errors.append('shake 기간할인 분류 %s' % key)
                if shake_end.get(key) != p['afterPrice']:
                    errors.append('shake 할인후 %s (%s != %s)' % (key, shake_end.get(key), p['afterPrice']))
            elif p['afterPrice'] != p['price'] or p['kind'] not in ('life', 'regular'):
                errors.append('shake 평생 분류 %s' % key)
        elif op == 'eyes':
            block = eyes_cards.get(key)
            if not block:
                errors.append('원본 없음 eyes %s' % key)
                continue
            source_checked += 1
            cur = re.search(r'current_p b">월\s*([\d,]+)원<', block)
            per_m = re.search(r'<span class="badge period">([^<]*)</span>', block)
            org_m = re.search(r'org_p">([\d,]+)원<', block)
            if not cur or int(cur.group(1).replace(',', '')) != p['price']:
                errors.append('eyes 가격 %s' % key)
            if p['kind'] == 'regular':
                if per_m or org_m:
                    errors.append('eyes 정가 분류 %s' % key)
            else:
                if not org_m or int(org_m.group(1).replace(',', '')) != p['listPrice']:
                    errors.append('eyes 정가 %s' % key)
                label = per_m.group(1).strip() if per_m else ''
                if label == '평생할인':
                    if p['kind'] != 'life' or p['afterPrice'] != p['price']:
                        errors.append('eyes 평생 분류 %s' % key)
                else:
                    m = re.match(r'(?:첫\s*)?(\d+)\s*개월', label)
                    if not m or int(m.group(1)) != p['promoMonths'] or p['kind'] != 'term':
                        errors.append('eyes 할인개월 %s' % key)
        elif op == 'amo':
            row = amo_rows.get(key)
            if not row:
                errors.append('원본 없음 amo %s' % key)
                continue
            source_checked += 1
            tds = re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)
            txt = [re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', x)).strip() for x in tds]
            def _num(i):
                m = re.match(r'([\d,]+)', txt[i]) if i < len(txt) else None
                return int(m.group(1).replace(',', '')) if m else None
            if _num(4) != p['listPrice']:
                errors.append('amo 정가 %s' % key)
            if _num(7) != p['price']:
                errors.append('amo 가격 %s' % key)
            if _num(9) != p['afterPrice']:
                errors.append('amo 할인후 %s' % key)
            mm = re.match(r'(\d+)', txt[8]) if len(txt) > 8 else None
            if mm and int(mm.group(1)) != p['promoMonths']:
                errors.append('amo 할인개월 %s' % key)
        elif op == 'sky':
            f = os.path.join(DATA, 'raw', 'sky_%s.html' % key)
            if not os.path.exists(f):
                errors.append('원본 없음 sky %s' % key)
                continue
            source_checked += 1
            raw = open(f, encoding='utf-8').read()
            plain = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', raw))
            m = re.search(r'월\s*([\d,]+)\s*원\s*(?:자세히)?\s*월\s*([\d,]+)\s*원', plain)
            if not m:
                errors.append('sky 가격 파싱 %s' % key)
                continue
            if int(m.group(1).replace(',', '')) != p['listPrice']:
                errors.append('sky 정가 %s' % key)
            if int(m.group(2).replace(',', '')) != p['price']:
                errors.append('sky 가격 %s' % key)
            if '약정 없는 평생 요금' not in plain:
                errors.append('sky 평생 문구 없음 %s' % key)
        elif op == 'chance':
            r = chance.get(key)
            if not r:
                errors.append('원본 없음 chance %s' % key)
                continue
            source_checked += 1
            tt = int(r['TT_AMT'].replace(',', ''))
            disc = int(str(r.get('DISCOUNT') or '0').replace(',', ''))
            org = int(str(r.get('ORGCHARGE') or '0').replace(',', ''))
            lim = (r.get('LIMPERIOD') or '').strip()
            if tt != p['listPrice']:
                errors.append('chance 정가 %s' % key)
            if (disc if disc else tt) != p['price']:
                errors.append('chance 가격 %s' % key)
            mm = re.match(r'(\d+)', lim)
            if mm:
                if org != p['afterPrice'] or p['kind'] != 'term' or int(mm.group(1)) != p['promoMonths']:
                    errors.append('chance 기간할인 %s' % key)
            elif p['afterPrice'] != p['price']:
                errors.append('chance 평생/정가 %s' % key)
        else:
            errors.append('알 수 없는 사업자 %s' % op)

    # 원본 건수 대조(수집한 원본 수 = 포함 + 제외)
    meta_raw = (load(os.path.join(ROOT, 'plans.json'), {}) or {}).get('meta') or {}
    for o in meta_raw.get('operators', []):
        k = o['key']
        if k == 'eyes':
            if eyes_total and eyes_total != o['count'] + o['skippedCount']:
                errors.append('eyes 원본 건수 불일치 %s != %s' % (eyes_total, o['count'] + o['skippedCount']))
        elif k == 'bizinm' and bizinm:
            if len(bizinm) != o['count'] + o['skippedCount']:
                errors.append('bizinm 원본 건수 불일치')
        elif k == 'chance' and chance:
            if len(chance) != o['count'] + o['skippedCount']:
                errors.append('chance 원본 건수 불일치')
        elif k == 'amo' and amo_rows:
            if len(amo_rows) != o['count'] + o['skippedCount']:
                errors.append('amo 원본 건수 불일치 %d != %d' % (len(amo_rows), o['count'] + o['skippedCount']))
        elif k == 'shake' and shake:
            if len(shake) != o['count'] + o['skippedCount']:
                errors.append('shake 원본 건수 불일치 %d != %d' % (len(shake), o['count'] + o['skippedCount']))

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
