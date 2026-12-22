# -*- coding: utf-8 -*-
"""사업자별 표준 레코드 → 사이트용 plans.json (v2)

- 모든 값은 사업자 화면/API 표시값. 계산은 월평균만 한다.
- 사업자별 수집 건수·확인 시각·제외 내역을 meta 에 남긴다.
"""
import json
import math
import os
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KST = timezone(timedelta(hours=9))
OPS = [('freet', '프리티'), ('mobing', '모빙'), ('hello', 'LG헬로모바일'), ('sk7', 'SK세븐모바일'),
       ('bizinm', '비즈인모바일'), ('shake', '쉐이크모바일'), ('eyes', '아이즈모바일'),
       ('amo', 'A모바일'), ('sky', 'KT스카이라이프'), ('chance', '찬스모바일')]
NET_ORDER = {'SKT': 0, 'KT': 1, 'LGU+': 2}


def load(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def main():
    plans, ops_meta, skipped = [], [], []
    for key, label in OPS:
        d = load(os.path.join(ROOT, 'data', 'plans_%s.json' % key), {}) or {}
        meta = d.get('meta') or {}
        rows = d.get('plans') or []
        for r in rows:
            r['labels'] = []
            if r['kind'] == 'term' and r['afterPrice'] < r['listPrice']:
                r['labels'].append('기간할인 뒤에도 평생할인 유지')
            if r['kind'] == 'life' and r['listPrice'] and r['price'] < r['listPrice']:
                r['labels'].append('평생할인')
            plans.append(r)
        ops_meta.append({
            'key': key,
            'name': label,
            'count': len(rows),
            'status': meta.get('status', 'unknown'),
            'collectedAt': meta.get('collectedAtLabel') or '',
            'fetchedAt': meta.get('fetchedAt') or '',
            'skippedCount': len(meta.get('skipped') or []),
            'skipped': meta.get('skipped') or [],
        })
        skipped += [dict(op=label, **s) for s in (meta.get('skipped') or [])]

    # 정렬: 사업자 → 월평균(24개월) → 이름 (사이트에서 다시 정렬하지만 결정적 순서 유지)
    def total(p, h):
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
            return s
        if p['kind'] != 'term':
            return p['price'] * h
        n = min(p['promoMonths'], h)
        return p['price'] * n + p['afterPrice'] * (h - n)

    def avg(p, h):
        if p['kind'] != 'term':
            return p['price']
        return int(math.floor(total(p, h) / float(h) + 0.5))

    for p in plans:
        p['avg6'] = avg(p, 6)
        p['avg12'] = avg(p, 12)
        p['avg24'] = avg(p, 24)
    plans.sort(key=lambda p: (OPS_INDEX(p['operator']), p['avg24'], p['price']))

    now = datetime.now(KST)
    out = {
        'meta': {
            'version': 'v2',
            'generatedAt': now.isoformat(timespec='seconds'),
            'generatedLabel': now.strftime('%Y-%m-%d %H:%M'),
            'timezone': 'Asia/Seoul',
            'totalCount': len(plans),
            'source': '사업자 공식 직영몰 직접 수집 (KTOA 스마트초이스 미사용)',
            'operatorCount': len([m for m in ops_meta if m['count'] > 0]),
            'operatorNames': [m['name'] for m in ops_meta if m['count'] > 0],
            'operators': ops_meta,
            'skippedTotal': len(skipped),
            'priceRule': '제휴카드·결합할인 미포함 · 사업자가 표시한 월 요금 그대로',
            'notes': [
                '월 요금은 사업자 직영몰이 표시한 값이며, 유심비·배송비는 포함하지 않습니다.',
                '자동이체·제휴카드·결합 조건을 충족해야 나오는 가격의 요금제는 목록에서 제외했습니다.',
                '채널(모요·폰비 등) 전용으로 사업자 직영몰에서 가입할 수 없는 요금제, 가입 대상이 제한된 특판 요금제도 제외했습니다.',
                '국내 모든 알뜰폰 사업자를 비교하는 사이트가 아닙니다. 공식 직영몰에서 요금·할인 종료 시점·가입 링크가 확인되는 사업자만 담았습니다.',
                '판매 목록에 없는(단종) 요금제는 수집 대상에 없습니다.',
            ],
        },
        'plans': plans,
    }
    site = os.path.join(ROOT, 'plans.json')
    with open(site, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    os.makedirs(os.path.join(ROOT, 'data'), exist_ok=True)
    with open(os.path.join(ROOT, 'data', 'plans.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    print('plans.json %d건 / 사업자 %d곳 / 제외 %d건' % (len(plans), len(ops_meta), len(skipped)))
    for m in ops_meta:
        print('  %-8s %3d건  %s  %s' % (m['name'], m['count'], m['status'], m['collectedAt']))
    kinds = {}
    for p in plans:
        kinds[p['kind']] = kinds.get(p['kind'], 0) + 1
    print('  kind', kinds)


def OPS_INDEX(op):
    for i, (k, _) in enumerate(OPS):
        if k == op:
            return i
    return 99


if __name__ == '__main__':
    main()
