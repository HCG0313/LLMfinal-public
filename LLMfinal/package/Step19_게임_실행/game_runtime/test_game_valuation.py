import unittest,tempfile,copy,json
from fractions import Fraction as F
from decimal import Decimal as D
from game_valuation import factor,conditional_value,valuation_snapshot,valuation_fact,SCENARIOS
from game_market import snapshot_market
from game_statements import statement_snapshot
from game_trends import trend_snapshot
from SCHOOL_GAME import SchoolGame
from independent_mentors import messages_for,analyze_independent
from compact_context import compact_reports
from test_independent_mentors import Fake

class ValuationTests(unittest.TestCase):
 def test_fraction_oracle(self):
  for name,r,g,t in SCENARIOS:
   r,g,t=map(F,(r,g,t));flows=[(1+g)**i for i in range(5)]
   oracle=sum(cf/(1+r)**i for i,cf in enumerate(flows,1))+flows[-1]*(1+t)/(r-t)/(1+r)**5
   self.assertLess(abs(F(factor(str(float(r)),str(float(g)),str(float(t))))-oracle),F(1,10**38))
 def test_flat_growth_closed_form(self):
  self.assertLess(abs(factor('.1','0','0')-D(10)),D('1e-40'))
 def test_explicit_conditional_margin(self):
  a=conditional_value('LUMI','2022-01-06','80','10','.1','0','0');self.assertEqual(a['value_per_share'],'100.0000');self.assertEqual(a['conditional_margin_pct'],'20.0000');self.assertIsNone(a['actual_margin_pct']);self.assertEqual(a['calculation']['status'],'ok')
  b=conditional_value('LUMI','2022-01-06','120','10','.1','0','0');self.assertEqual(b['conditional_margin_pct'],'-20.0000')
 def test_invalid_inputs(self):
  for args in [('.1','0','.1'),('0','0','0'),('.1','-1','0'),('NaN','0','0')]:
   with self.assertRaises(ValueError):factor(*args)
  for cf in ['0','-1','NaN']:
   with self.assertRaises(ValueError):conditional_value('LUMI','2022-01-06',60,cf,'.1','0','0')
 def test_all_game_dates_and_no_fabrication(self):
  with tempfile.TemporaryDirectory() as d:
   g=SchoolGame(d);count=0
   for day in sorted(g.tape):
    for symbol in ('LUMI','MORW','WIDE'):
     m=snapshot_market(g.tape,day,symbol);s=statement_snapshot(symbol,m['as_of']);t=trend_snapshot(symbol,m['as_of']);a=valuation_snapshot(m,s,t);count+=1
     self.assertIsNone(a['actual_intrinsic_value']);self.assertIsNone(a['actual_margin_pct']);self.assertIsNone(a['actual_price_assessment'])
     if symbol=='WIDE':self.assertEqual(a['status'],'not_applicable');self.assertFalse(a['scenarios']);continue
     if s['status']!='ok':self.assertFalse(a['scenarios']);continue
     self.assertEqual(a['status'],'reverse_scenarios_only');self.assertEqual(len(a['scenarios']),3)
     p=F(m['ohlc']['close']);v=p/F(3,4)
     self.assertLessEqual(abs(F(a['required_value_for_example_margin'])-v),F(1,20000))
     for x in a['scenarios']:
      r,h,tg=[F(x[k])/100 for k in ('discount_pct','explicit_growth_pct','terminal_growth_pct')];f=sum((1+h)**(i-1)/(1+r)**i for i in range(1,6))+(1+h)**4*(1+tg)/(r-tg)/(1+r)**5
      self.assertLessEqual(abs(F(x['required_year1_fcfe_per_share_at_price'])-p/f),F(1,20000));self.assertLessEqual(abs(F(x['required_year1_fcfe_per_share_for_example_margin'])-v/f),F(1,20000))
   self.assertEqual(count,264)
 def test_future_and_scope_guard(self):
  with tempfile.TemporaryDirectory() as d:
   g=SchoolGame(d);m=snapshot_market(g.tape,3,'LUMI');s=statement_snapshot('LUMI',m['as_of']);t=trend_snapshot('LUMI',m['as_of']);a=valuation_snapshot(m,s,t);tape=copy.deepcopy(g.tape)
   for day in tape:
    if day>3:tape[day]['bars']['LUMI']={'not_visible':True}
   self.assertEqual(a,valuation_snapshot(snapshot_market(tape,3,'LUMI'),s,t))
   with self.assertRaises(ValueError):valuation_snapshot(m,s,trend_snapshot('MORW',m['as_of']))
   with self.assertRaises(ValueError):valuation_snapshot(m,s,trend_snapshot('LUMI','2022-04-01'))
 def test_prompt_and_record(self):
  with tempfile.TemporaryDirectory() as d:
   g=SchoolGame(d);s=g.create('demo');g.begin(s,'demo');c=g.llm_case(s);a=messages_for(c,'buffett');self.assertEqual(a[1],messages_for(c,'shadow')[1]);p=json.loads(a[1]['content'].splitlines()[0]);self.assertEqual(p['가치평가 상태'],compact_reports(c)['가치평가 상태']);self.assertNotIn(c['valuation_fact'],c['rag_query']);f=Fake();r=analyze_independent(f,c);self.assertEqual(r['valuation_analysis'],c['valuation_analysis']);self.assertEqual(r['valuation_fact_provided'],compact_reports(c)['가치평가 상태']);self.assertEqual(len(f.calls),2)
 def test_missing_disclosures(self):
  with tempfile.TemporaryDirectory() as d:
   g=SchoolGame(d);m=snapshot_market(g.tape,3,'LUMI');s=statement_snapshot('LUMI',m['as_of']);t=trend_snapshot('LUMI',m['as_of']);s['status']='not_disclosed';a=valuation_snapshot(m,s,t);self.assertFalse(a['scenarios']);self.assertIn('미산출',valuation_fact(a))
if __name__=='__main__':unittest.main()
