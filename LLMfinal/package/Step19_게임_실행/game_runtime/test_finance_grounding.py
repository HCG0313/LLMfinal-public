import unittest,tempfile,copy,json
from decimal import Decimal as D
from fractions import Fraction as F
from unittest.mock import patch
from game_finance import FIN,snapshot
from game_trends import trend_snapshot
from game_statements import statement_snapshot
from game_valuation import valuation_snapshot,conditional_value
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
    def test_canonical_date_required_across_finance_reports(self):
        for day in ('20220301','2022-W09-2','2022-02-30',None):
            for fn in (snapshot,statement_snapshot,trend_snapshot):
                with self.subTest(day=day,fn=fn.__name__):
                    with self.assertRaisesRegex(ValueError,'YYYY-MM-DD'):fn('LUMI',day)
            with self.assertRaisesRegex(ValueError,'YYYY-MM-DD'):
                conditional_value('LUMI',day,80,10,'.1','0','0')
            c=reports('LUMI','2022-03-01')
            c['market_analysis']['as_of']=day
            with self.assertRaisesRegex(ValueError,'YYYY-MM-DD'):reference(c)
            with self.assertRaisesRegex(ValueError,'YYYY-MM-DD'):
                valuation_snapshot(c['market_analysis'],c['financial_statements'],c['financial_trends'])

    def test_missing_duplicate_calculator_formula_rejected(self):
        for change in (lambda x:x.pop(),lambda x:x.append(copy.deepcopy(x[0]))):
            c=reports('LUMI','2022-03-01');change(c['financial_calculations']['calculations'])
            with self.assertRaisesRegex(ValueError,'formula inventory'):reference(c)

    def test_result_identity_and_request_hash_rejected(self):
        for change in (lambda x:x['result'].update(status='error'),
                       lambda x:x['result'].update(formula_id='K99'),
                       lambda x:x['result'].update(request_id='other'),
                       lambda x:x['request']['context'].update(entity='MORW')):
            c=reports('LUMI','2022-03-01');change(c['financial_calculations']['calculations'][0])
            with self.assertRaisesRegex(ValueError,'calculator contract'):reference(c)

    def test_nonfinite_financial_values_rejected(self):
        for value in ('NaN','Infinity',True):
            for location in ('calculator','trend','statement'):
                c=reports('LUMI','2022-03-01')
                if location=='calculator':c['financial_calculations']['calculations'][0]['result']['results'][0]['value']=value
                elif location=='trend':c['financial_trends']['annual'][-1]['amounts']['fcf']=value
                else:c['financial_statements']['groups']['income']['rows'][0]['values'][-1]=value
                with self.subTest(location=location,value=value):
                    with self.assertRaises(ValueError):reference(c)

    def test_consistent_but_wrong_calculator_and_trend_rejected(self):
        c=reports('LUMI','2022-03-01')
        calc=next(x for x in c['financial_calculations']['calculations'] if x['formula_id']=='K03')
        calc['result']['results'][0]['value']='0.9'
        a=c['financial_trends']['annual'][-1]
        a['guarded_engine_raw']['K03']='0.9';a['ratios']['gross_margin']='90.00'
        with self.assertRaisesRegex(ValueError,'Calculator/statement mismatch'):reference(c)

    def test_disclosure_history_and_missing_status_rejected(self):
        c=reports('LUMI','2022-03-01')
        c['financial_statements']['periods'][0]['published']='2099-01-01'
        c['financial_trends']['annual'][0]['published']='2099-01-01'
        with self.assertRaisesRegex(ValueError,'period mismatch'):reference(c)
        c=reports('LUMI','2022-03-01')
        for key in ('financial_calculations','financial_trends','financial_statements'):c[key]['status']='not_disclosed'
        with self.assertRaisesRegex(ValueError,'undisclosed data mismatch'):reference(c)

    def test_diagnostic_rejects_nonfinite_reference_value(self):
        r=reference(reports('LUMI','2022-03-01'))
        r['metrics']['fcf']['value']='NaN'
        with self.assertRaisesRegex(ValueError,'Nonfinite'):
            diagnose('FCF 68백만 가상 달러',r)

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
