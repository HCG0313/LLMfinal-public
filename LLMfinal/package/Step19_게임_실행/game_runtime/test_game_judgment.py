"""Local contract checks and optional real school generation diagnostic."""
import hashlib,json,tempfile,unittest,sys
from pathlib import Path
from datetime import datetime
from game_judgment import explicit_metrics,assess_pair
from game_finance import snapshot
from investment_opinions import build_opinion_messages
from game_rag import BY_ID

class Tests(unittest.TestCase):
 def setUp(self):
  self.report=snapshot('LUMI','2022-03-01');self.case={'id':'TEST','company':'한빛반도체','title':'현금 창출','facts':['매출 증가'], 'unknowns':['지속 여부'],'financial_calculations':self.report,'development_reference_notes':[BY_ID['D01']],'judgment_contract':'game_judgment_dev_v1'}
 def test_exact(self):
  x=explicit_metrics('영업이익률 17.16%와 단순 FCF 68.00백만 가상 달러',self.report);self.assertEqual((x['matched'],x['review_flags']),(2,0))
 def test_wrong(self):
  x=explicit_metrics('영업이익률은 18%입니다.',self.report);self.assertEqual(x['status'],'review_difference');self.assertEqual(x['review_flags'],1)
 def test_negative(self):
  x=explicit_metrics('영업이익률 −1.79%, 단순 FCF -118백만 가상 달러',snapshot('MORW','2022-03-01'));self.assertEqual(x['matched'],2)
 def test_unlabeled_not_proof(self):self.assertEqual(explicit_metrics('17.16%입니다.',self.report)['status'],'no_explicit_metric_detected')
 def test_different_unit_not_interpreted(self):self.assertEqual(explicit_metrics('FCF 6800만 달러',self.report)['status'],'no_explicit_metric_detected')
 def test_no_finance(self):self.assertEqual(explicit_metrics('영업이익률 17.16%',snapshot('WIDE','2022-03-01'))['status'],'not_applicable')
 def test_pair(self):
  r=assess_pair({'mentors':{'buffett':{'raw_answer':'영업이익률 17.16%'},'shadow':None}},self.case,{'status':'matched','notes':[BY_ID['D01']]});self.assertEqual(r['roles']['buffett']['matched'],1);self.assertEqual(r['roles']['shadow']['status'],'missing_output');self.assertFalse(r['semantic_correctness_verified']);self.assertFalse(r['production_approved'])
 def test_common_prompt(self):
  b=build_opinion_messages(self.case,'buffett',reason='사용자 의견');s=build_opinion_messages(self.case,'shadow',reason='사용자 의견',buffett_view='가상 의견',required_choice='B')
  def payload(x):return json.loads(x[1]['content'].split('\n현재 사실만')[0])
  for k in ('facts','unknowns','development_reference_notes','learner_reason'):self.assertEqual(payload(b)[k],payload(s)[k])
  self.assertIn('지표 이름과 수치·단위를 그대로',b[0]['content']);self.assertIn('learner_reason은 사용자 의견',s[0]['content']);self.assertIn('버핏의 주장은 검토 대상',s[0]['content']);self.assertIn('현금 창출',b[0]['content']);self.assertIn('확인 조건',s[0]['content'])
 def test_no_match_prompt(self):
  self.case['development_reference_notes']=[];b=build_opinion_messages(self.case,'buffett');self.assertNotIn('development_reference_notes',b[1]['content']);self.assertIn('수치를 만들지 않는다',b[0]['content'])
 def test_display_values_for_all(self):
  for symbol in ['LUMI','MORW']:
   for date in ['2020-02-21','2021-03-01','2022-03-01']:
    r=snapshot(symbol,date)
    if r['status']!='ok':continue
    for c in r['calculations']:
     if c['formula_id']=='K01':continue
     x=explicit_metrics(c['label']+' '+c['display'],r);self.assertEqual(x['matched'],1,(symbol,date,c))

def school_smoke(service,arm):
 from SCHOOL_GAME import SchoolGame
 # Familiar train catalog situations only. Not held out; no learning.
 rows=[]
 with tempfile.TemporaryDirectory() as d:
  game=SchoolGame(Path(d))
  for cid,day in [('SH17',3),('SH28',40),('SH41',8)]:
   assert game.catalog[cid]['split']=='train'
   s=game.create('short');s.update(phase='debate',plan=[{'kind':'shareholder','case_id':cid,'day':day}],event_index=0,day=day)
   case=game.llm_case(s)
   try:
    result=service.analyze(case,response_format='problem_opinion');rows.append({'case_id':cid,'case':case,'result':result});print('SMOKE CASE',cid,'GENS',result['actual_llm_generations'],'OPPOSITION',result['opposition']['passed'],flush=True)
   except Exception as e:rows.append({'case_id':cid,'case':case,'error':str(e)});print('SMOKE ERROR',cid,str(e),flush=True)
 out=Path.home()/'LLM/outputs'/('STEP17_JUDGMENT_SMOKE_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json');out.parent.mkdir(exist_ok=True)
 summary={'scope':'familiar_game_train_catalog_diagnostic','arm':arm,'semantic_correctness_verified':False,'production_approved':False,'held_corpus_used':False,'cases':len(rows),'pair_pass':sum(bool(x.get('result',{}).get('opposition',{}).get('passed')) and x.get('result',{}).get('actual_llm_generations',0)>=2 for x in rows),'rows':rows}
 out.write_text(json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8');print('JUDGMENT SMOKE PAIRS:',summary['pair_pass'],'/',len(rows));print('JUDGMENT REPORT:',out);print('JUDGMENT REPORT SHA256:',hashlib.sha256(out.read_bytes()).hexdigest());
 if summary['pair_pass']!=len(rows):raise SystemExit(1)
if __name__=='__main__':unittest.main(verbosity=2)
