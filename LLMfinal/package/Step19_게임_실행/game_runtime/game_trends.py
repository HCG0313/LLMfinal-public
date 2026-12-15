"""Point-in-time annual analysis; reuse guarded engine, no valuation or causal inference."""
from decimal import Decimal as D, localcontext
from game_finance import FIN, snapshot, require_financial_date

AMOUNTS={'revenue':'매출','gross':'매출총이익','operating':'영업이익','net':'순이익','cfo':'영업현금흐름','capex_out':'설비투자 지출','fcf':'FCF','cash':'현금','interest_debt':'이자부 차입금','net_debt':'순차입금','equity':'자본','liabilities':'총부채','net_borrowing':'순차입 유입','equity_issuance':'주식발행 유입','dividend_out':'배당 지출'}
RATIOS={'gross_margin':'매출총이익률','operating_margin':'영업이익률','net_margin':'순이익률','fcf_margin':'FCF 마진','capex_ratio':'설비투자/매출','current_ratio':'유동비율','debt_equity':'총부채/자본','debt_asset':'총부채/자산','roe_proxy':'순이익/평균자본','roa_proxy':'순이익/평균자산','cash_conversion':'영업현금흐름/순이익','inventory_turnover':'재고회전율','interest_coverage':'이자보상배율'}
MULTIPLES={'cash_conversion','inventory_turnover','interest_coverage'}
ENGINE={'K03':'gross_margin','K04':'operating_margin','K07':'current_ratio','K08':'inventory_turnover','K34':'interest_coverage'}
GROWTH_KEYS=('revenue','gross','operating','net','cfo','fcf','capex_out','interest_debt','cash','equity')

def ratio(n,d,scale=100):return n/d*scale if d>0 else None
def fmt(v):return None if v is None else format(v.quantize(D('0.01')),'f')

def trend_snapshot(symbol,as_of):
 require_financial_date(as_of)
 rows=sorted((r for r in FIN.get(symbol,[]) if r['published']<=as_of),key=lambda r:r['year'])
 result={'schema':'game_trends_v1','symbol':symbol,'as_of':as_of,'synthetic':True,'status':'ok' if rows else 'not_applicable' if symbol=='WIDE' else 'not_disclosed','money_unit':'million fictional USD','ratio_units':{k:'multiple' if k in MULTIPLES else 'percent' for k in RATIOS},'annual':[],'year_over_year':[],'limitations':['가상 연간 자료; 실제 기업 공시 아님','ROE/ROA는 순이익/평균 총자본·총자산의 단순 대용치, 보통주 귀속 수익률 아님','전년 연속 자료 없으면 평균자산·평균자본 지표와 전년 대비 변화 미산출','전년 값이 0 이하이면 성장률 미산출; 절대 변화액만 사용','FCF는 영업현금흐름−현금 설비투자; 소유주 이익 아님','ROIC·내재가치·안전마진 산출에 필요한 입력 부족','현금 증가만으로 자금 자립이나 지급능력 확정 금지','재고회전율·이자보상배율 등은 업종과 상황 고려 필요']}
 if not rows:return result
 with localcontext() as ctx:
  ctx.prec=40
  previous=None
  for i,r in enumerate(rows):
   y=r['year']; prior=rows[i-1] if i else None
   contiguous=prior is not None and prior['year']==y-1
   values={k:D(str(r[k])) for k in AMOUNTS if k in r}
   values.update(capex_out=-D(r['capex']),interest_debt=D(r['short_debt'])+D(r['long_debt']),dividend_out=-D(r['dividends']))
   values['net_debt']=values['interest_debt']-values['cash']
   engine=snapshot(symbol,r['published'])
   if engine.get('year')!=y or engine.get('status')!='ok':raise ValueError('Trend calculation period mismatch')
   ratios={k:None for k in RATIOS}; used={}
   for item in engine['calculations']:
    kid=item['formula_id']; raw=D(item['result']['results'][0]['value']);used[kid]=str(raw)
    if kid in ENGINE:
     key=ENGINE[kid];ratios[key]=raw if key in MULTIPLES else raw*100
    if kid=='K10':values['fcf']=raw/D(1000000)
    if kid=='K01':values['equity']=raw/D(1000000)
   ratios.update(net_margin=ratio(values['net'],values['revenue']),fcf_margin=ratio(values['fcf'],values['revenue']),capex_ratio=ratio(values['capex_out'],values['revenue']),debt_equity=ratio(values['liabilities'],values['equity']),debt_asset=ratio(values['liabilities'],D(r['assets'])),cash_conversion=ratio(values['cfo'],values['net'],1))
   if contiguous:
    ratios['roe_proxy']=ratio(values['net'],(values['equity']+D(prior['equity']))/2) if values['equity']>0 and prior['equity']>0 else None
    ratios['roa_proxy']=ratio(values['net'],(D(r['assets'])+D(prior['assets']))/2)
   result['annual'].append({'year':y,'published':r['published'],'amounts':{k:fmt(v) for k,v in values.items()},'ratios':{k:fmt(v) for k,v in ratios.items()},'guarded_engine_raw':used,'flags':{'operating_loss':values['operating']<0,'negative_fcf':values['fcf']<0,'cfo_below_capex':values['cfo']<values['capex_out'],'external_financing_inflow':values['net_borrowing']>0 or values['equity_issuance']>0}})
   if contiguous and previous:
    old,oldrat=previous
    result['year_over_year'].append({'from_year':y-1,'to_year':y,'amount_delta':{k:fmt(v-old[k]) for k,v in values.items()},'growth_pct':{k:fmt(ratio(values[k]-old[k],old[k])) for k in GROWTH_KEYS},'ratio_delta':{k:fmt(v-oldrat[k]) if v is not None and oldrat[k] is not None else None for k,v in ratios.items()}})
   previous=(values,ratios)
 return result

def trend_fact(report):
 if report['status']!='ok':return '개별 기업 재무 추세 분석 적용 불가 또는 공개자료 없음.'
 years='/'.join(str(r['year']) for r in report['annual'])
 def show(v):return '미산출' if v is None else v
 lines=[f'계산된 연도별 지표({years}년 순서, 금액 백만 가상 달러; 비율 %, 배율은 배):']
 for k in ('fcf','interest_debt','net_debt'):
  lines.append(AMOUNTS[k]+' '+ '/'.join(show(r['amounts'][k]) for r in report['annual']))
 for k in RATIOS:
  lines.append(RATIOS[k]+(' (배)' if k in MULTIPLES else ' (%)')+' '+ '/'.join(show(r['ratios'][k]) for r in report['annual']))
 if report['year_over_year']:
  d=report['year_over_year'][-1];lines.append(f"최근 전년 대비({d['from_year']}→{d['to_year']}): "+'; '.join(AMOUNTS[k]+' '+show(d['amount_delta'][k])+' (변화액), '+(show(d['growth_pct'][k])+'%' if d['growth_pct'][k] is not None else '미산출')+' (성장률)' for k in ('revenue','operating','net','cfo','fcf','capex_out','interest_debt')))
  lines.append('수익성 변화(%p): '+ '; '.join(RATIOS[k]+' '+show(d['ratio_delta'][k]) for k in ('gross_margin','operating_margin','net_margin','fcf_margin')))
 else:lines.append('연속 전년 공개자료 부족: 전년 대비 미산출.')
 lines.append('전년 0 이하 성장률 미산출(변화액 사용). 순이익/평균자본·자산은 단순 대용치. FCF≠소유주이익. 이 지표로 경쟁우위·지급능력·내재가치 확정 금지. ROIC 및 가치평가 입력 부족.')
 return '\n'.join(lines)
