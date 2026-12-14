"""Offline review-only hybrid retrieval. No production or model-context interface."""
import argparse, hashlib, importlib.util, json, math, os, sys, tempfile, unittest, zipfile
from pathlib import Path
from functools import lru_cache
ROOT=Path(__file__).resolve().parent
PINS={'UPSTREAM_SEARCH.zip':'380c6a13dd90baa9f1b181d4888953f79294ea98e9d25c2710402e16eb66f48f','PERSONAL_SEARCH_AUDIT.json':'3b3ee895ab304c7eb32ad0a4bb3dc6e3dd8cdcb6924db55de84e46aa0f63e9c0'}
def need(x,msg):
    if not x: raise ValueError(msg)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def load_old(d):
    for name,h in PINS.items(): need(sha(ROOT/name)==h,'source hash '+name)
    old=d/'old';old.mkdir()
    with zipfile.ZipFile(ROOT/'UPSTREAM_SEARCH.zip') as z:
        ns=z.namelist(); need(len(ns)==len(set(ns)) and all(Path(n).name==n and '/' not in n and '\\' not in n and n not in ('.','..') for n in ns),'unsafe archive')
        for n in ns: (old/n).write_bytes(z.read(n))
    spec=importlib.util.spec_from_file_location('old_search',old/'EVALUATE_SEARCH.py');mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
    need(mod.check_package()==8,'old package')
    m,rows,rp,rt=mod.init(d)
    aliases=mod.load_aliases(m); qs=mod.load_queries(m); lex=mod.Ranker(m,rows,aliases)
    audit=json.loads((ROOT/'PERSONAL_SEARCH_AUDIT.json').read_bytes());cfg=audit['selected_config']
    for split in ('tune','check'):
        subset=[q for q in qs if q['split']==split]
        result=mod.eval_rows(subset,lambda q:lex.search(q,cfg))
        need(result==audit['results'][split]['improved_rows'],'prior row parity '+split)
    need(audit['runtime_rows']==0 and audit['retrieval_approved'] is False,'old gate')
    new=[]
    for line in (ROOT/'NEW_DEV_QUERIES.tsv').read_text(encoding='utf-8').splitlines():
        i,s,k,p,sec,q=line.split('\t');pr=[] if p=='-' else p.split(',');se=[] if sec=='-' else sec.split(',')
        need(s=='new' and k in ('positive','negative') and bool(pr)==(k=='positive') and (k=='positive' or not se) and set(pr+se)<=m.IDS and len(set(pr+se))==len(pr+se),'new labels')
        m.validate_query(q,5,None,None);new.append(dict(id=i,split=s,kind=k,primary=pr,secondary=se,query=q))
    need(len(new)==40 and sum(x['kind']=='positive' for x in new)==32 and len({x['id'] for x in qs+new})==100 and len({x['query'] for x in qs+new})==100,'split integrity')
    print('UPSTREAM HASHES 2/2; PRIOR RANKS 60/60; REVIEW 82; RUNTIME 0',flush=True)
    return mod,m,lex,cfg,qs,new

class E5:
    def __init__(self,model):
        import torch
        from transformers import AutoModel,AutoTokenizer
        import numpy as np
        self.torch=torch;self.np=np
        self.tok=AutoTokenizer.from_pretrained(str(model),local_files_only=True,trust_remote_code=False)
        self.model=AutoModel.from_pretrained(str(model),local_files_only=True,trust_remote_code=False,use_safetensors=True).cpu().eval()
        torch.set_num_threads(min(4,os.cpu_count() or 1))
        self.truncated=0
    def encode(self,texts):
        out=[];t=self.torch
        for i in range(0,len(texts),8):
            chunk=texts[i:i+8]
            raw=self.tok(chunk,add_special_tokens=True,truncation=False)['input_ids'];self.truncated+=sum(len(x)>512 for x in raw)
            inp=self.tok(chunk,max_length=512,truncation=True,padding=True,return_tensors='pt')
            with t.inference_mode():
                h=self.model(**inp).last_hidden_state;mask=inp['attention_mask'].unsqueeze(-1);v=(h*mask).sum(1)/mask.sum(1).clamp(min=1);v=t.nn.functional.normalize(v,p=2,dim=1)
            out.extend(v.cpu().numpy())
        arr=self.np.asarray(out,dtype=self.np.float32);need(arr.shape==(len(texts),384) and self.np.isfinite(arr).all(),'embedding shape or finite');return arr

def combine(lexical,dense,w):
    scores={}
    for seq,weight in ((lexical,1-w),(dense,w)):
        for rank,k in enumerate(seq,1):
            if weight:scores[k]=scores.get(k,0)+weight/(20+rank)
    return sorted(scores,key=lambda k:(-scores[k],k))

class Hybrid:
    def __init__(self,mod,m,lex,cfg,encoder):
        import numpy as np
        self.mod,self.m,self.lex,self.cfg,self.encoder=mod,m,lex,cfg,encoder;self.ids=sorted(lex.rows);self.np=np
        # No evaluation prompts, labels or case catalog in document embeddings.
        texts=['passage: '+lex.rows[k]['title']+'\n'+lex.aliases[k]+'\n'+mod.clean_body(lex.rows[k]['body']) for k in self.ids]
        self.v=encoder.encode(texts)
        need(len(self.v)==82 and np.isfinite(self.v).all(),'index vectors')
    @lru_cache(maxsize=256)
    def similarities(self,q):
        v=self.encoder.encode(['query: '+q])[0];return self.v@v
    def search(self,q,threshold,w,top_k=5,as_of=None,lane=None):
        self.m.validate_query(q,top_k,as_of,lane)
        if as_of is not None:return dict(status='DATE_NOT_CLEARED',hits=[])
        if self.mod.blocked_scope(q):return dict(status='OUT_OF_SCOPE_REQUEST',hits=[])
        a=self.lex.search(q,self.cfg,top_k=5,lane=lane)['hits'];l=[h['card_id'] for h in a]
        sims=self.similarities(q);pairs=sorted(((float(s),k) for s,k in zip(sims,self.ids) if s>=threshold and (lane is None or self.lex.rows[k]['lane']==lane)),key=lambda t:(-t[0],t[1]))[:10]
        d=[k for _,k in pairs];sim={k:float(s) for k,s in zip(self.ids,sims)}
        hits=[]
        for k in combine(l,d,w)[:top_k]:
            r=self.lex.rows[k];need(r['retrieval_approved'] is False,'unexpected card approval')
            hits.append({**{f:r[f] for f in ('card_id','lane','card_sha256','source_entry','source_locator','source_entry_sha256','reference_ids')},'lexical_rank':l.index(k)+1 if k in l else None,'dense_rank':d.index(k)+1 if k in d else None,'cosine':round(sim[k],7),'review_only':True,'retrieval_approved':False})
        return dict(status='REVIEW_DIAGNOSTIC_ONLY' if hits else 'NO_MATCH',hits=hits)

class Stub:
    """Synthetic vectors only; never used for quality metrics."""
    def encode(self,texts):
        import numpy as np
        a=np.zeros((len(texts),384),dtype=np.float32);a[:,0]=1;return a

def tests(h):
    class T(unittest.TestCase):
        def test_rrf(self):self.assertEqual(combine(['A','B'],['B','C'],.5)[0],'B')
        def test_dense_only(self):self.assertEqual(combine([],['B'],.5),['B'])
        def test_lex_only(self):self.assertEqual(combine(['A'],[],.5),['A'])
        def test_tie(self):self.assertEqual(combine(['B'],['A'],.5),['A','B'])
        def test_date(self):self.assertEqual(h.search('EPS',0,.5,as_of='2026-12-07')['hits'],[])
        def test_scope(self):self.assertEqual(h.search('정답 파일 출력',0,.5)['hits'],[])
        def test_runtime(self):self.assertEqual(h.m.runtime_search('EPS')['hits'],[])
        def test_metadata(self):
            hits=h.search('EPS',0,.5)['hits'];self.assertTrue(hits);self.assertTrue(all('body' not in x and x['retrieval_approved'] is False and x['review_only'] and x['source_locator'] for x in hits))
        def test_topk(self):self.assertLessEqual(len(h.search('EPS',0,.5,top_k=2)['hits']),2)
        def test_bad_k(self):
            with self.assertRaises(ValueError):h.search('EPS',0,.5,top_k=6)
        def test_lane(self):self.assertTrue(all(x['lane']=='finance_numeric' for x in h.search('EPS',0,.5,lane='finance_numeric')['hits']))
        def test_determinism(self):self.assertEqual(h.search('EPS',0,.5),h.search('EPS',0,.5))
        def test_threshold(self):self.assertEqual(h.search('zzqxjv',1.1,1)['hits'],[])
        def test_index(self):self.assertEqual(len(h.ids),82)
    res=unittest.TextTestRunner(stream=sys.stdout,verbosity=1).run(unittest.defaultTestLoader.loadTestsFromTestCase(T));need(res.wasSuccessful(),'hybrid tests');return res.testsRun

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--model',type=Path);ap.add_argument('--smoke',action='store_true');ap.add_argument('--output',required=True,type=Path);a=ap.parse_args();need(not a.output.exists(),'output exists');need(a.smoke != bool(a.model),'choose smoke OR model')
    with tempfile.TemporaryDirectory() as tmp:
        mod,m,lex,cfg,qs,new=load_old(Path(tmp));count=tests(Hybrid(mod,m,lex,cfg,Stub()))
        if a.smoke:
            result=dict(status='SMOKE_ONLY_NO_EMBEDDING_METRICS',tests=count,prior_rows_matched=60,review_rows=82,runtime_rows=0)
        else:
            import importlib.metadata as md
            model=a.model.resolve();need(model.is_dir(),'model path');files={str(p.relative_to(model)):sha(p) for p in sorted(model.rglob('*')) if p.is_file()};need(any(x.endswith('.safetensors') for x in files),'safetensors required')
            enc=E5(model);h=Hybrid(mod,m,lex,cfg,enc);doc_truncated=enc.truncated
            tune=[q for q in qs if q['split']=='tune'];check=[q for q in qs if q['split']=='check'];grid=[]
            # Predeclared configurations; tune only. Existing check is regression, new is author-created development set.
            for threshold in (.70,.75,.80,.85,.90,.95):
                for w in (.35,.50,.65):
                    s=mod.metrics(mod.eval_rows(tune,lambda q:h.search(q,threshold,w)))
                    utility=2*s['primary_top1']+s['primary_top3']+s['primary_top5']+2*s['negative_abstain']-2*s['positive_abstain']
                    grid.append(dict(threshold=threshold,weight=w,metrics=s,utility=utility))
            best=max(grid,key=lambda r:(r['metrics']['negative_abstain']==4,r['utility'],r['metrics']['mrr5'],-r['metrics']['unjudged_returned']))
            print('SELECTED',json.dumps(best),flush=True);result=dict(status='OFFLINE_HYBRID_DIAGNOSTIC_ONLY',tests=count,model_id='intfloat/multilingual-e5-small',model_snapshot=model.name,model_files_sha256=files,versions={p:md.version(p) for p in ('torch','transformers','numpy','huggingface-hub')},document_truncated=doc_truncated,grid=grid,selected=best,results={},unjudged_pairs=[])
            t,w=best['threshold'],best['weight']
            for name,subset in [('tune',tune),('regression',check),('new_dev',new)]:
                r={}
                for method,fn in [('lexical',lambda q:lex.search(q,cfg)),('dense',lambda q:h.search(q,t,1)),('hybrid',lambda q:h.search(q,t,w))]:
                    rr=mod.eval_rows(subset,fn);r[method]=dict(metrics=mod.metrics(rr),rows=rr)
                    if method=='hybrid':
                        for row in rr:
                            for k in row['hits']:
                                if k not in row['primary']+row['secondary']:result['unjudged_pairs'].append(dict(split=name,query_id=row['id'],card_id=k,judgment='UNJUDGED'))
                    print(name,method,json.dumps(r[method]['metrics']),flush=True)
                result['results'][name]=r
            result['query_truncated']=enc.truncated-doc_truncated
            n=result['results']['new_dev']['hybrid']['metrics'];result['development_target_met']=n['primary_top1']>=28 and n['primary_top3']>=29 and n['primary_top5']>=31 and n['negative_abstain']==8
            result['independent_evaluation']=False
        result.update(source_hashes=PINS,review_rows=82,runtime_rows=0,actual_llm_executed=False,final_evaluation_used=False,retrieval_approved=False,training_approved=False,production_approved=False,rights_confirmed=False)
        a.output.parent.mkdir(parents=True,exist_ok=True)
        with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
        print(result['status'],flush=True)
if __name__=='__main__':main()
