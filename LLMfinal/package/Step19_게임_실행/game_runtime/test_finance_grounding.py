import unittest,tempfile,copy,json
from decimal import Decimal as D
from fractions import Fraction as F
from unittest.mock import patch
from game_finance import FIN,snapshot
from game_trends import trend_snapshot
from game_statements import statement_snapshot
from game_valuation import valuation_snapshot
from game_market import snapshot_market
from finance_grounding import reference,diagnose,prompt_extra
from independent_mentors import analyze_independent,messages_for
from test_independent_mentors import Fake
from SCHOOL_GAME import SchoolGame

def reports(symbol,date,market=None):
    m=market or {'symbol':symbol,'as_of':date,'ohlc':{'close':'60'},'price_unit':'fictional_USD_per_share'}
    s=statement_snapshot(symbol,date);t=trend_snapshot(symbol,date)
    return dict(financial_calculations=snapshot(symbol,date),financial_statements=s,financial_trends=t,market_analysis=m,valuation_analysis=valuation_snapshot(m,s,t))

class FinanceGroundingTests(unittest.TestCase):
    def test_all_game_symbol_days(self):
        with tempfile.TemporaryDirectory() as td:
            g=SchoolGame(td);n=0
            for day,row in g.tape.items():
                for symbol in ('LUMI','MORW','WIDE'):
                    c=reports(symbol,row['date'],snapshot_market(g.tape,day,symbol));r=reference(c);n+=1
                    visible=[x for x in FIN.get(symbol,[]) if x['published']<=row['date']]
                    if not visible:
                        self.assertFalse(r['metrics']);self.assertIsNone(r['year']);continue
                    x=visible[-1];self.assertEqual(r['year'],x['year']);self.assertEqual(D(r['metrics']['fcf']['value']),D(x['cfo']+x['capex']));self.assertLessEqual(abs(F(r['metrics']['interest_coverage']['value'])-F(x['operating'],x['interest'])),F(1,200));self.assertLessEqual(abs(F(r['metrics']['fcf_debt']['value'])-F(100*x['fcf'],x['short_debt']+x['long_debt'])),F(1,200));self.assertIsNone(r['actual_intrinsic_value'])
            self.assertEqual(n,264)
    def test_exact_and_wrong_ratio(self):
        r=reference(reports('LUMI','2022-03-01'));self.assertEqual(r['metrics']['fcf_debt']['value'],'27.20');self.assertEqual(r['metrics']['interest_coverage']['value'],'26.36')
        d=diagnose('FCF 68백만 가상 달러, 이자보상배율 26.36배, FCF/이자부 차입금 26.36배.',r);self.assertEqual((d['matched'],d['review_flags']),(2,1));self.assertEqual(d['mentions'][-1]['status'],'review_value')
        self.assertEqual(diagnose('FCF/이자부 차입금 27.20%',r)['matched'],1)
    def test_negative_and_unit(self):
        r=reference(reports('MORW','2022-03-01'));d=diagnose('단순 FCF −118백만 가상 달러, 영업이익률 -1.79%.',r);self.assertEqual(d['matched'],2)
        self.assertEqual(diagnose('FCF 118%',r)['mentions'][0]['status'],'review_unit')
    def test_ambiguous_and_missing(self):
        r=reference(reports('LUMI','2022-03-01'))
        for text in ('2020년 FCF 20백만 가상 달러','가정 FCF 20백만 가상 달러'):
            self.assertEqual(diagnose(text,r)['mentions'][0]['status'],'review_period_or_scenario')
        self.assertEqual(diagnose('금융 분석을 진행했습니다.',r)['status'],'no_explicit_metric_detected')
        for s,d in [('WIDE','2022-03-01'),('LUMI','2018-01-01')]:
            r=reference(reports(s,d));self.assertIsNone(prompt_extra(r));self.assertEqual(diagnose('FCF 5백만 가상 달러',r)['mentions'][0]['status'],'review_not_available')
    def test_scope_and_value_tamper(self):
        c=reports('LUMI','2022-03-01')
        for action in [lambda x:x['financial_trends'].update(symbol='MORW'),lambda x:x['financial_statements']['periods'][-1].update(published='2099-01-01'),lambda x:x['financial_trends']['annual'][-1]['amounts'].update(fcf='999'),lambda x:x['valuation_analysis'].update(actual_intrinsic_value='10'),lambda x:x['financial_trends']['annual'][-1]['amounts'].update(net_debt='999')]:
            q=copy.deepcopy(c);action(q)
            with self.assertRaises(ValueError):reference(q)
    def test_future_mutation(self):
        d='2022-02-17';before=reference(reports('LUMI',d));row=FIN['LUMI'][-1];old=row['cfo'];row['cfo']=999999
        try:self.assertEqual(before,reference(reports('LUMI',d)))
        finally:row['cfo']=old
    def test_prompt_record_and_no_choice_override(self):
        with tempfile.TemporaryDirectory() as td:
            g=SchoolGame(td);s=g.create('demo');g.begin(s,'demo');c=g.llm_case(s);a,b=messages_for(c,'buffett'),messages_for(c,'shadow');self.assertEqual(a[1],b[1]);self.assertIn('이자보상배율=영업이익/이자비용',a[0]['content']);self.assertIn(prompt_extra(c['finance_reference']),a[1]['content']);self.assertNotIn(prompt_extra(c['finance_reference']),c['rag_query'])
            raw='FCF/이자부 차입금 26.36배입니다. 제 의견은 보유입니다.';f=Fake();orig=f.generate
            def generate(*args,**kwargs):return dict(orig(*args,**kwargs),answer=raw)
            f.generate=generate;updates=[];r=analyze_independent(f,c,on_progress=updates.append)
            self.assertEqual(r['finance_reference'],c['finance_reference']);self.assertEqual(len(f.calls),2);self.assertTrue(r['opposition']['passed']);self.assertTrue(any(x['mentors'].get('buffett',{}).get('finance_diagnostic') for x in updates))
            for m in r['mentors'].values():
                self.assertEqual(m['raw_answer'],raw);self.assertIsNone(m['assigned_choice']);self.assertEqual(m['finance_diagnostic']['review_flags'],1);self.assertFalse(m['finance_diagnostic']['semantic_correctness_verified'])
if __name__=='__main__':unittest.main()
