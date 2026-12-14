import copy,json,tempfile,unittest
from SCHOOL_GAME import SchoolGame
from independent_mentors import messages_for,analyze_independent,validate,HEADINGS
from compact_context import compact_reports
from test_independent_mentors import Fake
class CompactTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.g=SchoolGame(self.t.name);self.s=self.g.create('demo');self.g.begin(self.s,'demo');self.c=self.g.llm_case(self.s)
 def test_source_preservation_and_shared_payload(self):
  c=self.c;original=copy.deepcopy(c);a=messages_for(c,'buffett');b=messages_for(c,'shadow',retry=True);self.assertEqual(a[1],b[1]);self.assertEqual(c,original);p=json.loads(a[1]['content'].splitlines()[0]);self.assertEqual(p['확인된 상황 및 가상자료'],c['mentor_event_facts']);self.assertNotIn(c['statement_fact'],a[1]['content']);self.assertIn('전체 재무제표는 게임 화면',p['공개 재무 범위']);self.assertIn('FCF 63.00',p['계산된 핵심 재무 추세']);self.assertIn('이자보상배율 17.08배',p['계산된 핵심 재무 추세']);self.assertIn('실제 내재가치·안전마진 미산출',p['가치평가 상태'])
 def test_decision_first_and_caps(self):
  f=Fake(repeat=True);r=analyze_independent(f,self.c);self.assertEqual([x[2]['max_new_tokens'] for x in f.calls],[256,320,256,320]);self.assertEqual(len({x[0][1]['content'] for x in f.calls}),1);self.assertFalse(r['opposition']['passed']);self.assertEqual(HEADINGS['shadow'][0],'투자 의견');self.assertEqual(r['source_fact_snapshots']['statement_fact'],self.c['statement_fact']);self.assertEqual(r['financial_statements'],self.c['financial_statements']);self.assertEqual(r['mentors']['shadow']['generation_attempts'][0]['prompt_audit']['messages'],f.calls[2][0])
 def test_all_plans_scope_and_no_future(self):
  n=0
  for mode in ('demo','short','full'):
   s=self.g.create(mode);self.g.begin(s,mode)
   for i,event in enumerate(s['plan']):
    s.update(event_index=i,day=event['day']);c=self.g.llm_case(s);p=compact_reports(c);self.assertEqual(messages_for(c,'buffett')[1],messages_for(c,'shadow')[1]);self.assertTrue(all(r['published']<=c['rag_as_of'] for r in c['financial_trends']['annual']));self.assertNotIn('공개 연도별 전체 재무제표',p);n+=1
  self.assertEqual(n,85)
 def test_no_disclosure_fund(self):
  c=copy.deepcopy(self.c);c['financial_statements']['status']=c['financial_trends']['status']='not_applicable';c['valuation_analysis']['status']='not_applicable';p=compact_reports(c);self.assertNotIn('계산된 핵심 재무 추세',p);self.assertIn('적용 불가',p['가치평가 상태'])
 def test_future_and_scope_tamper(self):
  for change in (lambda c:c['financial_trends'].update(symbol='BAD'),lambda c:c['financial_trends']['annual'][-1].update(published='2099-01-01'),lambda c:c['valuation_analysis'].update(actual_intrinsic_value='1')):
   c=copy.deepcopy(self.c);change(c)
   with self.assertRaises(ValueError):compact_reports(c)
 def test_missing_growth_not_made_up(self):
  c=copy.deepcopy(self.c);c['financial_trends']['year_over_year'][-1]['growth_pct']['fcf']=None;self.assertIn('FCF 변화액 3.00, 성장률 미산출',compact_reports(c)['계산된 핵심 재무 추세'])
