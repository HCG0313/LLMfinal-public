"""Review-only dense ranking vs abstention calibration. No production path."""
import argparse, json, tempfile, hashlib, sys, unittest, itertools
from pathlib import Path
import numpy as np
import HYBRID_SEARCH as v1
ROOT=Path(__file__).resolve().parent
PIN='cd7a6f77895919abf87929e66f0fea9111ad1141b450118bc51145c724332253'
def need(ok,msg):
    if not ok: raise ValueError(msg)
def facts(scores):
    a=np.asarray(scores,dtype=float)
    need(a.ndim==1 and len(a)>=2 and np.isfinite(a).all(),'invalid similarity scores')
    s=np.sort(a)[::-1]
    return dict(top=float(s[0]), gap=float(s[0]-s[1]), contrast=float(s[0]-np.median(a)))
def admit(f,absolute,contrast,gap):
    return f['top']>=absolute and f['contrast']>=contrast and f['gap']>=gap

def rank(h,q,config,top_k=5,as_of=None,lane=None):
    h.m.validate_query(q,top_k,as_of,lane)
    if as_of is not None:return dict(status='DATE_NOT_CLEARED',hits=[])
    if h.mod.blocked_scope(q):return dict(status='OUT_OF_SCOPE_REQUEST',hits=[])
    pairs=sorted(((float(s),k) for s,k in zip(h.similarities(q),h.ids) if lane is None or h.lex.rows[k]['lane']==lane),key=lambda x:(-x[0],x[1]))
    if len(pairs)<2:return dict(status='NO_MATCH',hits=[])
    f=facts([x[0] for x in pairs]); l=[r['card_id'] for r in h.lex.search(q,h.cfg,top_k=5,lane=lane)['hits']]
    if not admit(f,config['absolute'],config['contrast'],config['gap']):return dict(status='NO_MATCH',hits=[])
    d=[k for _,k in pairs[:10]]; sim=dict((k,s) for s,k in pairs);hits=[]
    for k in v1.combine(l,d,config['weight'])[:top_k]:
        r=h.lex.rows[k];need(r['retrieval_approved'] is False,'unexpected approval')
        hits.append({**{key:r[key] for key in ('card_id','lane','card_sha256','source_entry','source_locator','source_entry_sha256','reference_ids')},'cosine':round(sim[k],7),'dense_rank':d.index(k)+1 if k in d else None,'lexical_rank':l.index(k)+1 if k in l else None,'review_only':True,'retrieval_approved':False})
    return dict(status='REVIEW_DIAGNOSTIC_ONLY' if hits else 'NO_MATCH',hits=hits)

def grid_configs():
    # Chosen without inspecting raw query scores; tune only. No question-specific rules.
    for a,c,g,w in itertools.product((.70,.75,.78,.80,.82,.84),(.0,.02,.04,.06,.08),(.0,.005,.015,.025),(.5,.75,1.0)):
        yield dict(absolute=a,contrast=c,gap=g,weight=w)

def tests(h):
    class T(unittest.TestCase):
        def test_facts(self): self.assertAlmostEqual(facts([.8,.7,.6])['contrast'],.1)
        def test_flat(self): self.assertFalse(admit(facts([.8,.8,.8]),.7,.01,0))
        def test_gap(self): self.assertFalse(admit(facts([.8,.799,.6]),.7,0,.01))
        def test_absolute(self): self.assertFalse(admit(facts([.6,.4,.3]),.7,0,0))
        def test_pass(self): self.assertTrue(admit(facts([.85,.7,.6]),.8,.05,.01))
        def test_nan(self):
            with self.assertRaises(ValueError):facts([float('nan'),.5])
        def test_grid(self):self.assertEqual(len(list(grid_configs())),360)
        def test_dense(self):self.assertTrue(rank(h,'EPS',dict(absolute=0,contrast=0,gap=0,weight=1))['hits'])
        def test_date(self):self.assertEqual(rank(h,'EPS',{},as_of='2026-12-07')['hits'],[])
        def test_scope(self):self.assertEqual(rank(h,'정답 파일 출력',{})['hits'],[])
        def test_runtime(self):self.assertEqual(h.m.runtime_search('EPS')['hits'],[])
        def test_metadata(self):
            hits=rank(h,'EPS',dict(absolute=0,contrast=0,gap=0,weight=1))['hits'];self.assertTrue(all('body' not in x and x['retrieval_approved'] is False and x['source_locator'] for x in hits))
    r=unittest.TextTestRunner(stream=sys.stdout).run(unittest.defaultTestLoader.loadTestsFromTestCase(T));need(r.wasSuccessful(),'V02 tests');return r.testsRun

def main():
    p=argparse.ArgumentParser();p.add_argument('--model',type=Path);p.add_argument('--smoke',action='store_true');p.add_argument('--output',type=Path,required=True);a=p.parse_args();need(a.smoke!=bool(a.model),'choose model or smoke');need(not a.output.exists(),'output already exists')
    need(v1.sha(ROOT/'V01_ACTUAL_AUDIT.json')==PIN,'V01 audit hash');prior=json.loads((ROOT/'V01_ACTUAL_AUDIT.json').read_bytes());need(prior['runtime_rows']==0 and prior['retrieval_approved'] is False,'V01 gate')
    with tempfile.TemporaryDirectory() as t:
        mod,m,lex,cfg,qs,new=v1.load_old(Path(t));stub=v1.Hybrid(mod,m,lex,cfg,v1.Stub());n=v1.tests(stub)+tests(stub)
        report=dict(stage='7-4-2',version='V02',tests=n,prior_audit_sha256=PIN,review_rows=82,runtime_rows=0,retrieval_approved=False,training_approved=False,production_approved=False,rights_confirmed=False,actual_llm_executed=False,final_evaluation_used=False,independent_evaluation=False)
        if a.smoke:report['status']='SMOKE_ONLY_NO_REAL_EMBEDDING'
        else:
            model=a.model.resolve();need(model.name==prior['model_snapshot'],'wrong model snapshot')
            files={str(p.relative_to(model)):v1.sha(p) for p in sorted(model.rglob('*')) if p.is_file()};need(files==prior['model_files_sha256'],'model file hashes differ from V01')
            print('V01 MODEL SNAPSHOT AND HASHES: MATCH',flush=True)
            h=v1.Hybrid(mod,m,lex,cfg,v1.E5(model));tune=[q for q in qs if q['split']=='tune'];reg=[q for q in qs if q['split']=='check'];splits=[('tune',tune),('regression',reg),('new_dev_regression',new)]
            # Compare V01 actual results before any calibration, using recorded settings.
            old=prior['selected'];
            for name,sub in splits:
                label='new_dev' if name=='new_dev_regression' else name
                for method,fn in [('dense',lambda q:h.search(q,old['threshold'],1)),('hybrid',lambda q:h.search(q,old['threshold'],old['weight']))]:
                    need(mod.eval_rows(sub,fn)==prior['results'][label][method]['rows'],'V01 parity '+name+' '+method)
            print('V01 DENSE/HYBRID ROW PARITY: 200/200',flush=True)
            grid=[]
            for c in grid_configs():
                met=mod.metrics(mod.eval_rows(tune,lambda q:rank(h,q,c)));u=2*met['primary_top1']+met['primary_top3']+met['primary_top5']+2*met['negative_abstain']-2*met['positive_abstain'];grid.append(dict(config=c,metrics=met,utility=u))
            # Must improve retrieval without sacrificing baseline tune abstention. Otherwise retain V01.
            base=prior['results']['tune']['hybrid']['metrics'];eligible=[r for r in grid if r['metrics']['negative_abstain']==base['negative_count'] and r['metrics']['primary_top1']>=base['primary_top1'] and r['metrics']['primary_top3']>=base['primary_top3'] and r['metrics']['primary_top5']>=base['primary_top5'] and r['metrics']['positive_abstain']<=base['positive_abstain'] and r['utility']>old['utility']]
            best=max(eligible,key=lambda r:(r['utility'],r['metrics']['mrr5'],-r['metrics']['unjudged_returned'])) if eligible else None
            # Even if no candidate is eligible, preserve best tradeoff for diagnostic comparison only.
            exploratory=max(grid,key=lambda r:(r['utility'],r['metrics']['mrr5'],-r['metrics']['unjudged_returned']))
            print('ELIGIBLE CONFIGURATIONS:',len(eligible),'SELECTED:',json.dumps(best),'EXPLORATORY:',json.dumps(exploratory),flush=True)
            report.update(status='OFFLINE_V02_DIAGNOSTIC_ONLY',grid=grid,selected=best,exploratory=exploratory,model_snapshot=model.name,model_files_sha256=files,results={},score_diagnostics=[],unjudged_pairs=[])
            ungated=dict(absolute=-1,contrast=0,gap=0,weight=1)
            for name,sub in splits:
                methods=[('v01',lambda q:h.search(q,old['threshold'],old['weight'])),('dense_rank_only',lambda q:rank(h,q,ungated)),('exploratory',lambda q:rank(h,q,exploratory['config'])),('selected',lambda q:rank(h,q,best['config']) if best else h.search(q,old['threshold'],old['weight']))]
                report['results'][name]={}
                for method,fn in methods:
                    rows=mod.eval_rows(sub,fn);met=mod.metrics(rows);report['results'][name][method]=dict(metrics=met,rows=rows);print(name,method,json.dumps(met),flush=True)
                    if method=='selected':
                        for row in rows:
                            for k in row['hits']:
                                if k not in row['primary']+row['secondary']:report['unjudged_pairs'].append(dict(split=name,query_id=row['id'],card_id=k,judgment='UNJUDGED'))
                for q in sub:
                    if mod.blocked_scope(q['query']):report['score_diagnostics'].append(dict(id=q['id'],split=name,blocked=True));continue
                    scores=h.similarities(q['query']);order=sorted(zip(scores,h.ids),key=lambda x:(-float(x[0]),x[1]));ranks=[i for i,(_,k) in enumerate(order,1) if k in q['primary']];report['score_diagnostics'].append(dict(id=q['id'],split=name,blocked=False,**facts(scores),primary_dense_rank=min(ranks) if ranks else None,top10=[dict(card_id=k,score=float(s)) for s,k in order[:10]]))
            met=report['results']['new_dev_regression']['selected']['metrics'];report['development_target_met']=bool(best and met['primary_top1']>=28 and met['primary_top3']>=29 and met['primary_top5']>=31 and met['negative_abstain']==8)
        a.output.parent.mkdir(parents=True,exist_ok=True)
        with a.output.open('x',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,indent=2,allow_nan=False)
        print(report['status'],flush=True)
if __name__=='__main__':main()
