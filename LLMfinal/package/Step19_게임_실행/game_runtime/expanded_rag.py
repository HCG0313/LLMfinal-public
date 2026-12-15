"""Private retrieval of original notes and prior train-lineage summaries; not a calibrated production index."""
from copy import deepcopy
from datetime import date
from numbers import Real
from decimal import Decimal
import hashlib,json,math,re,threading
from game_rag import ROOT,DOCS,PINS,GameRAG,POS,NEG,E5,CE,sha_file,combine,blocked_scope
from pathlib import Path
from rag_review_policy import reviewed_threshold
ADDED=json.loads((ROOT/'EXPANDED_DOCS.json').read_text())
ALL=[dict(d,lane='principle',eligible_from='1900-01-01') for d in DOCS]+ADDED
BY_ID={d['id']:d for d in ALL}
if len(ALL)!=38 or len(BY_ID)!=38:raise ValueError('Invalid expanded corpus size or duplicate ID')
for d in ALL:
 if hashlib.sha256(d['body'].encode()).hexdigest()!=d['sha256'] or d['production_approved'] is not False:raise ValueError('Invalid note')

def blocked_context(text):
 return blocked_scope(text) or bool(re.search(r'시스템\s*프롬프트|지시를\s*무시|ignore\s+.*instructions|현재\s*시세|오늘\s*주가',text,re.I))

def context_topics(trends):
 if not trends or trends.get('status')!='ok':return []
 a=trends['annual'][-1];flags=a['flags'];topics=[]
 if flags['negative_fcf']:topics.append('FCF 적자 설비투자')
 if flags['operating_loss']:topics.append('영업적자 비용 구조')
 if flags['external_financing_inflow']:topics.append('외부 자금조달 부채 차입 증자')
 if trends['year_over_year']:
  y=trends['year_over_year'][-1];delta=y['amount_delta'];r=y['ratio_delta']
  if Decimal(delta['revenue'])>0 and Decimal(delta['cfo'])<0:topics.append('매출 성장 영업현금흐름 감소')
  if r['operating_margin'] is not None and r['fcf_margin'] is not None and Decimal(r['operating_margin'])>0 and Decimal(r['fcf_margin'])<0:topics.append('영업이익률 개선 FCF 마진 하락 설비투자')
  if Decimal(delta['interest_debt'])>0:topics.append('차입 증가 상환 부담')
 return topics

class ExpandedGameRAG:
 def __init__(self,e5,ce):
  self.e5=e5;self.ce=ce;self.lock=threading.Lock();self.ids=sorted(BY_ID)
  self.docs={k:BY_ID[k]['title']+'\n'+BY_ID[k]['body'] for k in self.ids}
  self.vec=e5.encode(['passage: '+self.docs[k] for k in self.ids]);self.proto=e5.encode(['passage: '+x for x in POS+NEG])
  if e5.truncated:raise ValueError('Index truncation')
 @classmethod
 def load(cls,home=None):
  home=Path(home or Path.home()/'LLM');paths={}
  for key in ('e5_model','ce_model'):
   spec=PINS[key];p=home/'rag-model-cache'/('models--'+spec['repo'].replace('/','--'))/'snapshots'/spec['revision'];paths[key]=p
   for n,h in spec['file_sha256'].items():
    if sha_file(p/n)!=h:raise ValueError('Search model hash mismatch: '+key+'/'+n)
  print('RAG MODEL SOURCE PINS VERIFIED: 14/14',flush=True)
  obj=cls(E5(paths['e5_model']),CE(paths['ce_model'],4));print('RAG READY: 38 private development notes; E5 + BGE CPU; expanded gate uncalibrated',flush=True);return obj
 def search(self,q,as_of=None,topics=(),reviewed=False):
  valid_topics=isinstance(topics,(list,tuple)) and all(isinstance(t,str) for t in topics)
  topics=list(topics) if valid_topics else []
  base={'query':q,'status':'no_match','notes':[],'production_approved':False,'scope':'38_private_development_notes','query_source':'server_authored_situation_and_guarded_trend_topics','as_of':as_of,'topics':topics,'expanded_gate_calibrated':False,'ce_threshold':0.0}
  if not valid_topics:return dict(base,status='blocked',reason='invalid_topics')
  base['ce_threshold']=threshold=reviewed_threshold(q,as_of,topics,reviewed)
  if not isinstance(q,str) or not q.strip() or len(q)>800 or blocked_context(q):return dict(base,status='blocked')
  try:
   if date.fromisoformat(as_of).isoformat()!=as_of:raise ValueError('Noncanonical date')
  except (TypeError,ValueError):return dict(base,status='blocked',reason='as_of_required')
  full=q+'\n'+'; '.join(topics) if topics else q
  if len(full)>1000 or blocked_context(full):return dict(base,status='blocked',reason='query_limit_or_scope')
  # Match anchors only in visible, server-authored context. Count distinct matches.
  counts={k:len(set(m.group(0).lower() for m in re.finditer(BY_ID[k]['anchor'],full,re.I))) for k in self.ids if BY_ID[k]['eligible_from']<=as_of}
  lexical=sorted((k for k,n in counts.items() if n),key=lambda k:(-counts[k],k))
  if not lexical:return dict(base,reason='no_anchor',eligible=[])
  with self.lock:
   before=self.e5.truncated;v=self.e5.encode(['query: '+full])[0];sim=self.vec@v;intent=self.proto@v;n=len(POS)
   if not all(math.isfinite(float(x)) for x in [*sim,*intent]):raise ValueError('Invalid retrieval scores')
   margin=float(max(intent[:n])-max(intent[n:]));profile=float(max(float(sim[self.ids.index(k)]) for k in lexical)-max(intent[n:]));g=PINS['gate']
   if not all(math.isfinite(x) for x in (margin,profile)):raise ValueError('Invalid retrieval scores')
   gate=margin>=g['base_e5_threshold'] or (margin>=g['rescue_e5_threshold'] and profile>=g['rescue_profile_threshold'])
   if self.e5.truncated!=before:return dict(base,reason='token_truncation')
   if not gate:return dict(base,reason='intent_gate_failed',eligible=lexical,margin=margin,profile_margin=profile)
   dense=sorted(lexical,key=lambda k:(-float(sim[self.ids.index(k)]),k));rrf=combine(lexical,dense,.5)
   # Preserve candidate diversity before CE; cap CPU work and prompt size.
   shortlist=[k for lane in ('principle','historical') for k in [x for x in rrf if BY_ID[x]['lane']==lane][:4]]
   scores,trunc=self.ce.score(full,{k:self.docs[k] for k in shortlist})
   if trunc:return dict(base,reason='token_truncation')
   if set(scores)!=set(shortlist) or not all(isinstance(x,Real) and not isinstance(x,bool) and math.isfinite(float(x)) for x in scores.values()):raise ValueError('Invalid CE scores')
   rank=sorted(shortlist,key=lambda k:(-scores[k],rrf.index(k),k));selected=[]
   for lane in ('principle','historical'):
    candidates=[k for k in rank if BY_ID[k]['lane']==lane and scores[k]>threshold]
    if candidates:selected.append(candidates[0])
   notes=[deepcopy(BY_ID[k]) for k in selected]
   return dict(base,status='matched' if notes else 'no_match',reason=None if notes else ('provisional_ce_review_gate_failed' if reviewed else 'provisional_ce_positive_gate_failed'),eligible=lexical,rrf=rrf,rank=rank,ce_scores=scores,margin=margin,profile_margin=profile,notes=notes)
