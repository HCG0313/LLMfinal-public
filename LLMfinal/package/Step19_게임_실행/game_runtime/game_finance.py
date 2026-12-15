"""Use the previously validated financial engine only on disclosed synthetic statements."""
import json,sys
from decimal import Decimal as D
from datetime import date as calendar_date
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'finance_runtime'))
from finance_engine_guarded import handle_json
from finance_core import TIME_ROLES
FIN=json.loads((ROOT/'fictional_financials.json').read_text(encoding='utf-8'))
LABELS={'K01':'계산 자본','K03':'매출총이익률','K04':'영업이익률','K07':'유동비율','K08':'연간 재고회전율','K10':'단순 FCF','K34':'이자보상배율'}

def require_financial_date(value):
 try:
  if calendar_date.fromisoformat(value).isoformat()!=value:raise ValueError('Noncanonical date')
 except (TypeError,ValueError) as exc:
  raise ValueError('Financial date must be YYYY-MM-DD') from exc
 return value

def snapshot(symbol,date):
 require_financial_date(date)
 rows=sorted((r for r in FIN.get(symbol,[]) if r['published']<=date),key=lambda r:r['year'])
 if not rows:return {'status':'not_applicable' if symbol=='WIDE' else 'not_disclosed','symbol':symbol,'as_of':date,'calculations':[]}
 r=rows[-1];y=r['year'];start=f'{y}-01-01';end=f'{y}-12-31'
 specs=[('K01',{'assets':r['assets'],'liabilities':r['liabilities']},{}),('K03',{'revenue':r['revenue'],'cogs':r['cost']},{}),('K04',{'operating_income':r['operating'],'revenue':r['revenue']},{}),('K07',{'current_assets':r['current_assets'],'current_liabilities':r['current_liabilities']},{}),('K10',{'cfo':r['cfo'],'capex':-r['capex']},{'cash_capex_basis_confirmed':True}),('K34',{'ebit':r['operating'],'interest':r['interest']},{'same_period_and_interest_scope':True})]
 if len(rows)>1 and rows[-2]['year']==y-1:
  specs.append(('K08',{'cogs':r['cost'],'inv_begin':rows[-2]['inventory'],'inv_end':r['inventory']},{}))
 calculations=[]
 for kid,vals,flags in specs:
  ctx={'currency':'USD','entity':symbol,'scope':'synthetic_company','period_unit':'year','value_basis':'not_applicable','start':start,'end':end,**flags}
  inputs={k:{'value':str(v),'unit':'money','scale':'1000000','currency':'USD','evidence_kind':'assumption','source_ref':f'fictional_financials.json:{symbol}:{y}:{k}; synthetic annual exercise data'+(f'; opening inventory={y-1} closing' if k=='inv_begin' else ''),'entity':symbol,'scope':ctx['scope'],'start':start,'end':end,'time_role':TIME_ROLES.get(kid,{}).get(k,'period')} for k,v in vals.items()}
  req={'schema_version':'6.2.1','request_id':f'GAME-{symbol}-{y}-{kid}','formula_id':kid,'context':ctx,'inputs':inputs}
  result=handle_json(json.dumps(req,ensure_ascii=False));
  if result['status']!='ok':raise ValueError(f'계산 엔진 검증 실패 {kid}: {result.get("error_code")}')
  raw=D(result['results'][0]['value']);
  if kid in ('K01','K10'): shown=f'{raw/D(1000000):,.2f}백만 가상 달러'
  elif kid in ('K03','K04','K07'): shown=f'{raw*100:.2f}%'
  else:shown=f'{raw:.2f}배'
  if kid=='K01' and raw!=D(r['equity'])*1000000:raise ValueError('가상 자본 불일치')
  if kid=='K10' and raw!=D(r['fcf'])*1000000:raise ValueError('가상 FCF 불일치')
  calculations.append({'formula_id':kid,'label':LABELS[kid],'display':shown,'request':req,'result':result})
 return {'status':'ok','symbol':symbol,'as_of':date,'year':y,'published':r['published'],'synthetic':True,'calculations':calculations}

def prompt_fact(report):
 if report['status']!='ok':return None
 values='; '.join(x['label']+' '+x['display'] for x in report['calculations'] if x['formula_id']!='K01')
 return f"{report['year']}년 가상 재무제표 기반 금융 계산 엔진 결과: {values}. 실제 공시 아님. 수치만으로 내재가치·저평가·회복을 확정하지 않음."
