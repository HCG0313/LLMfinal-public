"""Two separately trained research mentors, sharing one immutable quantized base."""
import contextlib,copy,json,re,time,uuid
from pathlib import Path
import torch
from safetensors.torch import load_file
from peft.tuners.lora.layer import LoraLayer
from protocol import ROOT,CARDS,build_messages,parse_answer,read
from generation_quality import repeat_fraction
CATALOG={c['id']:c for c in read(ROOT/'case_catalog.json')}
RULES={
'BF40':['CEO','대표','경영진','사장','임원','횡령','감사','회계','공시','사임','해임','논란','스캔들','상장폐지','상폐'],
'BF35':['만기','차환','차입','대출','현금 필요','비상','상환','보험'],
'BF37':['감가상각','유지비','유지 투자','회계 이익','영업현금','순이익','실적','매각'],
'BF38':['증자','추가 투자','인수','증설','계약','신제품','수익률'],
'BF39':['규제','보장 폐지','요금','제재','소송'],
'BF42':['주가','급락','하락률','고점','반값','안전마진','물타기'],
'BF24':['가격','가치','배당','매입','저평가'],
'BF01':['ETF','펀드','분산','추천','경쟁','이해','몰빵','올인','테마주'],
'BF36':['이탈','결함','해지','하향','리콜','악화'],
'BF41':['금리','예측','침체','반등','과신']}
def normalize(s):return re.sub(r'\s+','',s).casefold()
def custom_case(title,facts,unknowns,company='가상 입력 기업'):
 text=normalize(title+' '+facts+' '+unknowns)
 ranked=sorted(((sum(normalize(k) in text for k in words),pid) for pid,words in RULES.items()),key=lambda x:(-x[0],x[1]))
 bids=[pid for score,pid in ranked if score][:1] or ['BF01']
 if any(normalize(k) in text for k in ['비상 지출','생활비 부족','등록금','다음 달 쓸','다음 주 쓸']) and any(normalize(k) in text for k in ['투자자','사용자','개인']):bids=['BF35']
 sid='SEC04' if any(normalize(k) in text for k in ['손절','체결','호가','거래 정지']) else 'SEC03' if any(normalize(k) in text for k in ['분산','집중','ETF','비중','몰빵','올인']) else 'SEC01' if any(normalize(k) in text for k in ['CEO','대표','경영진','사장','임원','횡령','감사','공시','소문','조사','상장폐지','상폐']) else 'SEC02'
 return dict(id='CUSTOM',title=title,company=company,facts=[facts],unknowns=[unknowns] if unknowns else ['추가로 확인할 정보가 입력되지 않았다.'],buffett_evidence=bids,shadow_evidence=[sid],fictional=True,evidence_match_specific=any(score for score,_ in ranked))

class MentorService:
 def __init__(self,ns):
  self.ns=ns;self.model=ns['model'];self.model_id=ns['MODEL_ID7'];self.loaded={};self.scales={};self.role_metadata={}
  manifest=read(ROOT/'run/training_manifest.json')
  for filename,expected in manifest.get('input_artifact_sha256',{}).items():
   assert ns['hashlib'].sha256((ROOT/filename).read_bytes()).hexdigest()==expected,'Training input changed: '+filename
  complete=read(ROOT/'run/complete.json')
  selection_path=ROOT/'runtime_selection.json'
  selected=read(selection_path).get('roles',complete['roles']) if selection_path.exists() else complete['roles']
  if selected.get('shadow',{}).get('runtime_adapter_name')=='shadow_v6':
   corrective=read(ROOT/'corrective_v6/run/training_manifest.json')
   for filename,key in [('train.json','train_sha256'),('dev.json','dev_sha256')]:
    assert ns['hashlib'].sha256((ROOT/'corrective_v6'/filename).read_bytes()).hexdigest()==corrective[key]
  reload_proof={}
  for role,row in selected.items():
   self.role_metadata[role]=row
   if row.get('mode')=='base':
    base_manifest=read(ROOT.parent/'base_manifest.json')
    assert base_manifest['repo']==self.model_id and base_manifest['revision']==ns['MODEL_REVISION7']
    verified={}
    for item in base_manifest['files']:
     digest=ns['hashlib'].sha256()
     with (ROOT.parent/'base'/item['name']).open('rb') as handle:
      for chunk in iter(lambda:handle.read(8*1024*1024),b''):digest.update(chunk)
     assert digest.hexdigest()==item['sha256'],'Base file changed: '+item['name']
     verified[item['name']]=digest.hexdigest()
    self.loaded[role]='base'
    reload_proof[role]={'adapter':'base','uses_trained_lora':False,'base_revision':ns['MODEL_REVISION7'],'base_files_sha256_verified':verified}
    continue
   name=row.get('runtime_adapter_name',role+'_v5');path=Path(row['adapter_directory'])
   assert ns['hashlib'].sha256((path/'adapter_model.safetensors').read_bytes()).hexdigest()==row['adapter_sha256']
   self.model.load_adapter(path,adapter_name=name,is_trainable=False)
   ns['EXPECTED_ADAPTERS_FINAL'].add(name)
   ns['ALL_ADAPTER_STATES_FINAL'][name]=ns['get_adapter_state7'](name)
   assert ns['state_equal'](ns['ALL_ADAPTER_STATES_FINAL'][name],load_file(str(path/'adapter_model.safetensors'))),'Saved and loaded adapter differ: '+name
   ns['ALL_ADAPTER_HASHES_FINAL'][name]=row['adapter_sha256'];self.loaded[role]=name
   scale=float(row.get('adapter_multiplier',1.0));assert 0<scale<=1
   self.scales[name]=scale
   layers=[m for m in self.model.modules() if isinstance(m,LoraLayer) and name in m.scaling]
   assert len(layers)==72
   for layer in layers:layer.set_scale(name,scale)
   assert all(layer.scaling[name]==scale*layer.lora_alpha[name]/layer.r[name] for layer in layers)
   reload_proof[role]={'adapter':name,'sha256':row['adapter_sha256'],'adapter_directory':str(path),'loaded_tensors_match_saved_file':True,'uses_trained_lora':True,'adapter_multiplier':scale,'scale_verified_layers':len(layers)}
  self.model.set_adapter(ns['SELECTED_ADAPTER_FINAL'])
  for p in self.model.parameters():p.requires_grad_(False)
  self.model.eval()
  (ROOT/'fresh_reload_validation.json').write_text(json.dumps({'separate_from_training_process':True,'roles':reload_proof,'all_parameters_frozen':all(not p.requires_grad for p in self.model.parameters())},ensure_ascii=False,indent=2),encoding='utf-8')

 def generate(self,messages,adapter,opposing_choice=None,opposing_available=True,trade_choices=None,max_new_tokens=320,opinion_format=False,natural_choices=False,independent=False,brief_answer=False):
  ids=self.ns['encode_prompt'](messages)
  input_limit=4096 if independent else 1536
  context_limit=getattr(self.model.config,'max_position_embeddings',None)
  if len(ids)>input_limit or (isinstance(context_limit,int) and len(ids)+max_new_tokens>context_limit):raise ValueError(f'입력 한도 초과: {len(ids)} 토큰 (입력 상한 {input_limit}, 생성 {max_new_tokens}). 근거를 임의로 잘라내지 않습니다.')
  model=self.model;is_base=adapter=='base';model.set_adapter(self.ns['SELECTED_ADAPTER_FINAL'] if is_base else adapter)
  if not is_base:assert model.active_adapters==[adapter], 'Wrong role adapter enabled'
  layers=[m for m in model.modules() if isinstance(m,LoraLayer)]
  if not is_base:
   for layer in layers:
    if adapter in layer.scaling:layer.set_scale(adapter,self.scales[adapter])
  for p in model.parameters():p.requires_grad_(False)
  model.eval();model.config.use_cache=True;model.gradient_checkpointing_disable()
  generation=copy.deepcopy(self.ns['GENERATION_CONFIG']);generation.max_new_tokens=max_new_tokens;generation.repetition_penalty=1.12 if opinion_format else 1.05
  if independent:
   if opinion_format or natural_choices or opposing_choice:raise ValueError('Independent generation cannot force choices')
   generation.repetition_penalty=1.12;generation.no_repeat_ngram_size=5
  if natural_choices:generation.bad_words_ids=[self.ns['tokenizer'].encode(word,add_special_tokens=False) for word in ['[BF','[SEC','BF','SEC']]
  batch=torch.tensor([ids],device='cuda:0');t=time.perf_counter()
  context=model.disable_adapter() if is_base else contextlib.nullcontext()
  processors=[]
  stopping=[]
  if brief_answer:
   from transformers import StoppingCriteria
   tokenizer=self.ns['tokenizer']
   def brief_complete(text):
    # A decimal point is part of a calculation, not a sentence boundary.
    text=re.sub(r'(?<=\d)\.(?=\d)', '·', text)
    return bool(re.fullmatch(r'\s*[^.!?。！？]{10,}[.!?。！？]\s*[^.!?。！？]{10,}[.!?。！？]',text))
   class BriefStop(StoppingCriteria):
    def __call__(self,input_ids,scores,**kwargs):
     if input_ids.shape[1]-len(ids)<28:return False
     answer=tokenizer.decode(input_ids[0,len(ids):].tolist(),skip_special_tokens=True).strip()
     return brief_complete(answer)
   stopping.append(BriefStop())
  if opinion_format:
   from investment_opinions import OpinionStructureProcessor
   processors.append(OpinionStructureProcessor(self.ns['tokenizer'],len(ids)))
   if not opposing_choice:
    from investment_opinions import MentorChoiceProcessor
    processors.append(MentorChoiceProcessor(self.ns['tokenizer'],len(ids),trade_choices,natural=natural_choices))
  if opposing_choice:
   from investment_opinions import OpposingPrefixProcessor
   processors.append(OpposingPrefixProcessor(self.ns['tokenizer'],len(ids),opposing_choice,opposing_available,natural=natural_choices))
  with context,torch.inference_mode(),torch.autocast('cuda',dtype=torch.float16,cache_enabled=False):
   if is_base:assert all(layer.disable_adapters for layer in layers),'Base mode still has an enabled adapter'
   output=model.generate(input_ids=batch,attention_mask=torch.ones_like(batch),generation_config=generation,use_model_defaults=False,do_sample=False,num_beams=1,logits_processor=processors,stopping_criteria=stopping)
  torch.cuda.synchronize();generated=output[0,len(ids):].detach().cpu().tolist();eos=generation.eos_token_id;eos=[eos] if isinstance(eos,int) else eos
  stopped=bool(generated and generated[-1] in eos)
  answer=self.ns['tokenizer'].decode(generated,skip_special_tokens=True).strip()
  brief_stop=bool(brief_answer and not stopped and brief_complete(answer))
  return {'answer':answer,'brief_answer':brief_answer,'stopped_at_brief_boundary':brief_stop,'input_tokens':len(ids),'generated_tokens':len(generated),'elapsed_seconds':time.perf_counter()-t,'generation_limit_reached':len(generated)>=max_new_tokens and not (stopped or brief_stop),'stopped_by_eos':stopped,'actual_local_llm_generation':True,'adapters_disabled_during_generation':is_base,'adapter_multiplier':0.0 if is_base else self.scales[adapter],'prompt_sha256':self.ns['fingerprint'](ids),'debate_choice_assigned_by_game':opposing_choice,'opposing_prefix_constrained':bool(opposing_choice),'provided_reference_id_constrained':None,'uses_evidence_cards':False if opinion_format else None,'natural_choices':natural_choices,'max_new_tokens':max_new_tokens,'independent_generation':independent,'repeat12_fraction':repeat_fraction(generated,12) if independent else None,'repetition_penalty':generation.repetition_penalty,'no_repeat_ngram_size':getattr(generation,'no_repeat_ngram_size',0)}

 def analyze(self,case,reason='',response_format='three_section',on_progress=None):
  if response_format=='problem_opinion':
   from investment_opinions import analyze_opposition
   return analyze_opposition(self,case,reason,on_progress=on_progress)
  builder,parser=build_messages,parse_answer
  results={};errors={};buffett_view='버핏형 실제 응답은 아직 검증되지 않았다. 장기 사업가치를 중시하는 접근의 빠진 위험을 같은 사실로 검토한다.'
  used_actual=False
  with self.ns['MENTOR_LOCK_FINAL']:
   try:
    for role in ['buffett','shadow']:
     try:
      messages=builder(case,role,reason,buffett_view if role=='shadow' else None)
      generated=self.generate(messages,self.loaded[role]);validation=parser(generated['answer'],bool(reason.strip()),case[role+'_evidence'],generated)
      results[role]={'role':role,'adapter':self.loaded[role],'adapter_sha256':self.role_metadata[role].get('adapter_sha256'),'uses_trained_lora':self.loaded[role]!='base','raw_answer':generated['answer'],'sections_unreviewed':validation['sections'],'validation':validation,'generation':{k:v for k,v in generated.items() if k!='answer'},'evidence_provided':[CARDS[pid] for pid in case[role+'_evidence']],'semantic_review_completed':False,'approved_answer':None}
      if role=='buffett' and validation['technical_checks_passed']:
       opinion=validation['sections'].get('의견') or validation['sections'].get('시선','')
       candidate_view=re.sub(r'\[(?:BF\d+|SEC\d+)\]','',opinion).strip()
       if candidate_view:buffett_view=candidate_view;used_actual=True
     except Exception as exc:errors[role]=str(exc);results[role]=None
   finally:
    self.model.set_adapter(self.ns['SELECTED_ADAPTER_FINAL'])
    for p in self.model.parameters():p.requires_grad_(False)
    for name in self.loaded.values():
     if name!='base':assert self.ns['state_equal'](self.ns['ALL_ADAPTER_STATES_FINAL'][name],self.ns['get_adapter_state7'](name))
  return dict(analysis_id=uuid.uuid4().hex,model_id=self.model_id,model_revision=self.ns['MODEL_REVISION7'],case_id=case['id'],case={k:case[k] for k in ['id','title','company','facts','unknowns']},source_match_specific=case.get('evidence_match_specific',True),mentors=results,runtime_errors=errors,actual_llm_generations=sum(v is not None for v in results.values()),shadow_uses_generated_buffett_view=used_actual,shadow_input_buffett_view=buffett_view,shadow_evidence_independent_of_buffett_claims=True,unreviewed_research_only=True,prewritten_answer_substitution=False)
