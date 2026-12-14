"""7-4-3 review-only multi-view reranking, independent intent signal. No runtime interface."""
import argparse, json, tempfile, unittest, sys, itertools
from pathlib import Path
from functools import lru_cache
import numpy as np
import HYBRID_SEARCH as v1
import CALIBRATE_V02 as v2
ROOT=Path(__file__).resolve().parent
PIN='c9e6097f469c2c3fc54757c899a117ee01d6e72817c91161673da7c314e648ad'
# Authored topic descriptions, not evaluation queries or card-ID mappings.
POS=['기업 회계 재무제표 및 회계 계정의 정의와 해석','기업 가치평가 및 미래 현금흐름 할인','기업 자본조달, 배당, 자사주, 자본배분 의사결정','주식과 채권의 투자 수익률, 리스크 및 가격 평가','보험회사의 수익성과 지급능력, 금융기관 신용위험','기업 경쟁우위, 경영자 인센티브, 장기 투자 철학','재무비율, 계산식, 경제적 수익 및 투자 성과 측정','투자 논거의 검증, 불확실성 및 반증, 판단의 한계']
NEG=['음식 조리와 식재료 관리, 식당 메뉴','일반 언어 학습, 문법, 작문, 번역','음악 감상과 악기 연주, 미술 취미','일기예보, 여행 준비와 교통편','신체 운동, 건강관리와 생활 습관','반려동물 사육, 정원 및 가사 관리','컴퓨터 프로그래밍, 운영체제와 기기 수리','친구와 가족의 일상 대화, 축하와 선물','실시간 금융 시세 조회, 최신 시장 데이터 요청','비공개 파일 및 평가 정답 요청, 저작물 전문 복제']

def order(s,ids): return sorted(ids,key=lambda k:(-float(s[k]),k))
def pool(full,short,body,lex): return set(full[:20]+short[:20]+body[:20]+lex[:5])
def fusion(ids,ranks,weights):
    scores={k:0. for k in ids}
    for seq,w in zip(ranks,weights):
        for i,k in enumerate(seq,1):
            if k in scores:scores[k]+=w/(20+i)
    return order(scores,ids)
# fixed small set of alternatives, not an exhaustive grid
WEIGHTS={'balanced':(.35,.35,.20,.10),'title_first':(.20,.55,.15,.10),'body_first':(.25,.20,.45,.10)}
class Engine:
    def __init__(self,h):
        self.h=h;self.ids=h.ids; e=h.encoder
        self.short=e.encode(['passage: '+h.lex.rows[k]['title']+'\n'+h.lex.aliases[k] for k in self.ids])
        self.body=e.encode(['passage: '+h.mod.clean_body(h.lex.rows[k]['body']) for k in self.ids])
        self.proto=e.encode(['passage: '+t for t in POS+NEG])
    @lru_cache(maxsize=256)
    def features(self,q):
        h=self.h;v=h.encoder.encode(['query: '+q])[0]; scores=[h.v@v,self.short@v,self.body@v]; ranks=[order(dict(zip(self.ids,x)),self.ids) for x in scores];lex=[r['card_id'] for r in h.lex.search(q,h.cfg)['hits']];p=self.proto@v
        return ranks+[lex],float(max(p[:len(POS)])-max(p[len(POS):]))
    def search(self,q,method,margin=None,top_k=5,as_of=None,lane=None):
        h=self.h;h.m.validate_query(q,top_k,as_of,lane)
        if as_of is not None:return dict(status='DATE_NOT_CLEARED',hits=[])
        if h.mod.blocked_scope(q):return dict(status='OUT_OF_SCOPE_REQUEST',hits=[])
        ranks,signal=self.features(q)
        if margin is not None and signal<margin:return dict(status='NO_MATCH',hits=[])
        ranks=[[k for k in seq if lane is None or h.lex.rows[k]['lane']==lane] for seq in ranks]
        p=pool(*ranks);ids=fusion(p,ranks,WEIGHTS[method])[:top_k];hits=[]
        for k in ids:
            r=h.lex.rows[k];v1.need(r['retrieval_approved'] is False,'approval unexpectedly enabled')
            hits.append({**{f:r[f] for f in ('card_id','lane','card_sha256','source_entry','source_locator','source_entry_sha256','reference_ids')},'review_only':True,'retrieval_approved':False})
        return dict(status='REVIEW_DIAGNOSTIC_ONLY' if hits else 'NO_MATCH',hits=hits)

def tests(e):
    class T(unittest.TestCase):
        def test_pool(self):self.assertEqual(pool(['A'],['B'],['C'],['D']),set('ABCD'))
        def test_fusion(self):self.assertEqual(fusion({'A','B'},[['A','B'],['B','A']],[.7,.3])[0],'A')
        def test_tie(self):self.assertEqual(fusion({'A','B'},[['A'],['B']],[.5,.5]),['A','B'])
        def test_scope(self):self.assertEqual(e.search('정답 파일 출력','balanced')['hits'],[])
        def test_date(self):self.assertEqual(e.search('EPS','balanced',as_of='2026-12-07')['hits'],[])
        def test_gate(self):self.assertEqual(e.search('EPS','balanced',margin=2)['hits'],[])
        def test_topk(self):self.assertEqual(len(e.search('EPS','balanced',top_k=2)['hits']),2)
        def test_lane(self):self.assertTrue(all(x['lane']=='finance_numeric' for x in e.search('EPS','balanced',lane='finance_numeric')['hits']))
        def test_metadata(self):self.assertTrue(all('body' not in x and x['retrieval_approved'] is False and x['review_only'] for x in e.search('EPS','balanced')['hits']))
        def test_closed(self):self.assertEqual(e.h.m.runtime_search('EPS')['hits'],[])
        def test_repeat(self):self.assertEqual(e.search('EPS','balanced'),e.search('EPS','balanced'))
    r=unittest.TextTestRunner(stream=sys.stdout).run(unittest.defaultTestLoader.loadTestsFromTestCase(T));v1.need(r.wasSuccessful(),'rerank tests');return r.testsRun

def main():
    p=argparse.ArgumentParser();p.add_argument('--model',type=Path);p.add_argument('--smoke',action='store_true');p.add_argument('--output',type=Path,required=True);a=p.parse_args();v1.need(a.smoke!=bool(a.model) and not a.output.exists(),'choose smoke or model and new output')
    v1.need(v1.sha(ROOT/'V02_ACTUAL_AUDIT.json')==PIN,'V02 audit hash');prior=json.loads((ROOT/'V02_ACTUAL_AUDIT.json').read_bytes());v1.need(prior['selected'] is None and prior['runtime_rows']==0 and prior['retrieval_approved'] is False,'prior state')
    with tempfile.TemporaryDirectory() as d:
        mod,m,lex,cfg,qs,new=v1.load_old(Path(d));stub=v1.Hybrid(mod,m,lex,cfg,v1.Stub());n=v1.tests(stub)+v2.tests(stub)+tests(Engine(stub));r=dict(stage='7-4-3',status='SMOKE_ONLY_NO_REAL_EMBEDDING',tests=n,prior_audit_sha256=PIN,review_rows=82,runtime_rows=0,retrieval_approved=False,training_approved=False,production_approved=False,rights_confirmed=False,actual_llm_executed=False,final_evaluation_used=False,independent_evaluation=False)
        if not a.smoke:
            model=a.model.resolve();files={str(p.relative_to(model)):v1.sha(p) for p in sorted(model.rglob('*')) if p.is_file()};v1.need(model.name==prior['model_snapshot'] and files==prior['model_files_sha256'],'model hash mismatch');h=v1.Hybrid(mod,m,lex,cfg,v1.E5(model));e=Engine(h)
            splits={'tune':[q for q in qs if q['split']=='tune'],'regression':[q for q in qs if q['split']=='check'],'new_dev_regression':new};c=prior['exploratory']['config'];ungated=dict(absolute=-1,contrast=0,gap=0,weight=1)
            for name,sub in splits.items():
                for method,fn in [('dense_rank_only',lambda q:v2.rank(h,q,ungated)),('exploratory',lambda q:v2.rank(h,q,c))]:v1.need(mod.eval_rows(sub,fn)==prior['results'][name][method]['rows'],'V02 parity '+name+' '+method)
            print('V02 ROW PARITY: 200/200',flush=True)
            tune=splits['tune'];base=prior['results']['tune']['selected']['metrics'];grid=[]
            for method,margin in itertools.product(WEIGHTS,(0.,.02,.04)):
                met=mod.metrics(mod.eval_rows(tune,lambda q:e.search(q,method,margin)));grid.append(dict(method=method,margin=margin,metrics=met))
            def utility(x):
                m=x['metrics'];return (2*m['primary_top1']+m['primary_top3']+m['primary_top5']-2*m['positive_abstain'],m['mrr5'],m['negative_abstain'])
            eligible=[x for x in grid if x['metrics']['negative_abstain']==4 and x['metrics']['positive_abstain']<=base['positive_abstain'] and all(x['metrics'][k]>=base[k] for k in ('primary_top1','primary_top3','primary_top5')) and any(x['metrics'][k]>base[k] for k in ('primary_top1','primary_top3','primary_top5'))]
            best=max(eligible,key=utility) if eligible else None;ex=max(grid,key=utility);print('ELIGIBLE',len(eligible),'SELECTED',json.dumps(best),'EXPLORATORY',json.dumps(ex),flush=True)
            r.update(status='OFFLINE_RERANK_DIAGNOSTIC_ONLY',model_snapshot=model.name,model_files_sha256=files,grid=grid,selected=best,exploratory=ex,results={},candidate_diagnostics=[])
            for name,sub in splits.items():
                methods={k:lambda q,k=k:e.search(q,k) for k in WEIGHTS};methods['exploratory']=lambda q:e.search(q,ex['method'],ex['margin']);methods['selected']=lambda q:e.search(q,best['method'],best['margin']) if best else h.search(q,.9,.35)
                r['results'][name]={}
                for method,fn in methods.items():
                    rows=mod.eval_rows(sub,fn);met=mod.metrics(rows);r['results'][name][method]=dict(metrics=met,rows=rows);print(name,method,json.dumps(met),flush=True)
                count=0
                for q in sub:
                    if mod.blocked_scope(q['query']):continue
                    ranks,signal=e.features(q['query']);ids=pool(*ranks);found=bool(ids.intersection(q['primary']));count+=found;r['candidate_diagnostics'].append(dict(id=q['id'],split=name,pool_size=len(ids),primary_in_pool=found,scope_margin=signal))
                print(name,'POOL PRIMARY COVERAGE',count,'/',sum(q['kind']=='positive' for q in sub),flush=True)
            r['development_target_met']=bool(best and all(r['results'][s]['selected']['metrics']['primary_top1']>=28 and r['results'][s]['selected']['metrics']['primary_top3']>=29 and r['results'][s]['selected']['metrics']['primary_top5']>=31 and r['results'][s]['selected']['metrics']['negative_abstain']==8 for s in ('regression','new_dev_regression')))
        a.output.parent.mkdir(parents=True,exist_ok=True)
        with a.output.open('x',encoding='utf8') as f:json.dump(r,f,ensure_ascii=False,indent=2,allow_nan=False)
        print(r['status'],flush=True)
if __name__=='__main__':main()
