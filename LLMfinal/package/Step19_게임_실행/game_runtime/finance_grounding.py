"""Point-in-time finance reference consistency and narrow, review-only literal diagnostics.
No LLM text is rewritten; no claims of semantic validation or forced investment decision.
"""
import re,unicodedata
from decimal import Decimal as D, InvalidOperation
from game_trends import AMOUNTS,RATIOS,MULTIPLES
from game_finance import require_financial_date
from finance_core import sha as canonical_sha
from game_judgment import NUMBER

# Currency mentions are recognized only in explicitly named million-dollar units.
# More complex expressions, other scales and historical comparisons are not scored.
KEYS={'fcf':r'(?:단순\s*)?(?:FCF|잉여현금흐름)', 'interest_coverage':r'이자보상배율',
      'interest_debt':r'이자부\s*차입금', 'net_debt':r'순차입금',
      'operating_margin':r'영업이익률','gross_margin':r'매출총이익률','current_ratio':r'유동비율',
      'fcf_debt':r'(?:단순\s*)?FCF\s*/\s*이자부\s*차입금'}
MONEY={'fcf','interest_debt','net_debt'}
UNITS=r'백만\s*(?:가상\s*)?달러|%|배'
ENGINE_LINK={'K01':'equity','K03':'gross_margin','K04':'operating_margin','K07':'current_ratio','K08':'inventory_turnover','K10':'fcf','K34':'interest_coverage'}

def finite_decimal(value):
    if isinstance(value,bool):raise ValueError('Boolean financial value')
    try:
        result=D(str(value))
    except (InvalidOperation,TypeError,ValueError) as exc:
        raise ValueError('Invalid financial value') from exc
    if not result.is_finite():raise ValueError('Nonfinite financial value')
    return result


def reference(case):
    """Cross-check the existing calculations and trends; never calculate a price verdict."""
    c=case['financial_calculations'];t=case['financial_trends'];s=case['financial_statements'];v=case['valuation_analysis'];m=case['market_analysis']
    require_financial_date(m['as_of'])
    if any((x['symbol'],x['as_of'])!=(m['symbol'],m['as_of']) for x in (c,t,s,v)):
        raise ValueError('Financial reference scope/date mismatch')
    if c['status'] not in ('ok','not_applicable','not_disclosed') or len({c['status'],t['status'],s['status']})!=1:
        raise ValueError('Financial disclosure status mismatch')
    out={'schema':'finance_grounding_v1','symbol':m['symbol'],'as_of':m['as_of'],'status':c['status'],'year':None,'metrics':{},'actual_intrinsic_value':v['actual_intrinsic_value'],'actual_margin_pct':v['actual_margin_pct'],'semantic_correctness_verified':False}
    if v['actual_intrinsic_value'] is not None or v['actual_margin_pct'] is not None or v['actual_price_assessment'] is not None:
        raise ValueError('Unexpected actual valuation in synthetic game')
    if c['status']!='ok':
        if c['calculations'] or t['annual'] or t['year_over_year'] or s['periods'] or any(g['rows'] for g in s['groups'].values()):raise ValueError('Financial undisclosed data mismatch')
        return out
    if not t['annual'] or not s['periods']:raise ValueError('Financial period missing')
    periods=[(x['year'],x['published']) for x in s['periods']]
    years=[y for y,_ in periods]
    if years!=sorted(set(years)) or any(require_financial_date(day)>m['as_of'] for _,day in periods) or periods!=[(x['year'],x['published']) for x in t['annual']]:
        raise ValueError('Financial period mismatch')
    a=t['annual'][-1];p=s['periods'][-1]
    if not(c['year']==a['year']==p['year'] and c['published']==a['published']==p['published']):
        raise ValueError('Financial latest disclosure mismatch')
    vals={};series={}
    for group in s['groups'].values():
        if group['unit']!='million fictional USD':continue
        for row in group['rows']:
            values=[finite_decimal(x) for x in row['values']]
            if len(values)!=len(periods) or (row['key'] in series and series[row['key']]!=values):raise ValueError('Financial statement row mismatch')
            series[row['key']]=values;vals[row['key']]=values[-1]
    required=set(ENGINE_LINK)-{'K08'}
    contiguous=len(years)>1 and years[-2]==years[-1]-1
    if contiguous:required.add('K08')
    ids=[calc['formula_id'] for calc in c['calculations']]
    if set(ids)!=required or len(ids)!=len(required) or set(a['guarded_engine_raw'])!=required:raise ValueError('Financial formula inventory mismatch')
    if min(vals['revenue'],vals['current_liabilities'],vals['interest'])<=0:raise ValueError('Financial statement denominator invalid')
    independent={'K01':(vals['assets']-vals['liabilities'])*1000000,
                 'K03':(vals['revenue']-vals['cost'])/vals['revenue'],
                 'K04':vals['operating']/vals['revenue'],
                 'K07':vals['current_assets']/vals['current_liabilities'],
                 'K10':(vals['cfo']+vals['capex'])*1000000,
                 'K34':vals['operating']/vals['interest']}
    if contiguous:
        inventory=series['inventory'][-2]+vals['inventory']
        if inventory<=0:raise ValueError('Financial inventory denominator invalid')
        independent['K08']=2*vals['cost']/inventory
    if independent['K01']!=vals['equity']*1000000 or independent['K10']!=vals['fcf']*1000000:raise ValueError('Financial statement identity mismatch')
    metrics={}
    for calc in c['calculations']:
        k=calc['formula_id'];key=ENGINE_LINK[k];result=calc['result'];req=calc['request'];ctx=req['context']
        if (result['status']!='ok' or result['formula_id']!=k or req['formula_id']!=k
                or req['request_id']!=result['request_id'] or result['request_sha256']!=canonical_sha(req)
                or (ctx['entity'],ctx['start'],ctx['end'])!=(m['symbol'],f"{c['year']}-01-01",f"{c['year']}-12-31")
                or len(result['results'])!=1):raise ValueError('Financial calculator contract mismatch: '+k)
        raw=finite_decimal(result['results'][0]['value'])
        if raw!=finite_decimal(a['guarded_engine_raw'][k]):raise ValueError('Calculator raw/trend mismatch: '+k)
        if abs(raw-independent[k])>D('1e-23'):raise ValueError('Calculator/statement mismatch: '+k)
        expected=raw/1000000 if k in ('K01','K10') else raw if key in MULTIPLES else raw*100
        observed=finite_decimal((a['amounts'] if k in ('K01','K10') else a['ratios'])[key])
        if abs(expected-observed)>D('.005'):raise ValueError('Calculator/trend mismatch: '+k)
        if key in KEYS:metrics[key]={'label':calc['label'],'value':str(observed),'unit':'백만 가상 달러' if key in MONEY else '배' if key in MULTIPLES else '%','source':k}
    debt=vals['short_debt']+vals['long_debt'];net=debt-vals['cash']
    for key,amount in [('interest_debt',debt),('net_debt',net)]:
        if finite_decimal(a['amounts'][key])!=amount:raise ValueError('Debt statement mismatch: '+key)
        metrics[key]={'label':AMOUNTS[key],'value':str(amount.quantize(D('.01'))),'unit':'백만 가상 달러','source':'statement/trend cross-check'}
    # Distinct diagnostic reference, not a new general-purpose engine formula or buy rule.
    if debt>0:metrics['fcf_debt']={'label':'FCF/이자부 차입금','value':str((finite_decimal(a['amounts']['fcf'])/debt*100).quantize(D('.01'))),'unit':'%','source':'derived from K10 and disclosed interest-bearing debt'}
    out.update(year=c['year'],metrics=metrics)
    return out

def prompt_instruction(ref):
    if ref['status']!='ok':return '기업 재무자료 미적용: 개별 기업 계산값이나 적정가를 만들지 마세요.'
    return '계산값은 해당 공개 연도·단위 그대로 사용하세요. FCF=CFO+음수 CAPEX, 이자보상배율=영업이익/이자비용(차입금 아님). 현금 증가만으로 매수·지급능력을 확정하지 마세요.'

def prompt_extra(ref):
    v=ref['metrics'].get('fcf_debt')
    if v is None:return None
    return f"{ref['year']}년 FCF/이자부 차입금 {v['value']}% (이자보상배율과 별개이며 매수 기준 아님)."

def diagnose(raw,ref):
    """Flag review candidates, not proven errors. Unrecognized claims remain unverified."""
    text=unicodedata.normalize('NFKC',raw or '').replace('−','-');mentions=[]
    # More specific metric first, and don't match FCF inside FCF/debt.
    labels='|'.join(f'(?P<{k}>{KEYS[k]})' for k in ('fcf_debt',*tuple(k for k in KEYS if k!='fcf_debt')))
    pattern=rf'(?<![\w/])(?:{labels})\s*(?:은|는|이|가|[:=])?\s*(?P<value>{NUMBER})\s*(?P<unit>{UNITS})(?![\w%])'
    # Korean suffixes may follow units, so only disallow numeric/unit suffix; allow Korean particles.
    pattern=pattern.replace(r'(?![\w%])',r'(?![0-9%])')
    for match in re.finditer(pattern,text,re.I):
        key=next(k for k in KEYS if match.group(k) is not None);value=D(match.group('value').replace(',',''));unit=re.sub(r'\s+','',match.group('unit'));expected=ref['metrics'].get(key)
        # If an explicit year in the same sentence precedes the mention and isn't latest, don't compare.
        prefix=text[max(text.rfind('\n',0,match.start()),text.rfind('。',0,match.start()),text.rfind('다.',0,match.start()))+1:match.start()]
        years=re.findall(r'\b(20\d{2})\s*년',prefix)
        status='review_not_available' if not expected else 'review_period_or_scenario' if (years and any(int(y)!=ref['year'] for y in years)) or re.search(r'가정|예상|전망|목표|만약|필요',prefix[-100:]) else 'literal_match'
        if expected and status=='literal_match':
            wanted=expected['unit'];v=finite_decimal(expected['value']);observed=value
            if key in MONEY and unit not in ('백만가상달러','백만달러'):status='review_unit'
            elif key in MONEY and unit=='백만달러':status='review_unit' # actual vs fictional ambiguity
            elif key=='fcf_debt' and unit=='배':observed=value*100
            elif key not in MONEY and unit!=wanted:status='review_unit'
            if status=='literal_match' and abs(observed-v)>D('.005'):status='review_value'
        mentions.append({'metric':key,'span':match.group(0),'year':ref['year'],'expected':expected,'status':status})
    flags=sum(x['status']!='literal_match' for x in mentions)
    return {'status':'review_required' if flags else 'literal_match_only' if mentions else 'no_explicit_metric_detected','mentions':mentions,'review_flags':flags,'matched':len(mentions)-flags,'semantic_correctness_verified':False,'scope':'limited named value/unit patterns; context, other units and omitted facts not validated'}
