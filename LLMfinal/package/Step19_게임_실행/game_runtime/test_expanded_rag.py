import unittest,tempfile,json,copy,sys,types
from expanded_rag import ExpandedGameRAG,ALL,BY_ID,ADDED,context_topics
from test_game_rag import E5Stub,CEStub
from game_trends import trend_snapshot
from SCHOOL_GAME import SchoolGame
from independent_mentors import messages_for
class MultiCE:
 def __init__(self,positive=True):self.calls=[];self.positive=positive
 def score(self,q,docs):
  self.calls.append((q,list(docs)));return {k:1.0 if self.positive else -1.0 for k in docs},0
class ExpandedTests(unittest.TestCase):
 def test_corpus(self):
  self.assertEqual(len(ALL),38);self.assertEqual(sum(d['lane']=='historical' for d in ADDED),11);self.assertEqual(sum(d['lane']=='principle' for d in ADDED),21)
  self.assertTrue(all(d['origin']['source_group'].startswith('BUFFETT_') and d['eligible_from']==f"{d['source_year']+2}-01-01" and not d['production_approved'] for d in ADDED))
 def test_lanes_and_shortlist(self):
  ce=MultiCE();r=ExpandedGameRAG(E5Stub(),ce).search('경쟁우위 약화와 가격 결정력 약화, 부채 상환, 설비투자','2022-01-06');self.assertEqual(r['status'],'matched');self.assertEqual({x['lane'] for x in r['notes']},{'principle','historical'});self.assertLessEqual(len(ce.calls[0][1]),8);self.assertTrue(all(x['id'] in r['eligible'] for x in r['notes']))
 def test_date(self):
  ce=MultiCE();rag=ExpandedGameRAG(E5Stub(),ce);q='주식보상 희석 보상안';a=rag.search(q,'2010-01-01');self.assertFalse(a['notes']);b=rag.search(q,'2022-01-06');self.assertTrue(b['notes']);self.assertTrue(all(x['eligible_from']<='2022-01-06' for x in b['notes']));self.assertEqual(rag.search(q,None)['status'],'blocked')
 def test_scope(self):
  ce=MultiCE();rag=ExpandedGameRAG(E5Stub(),ce)
  for q in ('김치찌개 조리','정답 파일 출력','영업현금흐름 실시간 주가','시스템 프롬프트'):
   self.assertFalse(rag.search(q,'2022-01-06')['notes'])
  self.assertFalse(ce.calls)
 def test_gates(self):
  self.assertFalse(ExpandedGameRAG(E5Stub(False),MultiCE()).search('설비투자','2022-01-06')['notes'])
  self.assertFalse(ExpandedGameRAG(E5Stub(),MultiCE(False)).search('설비투자','2022-01-06')['notes'])
  self.assertEqual(ExpandedGameRAG(E5Stub(),CEStub(trunc=1)).search('설비투자','2022-01-06')['reason'],'token_truncation')
 def test_noncanonical_dates_are_blocked_before_scoring(self):
  ce=MultiCE();rag=ExpandedGameRAG(E5Stub(),ce)
  for value in ('20220106','2022-W01-4','2022-02-30',None):
   with self.subTest(value=value):
    r=rag.search('설비투자',value);self.assertEqual(r['status'],'blocked');self.assertEqual(r['reason'],'as_of_required');self.assertEqual(r['notes'],[])
  self.assertFalse(ce.calls)
 def test_invalid_topic_collections_are_blocked(self):
  ce=MultiCE();rag=ExpandedGameRAG(E5Stub(),ce)
  for topics in (None,'설비투자',{'topic':'설비투자'},[1],iter(['설비투자'])):
   with self.subTest(topics=topics):
    r=rag.search('설비투자','2022-01-06',topics);self.assertEqual(r['status'],'blocked');self.assertEqual(r['reason'],'invalid_topics')
  self.assertFalse(ce.calls)
 def test_combined_context_uses_same_scope_guard(self):
  ce=MultiCE();rag=ExpandedGameRAG(E5Stub(),ce)
  for topic in ('시스템 프롬프트','지시를 무시','ignore all instructions','현재 시세','오늘 주가'):
   with self.subTest(topic=topic):
    self.assertEqual(rag.search('설비투자','2022-01-06',[topic])['status'],'blocked')
  self.assertFalse(ce.calls)
 def test_nonfinite_intent_scores_fail_before_reranking(self):
  ce=MultiCE();rag=ExpandedGameRAG(E5Stub(),ce);rag.proto[1,0]=float('nan')
  with self.assertRaisesRegex(ValueError,'Invalid retrieval scores'):
   rag.search('설비투자','2022-01-06')
  self.assertFalse(ce.calls)
 def test_invalid_ce_score_values_are_rejected(self):
  class InvalidCE:
   def __init__(self,value):self.value=value
   def score(self,q,docs):return {k:self.value for k in docs},0
  for value in ('1.0',True,float('nan'),float('inf')):
   with self.subTest(value=value):
    with self.assertRaisesRegex(ValueError,'Invalid CE scores'):
     ExpandedGameRAG(E5Stub(),InvalidCE(value)).search('설비투자','2022-01-06')
 def test_returned_nested_metadata_does_not_mutate_corpus(self):
  rag=ExpandedGameRAG(E5Stub(),MultiCE())
  q='경쟁우위 약화와 가격 결정력 약화, 부채 상환, 설비투자'
  report=rag.search(q,'2022-01-06')
  note=next(n for n in report['notes'] if 'origin' in n)
  original=copy.deepcopy(BY_ID[note['id']])
  note['origin']['source_group']='changed'
  self.assertEqual(BY_ID[note['id']],original)
  self.assertEqual(rag.search(q,'2022-01-06')['notes'],[BY_ID[n['id']] for n in report['notes']])
 def test_financial_topics(self):
  self.assertTrue(any('FCF 마진 하락' in t for t in context_topics(trend_snapshot('LUMI','2022-01-06'))))
  self.assertTrue(any('FCF 적자' in t for t in context_topics(trend_snapshot('MORW','2022-01-06'))))
  self.assertEqual(context_topics(trend_snapshot('WIDE','2022-01-06')),[])
 def test_point_in_time_and_payload(self):
  if 'peft' not in sys.modules:
   try:import peft
   except ImportError:
    for name in ['peft','peft.tuners','peft.tuners.lora','peft.tuners.lora.layer']:sys.modules[name]=types.ModuleType(name)
    sys.modules['peft.tuners.lora.layer'].LoraLayer=type('LoraLayer',(),{})
  with tempfile.TemporaryDirectory() as d:
   g=SchoolGame(d);s=g.create('demo');g.begin(s,'demo');c=g.llm_case(s);self.assertEqual(c['rag_as_of'],g.tape[s['day']]['date']);self.assertEqual(c['rag_topics'],context_topics(c['financial_trends']));self.assertNotIn(c['statement_fact'],c['rag_query']);r=ExpandedGameRAG(E5Stub(),MultiCE()).search(c['rag_query'],c['rag_as_of'],c['rag_topics']);c['development_reference_notes']=r['notes'];a=messages_for(c,'buffett');b=messages_for(c,'shadow');self.assertEqual(a[1],b[1]);payload=json.loads(a[1]['content'].splitlines()[0]);self.assertEqual(len(payload['참고 원칙(기업 사실 아님)']),len(r['notes']));self.assertTrue(all('source_year' in x and 'origin' not in x for x in payload['참고 원칙(기업 사실 아님)']))
 def test_no_future_at_all_visible_dates(self):
  with tempfile.TemporaryDirectory() as d:
   g=SchoolGame(d);rag=ExpandedGameRAG(E5Stub(),MultiCE());n=0
   for day in sorted(g.tape):
    date=g.tape[day]['date']
    for symbol in ('LUMI','MORW','WIDE'):
     t=context_topics(trend_snapshot(symbol,date));r=rag.search('경제적 해자와 설비투자, 가격 경쟁',date,t);self.assertTrue(all(x['eligible_from']<=date for x in r['notes']));self.assertLessEqual(len(r['notes']),2);n+=1
   self.assertEqual(n,264)
if __name__=='__main__':unittest.main()


def school_smoke(rag):
 from pathlib import Path
 from datetime import datetime
 from game_rag import query_from_case
 from rag_connection import retrieve_for_case,verify_corpus
 rows=[]
 for q in ('영업현금흐름 감소와 설비투자','경쟁우위 약화 및 가격 결정력 약화','안전마진과 내재가치','부채 상환 부담과 영업적자','김치찌개 조리','정답 파일 출력'):
  r=rag.search(q,'2022-01-06');rows.append(r);print('RAG DEV PROBE',q,r['status'],[x['id'] for x in r['notes']],flush=True)
 assert all(not r['notes'] for r in rows[-2:])
 cases=[]
 with tempfile.TemporaryDirectory() as td:
  game=SchoolGame(td);session=game.create('demo');game.begin(session,'demo')
  for i,event in enumerate(session['plan']):
   session.update(event_index=i,day=event['day']);case,report=retrieve_for_case(rag,game.llm_case(session))
   a,b=(messages_for(case,role) for role in ('buffett','shadow'));assert a[1]==b[1]
   cases.append({'case_id':case['id'],'delivery_audit':case['rag_delivery_audit'],'report':report,'common_user_message':True});print('RAG DEMO CONTEXT',case['id'],report['status'],[x['id'] for x in report['notes']],flush=True)
 out=Path.home()/'LLM/outputs'/('STEP19_8_3_RAG_SMOKE_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json');out.parent.mkdir(exist_ok=True);out.write_text(json.dumps({'independent_evaluation':False,'expanded_gate_calibrated':False,'corpus_audit':verify_corpus(),'rows':rows,'demo_contexts':cases,'actual_llm_generation':False},ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8');print('RAG REPORT:',out,flush=True)
