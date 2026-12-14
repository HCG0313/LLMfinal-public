"""Point-in-time finance reference consistency and narrow, review-only literal diagnostics.
No LLM text is rewritten; no claims of semantic validation or forced investment decision.
"""
import re,unicodedata
from decimal import Decimal as D, InvalidOperation
from game_trends import AMOUNTS,RATIOS,MULTIPLES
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

def reference(case):
    """Cross-check the existing calculations and trends; never calculate a price verdict."""
    c=case['financial_calculations'];t=case['financial_trends'];s=case['financial_statements'];v=case['valuation_analysis'];m=case['market_analysis']
    if any((x['symbol'],x['as_of'])!=(m['symbol'],m['as_of']) for x in (c,t,s,v)):
        raise ValueError('Financial reference scope/date mismatch')
    if len({c['status'],t['status'],s['status']})!=1:
        raise ValueError('Financial disclosure status mismatch')
    out={'schema':'finance_grounding_v1','symbol':m['symbol'],'as_of':m['as_of'],'status':c['status'],'year':None,'metrics':{},'actual_intrinsic_value':v['actual_intrinsic_value'],'actual_margin_pct':v['actual_margin_pct'],'semantic_correctness_verified':False}
    if v['actual_intrinsic_value'] is not None or v['actual_margin_pct'] is not None or v['actual_price_assessment'] is not None:
        raise ValueError('Unexpected actual valuation in synthetic game')
    if c['status']!='ok':return out
    a=t['annual'][-1];p=s['periods'][-1]
    if not(c['year']==a['year']==p['year'] and c['published']==a['published']==p['published']<=m['as_of']):
        raise ValueError('Financial latest disclosure mismatch')
    if [(x['year'],x['published']) for x in t['annual']]!=[(x['year'],x['published']) for x in s['periods']]:
        raise ValueError('Financial period mismatch')
    vals={row['key']:D(str(row['values'][-1])) for group in s['groups'].values() if group['unit']=='million fictional USD' for row in group['rows']}
    metrics={}
    for calc in c['calculations']:
        k=calc['formula_id'];key=ENGINE_LINK[k];raw=D(calc['result']['results'][0]['value']);expected=raw/1000000 if k in ('K01','K10') else raw if key in MULTIPLES else raw*100
        observed=D((a['amounts'] if k in ('K01','K10') else a['ratios'])[key])
        if abs(expected-observed)>D('.005'):raise ValueError('Calculator/trend mismatch: '+k)
        if k=='K10' and expected!=vals['cfo']+vals['capex']:raise ValueError('FCF statement mismatch')
        if k=='K34' and abs(raw-vals['operating']/vals['interest'])>D('1e-23'):raise ValueError('Coverage statement mismatch')
        if key in KEYS:metrics[key]={'label':calc['label'],'value':str(observed),'unit':'백만 가상 달러' if key in MONEY else '배' if key in MULTIPLES else '%','source':k}
    debt=vals['short_debt']+vals['long_debt'];net=debt-vals['cash']
    for key,amount in [('interest_debt',debt),('net_debt',net)]:
        if D(a['amounts'][key])!=amount:raise ValueError('Debt statement mismatch: '+key)
        metrics[key]={'label':AMOUNTS[key],'value':str(amount.quantize(D('.01'))),'unit':'백만 가상 달러','source':'statement/trend cross-check'}
    # Distinct diagnostic reference, not a new general-purpose engine formula or buy rule.
    if debt>0:metrics['fcf_debt']={'label':'FCF/이자부 차입금','value':str((D(a['amounts']['fcf'])/debt*100).quantize(D('.01'))),'unit':'%','source':'derived from K10 and disclosed interest-bearing debt'}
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
            wanted=expected['unit'];v=D(expected['value']);observed=value
            if key in MONEY and unit not in ('백만가상달러','백만달러'):status='review_unit'
            elif key in MONEY and unit=='백만달러':status='review_unit' # actual vs fictional ambiguity
            elif key=='fcf_debt' and unit=='배':observed=value*100
            elif key not in MONEY and unit!=wanted:status='review_unit'
            if status=='literal_match' and abs(observed-v)>D('.005'):status='review_value'
        mentions.append({'metric':key,'span':match.group(0),'year':ref['year'],'expected':expected,'status':status})
    flags=sum(x['status']!='literal_match' for x in mentions)
    return {'status':'review_required' if flags else 'literal_match_only' if mentions else 'no_explicit_metric_detected','mentions':mentions,'review_flags':flags,'matched':len(mentions)-flags,'semantic_correctness_verified':False,'scope':'limited named value/unit patterns; context, other units and omitted facts not validated'}
