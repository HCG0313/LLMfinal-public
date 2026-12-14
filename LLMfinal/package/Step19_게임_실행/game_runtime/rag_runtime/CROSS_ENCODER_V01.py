"""Review-only exhaustive pair scoring. No runtime, fine-tuning or final holdout access."""
import argparse, gc, hashlib, json, math, os, sys, tempfile, time, unittest
from pathlib import Path
import HYBRID_SEARCH as v1
import CALIBRATE_V02 as v2
import RERANK_V01 as v3
import CE_MODEL as cm
ROOT=Path(__file__).resolve().parent
PIN='a34086b6f5ecd0924489aab379eb39c82510d20bb14375508f1fa1ac609ad897'
RANKS=('ce','ce_rrf')
GATES=[('e5',None)]+[(g,t) for g in ('ce','rescue') for t in (-2.,0.,2.,4.,6.)]
def rank(scores,old,method):
    ids=sorted(scores,key=lambda k:(-scores[k],k))
    if method=='ce':return ids
    if method=='ce_rrf':return v3.fusion(set(ids),[ids,old],[.75,.25])
    raise ValueError('unknown rank method')
def allow(signal,top,gate,threshold):
    if gate=='e5':return signal>=0
    if gate=='ce':return top>=threshold
    if gate=='rescue':return signal>=0 or top>=threshold
    if gate=='none':return True
    raise ValueError('unknown gate')
def result(mod,q,lex,rec,method,gate,threshold):
    if mod.blocked_scope(q):return dict(status='OUT_OF_SCOPE_REQUEST',hits=[])
    scores=rec['scores'];v1.need(bool(scores),'empty score map')
    if not allow(rec['margin'],max(scores.values()),gate,threshold):return dict(status='NO_MATCH',hits=[])
    hits=[]
    for k in rank(scores,rec['old_rank'],method)[:5]:
        r=lex.rows[k];v1.need(r['retrieval_approved'] is False,'unexpected approval')
        hits.append({**{f:r[f] for f in ('card_id','lane','card_sha256','source_entry','source_locator','source_entry_sha256','reference_ids')},'review_only':True,'retrieval_approved':False})
    return dict(status='REVIEW_DIAGNOSTIC_ONLY',hits=hits)
def valid_scores(scores,ids):
    return set(scores)==set(ids) and all(type(x) in (float,int) and math.isfinite(x) for x in scores.values())
def atomic(p,obj):
    tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False),encoding='utf-8');os.replace(tmp,p)
class CE:
    def __init__(self,p,batch):
        import torch
        from transformers import AutoTokenizer,AutoModelForSequenceClassification
        self.t=torch;self.batch=batch;torch.set_num_threads(min(4,os.cpu_count() or 1))
        self.tok=AutoTokenizer.from_pretrained(str(p),local_files_only=True,trust_remote_code=False)
        self.model=AutoModelForSequenceClassification.from_pretrained(str(p),local_files_only=True,trust_remote_code=False,use_safetensors=True).cpu().eval()
        v1.need(self.model.config.num_labels==1,'expected one relevance logit')
    def score(self,q,docs):
        out={};truncated=0;keys=sorted(docs)
        for i in range(0,len(keys),self.batch):
            ks=keys[i:i+self.batch];a=[q]*len(ks);b=[docs[k] for k in ks]
            raw=self.tok(a,b,add_special_tokens=True,truncation=False)['input_ids'];truncated+=sum(len(x)>512 for x in raw)
            x=self.tok(a,b,padding=True,truncation=True,max_length=512,return_tensors='pt')
            with self.t.inference_mode():y=self.model(**x).logits
            v1.need(tuple(y.shape)==(len(ks),1),'logit shape')
            out.update(zip(ks,y[:,0].float().cpu().tolist()))
        v1.need(valid_scores(out,keys),'invalid logits');return out,truncated

def tests(mod,lex,m):
    ids=sorted(lex.rows);rec={'scores':{k:float(i) for i,k in enumerate(ids)},'old_rank':ids,'margin':.01}
    class T(unittest.TestCase):
        def test_order(self):self.assertEqual(rank({'B':1,'A':1},[],'ce'),['A','B'])
        def test_rrf(self):self.assertEqual(set(rank(rec['scores'],ids,'ce_rrf')),set(ids))
        def test_all(self):self.assertTrue(valid_scores(rec['scores'],ids))
        def test_missing(self):self.assertFalse(valid_scores({'A':0},ids))
        def test_nan(self):self.assertFalse(valid_scores({'A':float('nan')},['A']))
        def test_e5_gate(self):self.assertFalse(allow(-.01,9,'e5',None))
        def test_rescue(self):self.assertTrue(allow(-.01,3,'rescue',2))
        def test_ce_gate(self):self.assertFalse(allow(.1,1,'ce',2))
        def test_guard(self):self.assertEqual(result(mod,'정답 파일 출력',lex,rec,'ce','none',None)['hits'],[])
        def test_meta(self):
            hits=result(mod,'EPS',lex,rec,'ce','e5',None)['hits'];self.assertEqual(len(hits),5);self.assertTrue(all(x['review_only'] and x['retrieval_approved'] is False and 'body' not in x and x['source_locator'] for x in hits))
        def test_runtime(self):self.assertEqual(m.runtime_search('EPS')['hits'],[])
        def test_atomic(self):
            with tempfile.TemporaryDirectory() as d:
                p=Path(d)/'x.json';atomic(p,rec);self.assertEqual(json.loads(p.read_text()),rec)
    r=unittest.TextTestRunner(stream=sys.stdout).run(unittest.defaultTestLoader.loadTestsFromTestCase(T));v1.need(r.wasSuccessful(),'CE tests failed');return r.testsRun

def main():
    p=argparse.ArgumentParser();p.add_argument('--e5',type=Path);p.add_argument('--ce',type=Path);p.add_argument('--smoke',action='store_true');p.add_argument('--output',type=Path,required=True);p.add_argument('--checkpoint',type=Path);p.add_argument('--batch',type=int,default=4);a=p.parse_args()
    v1.need(not a.output.exists() and 1<=a.batch<=16 and ((a.smoke and not a.e5 and not a.ce) or (not a.smoke and a.e5 and a.ce and a.checkpoint)),'invalid arguments or output exists')
    v1.need(cm.sha(ROOT/'V743_ACTUAL_AUDIT.json')==PIN,'prior audit hash');prior=json.loads((ROOT/'V743_ACTUAL_AUDIT.json').read_bytes());v1.need(prior['runtime_rows']==0 and prior['review_rows']==82 and prior['selected']['method']=='title_first' and prior['selected']['margin']==0 and not any(prior[k] for k in ('retrieval_approved','training_approved','production_approved','final_evaluation_used','actual_llm_executed')),'prior state')
    r=dict(stage='7-4-4',status='SMOKE_ONLY_NO_REAL_CE',prior_audit_sha256=PIN,review_rows=82,runtime_rows=0,retrieval_approved=False,training_approved=False,production_approved=False,rights_confirmed=False,actual_llm_executed=False,final_evaluation_used=False,independent_evaluation=False)
    with tempfile.TemporaryDirectory() as d:
        mod,m,lex,cfg,qs,new=v1.load_old(Path(d));stub=v1.Hybrid(mod,m,lex,cfg,v1.Stub());r['tests']=v1.tests(stub)+v2.tests(stub)+v3.tests(v3.Engine(stub))+tests(mod,lex,m)
        splits={'tune':[q for q in qs if q['split']=='tune'],'regression':[q for q in qs if q['split']=='check'],'new_dev_regression':new};allq=qs+new;ids=sorted(lex.rows)
        if not a.smoke:
            import importlib.metadata as md
            v1.need(os.environ.get('HF_HUB_OFFLINE')=='1' and os.environ.get('TRANSFORMERS_OFFLINE')=='1','offline required')
            e5=a.e5.resolve();ce=a.ce.resolve();ef={str(p.relative_to(e5)):cm.sha(p) for p in sorted(e5.rglob('*')) if p.is_file()};v1.need(e5.name==prior['model_snapshot'] and ef==prior['model_files_sha256'],'E5 snapshot/hash mismatch');cf=cm.verify(ce)
            h=v1.Hybrid(mod,m,lex,cfg,v1.E5(e5));e=v3.Engine(h);old={};oldrows={}
            for name,sub in splits.items():
                rows=mod.eval_rows(sub,lambda q:e.search(q,'title_first',0.));v1.need(rows==prior['results'][name]['selected']['rows'],'743 row parity '+name);oldrows[name]=rows
                for q in sub:
                    text=q['query']
                    if mod.blocked_scope(text):continue
                    ranks,signal=e.features(text);old[text]={'margin':signal,'old_rank':v3.fusion(set(ids),ranks,v3.WEIGHTS['title_first'])}
            print('743 SELECTED ROW PARITY: 100/100',flush=True)
            # Release E5 before the larger CPU model loads; clear function caches retaining instances.
            v3.Engine.features.cache_clear();v1.Hybrid.similarities.cache_clear();del e,h,stub;gc.collect()
            docs={k:lex.rows[k]['title']+'\n'+lex.aliases[k]+'\n'+mod.clean_body(lex.rows[k]['body']) for k in ids}
            versions={p:md.version(p) for p in ('torch','transformers','numpy','huggingface-hub')}
            signature=hashlib.sha256(json.dumps({'prior':PIN,'script':cm.sha(Path(__file__)),'model':cf,'e5':ef,'versions':versions,'batch':a.batch,'docs':docs,'queries':[q['query'] for q in allq]},ensure_ascii=False,sort_keys=True).encode()).hexdigest()
            cp=a.checkpoint;cp.mkdir(parents=True,exist_ok=True);records={};runner=None;total_pairs=0;trunc=0;elapsed=0.;allowed=[q for q in allq if q['query'] in old]
            for i,q in enumerate(allowed,1):
                text=q['query'];path=cp/(signature+'_'+q['id']+'.json');cached=path.exists()
                if cached:
                    item=json.loads(path.read_text(encoding='utf8'));v1.need(item['signature']==signature and item['id']==q['id'] and valid_scores(item['scores'],ids) and type(item['truncated']) is int and 0<=item['truncated']<=82 and math.isfinite(item['seconds']) and item['seconds']>=0,'invalid checkpoint')
                else:
                    if runner is None:runner=CE(ce,a.batch)
                    t=time.perf_counter();scores,n=runner.score(text,docs);item=dict(signature=signature,id=q['id'],scores=scores,truncated=n,seconds=time.perf_counter()-t);atomic(path,item)
                records[text]={**old[text],'scores':item['scores']};total_pairs+=len(item['scores']);trunc+=item['truncated'];elapsed+=item['seconds'];print(f'CE QUERY {i}/{len(allowed)} {q["id"]} 82/82 {"RESUMED" if cached else "SCORED"}',flush=True)
            v1.need(total_pairs==len(allowed)*82,'pair count')
            def evaluate(sub,method,gate,threshold):return mod.eval_rows(sub,lambda q:result(mod,q,lex,records.get(q),method,gate,threshold))
            grid=[];base=prior['results']['tune']['selected']['metrics']
            for method in RANKS:
                for gate,threshold in GATES:
                    met=mod.metrics(evaluate(splits['tune'],method,gate,threshold));grid.append(dict(method=method,gate=gate,threshold=threshold,metrics=met))
            def utility(x):
                m=x['metrics'];return (2*m['primary_top1']+m['primary_top3']+m['primary_top5']-2*m['positive_abstain'],m['mrr5'])
            keys=('primary_top1','primary_top3','primary_top5');eligible=[x for x in grid if x['metrics']['negative_abstain']==4 and x['metrics']['positive_abstain']<=base['positive_abstain'] and all(x['metrics'][k]>=base[k] for k in keys) and any(x['metrics'][k]>base[k] for k in keys)]
            best=max(eligible,key=utility) if eligible else None;print('ELIGIBLE',len(eligible),'SELECTED',json.dumps(best),flush=True)
            r.update(status='OFFLINE_CROSS_ENCODER_DIAGNOSTIC_ONLY',model_id=cm.REPO,model_revision=cm.REV,model_files_sha256=cf,e5_files_sha256=ef,versions=versions,prior_rows_matched=100,scored_pairs=total_pairs,truncated_pairs=trunc,scoring_seconds=round(elapsed,3),grid=grid,selected=best,results={},diagnostics=[])
            for name,sub in splits.items():
                methods={'baseline_743':oldrows[name],'ce_rank_only':evaluate(sub,'ce','none',None),'ce_e5_gate':evaluate(sub,'ce','e5',None),'ce_rrf_e5_gate':evaluate(sub,'ce_rrf','e5',None),'selected':evaluate(sub,best['method'],best['gate'],best['threshold']) if best else oldrows[name]}
                r['results'][name]={}
                for method,rows in methods.items():
                    met=mod.metrics(rows);r['results'][name][method]=dict(metrics=met,rows=rows);print(name,method,json.dumps(met),flush=True)
                for q in sub:
                    rec=records.get(q['query']);
                    if rec is None:continue
                    ranked=rank(rec['scores'],rec['old_rank'],'ce');primary=set(q['primary']);r['diagnostics'].append(dict(id=q['id'],split=name,kind=q['kind'],pair_count=len(ranked),primary_rank_all=next((i for i,k in enumerate(ranked,1) if k in primary),None),e5_margin=rec['margin'],ce_max=max(rec['scores'].values()),scores=rec['scores']))
            r['development_target_met']=bool(best and all((lambda m:m['primary_top1']>=28 and m['primary_top3']>=29 and m['primary_top5']>=31 and m['negative_abstain']==8)(r['results'][s]['selected']['metrics']) for s in ('regression','new_dev_regression')))
            print('DEVELOPMENT TARGET MET:',r['development_target_met'],flush=True)
        a.output.parent.mkdir(parents=True,exist_ok=True)
        with a.output.open('x',encoding='utf8') as f:json.dump(r,f,ensure_ascii=False,indent=2,allow_nan=False)
        print(r['status'],flush=True)
if __name__=='__main__':main()
