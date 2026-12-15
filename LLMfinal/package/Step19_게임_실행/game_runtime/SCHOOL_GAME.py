"""Private school GPU game. Reuses the original game, not a replacement demo."""
import argparse, hashlib, hmac, json, os, secrets, sys, threading, traceback, time, zipfile
from pathlib import Path
from contextlib import asynccontextmanager
ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parent
sys.path.insert(0,str(ROOT/'shareholder_v5'))
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false')
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from investment_api import install
from investment_game import Game
from game_finance import snapshot,prompt_fact
from game_rag import GameRAG,query_from_case
from expanded_rag import ExpandedGameRAG,context_topics
from game_judgment import assess_pair
from independent_mentors import analyze_independent,question_topic
from latest_checkpoint import load_latest_checkpoint
from game_market import snapshot_market, market_fact
from game_statements import statement_snapshot, statement_fact
from game_trends import trend_snapshot, trend_fact
from game_valuation import valuation_snapshot, valuation_fact
from finance_grounding import reference
from rag_connection import retrieve_for_case,verify_corpus
from v10_preview import V10_ARM,V10_NAME,V10_PORT,validate_adapter

PINS=json.loads((PROJECT/'MODEL_PINS.json').read_text())
FIN=json.loads((ROOT/'fictional_financials.json').read_text())
PORT=8767

def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()

def verify_package():
 manifest=json.loads((PROJECT/'MANIFEST.json').read_text())
 for name,digest in manifest.items():
  if sha(PROJECT/name)!=digest:raise RuntimeError('Package integrity failure: '+name)
 print('PACKAGE FILES VERIFIED:',len(manifest),flush=True)

def finance_fact(symbol,date):
 rows=[r for r in FIN.get(symbol,[]) if r['published']<=date]
 if not rows:return None
 r=rows[-1]
 return f"교육용 가상 재무제표 {r['year']}년(가상 공시일 {r['published']}, 백만 가상 달러): 매출 {r['revenue']}, 영업이익 {r['operating']}, 순이익 {r['net']}, 현금 {r['cash']}, 자산 {r['assets']}, 부채 {r['liabilities']}, 자본 {r['equity']}, 영업현금흐름 {r['cfo']}, FCF {r['fcf']}. 실제 기업 공시가 아니며 주가 등락과 별도인 연습 자료."

class SchoolGame(Game):
 def llm_case(self,s):
  c=super().llm_case(s)
  # Omit the generated account fact and all appended financial facts from the search query.
  c['rag_query']=query_from_case(dict(c,facts=c['facts'][:-1]))
  c['mentor_event_facts']=list(c['facts'])
  event=self.event(s); date=self.tape[s['day']]['date']
  fact=finance_fact(event['symbol'],date)
  if fact:c['facts'].append(fact)
  report=snapshot(event['symbol'],date)
  calculated=prompt_fact(report)
  if calculated:c['facts'].append(calculated)
  c['financial_calculations']=report
  c['market_analysis']=snapshot_market(self.tape,s['day'],event['symbol'])
  c['market_fact']=market_fact(c['market_analysis'])
  c['financial_statements']=statement_snapshot(event['symbol'],date)
  c['statement_fact']=statement_fact(c['financial_statements'])
  c['financial_trends']=trend_snapshot(event['symbol'],date)
  c['trend_fact']=trend_fact(c['financial_trends'])
  c['valuation_analysis']=valuation_snapshot(c['market_analysis'],c['financial_statements'],c['financial_trends'])
  c['valuation_fact']=valuation_fact(c['valuation_analysis'])
  c['finance_reference']=reference(c)
  c['rag_as_of']=date
  c['rag_topics']=context_topics(c['financial_trends'])
  return c

def load_continued_adapter(archive,adapter):
 pin=PINS['step18_6']
 if sha(archive)!=pin['archive_sha256']:raise RuntimeError('Step18-6 archive hash mismatch')
 with zipfile.ZipFile(archive) as z:
  if z.testzip() is not None:raise RuntimeError('Step18-6 ZIP CRC failure')
  raw=z.read('RESULT.json')
  if hashlib.sha256(raw).hexdigest()!=pin['result_sha256']:raise RuntimeError('Step18-6 RESULT hash mismatch')
  result=json.loads(raw)
  if not (result['status']=='TRAINING_COMPLETE' and result['training_completed'] is True and result['source_files_unchanged'] is True and result['global_step']==pin['global_step'] and result['changed_trainable_tensors']==144 and result['source_pins']==PINS['source_pins'] and result['parent_zip_sha256']==pin['parent_zip_sha256']):raise RuntimeError('Step18-6 training lineage mismatch')
  adapter.mkdir(exist_ok=True)
  for filename in ('adapter_config.json','adapter_model.safetensors'):
   data=z.read('ADAPTER/'+filename);expected=result['adapter_files'][filename]
   if hashlib.sha256(data).hexdigest()!=expected:raise RuntimeError('Adapter member mismatch: '+filename)
   dest=adapter/filename
   if dest.exists() and sha(dest)!=expected:raise RuntimeError('Existing extracted adapter differs: '+filename)
   if not dest.exists():dest.write_bytes(data)
  cfg=json.loads((adapter/'adapter_config.json').read_text())
  if not (cfg['r']==8 and cfg['lora_alpha']==16 and set(cfg['target_modules'])=={'q_proj','v_proj'}):raise RuntimeError('Adapter config differs')
 print('STEP18-6 CHECKPOINT VERIFIED:',pin['archive_sha256'],flush=True)
 return adapter

def validate_model_request(arm,v10_adapter):
 if arm not in ('step19_7',V10_ARM) or (arm==V10_ARM)!=(v10_adapter is not None):
  raise ValueError('V10 preview requires an explicit adapter; V07 does not accept one')

def verify_tokenizer(tokenizer):
 if (tokenizer.eos_token_id,tokenizer.pad_token_id)!=(151645,151643):
  raise RuntimeError('Tokenizer special token IDs differ from the pinned model')
 template=tokenizer.chat_template
 if not isinstance(template,str) or hashlib.sha256(template.encode()).hexdigest()!='a55ee1b1660128b7098723e0abcd92caa0788061051c62d51cbe87d9cf1974d8':
  raise RuntimeError('Tokenizer chat template hash mismatch')

def verify_loaded_adapter(weights,saved,layers,equal):
 if len(weights)!=144 or not equal(weights,saved):
  raise RuntimeError('Saved adapter differs from loaded adapter')
 if len(layers)!=72:
  raise RuntimeError('Unexpected number of loaded LoRA layers')

def load_gpu(arm,rag,v10_adapter=None):
 validate_model_request(arm,v10_adapter)
 import torch
 if not torch.cuda.is_available():raise RuntimeError('CUDA unavailable')
 if arm==V10_ARM and not torch.cuda.is_bf16_supported():raise RuntimeError('V10 preview requires CUDA BF16 support')
 from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig, GenerationConfig
 from peft import PeftModel, get_peft_model_state_dict
 from peft.tuners.lora.layer import LoraLayer
 from safetensors.torch import load_file
 from service import MentorService
 source=Path.home()/'LLM/step15-probe.iX9mF8xW'
 pinned_sources={n:d for n,d in PINS['source_pins'].items() if arm!=V10_ARM or n.startswith('base/')}
 for name,digest in pinned_sources.items():
  if sha(source/name)!=digest:raise RuntimeError('Source hash mismatch: '+name)
 print('MODEL SOURCE PINS VERIFIED:',len(pinned_sources),flush=True)
 base=source/'base'
 if arm==V10_ARM:
  adapter=validate_adapter(v10_adapter);name=V10_NAME;compute_dtype=torch.bfloat16
 else:
  adapter=load_latest_checkpoint(Path.home()/'LLM/outputs'/PINS['step19_7']['archive'],PROJECT/'step19_7_v04_adapter',PINS)
  name='buffett_v5_step19_7_v04_light';compute_dtype=torch.float16
 tokenizer=AutoTokenizer.from_pretrained(str(base),local_files_only=True,trust_remote_code=False)
 verify_tokenizer(tokenizer)
 print('GPU:',torch.cuda.get_device_name(0),'LOADING',name,flush=True)
 model=AutoModelForCausalLM.from_pretrained(str(base),local_files_only=True,trust_remote_code=False,device_map={'':0},quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=compute_dtype))
 model=PeftModel.from_pretrained(model,str(adapter),adapter_name=name,is_trainable=False)
 model.set_adapter(name);model.eval();model.config.use_cache=True
 for p in model.parameters():p.requires_grad_(False)
 def state(adapter_name):return {k:v.detach().cpu().clone() for k,v in get_peft_model_state_dict(model,adapter_name=adapter_name).items()}
 def equal(a,b):return a.keys()==b.keys() and all(a[k].shape==b[k].shape and torch.equal(a[k],b[k]) for k in a)
 weights=state(name);saved=load_file(str(adapter/'adapter_model.safetensors'))
 layers=[l for l in model.modules() if isinstance(l,LoraLayer) and name in l.scaling]
 verify_loaded_adapter(weights,saved,layers,equal)
 for l in layers:l.set_scale(name,1.0)
 def encode(messages):
  prompt=tokenizer.apply_chat_template(messages,tokenize=False,add_generation_prompt=True,enable_thinking=False)
  return tokenizer(prompt,add_special_tokens=False,truncation=False)['input_ids']
 def fingerprint(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
 ns={'model':model,'tokenizer':tokenizer,'MODEL_ID7':'Qwen/Qwen3-4B','MODEL_REVISION7':'1cfa9a7208912126459214e8b04321603b3df60c','MENTOR_LOCK_FINAL':threading.RLock(),'SELECTED_ADAPTER_FINAL':name,'encode_prompt':encode,'fingerprint':fingerprint,'GENERATION_CONFIG':GenerationConfig(do_sample=False,num_beams=1,temperature=1.,top_p=1.,top_k=50,max_new_tokens=224,pad_token_id=151643,eos_token_id=151645,use_cache=True),'state_equal':equal,'get_adapter_state7':state,'ALL_ADAPTER_STATES_FINAL':{name:weights}}
 # Original generation/analyze logic; no dependency on archived training notebook or extra adapters.
 class SchoolMentor(MentorService):
  def __init__(self):
   self.ns=ns;self.model=model;self.model_id=ns['MODEL_ID7'];self.loaded={'buffett':name,'shadow':'base'};self.scales={name:1.0};self.role_metadata={'buffett':{'adapter_sha256':sha(adapter/'adapter_model.safetensors')},'shadow':{'adapter_sha256':None}}
  def analyze(self,case,reason='',response_format='problem_opinion',on_progress=None):
   if response_format!='problem_opinion':raise ValueError('Only original game opinion contract is enabled')
   # Search known topics with the normal threshold. The raw question stays out of retrieval.
   topic,metric=question_topic(reason)
   scoped=bool(topic and (metric or not case['id'] in ('SH17','SH01','SH41')))
   if scoped:
    contextual=dict(case,rag_query=topic if metric else topic+'\n'+case['rag_query'])
    case,report=retrieve_for_case(rag,contextual)
   else:case,report=retrieve_for_case(rag,case)
   case['judgment_contract']='game_judgment_dev_v1'
   result=analyze_independent(self,case,reason,on_progress)
   result['hybrid_rag']=report
   result['rag_context_provided']=bool(report['notes'])
   result['rag_question_topic_matched']=scoped
   print('RAG RESULT',json.dumps({'case_id':case['id'],'status':report['status'],'ids':[d['id'] for d in report['notes']]},ensure_ascii=False),flush=True)
   result['financial_calculations']=case.get('financial_calculations')
   result['financial_statements']=case.get('financial_statements')
   result['financial_trends']=case.get('financial_trends')
   result['valuation_analysis']=case.get('valuation_analysis')
   result['market_analysis']=case.get('market_analysis')
   result['judgment_diagnostics']=assess_pair(result,case,report)
   print('JUDGMENT DIAGNOSTICS',json.dumps(result['judgment_diagnostics'],ensure_ascii=False),flush=True)
   print('ACTUAL MENTOR RESULT',json.dumps({'case_id':result['case_id'],'actual_generations':result['actual_llm_generations'],'opposition':result['opposition'],'runtime_errors':result['runtime_errors'],'model':name},ensure_ascii=False),flush=True)
   return result
 service=SchoolMentor()
 print('MODEL READY:',service.loaded,'TENSORS:',len(weights),'ALL PARAMETERS FROZEN:',all(not p.requires_grad for p in model.parameters()),flush=True)
 return service

def initialize_model_state(state,arm,v10_adapter=None):
 """Publish a ready service only after both retrieval and model loading succeed."""
 state.pop('v5',None);state.pop('rag',None);state.pop('error',None)
 state['status']='모델 준비 중'
 try:
  print('RAG CORPUS AUDIT:',verify_corpus(),flush=True)
  rag=ExpandedGameRAG.load()
  service=load_gpu(arm,rag,v10_adapter)
  state.update(rag=rag,v5=service,status='준비 완료 · Hybrid RAG 연결')
 except Exception as exc:
  state.pop('v5',None);state.pop('rag',None)
  state.update(error=True,status='모델 로딩 실패: '+str(exc))
  traceback.print_exc()

def create_app(arm='step19_7',start_gpu=True,game=None,v10_adapter=None):
 validate_model_request(arm,v10_adapter)
 port=V10_PORT if arm==V10_ARM else PORT
 hosts={f'127.0.0.1:{port}',f'localhost:{port}'}
 origins={'http://'+host for host in hosts}
 label='로컬 연구 · V10 Epoch 1 / 그림자 기본 모델' if arm==V10_ARM else '로컬 GPU · Qwen3-4B · 가치 중심 LoRA / 그림자 기본 모델'
 state={'status':'모델 준비 중','label':label}
 token=secrets.token_urlsafe(32);lock=threading.Lock()
 @asynccontextmanager
 async def lifespan(app):
  if start_gpu:
   threading.Thread(target=initialize_model_state,args=(state,arm,v10_adapter),daemon=True).start()
  yield
 app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
 @app.middleware('http')
 async def gate(request,call_next):
  if request.headers.get('host') not in hosts:return JSONResponse({'error':'loopback only'},status_code=403)
  response=await call_next(request)
  if request.url.path in ('/','/index.html'):response.set_cookie('llm_local_session',token,httponly=True,samesite='strict',secure=False)
  response.headers['X-Content-Type-Options']='nosniff';response.headers['Cache-Control']='no-store'
  return response
 def auth(request,post=False):
  if not hmac.compare_digest(request.cookies.get('llm_local_session',''),token):raise HTTPException(401,'Open the local game first')
  if post and request.headers.get('origin') not in origins:raise HTTPException(403,'Same-origin request required')
 game=game or (SchoolGame(PROJECT/'v10_preview_sessions') if arm==V10_ARM else SchoolGame())
 install(app,state,auth,lock,game=game)
 @app.get('/api/duel/financials/{sid}')
 def finance_report(sid:str,request:Request):
  auth(request)
  from investment_game import GameError
  try:
   session=game.load(sid)
   if session['phase']=='lobby':return {'status':'not_started','calculations':[]}
   symbol=game.event(session)['symbol'];date=game.tape[session['day']]['date']
   report=snapshot(symbol,date);report['financial_statements']=statement_snapshot(symbol,date);report['financial_trends']=trend_snapshot(symbol,date)
   report['valuation_analysis']=valuation_snapshot(snapshot_market(game.tape,session['day'],symbol),report['financial_statements'],report['financial_trends'])
   return report
  except GameError as exc:raise HTTPException(400,str(exc))
 app.mount('/',StaticFiles(directory=ROOT/'web',html=True),name='game')
 return app

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--model',choices=[V10_ARM,'step19_7'],default=V10_ARM);p.add_argument('--rag-smoke',action='store_true');p.add_argument('--v10-adapter',type=Path);args=p.parse_args()
 if args.model==V10_ARM and args.v10_adapter is None:args.v10_adapter=Path.home()/'v10-epoch1-adapter'
 if (args.model==V10_ARM)!=(args.v10_adapter is not None):p.error('--v10-adapter is required only for v10_epoch1')
 verify_package()
 print('PRIVATE DEVELOPMENT GAME ONLY — NOT PRODUCTION APPROVED',flush=True)
 if args.rag_smoke:
  from test_expanded_rag import school_smoke
  print('RAG CORPUS AUDIT:',verify_corpus(),flush=True)
  school_smoke(ExpandedGameRAG.load());sys.exit(0)
 import uvicorn
 uvicorn.run(create_app(args.model,v10_adapter=args.v10_adapter),host='127.0.0.1',port=V10_PORT if args.model==V10_ARM else PORT,access_log=False)
