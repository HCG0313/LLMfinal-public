"""Private development retrieval; only the six original development notes.
Search only server-authored situation fields, not learner opinions, answer keys,
financial fact additions, role outputs, or held review corpora.
"""
import hashlib,json,math,re,sys,threading
from pathlib import Path
ROOT=Path(__file__).resolve().parent/'rag_runtime'
sys.path.insert(0,str(ROOT))
from scope_guard import blocked_scope
from HYBRID_SEARCH import E5,combine
from CROSS_ENCODER_V01 import CE
from RERANK_V01 import POS,NEG
DOCS=json.loads((ROOT/'DOCS.json').read_text())
PINS=json.loads((ROOT/'SEARCH_PINS.json').read_text())
BY_ID={d['id']:d for d in DOCS}
assert len(DOCS)==len(BY_ID)==6
for d in DOCS:
 if hashlib.sha256(d['body'].encode()).hexdigest()!=d['sha256'] or d['source_type']!='ORIGINAL_DEVELOPMENT_NOTE' or d['production_approved'] is not False:raise ValueError('Invalid development note')

def query_from_case(case):
 return '\n'.join([case['title'],case.get('question',case['title']),*case['facts'],*case['unknowns']])

def sha_file(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
 return h.hexdigest()

class GameRAG:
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
  obj=cls(E5(paths['e5_model']),CE(paths['ce_model'],4));print('RAG READY: six development notes; E5 + BGE CPU',flush=True);return obj
 def search(self,q):
  base={'query':q,'status':'no_match','notes':[],'production_approved':False,'scope':'six_original_development_notes','query_source':'server_authored_situation_only'}
  if not isinstance(q,str) or not q.strip() or len(q)>800 or blocked_scope(q) or re.search(r'시스템\s*프롬프트|지시를\s*무시|ignore\s+.*instructions|현재\s*시세|오늘\s*주가',q,re.I):return dict(base,status='blocked')
  lexical=[d['id'] for d in DOCS if re.search(d['anchor'],q,re.I)]
  # Game scenarios may contain multiple anchors; accept at most one real reranked top hit.
  # No lexical match = abstain without running expensive models.
  if not lexical:return dict(base,reason='no_anchor',eligible=[])
  with self.lock:
   before=self.e5.truncated;v=self.e5.encode(['query: '+q])[0];sim=self.vec@v;intent=self.proto@v;n=len(POS)
   margin=float(max(intent[:n])-max(intent[n:]));profile=float(max(sim)-max(intent[n:]));g=PINS['gate']
   gate=margin>=g['base_e5_threshold'] or (margin>=g['rescue_e5_threshold'] and profile>=g['rescue_profile_threshold'])
   dense=sorted(self.ids,key=lambda k:(-float(sim[self.ids.index(k)]),k));rrf=combine(lexical,dense,.5)
   scores,trunc=self.ce.score(q,self.docs)
   if trunc or self.e5.truncated!=before:return dict(base,reason='token_truncation')
   if set(scores)!=set(self.ids) or not all(math.isfinite(float(x)) for x in list(scores.values())+list(sim)+[margin,profile]):raise ValueError('Invalid retrieval scores')
   rank=sorted(self.ids,key=lambda k:(-scores[k],rrf.index(k),k))
   audit=dict(base,eligible=lexical,rank=rank,rrf=rrf,gate_pass=bool(gate),margin=margin,profile_margin=profile,ce_scores=scores,e5_scores={k:float(s) for k,s in zip(self.ids,sim)})
   if not gate or rank[0] not in lexical:return dict(audit,reason='dual_gate_or_top_anchor_failed')
   d=BY_ID[rank[0]]
   return dict(audit,status='matched',notes=[{k:d[k] for k in ('id','title','body','sha256','source_type','production_approved')}])
