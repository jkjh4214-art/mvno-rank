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

# ================================================================ v2.1 확장 사업자
# 원칙은 앞과 같다. 사업자가 표시한 값만 쓰고, 할인 종료 시점을 확인할 수 없는 요금제는 넣지 않는다.

def _gb_text(mb):
    if mb >= 1024:
        g = mb / 1024.0
        return ('%g' % g) + 'GB'
    return '%dMB' % int(mb)


def _tech_of(name):
    """이름의 '5G' 는 앞에 숫자가 붙은 '15GB'와 구분한다."""
    if re.search(r'(^|[^0-9A-Za-z.])5G(?!B)', name or ''):
        return '5G'
    return 'LTE'


def _mk_data(base_mb, daily_mb=0, qos_mbps=None):
    """표준 데이터 표기 + dataMB(일 제공량 포함) + qos 값."""
    parts = []
    if base_mb:
        parts.append(_gb_text(base_mb))
    if daily_mb:
        parts.append('매일 ' + _gb_text(daily_mb))
    text = '+'.join(parts) if parts else '데이터 없음'
    qtext = None
    if qos_mbps:
        qtext = ('%gMbps' % qos_mbps)
        text += '+' + qtext
    return text, int(base_mb + daily_mb), qtext, qos_mbps


def _split_data_text(text):
    """'11GB+일2GB+3Mbps' · '100GB+최대5Mbps' → (base_mb, daily_mb, qos_mbps)"""
    t = (text or '').replace(',', '')
    t = re.sub(r'<[^>]+>', ' ', t)
    t = re.sub(r'\(\s*최대[^)]*\)', ' ', t)  # '(최대 170GB)' 같은 상한 표기는 기본 제공량이 아니다
    daily = 0
    m = re.search(r'(?:매일|일)\s*([\d.]+)\s*(GB|G|MB)', t, re.I)
    m_after = re.search(r'([\d.]+)\s*(GB|G|MB)\s*/\s*일', t, re.I)
    if m:
        daily = int(round(float(m.group(1)) * (1024 if m.group(2).upper() != 'MB' else 1)))
    elif m_after:
        daily = int(round(float(m_after.group(1)) * (1024 if m_after.group(2).upper() != 'MB' else 1)))
    base = 0
    for m2 in re.finditer(r'([\d.]+)\s*(GB|G|MB)(?!ps)', t, re.I):
        if m and m.start() <= m2.start() < m.end():
            continue  # 일 제공량으로 이미 센 숫자
        if m_after and m_after.start() <= m2.start() < m_after.end():
            continue
        base = int(round(float(m2.group(1)) * (1024 if m2.group(2).upper() != 'MB' else 1)))
        break
    qos = None
    m3 = re.search(r'([\d.]+)\s*(mbps|kbps)', t, re.I)
    if m3:
        qos = float(m3.group(1))
        if m3.group(2).lower() == 'kbps':
            qos = qos / 1000.0
    return base, daily, qos


def _voice_sms(text, unlimited_word='기본제공'):
    t = (text or '').strip()
    if not t:
        return '없음', False
    if unlimited_word in t or t in ('무제한', '기본'):
        return '무제한', True
    m = re.search(r'([\d,]+)\s*(분|건|개)', t)
    if m:
        if _int(m.group(1), 0) == 0:
            return '없음', False
        return '%s%s' % (m.group(1), m.group(2)), False
    if t.startswith('0'):
        return '없음', False
    return t, False


# ---------------------------------------------------------------- 비즈인모바일

BIZIN_NET = {'KT망': 'KT', 'SKT망': 'SKT', 'LGU+망': 'LGU+', 'LGU망': 'LGU+', 'LG U+망': 'LGU+'}
BIZIN_SPECIAL = re.compile(r'(특판|경찰|라이더)')
BIZIN_CHANNEL = re.compile(r'(모요only|\[폰비\]|노란마켓|마이알뜰폰|세모통)')
BIZIN_TIER_FREE = re.compile(r'^(\d+)\s*개월(?:\s*간)?\s*무료$')
BIZIN_TIER_RANGE = re.compile(r'^(\d+)\s*개월\s*[~\-]\s*(\d+)\s*개월\s*([\d,]+)\s*원$')
BIZIN_TIER_FROM = re.compile(r'^(\d+)\s*개월\s*(?:부터|이후)\s*([\d,]+)\s*원$')


def _bizinm_tiers(r):
    """EVNTTAGNM1~3 의 단계별 요금 표기('2개월 무료', '3개월~6개월 9,900원',
    '7개월 부터 32,945원')를 구간 목록으로 읽는다. 1개월부터 빠짐없이 이어지고
    마지막이 'N개월부터 X원'인 열린 구간인 2단계 이상일 때만 반환한다."""
    segs = []
    for i in (1, 2, 3):
        if (r.get('EVNTTAGYN%d' % i) or '').strip() != '1':
            continue
        t = (r.get('EVNTTAGNM%d' % i) or '').strip()
        if not t:
            continue
        m = BIZIN_TIER_FREE.match(t)
        if m:
            segs.append(('free', 1, int(m.group(1)), 0))
            continue
        m = BIZIN_TIER_RANGE.match(t)
        if m and int(m.group(1)) <= int(m.group(2)):
            segs.append(('range', int(m.group(1)), int(m.group(2)), _int(m.group(3))))
            continue
        m = BIZIN_TIER_FROM.match(t)
        if m:
            segs.append(('from', int(m.group(1)), None, _int(m.group(2))))
    if len(segs) < 2 or segs[-1][0] != 'from':
        return None
    tiers, expect = [], 1
    for kind, a, b, p in segs:
        if a != expect or p is None:
            return None
        if kind == 'from':
            tiers.append({'months': None, 'price': p})
        else:
            tiers.append({'months': b - a + 1, 'price': p})
            expect = b + 1
    return tiers


def parse_bizinm(rows):
    out, skipped = [], []
    for r in rows:
        code = (r.get('GDCD') or '').strip()
        name = (r.get('GDNM') or '').strip()
        basic = _int(r.get('TT_AMT'))
        raw_price = _int(r.get('AMT_MONTHLY'))
        period = (r.get('PERIOD') or '').strip()
        tiers = _bizinm_tiers(r)
        if not code or basic is None or raw_price is None:
            skipped.append((code or '-', name, 'no price'))
            continue
        if BIZIN_SPECIAL.search(name):
            skipped.append((code, name, '가입 대상 제한(특판)'))
            continue
        if BIZIN_CHANNEL.search(name):
            skipped.append((code, name, '채널 전용(직영몰 가입 불가)'))
            continue
        if tiers:
            price = tiers[0]['price']
            after = tiers[-1]['price']
            if after > price:
                kind = 'term'
                months = sum(t['months'] for t in tiers[:-1])
            elif after == basic:
                kind, months, tiers = 'regular', None, None
            else:
                kind, months, tiers = 'life', None, None
        elif period == '평생':
            price = raw_price
            kind, months, after = 'life', None, price
        else:
            price = raw_price
            m = re.match(r'(\d+)\s*개월\s*차부터', period)
            if m:
                after = _int(r.get('AMT_DISCOUNT'))
                if after is None:
                    skipped.append((code, name, '할인 종료 후 요금 없음'))
                    continue
                months = int(m.group(1)) - 1
                if months < 1:
                    skipped.append((code, name, '할인기간 표기 확인 불가(%s)' % period))
                    continue
                kind = 'term'
            elif price == basic:
                kind, months, after = 'regular', None, basic
            else:
                skipped.append((code, name, '할인기간 표기 확인 불가(%s)' % (period or '없음')))
                continue
        if price > basic or after < price:
            skipped.append((code, name, '가격 관계 이상'))
            continue
        base, daily, qos = _split_data_text(r.get('SEEDATA'))
        qos_from_field = _int(r.get('QOSAMT'))
        if qos is None and r.get('QOSFG') == '1' and qos_from_field:
            qos = qos_from_field / 1000.0
        data_text, data_mb, qos_text, qos_mbps = _mk_data(base, daily, qos)
        voice_text, voice_unlim = _voice_sms(r.get('SEEVOICE'))
        sms_text, sms_unlim = _voice_sms(r.get('SEELETTER'))
        net = BIZIN_NET.get((r.get('EVNTTAGNM1') or '').strip(), 'KT')
        rec = dict(
            id='bizinm-' + code,
            operator='bizinm',
            operatorName='비즈인모바일',
            network=net,
            tech=_tech_of(name),
            name=name,
            price=price,
            afterPrice=after,
            listPrice=basic,
            promoMonths=months,
            kind=kind,
            dataText=data_text,
            dataMB=data_mb,
            qosText=qos_text,
            qosMbps=qos_mbps,
            voiceText=voice_text,
            voiceUnlimited=voice_unlim,
            smsText=sms_text,
            smsUnlimited=sms_unlim,
            payType='후불',
            url='https://bizinm.co.kr/view/plan/phone_plan.aspx',
            eligibility=eligibility_of(name),
        )
        if tiers:
            rec['tiers'] = tiers
        out.append(rec)
    return out, skipped


# ---------------------------------------------------------------- 쉐이크모바일

SHAKE_END_PAT = re.compile(r'(\d+)\s*개월차부터\s*([\d,]+)\s*원')


def parse_shake(rows, end_prices):
    """rows: getTG01ByLtediv 응답 / end_prices: {gdcd: 상세에서 확인한 할인 종료 후 요금}"""
    out, skipped = [], []
    for p in rows:
        gdcd = (p.get('gdcd') or '').strip()
        if not re.match(r'^PL[0-9A-Z_]+$', gdcd):
            skipped.append((gdcd or (p.get('ngdcd') or '-'), (p.get('gdnm') or '').strip(), '상품코드 없음(중복 행)'))
            continue
        code = gdcd
        name = (p.get('gdnm') or '').strip()
        amt = _int(p.get('amt'))
        price = _int(p.get('tt_AMT'))
        promo = _int(p.get('promo_MM'), 0) or 0
        life = _int(p.get('life_TIME_DISCOUNT'), 0) or 0
        if not code or amt is None or price is None:
            skipped.append((code or '-', name, 'no price'))
            continue
        if p.get('ltediv') == 'DATA_SHARING':
            skipped.append((code, name, '데이터쉐어링 부가 회선'))
            continue
        if promo > 0:
            after = end_prices.get(code)
            if after is None:
                skipped.append((code, name, '할인 종료 후 요금 확인 실패(상세)'))
                continue
            kind, months = 'term', promo
        elif life > 0:
            kind, months, after = 'life', None, price
        elif price == amt:
            kind, months, after = 'regular', None, amt
        else:
            skipped.append((code, name, '할인 근거 없음'))
            continue
        if price > amt or after < price:
            skipped.append((code, name, '가격 관계 이상'))
            continue
        base, daily, qos = _split_data_text(p.get('seedata'))
        data_text, data_mb, qos_text, qos_mbps = _mk_data(base, daily, qos)
        voice_text, voice_unlim = _voice_sms(p.get('voiceamountv'))
        sms_text, sms_unlim = _voice_sms(p.get('letteramountv'))
        out.append(dict(
            id='shake-' + code,
            operator='shake',
            operatorName='쉐이크모바일',
            network='KT',
            tech=(p.get('netdiv') or '').strip() or None,
            name=name,
            price=price,
            afterPrice=after,
            listPrice=amt,
            promoMonths=months,
            kind=kind,
            dataText=data_text,
            dataMB=data_mb,
            qosText=qos_text,
            qosMbps=qos_mbps,
            voiceText=voice_text,
            voiceUnlimited=voice_unlim,
            smsText=sms_text,
            smsUnlimited=sms_unlim,
            payType='후불',
            url='https://shakemobile.co.kr/M2Mobile/feeDetail/%s' % code,
            eligibility=eligibility_of(name),
        ))
    return out, skipped

# ---------------------------------------------------------------- 아이즈모바일

EYES_NET = {'skt': 'SKT', 'kt': 'KT', 'lgu': 'LGU+', 'lg': 'LGU+'}
EYES_CARD = re.compile(r'<a href="/payplan/plan_info/(\d+)/C01" class="plan_card full">(.*?)</a>', re.S)


def _eyes_text(html_block):
    t = re.sub(r'<script.*?</script>', ' ', html_block or '', flags=re.S)
    t = re.sub(r'<[^>]+>', ' ', t)
    import html as _html
    return re.sub(r'\s+', ' ', _html.unescape(t)).strip()


def _eyes_parts(block, name=''):
    tit_m = re.search(r'<p class="h2 plan_tit">(.*?)</p>', block, re.S)
    base_mb = daily_mb = 0
    qos = None
    if tit_m:
        for sp in re.findall(r'<span[^>]*>(.*?)</span>', tit_m.group(1), re.S):
            txt = _eyes_text(sp)
            if not txt:
                continue
            if re.search(r'bps', txt, re.I):
                q = _split_data_text(txt)[2]
                if q:
                    qos = q
                continue
            b, d, _q = _split_data_text(txt)
            base_mb += b
            daily_mb += d
    if not daily_mb and name:
        daily_mb = _split_data_text(name)[1]  # 카드 제목에만 있는 '일 2GB' 보완
    return base_mb, daily_mb, qos


def _eyes_voice(block, img):
    m = re.search(img + r'"[^>]*/>\s*([^<]*)', block)
    if not m:
        return '없음', False
    return _voice_sms(_eyes_text(m.group(1)))


def parse_eyes(pages):
    """pages: 목록 HTML 목록(페이지별). 카드의 표시값만 쓴다."""
    import html as _html
    import json as _json
    out, skipped = [], []
    seen = set()
    for page in pages:
        for seq, block in EYES_CARD.findall(page):
            if seq in seen:
                continue
            seen.add(seq)
            name_m = re.search(r'<p class="body_medium sb">([^<]*)</p>', block)
            name = _html.unescape(name_m.group(1)).strip() if name_m else ''
            net_m = re.search(r'<span class="badge (skt|kt|lgu|lg)">([^<]*)</span>', block)
            per_m = re.search(r'<span class="badge period">([^<]*)</span>', block)
            org_m = re.search(r'org_p">([\d,]+)원<', block)
            cur_m = re.search(r'current_p b">월\s*([\d,]+)원<', block)
            disc_m = re.search(r"data-discount='([^']*)'", block)
            if not (name and cur_m):
                skipped.append(('eyes-' + seq, name, '카드 값 부족'))
                continue
            if not per_m or not org_m:
                # 할인 표기가 없는 카드 = 정가 판매
                if per_m:
                    skipped.append(('eyes-' + seq, name, '정가 없이 할인 표기만 있음'))
                    continue
                p0 = _int(cur_m.group(1))
                base_mb0, daily_mb0, qos0 = _eyes_parts(block, name)
                data_text0, data_mb0, qos_text0, qos_mbps0 = _mk_data(base_mb0, daily_mb0, qos0)
                v0, vu0 = _eyes_voice(block, r'phone3\.png')
                s0, su0 = _eyes_voice(block, r'message\.png')
                net0 = re.search(r'<span class="badge (skt|kt|lgu|lg)">([^<]*)</span>', block)
                out.append(dict(
                    id='eyes-' + seq, operator='eyes', operatorName='아이즈모바일',
                    network=EYES_NET.get(net0.group(1)) if net0 else None,
                    tech=_tech_of(name), name=name, price=p0, afterPrice=p0, listPrice=p0,
                    promoMonths=None, kind='regular', dataText=data_text0, dataMB=data_mb0,
                    qosText=qos_text0, qosMbps=qos_mbps0, voiceText=v0, voiceUnlimited=vu0,
                    smsText=s0, smsUnlimited=su0, payType='후불',
                    url='https://www.eyes.co.kr/payplan/plan_info/%s/C01' % seq,
                    eligibility=eligibility_of(name)))
                continue
            period_label = per_m.group(1).strip()
            try:
                discount = _json.loads(_html.unescape(disc_m.group(1))) if disc_m else None
            except Exception:
                discount = None
            price = _int(cur_m.group(1))
            basic = _int(org_m.group(1)) if org_m else None
            if price is None or basic is None or not discount:
                skipped.append(('eyes-' + seq, name, '정가·할인정보 없음'))
                continue
            if period_label == '평생할인':
                kind, months, after = 'life', None, price
            else:
                m = re.match(r'(?:첫\s*)?(\d+)\s*개월', period_label)
                if not m:
                    skipped.append(('eyes-' + seq, name, '할인기간 표기 확인 불가(%s)' % period_label))
                    continue
                kind, months = 'term', int(m.group(1))
                after = None
                for d in discount:
                    if '평생' in (d.get('label') or ''):
                        after = _int(d.get('price'))
                if after is None:
                    skipped.append(('eyes-' + seq, name, '할인 종료 후 요금 없음'))
                    continue
            if price > basic or after < price:
                skipped.append(('eyes-' + seq, name, '가격 관계 이상'))
                continue
            # 데이터 / QoS
            base_mb, daily_mb, qos = _eyes_parts(block, name)
            data_text, data_mb, qos_text, qos_mbps = _mk_data(base_mb, daily_mb, qos)
            # 통화 / 문자
            voice_text, voice_unlim = '없음', False
            vm = re.search(r'phone3\.png"[^>]*/>\s*([^<]*)', block)
            if vm:
                v = _eyes_text(vm.group(1))
                voice_text, voice_unlim = _voice_sms(v)
            sms_text, sms_unlim = '없음', False
            sm_m = re.search(r'message\.png"[^>]*/>\s*([^<]*)', block)
            if sm_m:
                s2 = _eyes_text(sm_m.group(1))
                sms_text, sms_unlim = _voice_sms(s2)
            out.append(dict(
                id='eyes-' + seq,
                operator='eyes',
                operatorName='아이즈모바일',
                network=EYES_NET.get(net_m.group(1)) if net_m else None,
                tech=_tech_of(name),
                name=name,
                price=price,
                afterPrice=after,
                listPrice=basic,
                promoMonths=months,
                kind=kind,
                dataText=data_text,
                dataMB=data_mb,
                qosText=qos_text,
                qosMbps=qos_mbps,
                voiceText=voice_text,
                voiceUnlimited=voice_unlim,
                smsText=sms_text,
                smsUnlimited=sms_unlim,
                payType='후불',
                url='https://www.eyes.co.kr/payplan/plan_info/%s/C01' % seq,
                eligibility=eligibility_of(name),
            ))
    return out, skipped


# ---------------------------------------------------------------- A모바일

AMO_GROUP = {}


def parse_amobile(groups):
    """groups: [(그룹명, [행 HTML...]), ...] — 표의 열: 이름|음성|문자|데이터|기본료|평생할인|추가할인|월납부|할인개월|종료후"""
    out, skipped = [], []
    for gname, rows in groups:
        for idx, row in enumerate(rows):
            tds = re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)
            if len(tds) < 10:
                continue
            cell = [_eyes_text(x) for x in tds]
            name = cell[0]
            link = re.search(r"href='(/plan/(\d+))'", row)
            code = link.group(2) if link else ''
            basic = _int(re.match(r'([\d,]+)', cell[4]).group(1)) if re.match(r'([\d,]+)', cell[4]) else None
            price = _int(re.match(r'([\d,]+)', cell[7]).group(1)) if re.match(r'([\d,]+)', cell[7]) else None
            after = _int(re.match(r'([\d,]+)', cell[9]).group(1)) if re.match(r'([\d,]+)', cell[9]) else None
            months_m = re.match(r'(\d+)', cell[8])
            if not code or basic is None or price is None:
                skipped.append(('amo-' + (code or name), name, '가격 없음'))
                continue
            if gname.startswith('태블릿'):
                skipped.append(('amo-' + code, name, '데이터 전용(태블릿) 요금제'))
                continue
            if months_m:
                kind, months = 'term', int(months_m.group(1))
                if after is None:
                    skipped.append(('amo-' + code, name, '할인 종료 후 요금 없음'))
                    continue
            else:
                kind, months = ('life', None) if (basic > price) else ('regular', None)
                after = price
            if price > basic or after < price:
                skipped.append(('amo-' + code, name, '가격 관계 이상'))
                continue
            data_txt = cell[3]
            base, daily, qos = _split_data_text(data_txt)
            data_text, data_mb, qos_text, qos_mbps = _mk_data(base, daily, qos)
            voice_text, voice_unlim = _voice_sms(cell[1])
            sms_text, sms_unlim = _voice_sms(cell[2])
            elig = eligibility_of(name)
            if gname.startswith('시니어'):
                elig = 'senior'
            elif gname.startswith('태블릿'):
                elig = 'all'
            out.append(dict(
                id='amo-' + code,
                operator='amo',
                operatorName='A모바일',
                network='LGU+',
                tech='5G' if gname.startswith('5G') else _tech_of(name),
                name=name,
                price=price,
                afterPrice=after,
                listPrice=basic,
                promoMonths=months,
                kind=kind,
                dataText=data_text,
                dataMB=data_mb,
                qosText=qos_text,
                qosMbps=qos_mbps,
                voiceText=voice_text,
                voiceUnlimited=voice_unlim,
                smsText=sms_text,
                smsUnlimited=sms_unlim,
                payType='후불',
                url='https://amobile.co.kr/plan/%s' % code,
                eligibility=elig,
            ))
    return out, skipped


# ---------------------------------------------------------------- KT스카이라이프 모바일

SKY_GOODS = re.compile(r'/product/mobile/goods/(pl[0-9a-z]+)')


def parse_skylife(pages):
    """pages: {code: 상세 HTML} — 정가/할인가/데이터/통화/문자/약정 안내"""
    out, skipped = [], []
    for code, html_text in pages.items():
        x = _eyes_text(html_text)
        m = re.search(r'월\s*([\d,]+)\s*원\s*(?:자세히)?\s*월\s*([\d,]+)\s*원', x)
        title = re.search(r'<title>(.*?)\s*\|', html_text, re.S)
        name = _eyes_text(title.group(1)) if title else ''
        if not m or not name:
            skipped.append(('sky-' + code, name, '가격 블록 확인 실패'))
            continue
        basic, price = _int(m.group(1)), _int(m.group(2))
        if price > basic:
            skipped.append(('sky-' + code, name, '가격 관계 이상'))
            continue
        if '약정 없는 평생 요금' not in x:
            skipped.append(('sky-' + code, name, '할인 종료 시점 표기 없음'))
            continue
        kind, months, after = 'life', None, price
        dm = re.search(r'데이터\s*([\d.]+)\s*(GB|MB)', x)
        base = int(round(float(dm.group(1)) * (1024 if dm.group(2) == 'GB' else 1))) if dm else 0
        qm = re.search(r'최대\s*([\d.]+)\s*Mbps', x)
        qos = float(qm.group(1)) if qm else None
        data_text, data_mb, qos_text, qos_mbps = _mk_data(base, 0, qos)
        vm = re.search(r'통화\s*집/이동전화\s*([^ ]+\s*[^ ]*)', x)
        voice_text, voice_unlim = _voice_sms(vm.group(1) if vm else '')
        sm = re.search(r'메시지\s*([^ ]+\s*[^ ]*)', x)
        sms_text, sms_unlim = _voice_sms(sm.group(1) if sm else '')
        elig = 'all'
        if '만 65세 이상' in x:
            elig = 'senior'
        elif '만 19세 미만' in x:
            elig = 'youth'
        elif '복지' in name:
            elig = 'welfare'
        out.append(dict(
            id='sky-' + code,
            operator='sky',
            operatorName='KT스카이라이프',
            network='KT',
            tech=_tech_of(name),
            name=name,
            price=price,
            afterPrice=after,
            listPrice=basic,
            promoMonths=months,
            kind=kind,
            dataText=data_text,
            dataMB=data_mb,
            qosText=qos_text,
            qosMbps=qos_mbps,
            voiceText=voice_text,
            voiceUnlimited=voice_unlim,
            smsText=sms_text,
            smsUnlimited=sms_unlim,
            payType='후불',
            url='https://www.skylife.co.kr/product/mobile/goods/%s' % code,
            eligibility=elig,
        ))
    return out, skipped


# ---------------------------------------------------------------- 찬스모바일

def parse_chance(rows):
    """rows: AjaxPhone_plan type=02 응답
    DISCOUNT=0 → 정가 / DISCOUNT=월요금 / LIMPERIOD 있으면 기간할인(ORGCHARGE=종료 후)"""
    out, skipped = [], []
    for r in rows:
        code = (r.get('GDCD') or '').strip()
        name = (r.get('GDNM') or '').strip()
        tt = _int(r.get('TT_AMT'))
        disc = _int(r.get('DISCOUNT'), 0) or 0
        org = _int(r.get('ORGCHARGE'), 0) or 0
        lim = (r.get('LIMPERIOD') or '').strip()
        if not code or tt is None:
            skipped.append((code or '-', name, 'no price'))
            continue
        price = disc if disc else tt
        m = re.match(r'(\d+)', lim)
        if m and org:
            kind, months, after = 'term', int(m.group(1)), org
        elif disc:
            kind, months, after = 'life', None, price
        else:
            kind, months, after = 'regular', None, tt
        if price > tt or after < price:
            skipped.append((code, name, '가격 관계 이상'))
            continue
        data_raw = ' '.join([(r.get('DATAAMOUNT') or ''), (r.get('ADD_DATA') or ''), (r.get('QOSAMT') or '')])
        base, daily, qos = _split_data_text(data_raw)
        data_text, data_mb, qos_text, qos_mbps = _mk_data(base, daily, qos)
        voice_text, voice_unlim = _voice_sms(r.get('VOICEAMOUNT'))
        sms_text, sms_unlim = _voice_sms(r.get('LETTERAMOUNT'))
        if (r.get('BLOCKYN') or '') == 'Y':
            qos, qos_mbps, qos_text = None, None, None
            data_text, data_mb, _, _ = _mk_data(base, daily, None)
        out.append(dict(
            id='chance-' + code,
            operator='chance',
            operatorName='찬스모바일',
            network=(r.get('MNO_CD') or '').strip() or None,
            tech=(r.get('NETDIV') or '').strip() or None,
            name=name,
            price=price,
            afterPrice=after,
            listPrice=tt,
            promoMonths=months,
            kind=kind,
            dataText=data_text,
            dataMB=data_mb,
            qosText=qos_text,
            qosMbps=qos_mbps,
            voiceText=voice_text,
            voiceUnlimited=voice_unlim,
            smsText=sms_text,
            smsUnlimited=sms_unlim,
            payType='후불',
            url='https://chancemobile.co.kr/view/plan/phone_plan_detail.aspx?gdcd=%s&poscd=%s' % (code, r.get('AGCD') or ''),
            eligibility=eligibility_of(name),
        ))
    return out, skipped
