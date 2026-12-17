# -*- coding: utf-8 -*-
"""사업자 직영몰 원본 → 표준 요금제 레코드 변환기 (v2)

원칙
 - 숫자는 사업자가 화면/API 에 표시한 값만 쓴다. 추정으로 채우지 않는다.
 - 구조화 필드가 없어 할인기간을 확정할 수 없는 요금제는 만들지 않는다(제외).
 - 제휴카드·자동이체 등 조건을 충족해야 가격이 되는 요금제는 제외한다.
"""
import re

# ---------------------------------------------------------------- helpers

def _int(v, default=None):
    if v is None:
        return default
    s = str(v).replace(',', '').replace('원', '').strip()
    if s in ('', 'None', 'null'):
        return default
    try:
        return int(float(s))
    except ValueError:
        return default


def _gb(v):
    f = float(v)
    return int(round(f * 1024)) if f < 1 else int(round(f))


def _mb_to_gb_display(mb):
    if mb >= 1024:
        g = mb / 1024.0
        return ('%g' % g)
    return None


def eligibility_of(name):
    """가입 대상 제한을 이름에서만 판별한다(사업자 표기 기준)."""
    n = name or ''
    if re.search(r'(복지|수급|차상위|기초생활)', n):
        return 'welfare'
    if re.search(r'(시니어|어르신|효도|실버)', n):
        return 'senior'
    if re.search(r'(청소년|주니어|틴에이저|teen|키즈|어린이)', n, re.I):
        return 'youth'
    if re.search(r'(외국인|유학생)', n):
        return 'foreign'
    if re.search(r'(KR Basic|캐나다)', n):
        return 'foreign'
    return 'all'


# ---------------------------------------------------------------- 프리티

FREET_NET = {'freeS': 'SKT', 'freeC': 'KT', 'freeT': 'LGU+'}
# 할인 조건(자동이체 등)이 가격에 걸린 요금제 — 이름/조건 문구로 제외
FREET_CONDITION_PAT = re.compile(r'(하나은행|NH올원뱅크|NH더드림)')


def parse_freet(list_items, detail_by_code):
    """프리티: 목록 API(monthlyFee·periodDiscMonth·foreverDiscAmt) + 상세 API."""
    out, skipped = [], []
    for p in list_items:
        code = p['svcCd']
        d = detail_by_code.get(code) or {}
        name = (p.get('svcName') or d.get('svcName') or '').strip()
        basic = _int(p.get('basicFee'))
        price = _int(p.get('monthlyFee'))
        period = _int(p.get('periodDiscMonth'), 0) or 0
        period_amt = _int(p.get('periodDiscAmt'), 0) or 0
        forever = _int(p.get('foreverDiscAmt'), 0) or 0
        cond = (d.get('discountConditionDesc') or '') + ' ' + (d.get('rateAdsvcBasDesc') or '')
        if basic is None or price is None:
            skipped.append((code, name, 'no price'))
            continue
        if FREET_CONDITION_PAT.search(name) or '자동이체 시 요금제 할인' in cond:
            skipped.append((code, name, 'conditional discount(자동이체/제휴)'))
            continue
        if '캐나다' in name or 'KR Basic' in name:
            skipped.append((code, name, '해외 본인인증 전용'))
            continue
        # 가격 검산: 표시가 = 기본료 - (기간할인) 또는 - (평생할인)
        expect = basic - period_amt if period > 0 else basic - forever
        if expect != price:
            skipped.append((code, name, 'price formula mismatch %s!=%s' % (expect, price)))
            continue
        after = basic - forever if forever > 0 else basic
        if period > 0 and forever > 0:
            kind = 'term'          # 기간할인 + 이후 평생할인 유지
        elif period > 0:
            kind = 'term'
        elif forever > 0:
            kind = 'life'
        else:
            kind = 'regular'
        qos = (p.get('qos') or d.get('qos') or '').strip() or None
        out.append(dict(
            id='freet-' + code,
            operator='freet',
            operatorName='프리티',
            network=FREET_NET.get(p.get('comType'), None),
            tech=(p.get('genCd') or '').strip() or None,
            name=name,
            price=price,
            afterPrice=after,
            listPrice=basic,
            promoMonths=period if kind == 'term' else None,
            kind=kind,
            dataText=(p.get('freeData') or '').strip(),
            dataMB=_freet_data_mb(p.get('freeData')),
            qosText=qos,
            qosMbps=_qos_mbps(qos),
            voiceText=(p.get('freeVoice') or '').strip(),
            voiceUnlimited=(p.get('freeVoice') or '').strip() == '기본제공',
            smsText=(p.get('freeSms') or '').strip(),
            smsUnlimited=(p.get('freeSms') or '').strip() == '기본제공',
            payType=(p.get('svcType') or '').strip() or None,
            url='https://www.freet.co.kr/plan/ratePlan/detail?svcCd=%s' % code,
            eligibility=eligibility_of(name),
        ))
    return out, skipped


def _freet_data_mb(text):
    """'월7GB+추가10GB' → 7168, '매일5GB' → 5120, '월300MB' → 300"""
    if not text:
        return 0
    t = text.replace(' ', '')
    nums = re.findall(r'([\d.]+)\s*(GB|MB)', t)
    if not nums:
        return 0
    total = 0.0
    for v, unit in nums:
        total += float(v) * (1024 if unit == 'GB' else 1)
    return int(round(total))


# ---------------------------------------------------------------- 모빙

MOBING_NET = {'LGT': 'LGU+', 'SKT': 'SKT', 'KT': 'KT'}
MOBING_TECH = {'3G': '3G', '4G': 'LTE', '5G': '5G'}


def parse_mobing(plan_list):
    out, skipped = [], []
    for p in plan_list:
        pid = p['planID']
        name = (p.get('planNM') or '').strip()
        basic = _int(p.get('amountMon'))
        total = _int(p.get('totalAmountMon'))
        if basic is None or total is None:
            skipped.append((pid, name, 'no price'))
            continue
        ps = (p.get('promoSaleList') or [None])[0]
        lt = pr = 0
        terms = []
        if ps:
            lt = _int(ps.get('ltSaleAmount'), 0) or 0
            pr = _int(ps.get('prSaleAmount'), 0) or 0
            terms = sorted({_int(s.get('termMonth'), 0) for s in (ps.get('saleList') or [])})
        if basic - lt - pr != total:
            skipped.append((pid, name, 'price formula mismatch'))
            continue
        period = None
        if pr > 0:
            cand = [t for t in terms if t and t < 1200]
            if not cand:
                skipped.append((pid, name, '기간할인 개월수 없음'))
                continue
            period = max(cand) if len(cand) == 1 else min(cand)
        if period:
            kind = 'term'
        elif lt > 0:
            kind = 'life'
        else:
            kind = 'regular'
        after = basic - lt
        # 데이터
        dataMB = 0
        dm = p.get('basicDataMon')
        if dm not in (None, '', '0'):
            unit = (p.get('basicDataMonUnit') or 'GB').upper()
            dataMB += int(round(float(dm) * (1024 if unit == 'GB' else 1)))
        daily = p.get('basicDataDay')
        daily_text = ''
        if daily not in (None, '', '0'):
            unit = (p.get('basicDataDayUnit') or 'GB').upper()
            dataMB += int(round(float(daily) * (1024 if unit == 'GB' else 1)))
            daily_text = '%s%s' % (daily, unit)
        qos = None
        if p.get('basicQos') not in (None, '', '0'):
            qos = '%s%s' % (p.get('basicQos'), (p.get('basicQosUnit') or 'Mbps'))
        voice = _int(p.get('basicVoice'), 0) or 0
        sms = _int(p.get('basicSms'), 0) or 0
        out.append(dict(
            id='mobing-' + pid,
            operator='mobing',
            operatorName='모빙',
            network=MOBING_NET.get(p.get('telco')),
            tech=MOBING_TECH.get((p.get('networkID') or '').strip()),
            name=name,
            price=total,
            afterPrice=after,
            listPrice=basic,
            promoMonths=period,
            kind=kind,
            dataText=_data_text(dataMB, daily_text),
            dataMB=dataMB,
            qosText=qos,
            qosMbps=_qos_mbps(qos),
            voiceText='무제한' if voice >= 99999 else ('%d분' % voice if voice else '없음'),
            voiceUnlimited=voice >= 99999,
            smsText='무제한' if sms >= 99999 else ('%d건' % sms if sms else '없음'),
            smsUnlimited=sms >= 99999,
            payType='선불' if (p.get('groupNM') or '').startswith('선불') else '후불',
            url='https://www.mobing.co.kr/product/plan/view?planID=%s&promoSeq=%s' % (pid, p.get('promoSeq') or ''),
            eligibility=eligibility_of(name),
        ))
    return out, skipped


def _data_text(mb, daily_text=''):
    if not mb:
        return '데이터 없음'
    if daily_text:
        return '%s/일 %s' % (_mb_to_gb_display(mb), daily_text)
    g = mb / 1024.0
    if mb % 1024 == 0:
        return '%dGB' % int(g)
    if mb < 1024:
        return '%dMB' % mb
    return '%gGB' % round(g, 1)


# ---------------------------------------------------------------- LG헬로모바일

HELLO_NET = {'LGU': 'LGU+', 'KT': 'KT', 'SKT': 'SKT'}
HELLO_QOS = {1: '400Kbps', 2: '1Mbps', 3: '3Mbps', 4: '5Mbps', 5: '10Mbps'}


def parse_hello(items):
    out, skipped = [], []
    for p in items:
        code = p.get('paymentcode')
        name = (p.get('salesName') or '').strip()
        price = _int(p.get('directPromotionDirectmallPrice'))
        basic = _int(p.get('defaultPrice'))
        if price is None or basic is None:
            skipped.append((code, name, 'no price'))
            continue
        info = (p.get('directPromotionInfotext') or '').strip()
        months = _int(p.get('directPromotionAfterMonthChk'), 0) or 0
        after_raw = _int(p.get('directPromotionAfterPrice'))
        if info == 'A':
            kind, period, after = 'life', None, price
        elif info == 'P' and months and after_raw:
            kind, period, after = 'term', months, after_raw
        elif price == basic:
            kind, period, after = 'regular', None, basic
        else:
            skipped.append((code, name, '할인기간 표기 없음(info=%s)' % info))
            continue
        # 데이터
        mb = 0
        mv = p.get('dedicatedMonthlyOfferValue')
        if mv not in (None, '', '0'):
            mg = (p.get('dedicatedMonthlyOfferGubun') or 'G').upper()
            mb += int(round(float(mv) * (1024 if mg.startswith('G') else 1)))
        daily = p.get('dedicatedDailyOfferValue')
        daily_text = ''
        if daily not in (None, '', '0'):
            dg = (p.get('dedicatedDailyOfferGubun') or 'G').upper()
            mb += int(round(float(daily) * (1024 if dg.startswith('G') else 1)))
            daily_text = '%s%s' % (daily, dg)
        rate = _int(p.get('dedicatedDataDepletionRate'), 0) or 0
        qos = HELLO_QOS.get(rate)
        calls = (p.get('dedicatedCallsGubun') or '').strip()
        sms = (p.get('dedicatedSmsGubun') or '').strip()
        voice_unlim = calls == 'L'
        sms_unlim = sms == 'L'
        out.append(dict(
            id='hello-' + str(code),
            operator='hello',
            operatorName='LG헬로모바일',
            network=HELLO_NET.get((p.get('telecom') or '').strip()),
            tech=(p.get('usimType') or '').strip() or None,
            name=name,
            price=price,
            afterPrice=after,
            listPrice=basic,
            promoMonths=period,
            kind=kind,
            dataText=_data_text(mb, daily_text),
            dataMB=mb,
            qosText=qos,
            qosMbps=_qos_mbps(qos),
            voiceText='무제한' if voice_unlim else ('%s분' % p.get('dedicatedCallsValue') if p.get('dedicatedCallsValue') else '없음'),
            voiceUnlimited=voice_unlim,
            smsText='무제한' if sms_unlim else ('%s건' % p.get('dedicatedSmsValue') if p.get('dedicatedSmsValue') else '없음'),
            smsUnlimited=sms_unlim,
            payType='후불',
            url='https://direct.lghellovision.net/rate/rateViewUsim.do?searchText=' + _quote(name),
            eligibility=eligibility_of(name),
        ))
    return out, skipped


def _quote(s):
    from urllib.parse import quote
    return quote(s, safe='')


# ---------------------------------------------------------------- SK세븐모바일

SK7_LIFE_PAT = re.compile(r'프로모션 할인 혜택은 해지 전까지 평생 적용')
SK7_TERM_PAT = re.compile(r'(\d+)\s*개월간\s*([\d,]+)\s*원,\s*\d+\s*개월차부터\s*([\d,]+)\s*원')


def parse_sk7_list(html, clean_text):
    """SK세븐모바일 목록 HTML → 카드 목록(코드·이름·데이터·음성·문자·QoS·기술)"""
    cards = re.findall(r'<li class="planTab-item">.*?</li>', html, flags=re.S)
    items = []
    for c in cards:
        code = re.search(r"fnSearchView\('([A-Z0-9]+)'", c)
        title = re.search(r'planTab-item-title">(.*?)</strong>', c)
        if not code or not title:
            continue
        head = c.split('planTab-item-data')[1] if 'planTab-item-data' in c else ''
        spans = re.findall(r'<span>([^<]*)</span>', head)
        data_txt = spans[0].strip() if len(spans) > 0 else ''
        voice_txt = spans[1].strip() if len(spans) > 1 else ''
        sms_txt = spans[2].strip() if len(spans) > 2 else ''
        badges = re.findall(r'badge-keyin[^>]*>\s*<span>([^<]+)</span>', c)
        qos = next((b.strip() for b in badges if 'bps' in b), None)
        plain = clean_text(c)
        tech = '5G' if re.search(r'\b5G\b', plain) else 'LTE'
        items.append(dict(
            code=code.group(1),
            name=clean_text(title.group(1)).strip(),
            dataText=data_txt,
            voiceText='무제한' if voice_txt == '기본제공' else (voice_txt or ''),
            smsText='무제한' if sms_txt == '기본제공' else (sms_txt or ''),
            qos=qos,
            tech=tech,
        ))
    return items


def parse_sk7(list_items, detail_pages, clean_text):
    """list_items: 목록 카드(코드·이름·데이터·음성·문자·QoS 배지·가격)
       detail_pages: {code: html} — 기본료/프로모션 할인 후 기본료/평생·기간 문구"""
    out, skipped = [], []
    for it in list_items:
        code = it['code']
        html = detail_pages.get(code) or ''
        basic = _int(it.get('basicPrice'))
        price = _int(it.get('promoPrice'))
        if basic is None and it.get('basicPrice'):
            basic = _int(it.get('basicPrice'))
        text = clean_text(html)
        if basic is None or price is None:
            m1 = re.search(r'<em>기본료</em>\s*<p><b>([\d,]+)</b>', html)
            m2 = re.search(r'(?:프로모션 할인 후 기본료|프로모션 할인 기본료)</em>\s*<p><b>([\d,]+)</b>', html)
            basic = basic if basic is not None else _int(m1.group(1) if m1 else None)
            price = price if price is not None else _int(m2.group(1) if m2 else None)
        if basic is None or price is None:
            skipped.append((code, it.get('name'), 'no price'))
            continue
        period = None
        after = basic
        if SK7_LIFE_PAT.search(text):
            kind = 'life'
            after = price
        else:
            m = SK7_TERM_PAT.search(text)
            if m and price == _int(m.group(2)) and basic > price:
                kind, period, after = 'term', int(m.group(1)), _int(m.group(3))
            elif basic == price:
                kind, after = 'regular', basic
            else:
                skipped.append((code, it.get('name'), '할인기간 문구 없음'))
                continue
        data_mb = _sk7_data_mb(it.get('dataText'))
        out.append(dict(
            id='sk7-' + code,
            operator='sk7',
            operatorName='SK세븐모바일',
            network='SKT',
            tech=it.get('tech'),
            name=it.get('name'),
            price=price,
            afterPrice=after,
            listPrice=basic,
            promoMonths=period,
            kind=kind,
            dataText=it.get('dataText') or '데이터 없음',
            dataMB=data_mb,
            qosText=it.get('qos'),
            qosMbps=_qos_mbps(it.get('qos')),
            voiceText=it.get('voiceText') or '없음',
            voiceUnlimited=(it.get('voiceText') == '무제한'),
            smsText=it.get('smsText') or '없음',
            smsUnlimited=(it.get('smsText') == '무제한'),
            payType='후불',
            url='https://www.sk7mobile.com/prod/data/callingPlanView.do?prodCd=%s&refCode=USIM&refer=callingPlanList' % code,
            eligibility=eligibility_of(it.get('name')),
        ))
    return out, skipped


def _sk7_data_mb(text):
    if not text or '기본제공' in text:
        return 0
    nums = re.findall(r'([\d.]+)\s*(GB|MB)', text)
    total = 0.0
    for v, unit in nums:
        total += float(v) * (1024 if unit == 'GB' else 1)
    return int(round(total))


# ---------------------------------------------------------------- 공통

def _qos_mbps(text):
    if not text:
        return None
    t = text.lower().replace(' ', '')
    m = re.match(r'([\d.]+)(mbps|kbps)$', t)
    if not m:
        return None
    v = float(m.group(1))
    return v / 1000.0 if m.group(2) == 'kbps' else v
