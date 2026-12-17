# -*- coding: utf-8 -*-
"""알뜰폰 직영몰 직접 수집기 (v2) — KTOA 폐기, 사업자 공식 API/HTML 만 사용

수집 대상
  1) 프리티      api.freet.co.kr/plan/v1/list · /detail
  2) 모빙        www.mobing.co.kr/api/product/getPlanList
  3) LG헬로모바일 direct.lghellovision.net/fund/ajaxRateList.do
  4) SK세븐모바일 www.sk7mobile.com/prod/data/callingPlanList.do + 요금제 상세

Fail-closed: 한 사업자의 결과가 0건이거나 직전 정상 건수의 80% 미만이면
그 사업자의 기존 정상 데이터(data/plans_{op}.json)를 덮어쓰지 않고 유지한다.

사용:  python3 scripts/fetch_direct.py [--only freet,mobing,hello,sk7]
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parsers  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'data', 'raw')
KST = timezone(timedelta(hours=9))
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36')
DROP_RATIO = 0.8          # 직전 대비 80% 미만이면 이상으로 본다
WEIGHTS = {'freet': 200, 'mobing': 206, 'hello': 150, 'sk7': 123}


def now_kst():
    return datetime.now(KST)


def log(msg):
    print('[%s] %s' % (now_kst().strftime('%H:%M:%S'), msg), flush=True)


def http(url, data=None, headers=None, tries=3, timeout=30):
    hdrs = {'User-Agent': UA, 'Accept-Language': 'ko-KR,ko;q=0.9'}
    if headers:
        hdrs.update(headers)
    body = data.encode('utf-8') if isinstance(data, str) else data
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=body, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode('utf-8', 'replace')
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as e:
            last = e
            time.sleep(1.0 + i)
    raise RuntimeError('fetch failed %s: %s' % (url, last))


def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, path)


def load_json(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


# ------------------------------------------------------------------ 프리티

def fetch_freet():
    items = []
    for page in range(1, 30):
        url = 'https://api.freet.co.kr/plan/v1/list?pageNo=%d' % page
        raw = http(url, headers={'Referer': 'https://www.freet.co.kr/'})
        d = json.loads(raw)['data']
        rows = d.get('ratePlans') or []
        if not rows:
            break
        items.extend(rows)
        total = d.get('totalCount') or 0
        if len(items) >= total:
            break
        time.sleep(0.25)
    details = {}
    for i, p in enumerate(items):
        code = p['svcCd']
        raw = http('https://api.freet.co.kr/plan/v1/detail?svcCd=%s' % code,
                   headers={'Referer': 'https://www.freet.co.kr/'})
        try:
            details[code] = json.loads(raw).get('data') or {}
        except Exception:
            details[code] = {}
        if i % 25 == 0:
            log('  freet detail %d/%d' % (i, len(items)))
        time.sleep(0.12)
    save_json(os.path.join(RAW, 'freet_list.json'), items)
    save_json(os.path.join(RAW, 'freet_details.json'), details)
    return parsers.parse_freet(items, details)


# ------------------------------------------------------------------ 모빙

def fetch_mobing():
    rows, page = [], 1
    while True:
        raw = http('https://www.mobing.co.kr/api/product/getPlanList?page=%d&rowPerPage=100' % page)
        d = json.loads(raw)['entity']
        rows.extend(d.get('list') or [])
        pi = d.get('pageInfo') or {}
        if page >= (pi.get('totalPage') or 1):
            break
        page += 1
        time.sleep(0.25)
    save_json(os.path.join(RAW, 'mobing_list.json'), rows)
    return parsers.parse_mobing(rows)


# ------------------------------------------------------------------ LG헬로모바일

def fetch_hello():
    form = ('reqRateType=U&reqTelecom=&reqOrder=S1&mktList=&reqDataSum=&reqUsimType='
            '&reqDepleRateList=&reqCalls=&reqPriceGubunList=&reqMin=0&reqMax=1000000&reqText=')
    raw = http('https://direct.lghellovision.net/fund/ajaxRateList.do', data=form, headers={
        'Referer': 'https://direct.lghellovision.net/rate/rateViewUsim.do',
        'X-Requested-With': 'XMLHttpRequest',
        'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
    })
    items = (json.loads(raw) or {}).get('list') or []
    save_json(os.path.join(RAW, 'hello_list.json'), items)
    return parsers.parse_hello(items)


# ------------------------------------------------------------------ SK세븐모바일

def _clean_text(html):
    import html as _html
    t = re.sub(r'<script.*?</script>', ' ', html, flags=re.S)
    t = re.sub(r'<style.*?</style>', ' ', t, flags=re.S)
    t = _html.unescape(re.sub(r'<[^>]+>', ' ', t))
    return re.sub(r'\s+', ' ', t)


def fetch_sk7():
    listing = http('https://www.sk7mobile.com/prod/data/callingPlanList.do?refCode=USIM')
    items = parsers.parse_sk7_list(listing, _clean_text)
    details = {}
    for i, it in enumerate(items):
        url = ('https://www.sk7mobile.com/prod/data/callingPlanView.do'
               '?prodCd=%s&refCode=USIM&refer=callingPlanList' % it['code'])
        try:
            details[it['code']] = http(url)
        except Exception as e:
            log('  sk7 detail fail %s %s' % (it['code'], e))
            details[it['code']] = ''
        if i % 30 == 0:
            log('  sk7 detail %d/%d' % (i, len(items)))
        time.sleep(0.1)
    save_json(os.path.join(RAW, 'sk7_list.json'), items)
    save_json(os.path.join(RAW, 'sk7_details.json'), details)
    # 목록 카드의 가격(현재가)은 상세와 같으므로 상세에서 정가/할인가를 다시 읽는다
    for it in items:
        html = details.get(it['code']) or ''
        m1 = re.search(r'<em>기본료</em>\s*<p><b>([\d,]+)</b>', html)
        m2 = re.search(r'(?:프로모션 할인 후 기본료|프로모션 할인 기본료)\s*</em>\s*<p><b>([\d,]+)</b>', html)
        it['basicPrice'] = m1.group(1) if m1 else None
        it['promoPrice'] = m2.group(1) if m2 else None
    return parsers.parse_sk7(items, details, _clean_text)


# ------------------------------------------------------------------ 실행

def run(op, fetcher):
    prev_path = os.path.join(ROOT, 'data', 'plans_%s.json' % op)
    prev = load_json(prev_path, {}) or {}
    prev_count = len(prev.get('plans') or [])
    started = now_kst().isoformat(timespec='seconds')
    try:
        plans, skipped = fetcher()
    except Exception as e:
        log('%s FAILED: %s' % (op, e))
        meta = dict(prev.get('meta') or {})
        meta.update(status='stale', lastError=str(e), lastAttempt=started)
        if prev:
            prev['meta'] = meta
            save_json(prev_path, prev)
        return {'op': op, 'status': 'stale', 'count': prev_count, 'error': str(e)}

    count = len(plans)
    dropped = prev_count and count < prev_count * DROP_RATIO
    if count == 0 or dropped:
        log('%s 이상 감지: 신규 %d건 / 직전 %d건 → 기존 데이터 유지' % (op, count, prev_count))
        meta = dict(prev.get('meta') or {})
        meta.update(status='stale', lastError='count drop %d→%d' % (prev_count, count),
                    lastAttempt=started)
        if prev:
            prev['meta'] = meta
            save_json(prev_path, prev)
        return {'op': op, 'status': 'stale', 'count': prev_count, 'newCount': count}

    payload = {
        'meta': {
            'operator': op,
            'fetchedAt': now_kst().isoformat(timespec='seconds'),
            'collectedAtLabel': now_kst().strftime('%Y-%m-%d %H:%M'),
            'count': count,
            'skipped': [{'id': s[0], 'name': s[1], 'reason': s[2]} for s in skipped],
            'status': 'ok',
        },
        'plans': plans,
    }
    save_json(prev_path, payload)
    log('%s OK: %d건 (제외 %d건)' % (op, count, len(skipped)))
    return {'op': op, 'status': 'ok', 'count': count, 'skipped': len(skipped)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='freet,mobing,hello,sk7')
    args = ap.parse_args()
    which = [x.strip() for x in args.only.split(',') if x.strip()]
    fetchers = {'freet': fetch_freet, 'mobing': fetch_mobing,
                'hello': fetch_hello, 'sk7': fetch_sk7}
    results = []
    for op in which:
        log('=== %s 수집 시작' % op)
        results.append(run(op, fetchers[op]))
    summary = {'finishedAt': now_kst().isoformat(timespec='seconds'), 'results': results}
    save_json(os.path.join(ROOT, 'data', 'fetch_summary.json'), summary)
    log(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
