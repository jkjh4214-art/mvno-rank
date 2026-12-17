# -*- coding: utf-8 -*-
"""알뜰폰 직영몰 직접 수집기 (v2) — KTOA 폐기, 사업자 공식 API/HTML 만 사용

수집 대상
  1) 프리티      api.freet.co.kr/plan/v1/list · /detail
  2) 모빙        www.mobing.co.kr/api/product/getPlanList
  3) LG헬로모바일 direct.lghellovision.net/fund/ajaxRateList.do
  4) SK세븐모바일 www.sk7mobile.com/prod/data/callingPlanList.do + 요금제 상세
  5) 비즈인모바일 bizinm.co.kr/common/component/plan/AjaxPhone_plan.aspx (type 06)
  6) 쉐이크모바일 shakemobile.co.kr/M2Mobile/getTG01NETDIV · getTG01ByLtediv + 기간할인 상세
  7) 아이즈모바일 www.eyes.co.kr/payplan/all_plan (목록 카드, 페이지네이션)
  8) A모바일 amobile.co.kr/plan (표: 기본료·평생할인·추가할인·월납부·할인개월·종료후)
  9) KT스카이라이프 www.skylife.co.kr/product/mobile/all → 상품 상세
 10) 찬스모바일 chancemobile.co.kr/common/component/plan/AjaxPhone_plan.aspx (type 02)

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
WEIGHTS = {'freet': 200, 'mobing': 206, 'hello': 150, 'sk7': 123,
           'bizinm': 40, 'shake': 50, 'eyes': 200, 'amo': 30, 'sky': 15, 'chance': 50}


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


# ------------------------------------------------------------------ 비즈인모바일

def _json_post(url, payload, referer):
    raw = http(url, data=json.dumps(payload, ensure_ascii=False),
               headers={'Content-Type': 'application/json; charset=UTF-8', 'Referer': referer})
    return json.loads(raw)


def fetch_bizinm():
    url = 'https://bizinm.co.kr/common/component/plan/AjaxPhone_plan.aspx'
    d = _json_post(url, {'header': [{'type': '06'}],
                         'body': [{'order_type': '', 'order_align': '', 'seq': '',
                                   'opentype': '', 'simtype': ''}]},
                   'https://bizinm.co.kr/view/plan/phone_plan.aspx')
    if (d.get('RESULT') or '').upper() != 'Y':
        raise RuntimeError('bizinm RESULT=%s %s' % (d.get('RESULT'), d.get('RESULTMSG')))
    rows = d.get('DATA') or []
    save_json(os.path.join(RAW, 'bizinm_list.json'), rows)
    return parsers.parse_bizinm(rows)


# ------------------------------------------------------------------ 쉐이크모바일

def fetch_shake():
    base = 'https://shakemobile.co.kr/M2Mobile/'
    ref = 'https://shakemobile.co.kr/M2Mobile/Set3G'
    divs = _json_post(base + 'getTG01NETDIV', {}, ref)
    rows = []
    for d in divs:
        code = d.get('ltediv')
        if not code:
            continue
        part = _json_post(base + 'getTG01ByLtediv',
                          {'sLteDiv': code, 'promoPrtnChk': [], 'sort': ''}, ref)
        rows.extend(part or [])
        log('  shake %s %d건' % (code, len(part or [])))
        time.sleep(0.4)
    save_json(os.path.join(RAW, 'shake_list.json'), rows)
    # 기간할인 요금제는 상세 화면의 "N개월차부터 X원"으로 종료 후 요금을 확정한다
    end_prices = {}
    for r in rows:
        if (_int_or_zero(r.get('promo_MM')) or 0) <= 0:
            continue
        gdcd = r.get('gdcd') or ''
        code = gdcd if re.match(r'^PL[0-9A-Z_]+$', gdcd) else (r.get('ngdcd') or '')
        if not code:
            continue
        try:
            txt = http(base + 'feeDetail/' + code)
        except Exception as e:
            log('  shake detail fail %s %s' % (code, e))
            continue
        m = re.search(r'(\d+)\s*개월차부터\s*([\d,]+)\s*원', re.sub(r'<[^>]+>', ' ', txt))
        if m:
            end_prices[code] = int(m.group(2).replace(',', ''))
        time.sleep(0.2)
    save_json(os.path.join(RAW, 'shake_end_prices.json'), end_prices)
    log('  shake 기간할인 상세 확인 %d/%d' % (len(end_prices), sum(1 for r in rows if (_int_or_zero(r.get('promo_MM')) or 0) > 0)))
    return parsers.parse_shake(rows, end_prices)


def _int_or_zero(v):
    try:
        return int(str(v).replace(',', ''))
    except Exception:
        return 0


# ------------------------------------------------------------------ 아이즈모바일

def fetch_eyes():
    pages, seen_total = [], 0
    for page in range(1, 30):
        url = 'https://www.eyes.co.kr/payplan/all_plan/?&page=%d' % page
        html_text = http(url)
        cards = parsers.EYES_CARD.findall(html_text)
        if not cards:
            break
        pages.append(html_text)
        if page == 1:
            m = re.search(r'class="tot_cnt"[^>]*>(\d+)<', html_text)
            seen_total = int(m.group(1)) if m else 0
        log('  eyes page %d: %d건' % (page, len(cards)))
        if seen_total and sum(len(parsers.EYES_CARD.findall(p)) for p in pages) >= seen_total:
            break
        time.sleep(0.8)
    save_json(os.path.join(RAW, 'eyes_pages_meta.json'),
              {'pages': len(pages), 'total': seen_total,
               'fetchedAt': now_kst().isoformat(timespec='seconds')})
    for i, html_text in enumerate(pages, 1):
        with open(os.path.join(RAW, 'eyes_page_%02d.html' % i), 'w', encoding='utf-8') as f:
            f.write(html_text)
    return parsers.parse_eyes(pages)


# ------------------------------------------------------------------ A모바일

def fetch_amobile():
    html_text = http('https://amobile.co.kr/plan')
    with open(os.path.join(RAW, 'amo_plan.html'), 'w', encoding='utf-8') as f:
        f.write(html_text)
    parts = re.split(r'<h3 id="ctl00_ContentPlaceHolder1_ListView2_ctrl(\d+)_groupName">', html_text)
    groups = []
    for i in range(1, len(parts), 2):
        chunk = parts[i + 1]
        gname = parsers._eyes_text(re.match(r'\s*([^<]*)', chunk).group(1))
        rows = re.findall(r'<tr>(.*?)</tr>', chunk, re.S)
        rows = [r for r in rows if 'plan_list_tit' in r]
        if rows:
            groups.append((gname, rows))
        log('  amo %s %d건' % (gname, len(rows)))
    return parsers.parse_amobile(groups)


# ------------------------------------------------------------------ KT스카이라이프

def fetch_skylife():
    listing = http('https://www.skylife.co.kr/product/mobile/all')
    codes = sorted(set(re.findall(r'/product/mobile/goods/(pl[0-9a-z]+)', listing)))
    log('  sky 상품 %d개' % len(codes))
    pages = {}
    for i, code in enumerate(codes):
        try:
            pages[code] = http('https://www.skylife.co.kr/product/mobile/goods/' + code)
        except Exception as e:
            log('  sky detail fail %s %s' % (code, e))
        time.sleep(0.5)
    save_json(os.path.join(RAW, 'sky_codes.json'), codes)
    for code, txt in pages.items():
        with open(os.path.join(RAW, 'sky_%s.html' % code), 'w', encoding='utf-8') as f:
            f.write(txt)
    return parsers.parse_skylife(pages)


# ------------------------------------------------------------------ 찬스모바일

def fetch_chance():
    import http.cookiejar
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    hdrs = {'User-Agent': UA, 'Accept-Language': 'ko-KR,ko;q=0.9'}
    req = urllib.request.Request('https://chancemobile.co.kr/view/plan/phone_plan.aspx', headers=hdrs)
    with opener.open(req, timeout=30) as r:
        r.read()
    payload = json.dumps({'header': [{'type': '02'}],
                          'body': [{'seq': '', 'order_type': '', 'order_align': ''}]})
    req2 = urllib.request.Request(
        'https://chancemobile.co.kr/common/component/plan/AjaxPhone_plan.aspx',
        data=payload.encode('utf-8'),
        headers=dict(hdrs, **{'Content-Type': 'application/json; charset=UTF-8',
                              'Origin': 'https://chancemobile.co.kr',
                              'Referer': 'https://chancemobile.co.kr/view/plan/phone_plan.aspx'}))
    with opener.open(req2, timeout=30) as r:
        d = json.loads(r.read().decode('utf-8', 'replace'))
    if (d.get('RESULT') or '').upper() != 'Y':
        raise RuntimeError('chance RESULT=%s %s' % (d.get('RESULT'), d.get('RESULTMSG')))
    rows = d.get('DATA') or []
    save_json(os.path.join(RAW, 'chance_list.json'), rows)
    return parsers.parse_chance(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='freet,mobing,hello,sk7,bizinm,shake,eyes,amo,sky,chance')
    args = ap.parse_args()
    which = [x.strip() for x in args.only.split(',') if x.strip()]
    fetchers = {'freet': fetch_freet, 'mobing': fetch_mobing,
                'hello': fetch_hello, 'sk7': fetch_sk7,
                'bizinm': fetch_bizinm, 'shake': fetch_shake, 'eyes': fetch_eyes,
                'amo': fetch_amobile, 'sky': fetch_skylife, 'chance': fetch_chance}
    results = []
    for op in which:
        log('=== %s 수집 시작' % op)
        results.append(run(op, fetchers[op]))
    summary = {'finishedAt': now_kst().isoformat(timespec='seconds'), 'results': results}
    save_json(os.path.join(ROOT, 'data', 'fetch_summary.json'), summary)
    log(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
