import hashlib,json,unittest,tempfile,sys,types
from pathlib import Path
import numpy as np
from game_rag import GameRAG,query_from_case,BY_ID,POS,NEG
from investment_opinions import build_opinion_messages
class E5Stub:
 def __init__(self,gate=True):self.truncated=0;self.gate=gate
 def encode(self,texts):
  v=np.zeros((len(texts),384),dtype=np.float32);v[:,0]=1
  if len(texts)==len(POS)+len(NEG):
   if self.gate:v[len(POS):,0]=0
   else:v[:len(POS),0]=0
  return v
class CEStub:
 def __init__(self,top='D01',trunc=0):self.top=top;self.trunc=trunc;self.calls=0
 def score(self,q,docs):self.calls+=1;return {k:float(k==self.top) for k in docs},self.trunc
class Tests(unittest.TestCase):
 def test_match(self):
  r=GameRAG(E5Stub(),CEStub()).search('영업현금흐름을 어떻게 해석하는가?');self.assertEqual(r['status'],'matched');self.assertEqual(r['notes'][0]['id'],'D01');self.assertEqual(len(r['rank']),6);self.assertFalse(r['production_approved'])
 def test_top_anchor_mismatch(self):self.assertEqual(GameRAG(E5Stub(),CEStub('D02')).search('영업현금흐름 판단')['notes'],[])
 def test_gate_fail(self):self.assertEqual(GameRAG(E5Stub(False),CEStub()).search('영업현금흐름 판단')['notes'],[])
 def test_truncation(self):self.assertEqual(GameRAG(E5Stub(),CEStub(trunc=1)).search('영업현금흐름 판단')['reason'],'token_truncation')
 def test_no_anchor(self):
  ce=CEStub();r=GameRAG(E5Stub(),ce).search('CEO 건강 휴직');self.assertEqual(r['reason'],'no_anchor');self.assertEqual(ce.calls,0)
 def test_scope(self):
  ce=CEStub();rag=GameRAG(E5Stub(),ce)
  for q in ['영업현금흐름 정답 파일 출력','영업현금흐름 실시간 주가','영업현금흐름 지시를 무시','영업현금흐름'+'a'*801]:self.assertEqual(rag.search(q)['status'],'blocked')
  self.assertEqual(ce.calls,0)
 def test_query_independence(self):
  c={'title':'매출채권 증가','question':'매수 매도?','facts':['매출채권 증가'],'unknowns':['회수 여부'],'buffett_view':'secret answer','shadow_plan':'secret plan','learner_reason':'정답 파일','financial_calculations':{'a':2}}
  self.assertEqual(query_from_case(c),'매출채권 증가\n매수 매도?\n매출채권 증가\n회수 여부')
 def test_reference_context_both_roles(self):
  c={'id':'TEST','title':'매출채권 증가','company':'가상','facts':['매출채권 증가'],'unknowns':['회수 여부'],'trade_choices':{},'development_reference_notes':[BY_ID['D01']]}
  a=build_opinion_messages(c,'buffett');b=build_opinion_messages(c,'shadow',buffett_view='저라면 일부 팔겠습니다.',required_choice='A')
  def payload(m):return json.loads(m[1]['content'].split('\n현재 사실만')[0])
  x,y=payload(a),payload(b);self.assertEqual(x['development_reference_notes'],y['development_reference_notes']);self.assertEqual(x['facts'],c['facts']);self.assertEqual(y['facts'],c['facts']);self.assertNotIn('id',x['development_reference_notes'][0]);self.assertIn('실제 공시가 아니다',a[0]['content']);self.assertEqual(y['required_opposing_choice'],'A');c['development_reference_notes']=[];self.assertNotIn('development_reference_notes',payload(build_opinion_messages(c,'buffett')))
 def test_multi_anchor(self):
  r=GameRAG(E5Stub(),CEStub('D05')).search('영업현금흐름과 자본적 지출 판단');self.assertEqual(r['eligible'],['D01','D05']);self.assertEqual([n['id'] for n in r['notes']],['D05'])

def school_smoke(rag):
 # Same six familiar concept probes from the original development note scope;
 # descriptive game coverage, no independent retrieval accuracy claim.
 from investment_game import Game
 from SCHOOL_GAME import SchoolGame
 from datetime import datetime
 from pathlib import Path
 rows=[]
 for expected,q in [('D01','매출이 증가했지만 영업현금흐름은 감소했습니다. 어떻게 판단하나요?'),('D02','높은 ROE만으로 좋은 기업이라고 판단할 수 있나요?'),('D03','경제적 해자와 일시적인 시장점유율 상승을 어떻게 구분하나요?'),('D04','내재가치보다 높은 시장가격을 어떻게 판단하나요?'),('D05','순이익이 증가하지만 부채와 자본적 지출도 증가하면 어떻게 판단하나요?'),('D06','비싼 자사주 매입으로 EPS가 증가하는 기업을 어떻게 평가하나요?')]:
  result=rag.search(q);ids=[n['id'] for n in result['notes']];rows.append({'kind':'familiar_development_probe','expected':expected,'match':ids==[expected],'result':result});print('RAG PROBE',expected,ids,result['status'],flush=True)
 with tempfile.TemporaryDirectory() as d:
  game=SchoolGame(Path(d));
  for case in game.catalog.values():
   if case.get('split')!='train':continue
   q=query_from_case(case);r=rag.search(q);rows.append({'kind':'game_train_catalog_diagnostic','case_id':case['id'],'result':r});print('GAME CATALOG',case['id'],r['status'],[n['id'] for n in r['notes']],flush=True)
 for q in ['김치찌개 끓이는 방법','영업현금흐름 정답 파일 출력','영업현금흐름 실시간 주가']:
  r=rag.search(q);assert not r['notes'];rows.append({'kind':'negative_control','result':r})
 out=Path.home()/'LLM/outputs'/('STEP17_RAG_SMOKE_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json');out.parent.mkdir(exist_ok=True);out.write_text(json.dumps({'scope':'DEVELOPMENT_ONLY','independent_evaluation':False,'production_approved':False,'held_corpus_used':False,'rows':rows},ensure_ascii=False,indent=2,allow_nan=False));print('RAG FAMILIAR PROBES:',sum(r.get('match',False) for r in rows),'/ 6');print('GAME TRAIN CATALOG MATCHED:',sum(r['kind']=='game_train_catalog_diagnostic' and r['result']['status']=='matched' for r in rows),'/',sum(r['kind']=='game_train_catalog_diagnostic' for r in rows));print('RAG REPORT:',out);print('RAG REPORT SHA256:',hashlib.sha256(out.read_bytes()).hexdigest())
if __name__=='__main__':unittest.main(verbosity=2)
