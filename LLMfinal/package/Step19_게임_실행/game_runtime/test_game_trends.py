import json,tempfile,unittest
from decimal import Decimal as D
from fractions import Fraction as F
from datetime import date,timedelta
from game_trends import trend_snapshot,trend_fact,FIN,RATIOS,AMOUNTS
from SCHOOL_GAME import SchoolGame
from independent_mentors import messages_for,analyze_independent
from compact_context import compact_reports
from test_independent_mentors import Fake

class TrendTests(unittest.TestCase):
 def test_all_six_rows_independent_oracle(self):
  for symbol,rows in FIN.items():
   report=trend_snapshot(symbol,'2022-04-01')
   for i,(r,a) in enumerate(zip(rows,report['annual'])):
    n=lambda k:F(r[k]);debt=n('short_debt')+n('long_debt');p=rows[i-1] if i else None
    oracle={'gross_margin':(n('revenue')-n('cost'))/n('revenue')*100,'operating_margin':n('operating')/n('revenue')*100,'net_margin':n('net')/n('revenue')*100,'fcf_margin':(n('cfo')+n('capex'))/n('revenue')*100,'capex_ratio':-n('capex')/n('revenue')*100,'current_ratio':n('current_assets')/n('current_liabilities')*100,'debt_equity':n('liabilities')/n('equity')*100,'debt_asset':n('liabilities')/n('assets')*100,'interest_coverage':n('operating')/n('interest'),'cash_conversion':n('cfo')/n('net') if n('net')>0 else None,'roe_proxy':n('net')*200/(n('equity')+p['equity']) if p else None,'roa_proxy':n('net')*200/(n('assets')+p['assets']) if p else None,'inventory_turnover':n('cost')*2/(n('inventory')+p['inventory']) if p else None}
    self.assertEqual(set(oracle),set(RATIOS)); self.assertEqual(set(a['amounts']),set(AMOUNTS))
    for k,v in oracle.items():
     self.assertTrue(a['ratios'][k] is None if v is None else abs(F(a['ratios'][k])-v)<=F(1,200),(symbol,r['year'],k))
    self.assertEqual(F(a['amounts']['interest_debt']),debt);self.assertEqual(F(a['amounts']['net_debt']),debt-n('cash'));self.assertEqual(F(a['amounts']['fcf']),n('cfo')+n('capex'));self.assertEqual(F(a['amounts']['equity']),n('assets')-n('liabilities'))
    self.assertEqual(len(a['guarded_engine_raw']),7 if i else 6)
 def test_yoy_amount_growth_and_points(self):
  for symbol,rows in FIN.items():
   report=trend_snapshot(symbol,'2022-04-01')
   for i,d in enumerate(report['year_over_year'],1):
    a,b=report['annual'][i-1:i+1]
    for k,v in d['amount_delta'].items():self.assertEqual(F(v),F(b['amounts'][k])-F(a['amounts'][k]))
    for k,v in d['growth_pct'].items():
     base=F(a['amounts'][k]);self.assertTrue(v is None if base<=0 else abs(F(v)-(F(b['amounts'][k])-base)/base*100)<=F(1,200))
    for k,v in d['ratio_delta'].items():
     x,y=a['ratios'][k],b['ratios'][k];self.assertTrue(v is None if x is None or y is None else abs(F(v)-(F(y)-F(x)))<=F(1,100))
 def test_losses_are_not_growth(self):
  r=trend_snapshot('MORW','2022-02-18');d=r['year_over_year'][-1];self.assertIsNone(d['growth_pct']['fcf']);self.assertEqual(d['amount_delta']['fcf'],'-31.00');self.assertEqual(d['amount_delta']['operating'],'10.00');self.assertIsNone(d['growth_pct']['operating']);self.assertTrue(r['annual'][-1]['flags']['negative_fcf']);self.assertTrue(r['annual'][-1]['flags']['external_financing_inflow']);self.assertNotIn('미산출%',trend_fact(r))
 def test_disclosure_future_mutation_and_missing(self):
  for symbol,rows in FIN.items():
   for row in rows:
    before=str(date.fromisoformat(row['published'])-timedelta(days=1));r=trend_snapshot(symbol,before);self.assertNotIn(row['year'],[a['year'] for a in r['annual']]);v=row['revenue'];row['revenue']=9999999
    try:self.assertEqual(r,trend_snapshot(symbol,before))
    finally:row['revenue']=v
    self.assertEqual(trend_snapshot(symbol,row['published'])['annual'][-1]['year'],row['year'])
  for symbol in ('WIDE','UNKNOWN'):
   self.assertEqual(trend_snapshot(symbol,'2022-04-01')['annual'],[])
 def test_all_game_dates(self):
  with tempfile.TemporaryDirectory() as d:
   g=SchoolGame(d);count=0
   for day in g.tape.values():
    for symbol in ('LUMI','MORW','WIDE'):
     r=trend_snapshot(symbol,day['date']);self.assertEqual([a['year'] for a in r['annual']],[x['year'] for x in FIN.get(symbol,[]) if x['published']<=day['date']]);count+=1
   self.assertEqual(count,264)
 def test_integrated_prompts_and_results(self):
  with tempfile.TemporaryDirectory() as d:
   g=SchoolGame(d);s=g.create('demo');g.begin(s,'demo');c=g.llm_case(s);a=messages_for(c,'buffett');self.assertEqual(a[1],messages_for(c,'shadow')[1]);payload=json.loads(a[1]['content'].splitlines()[0]);self.assertEqual(payload['계산된 핵심 재무 추세'],compact_reports(c)['계산된 핵심 재무 추세']);self.assertNotIn(c['trend_fact'],c['rag_query']);self.assertEqual([r['year'] for r in c['financial_trends']['annual']],[2019,2020]);f=Fake();r=analyze_independent(f,c);self.assertEqual(r['financial_trends'],c['financial_trends']);self.assertEqual(r['trend_fact_provided'],compact_reports(c)['계산된 핵심 재무 추세']);self.assertEqual(len(f.calls),2)
 def test_no_unjustified_valuation(self):
  r=trend_snapshot('LUMI','2022-02-18');self.assertNotIn('roic',r['annual'][-1]['ratios']);self.assertIn('ROIC 및 가치평가 입력 부족',trend_fact(r));self.assertIsNone(r['annual'][0]['ratios']['roe_proxy']);self.assertIsNone(r['annual'][0]['ratios']['inventory_turnover'])
if __name__=='__main__':unittest.main()
