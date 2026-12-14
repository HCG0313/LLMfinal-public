"""Compact point-in-time mentor inputs; full reports remain in the game and audit."""
from game_trends import AMOUNTS,RATIOS,MULTIPLES
from finance_grounding import prompt_extra

# Preserve exact engine values; never infer unavailable figures or introduce a buy rule.
AMOUNT_KEYS=('revenue','operating','net','cfo','capex_out','fcf','cash','interest_debt','net_debt','equity','liabilities','net_borrowing','equity_issuance','dividend_out')
RATIO_KEYS=tuple(RATIOS)
GROWTH_KEYS=('revenue','operating','net','cfo','fcf','capex_out','interest_debt')
PP_KEYS=('gross_margin','operating_margin','net_margin','fcf_margin','current_ratio','debt_equity')
def shown(v):return '미산출' if v is None else v

def compact_reports(case):
    out={}
    if case.get('market_fact'):out['시점별 차트 근거']=case['market_fact']
    s=case.get('financial_statements');t=case.get('financial_trends');v=case.get('valuation_analysis')
    if s is not None and t is not None:
        if (s['symbol'],s['as_of'],s['status'])!=(t['symbol'],t['as_of'],t['status']):raise ValueError('Compact finance scope mismatch')
        if t['status']=='ok':
            rows=t['annual'];a=rows[-1]; periods=[(r['year'],r['published']) for r in rows]
            if periods!=[(r['year'],r['published']) for r in s['periods']] or any(p>t['as_of'] for _,p in periods):raise ValueError('Compact disclosure mismatch')
            out['공개 재무 범위']='가상 자료, 공개 연도 '+', '.join(f'{y}년(공시 {p})' for y,p in periods)+f'; 아래 현재 지표는 {a["year"]}년만 해당. 전체 재무제표는 게임 화면에 별도 제공.'
            amounts='; '.join(AMOUNTS[k]+' '+shown(a['amounts'][k]) for k in AMOUNT_KEYS)
            ratios='; '.join(RATIOS[k]+' '+shown(a['ratios'][k])+('' if a['ratios'][k] is None else '배' if k in MULTIPLES else '%') for k in RATIO_KEYS)
            lines=[f'{a["year"]}년 금액(백만 가상 달러, 설비투자/배당 지출은 양수): '+amounts, f'{a["year"]}년 계산 비율: '+ratios]
            extra=prompt_extra(case['finance_reference']) if case.get('finance_reference') else None
            if extra:lines.append(extra)
            changes=t['year_over_year']
            if changes and changes[-1]['to_year']==a['year']:
                d=changes[-1];lines.append(f'{d["from_year"]}→{d["to_year"]}년 전년 대비: '+'; '.join(AMOUNTS[k]+' 변화액 '+shown(d['amount_delta'][k])+', 성장률 '+(d['growth_pct'][k]+'%' if d['growth_pct'][k] is not None else '미산출') for k in GROWTH_KEYS))
                lines.append('비율 변화(%p): '+'; '.join(RATIOS[k]+' '+shown(d['ratio_delta'][k]) for k in PP_KEYS))
            else:lines.append('연속 전년 공개자료 부족: 전년 대비 미산출.')
            lines.append('전년 0 이하 성장률 미산출. FCF는 소유주이익 아님. 순이익/평균자본·자산은 단순 대용치. ROIC 미산출.')
            out['계산된 핵심 재무 추세']='\n'.join(lines)
        else:out['공개 재무 범위']='개별기업 재무자료 미적용 또는 공개자료 없음. 재무 수치 미산출.'
    if v is not None:
        if v['actual_intrinsic_value'] is not None or v['actual_margin_pct'] is not None or v['actual_price_assessment'] is not None:raise ValueError('Unexpected actual valuation')
        out['가치평가 상태']='분산펀드: 개별기업 DCF/안전마진 적용 불가.' if v['status']=='not_applicable' else '실제 내재가치·안전마진 미산출. 미확인: '+', '.join(v['missing'])+'. 가격 역산은 화면의 가정별 필요 주당 FCFE이며 실제 전망·적정가 아님.'
    return out
