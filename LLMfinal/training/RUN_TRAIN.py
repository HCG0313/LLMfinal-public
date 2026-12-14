"""Continue the exact personal V03 adapter on the pinned Step19-6 dataset; no fresh adapter."""
import os
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false')
import argparse,hashlib,json,math,zipfile,traceback,sys,shutil,io,collections,re
from pathlib import Path
from datetime import datetime
from importlib.metadata import version
P=argparse.ArgumentParser();P.add_argument('package',type=Path);P.add_argument('--execute-existing-data-training',action='store_true');P.add_argument('--parent-zip',type=Path,required=True);a=P.parse_args()
assert a.execute_existing_data_training,'Explicit private research continuation flag required'
H=Path.home()/'LLM'; SRC=H/'step15-probe.iX9mF8xW';BASE=SRC/'base';V5=SRC/'v5';DATA_PARENT_SHA='609791aab55d8e1c102faeb489db6afa6fea12ce6ef11eb34f12892001c5a79e';DATA_PARENT_RESULT_SHA='52d010f7a862ee0bc48d70d42c8f468afc4c91f0bc44c197df926dc5d5fb7efa';PARENT_SHA='3faeb3cb961ebd1014f7420595b2766f67686c3e1657fd07c34175e076db407b';PARENT_RESULT_SHA='0ca3fbc2b9126d045c8e0fb5c9b5204a4c5764315fac5683a5d969e17373814f'
sha=lambda b:hashlib.sha256(b).hexdigest()
def fh(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
with zipfile.ZipFile(a.package) as z:
 assert z.testzip() is None
 manifest=json.loads(z.read('MANIFEST.json')); assert set(z.namelist())==set(manifest)|{'MANIFEST.json'}
 assert all(sha(z.read(k))==v for k,v in manifest.items());assert fh(Path(__file__))==manifest['RUN_TRAIN.py']
 dataset=z.read('DATASET19_6.zip')
 assert sha(dataset)=='439692931325bc60bd36258e052c44ad7a583fcbd9c2ee78d8357c6ada4dc06b'
 with zipfile.ZipFile(io.BytesIO(dataset)) as dz:
  dm=json.loads(dz.read('MANIFEST.json'));assert dz.testzip() is None and len(dm)==9 and set(dz.namelist())==set(dm)|{'MANIFEST.json'} and all(sha(dz.read(k))==v for k,v in dm.items())
  payload={k:dz.read(k) for k in ('TRAIN.json','DATA_SUMMARY.json','MODEL_PINS.json')}
 payload['RUN_TRAIN.py']=z.read('RUN_TRAIN.py');payload['DATASET19_6.zip']=dataset;payload['SELECTIVE_LOSS.py']=z.read('SELECTIVE_LOSS.py')
 assert fh(Path(__file__).with_name('SELECTIVE_LOSS.py'))==manifest['SELECTIVE_LOSS.py']
 data=json.loads(payload['TRAIN.json']);summary=json.loads(payload['DATA_SUMMARY.json']);pins=json.loads(payload['MODEL_PINS.json'])
 assert len(data)==summary['rows']==48 and len({x['id'] for x in data})==48 and len({x['question'] for x in data})==48
 assert collections.Counter(x['kind'] for x in data)==summary['counts']=={'game_full_context':12,'counterfactual_application':12,'replay':24}
 assert summary['parent_archive_sha256']==DATA_PARENT_SHA and summary['parent_result_sha256']==DATA_PARENT_RESULT_SHA and summary['parent_global_step']==54
 assert all(isinstance(x[k],str) and x[k].strip() for x in data for k in ('system','question','answer'))
 print('DATASET19-6 VERIFIED: 48 rows; original dataset archive unchanged',flush=True)
 assert summary['no_eval_rows'] and summary['excluded_raw_cpt_sft'] and summary['original_hold_flags_unchanged']
 assert len(pins)==12 and all(fh(SRC/k)==v for k,v in pins.items()),'Original Base/V5 hash mismatch'
 print('SOURCE PINS VERIFIED',len(pins),flush=True)
out=H/'outputs'/('BUFFETT_V5_STEP19_7_V04_LIGHT_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'));out.mkdir(parents=True,exist_ok=False)
for k,v in payload.items():(out/k).write_bytes(v)
# Trust only the exact completed parent ZIP reported by the school, not a similarly named adapter.
assert fh(a.parent_zip)==PARENT_SHA,'Parent ZIP hash mismatch'
with zipfile.ZipFile(a.parent_zip) as pz:
 assert pz.testzip() is None and sha(pz.read('RESULT.json'))==PARENT_RESULT_SHA
 parent=json.loads(pz.read('RESULT.json'))
 assert parent['status']=='TRAINING_COMPLETE' and parent['training_completed'] is True and parent['global_step']==12 and parent['changed_trainable_tensors']==48 and parent['frozen_adapter_tensors_unchanged']==96 and parent['training_revision']=='V03_LIGHT_TOP12_ONE_EPOCH'
 assert parent['source_files_unchanged'] is True and parent['source_pins']==pins and parent['parent_zip_sha256']==DATA_PARENT_SHA and parent['parent_result_sha256']==DATA_PARENT_RESULT_SHA and parent['dataset_archive_sha256']==sha(dataset) and parent['data_sha256']==sha(payload['TRAIN.json']) and parent['package_sha256']=='9a7f880a837f905ed83b190229b13e64ef1b4eb993b10bfd789e6462fce688f1' and parent['release_approved'] is False
 parent_dir=out/'PARENT_ADAPTER';parent_dir.mkdir()
 for name in ('adapter_config.json','adapter_model.safetensors'):
  b=pz.read('ADAPTER/'+name);assert sha(b)==parent['adapter_files'][name];(parent_dir/name).write_bytes(b)
V5=parent_dir
parent_hashes={f.name:fh(f) for f in V5.iterdir()};print('PARENT CHECKPOINT VERIFIED: STEP19-7 V03 LIGHT',flush=True)
r={'scope':'PRIVATE_EXISTING_DATA_CONTINUATION','status':'STARTED','training_started':False,'training_completed':False,'source_adapter':'step19_7_v03_light','prior_personal_steps':12,'dataset_original_parent_sha256':DATA_PARENT_SHA,'parent_zip_sha256':PARENT_SHA,'parent_result_sha256':PARENT_RESULT_SHA,'parent_adapter_hashes':parent_hashes,'base_changed':False,'source_pins':pins,'package_sha256':fh(a.package),'data_sha256':sha(payload['TRAIN.json']),'dataset_archive_sha256':sha(dataset),'training_stage':'19-7','original_hold_flags_unchanged':True,'raw_corpus_used':False,'independent_review_completed':False,'release_approved':False,'smoke':[],'smoke_is_training_recall':True}
def save():
 t=out/'RESULT.tmp';t.write_text(json.dumps(r,ensure_ascii=False,indent=2,default=str,allow_nan=False),encoding='utf8');t.replace(out/'RESULT.json')
save()
try:
 import torch
 import inspect
 from SELECTIVE_LOSS import selective_loss
 from transformers import AutoTokenizer,AutoModelForCausalLM,BitsAndBytesConfig,DataCollatorForSeq2Seq,Trainer,TrainingArguments,GenerationConfig,set_seed
 from peft import PeftModel,LoraConfig,prepare_model_for_kbit_training
 from safetensors.torch import load_file
 assert torch.cuda.is_available();set_seed(42)
 r['environment']={k:version(k) for k in ('torch','transformers','peft','bitsandbytes','accelerate')};r['gpu']=torch.cuda.get_device_name(0)
 assert r['environment']['transformers']=='4.53.3' and r['environment']['peft']=='0.16.0',('unexpected runtime versions',r['environment'])
 r['training_revision']='V04_LIGHT_TOP12_ONE_EPOCH';r['cumulative_personal_steps_expected']=24;r['failed_v01_zip_sha256']='a411e5a49be26ef564cdd0ebf8a9d85a652b313eb6b644f4aa45d67e4e6e1153';r['vram_before_load']=list(torch.cuda.mem_get_info());save()
 tok=AutoTokenizer.from_pretrained(str(BASE),local_files_only=True,trust_remote_code=False);tok.padding_side='right'
 assert tok.eos_token_id==151645 and tok.pad_token_id==151643
 assert sha(tok.chat_template.encode())=='a55ee1b1660128b7098723e0abcd92caa0788061051c62d51cbe87d9cf1974d8'
 context_limit=int(json.loads((BASE/'config.json').read_text())['max_position_embeddings'])
 assert context_limit>=4608,('context limit',context_limit)
 def render(x):return tok.apply_chat_template([{'role':'system','content':x['system']},{'role':'user','content':x['question']}],tokenize=False,add_generation_prompt=True,enable_thinking=False)
 def enc(s):return tok(s,add_special_tokens=False,truncation=False)['input_ids']
 tr=[];token_rows=[]
 for x in data:
  prompt=render(x);xx=enc(prompt);yy=enc(x['answer']+'<|im_end|>');ids=xx+yy
  assert ids==enc(prompt+x['answer']+'<|im_end|>'),('token boundary',x['id'])
  assert 0<len(xx)<=4096 and 1<len(yy)<=512 and len(ids)<=4608 and ((len(ids)+7)//8)*8<=context_limit and yy[-1]==tok.eos_token_id and yy.count(tok.eos_token_id)==1 and tok.pad_token_id not in ids,('token contract',x['id'],len(ids))
  tr.append({'input_ids':ids,'attention_mask':[1]*len(ids),'labels':[-100]*len(xx)+yy});token_rows.append({'id':x['id'],'input':len(xx),'assistant':len(yy),'total':len(ids)})
 coll=DataCollatorForSeq2Seq(tok,model=None,padding=True,pad_to_multiple_of=8,label_pad_token_id=-100,return_tensors='pt')
 for off in range(0,len(tr),4):
  fs=tr[off:off+4];batch=coll(fs)
  for i,f in enumerate(fs):
   n=len(f['input_ids']);assert batch['labels'][i,:n].tolist()==f['labels'] and batch['labels'][i,n:].eq(-100).all()
 r['tokens']={'rows':len(tr),'total':sum(x['total'] for x in token_rows),'assistant':sum(x['assistant'] for x in token_rows),'max':max(x['total'] for x in token_rows),'max_input':max(x['input'] for x in token_rows),'max_assistant':max(x['assistant'] for x in token_rows),'by_row':token_rows};r['token_contract']={'per_row_system':True,'assistant_only':True,'single_eos':True,'truncation':False,'max_input':4096,'max_total':4608,'model_context':context_limit};save()
 print('TRAINING DATA:',summary['counts'],flush=True);print('TOKENS:',{k:v for k,v in r['tokens'].items() if k!='by_row'},flush=True)
 model=AutoModelForCausalLM.from_pretrained(str(BASE),local_files_only=True,trust_remote_code=False,device_map={'':0},attn_implementation='sdpa',quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16))
 model=prepare_model_for_kbit_training(model,use_gradient_checkpointing=True,gradient_checkpointing_kwargs={'use_reentrant':False})
 cfg=LoraConfig.from_pretrained(str(V5));assert cfg.r==8 and cfg.lora_alpha==16 and set(cfg.target_modules)=={'q_proj','v_proj'}
 model=PeftModel.from_pretrained(model,str(V5),is_trainable=True);model.peft_config['default'].base_model_name_or_path=str(BASE)
 params={n:p for n,p in model.named_parameters() if p.requires_grad};assert len(params)==144 and all('lora_' in n for n in params)
 r['trainable_parameters']=sum(p.numel() for p in params.values());assert r['trainable_parameters']==2949120
 initial={n:p.detach().cpu().clone() for n,p in params.items()}
 # Prove that training starts from the original V5 tensor values, not a fresh LoRA.
 stored=load_file(str(V5/'adapter_model.safetensors'),device='cpu');assert len(stored)==len(initial)
 for n,p in initial.items():
  k=n.replace('.default.weight','.weight');assert k in stored and torch.equal(p.to(stored[k].dtype),stored[k]),('adapter mismatch',n)
 del stored
 print('PARENT LOADED: 144 adapter tensors match STEP19-7 V03 LIGHT',flush=True)
 # Keep the complete rank-8 adapter; only its final 12 transformer layers update.
 core=model.get_base_model();layer_count=int(core.config.num_hidden_layers)
 assert layer_count==36
 all_params=params
 layers={n:int(re.search(r'\.layers\.(\d+)\.',n).group(1)) for n in all_params}
 assert collections.Counter(layers.values())=={i:4 for i in range(layer_count)}
 first=layer_count-12
 for n,p in all_params.items():p.requires_grad_(layers[n]>=first)
 params={n:p for n,p in all_params.items() if p.requires_grad}
 assert len(params)==48 and sum(p.numel() for p in params.values())==983040
 # Non-reentrant checkpointing does not require an embedding input-grad hook.
 if getattr(core,'_require_grads_hook',None) is not None:core.disable_input_require_grads()
 assert model.is_gradient_checkpointing
 r['adapter_parameters_total']=r['trainable_parameters'];r['trainable_parameters']=sum(p.numel() for p in params.values());r['trainable_layers']=list(range(first,layer_count));r['frozen_adapter_tensors']=96
 print('LIGHT TRAINABLE:',len(params),'tensors;',r['trainable_parameters'],'parameters; layers',first,'to',layer_count-1,flush=True)
 model.config.use_cache=False
 assert model.config.model_type=='qwen3' and 'logits_to_keep' in inspect.signature(model.get_base_model().forward).parameters
 assert model.config._attn_implementation=='sdpa'
 # A short real row: compare full and selective causal loss without weight updates.
 shortest=min(range(len(tr)),key=lambda i:len(tr[i]['input_ids']))
 b={k:v.to('cuda:0') for k,v in coll([tr[shortest]]).items()}
 model.eval()
 with torch.no_grad():
  ref=model(**b,use_cache=False).loss
  opt=selective_loss(model,b)
  assert torch.isfinite(ref).item() and torch.isfinite(opt).item() and torch.allclose(ref,opt,rtol=1e-4,atol=1e-3),('loss parity',float(ref),float(opt))
  r['selective_loss_parity']={'row':data[shortest]['id'],'full':float(ref),'selective':float(opt),'passed':True}
 print('SELECTIVE LOSS PARITY VERIFIED:',r['selective_loss_parity'],flush=True)
 del b,ref,opt;torch.cuda.empty_cache();save()
 # Evaluate exactly the same three recall rows before and after any optimizer update.
 def run_recall(stage):
  rows=[];model.eval();previous_cache=model.config.use_cache;model.config.use_cache=True
  try:
   for row_id in ('S196-003','S196-008','S196-011'):
    row=next(x for x in data if x['id']==row_id)
    inp=gen=None
    try:
     with torch.inference_mode():
      inp=tok(render(row),return_tensors='pt',add_special_tokens=False).to('cuda:0')
      gc=GenerationConfig(do_sample=False,num_beams=1,temperature=1.,top_p=1.,top_k=50,max_new_tokens=448,pad_token_id=tok.pad_token_id,eos_token_id=tok.eos_token_id)
      gen=model.generate(**inp,generation_config=gc,use_model_defaults=False,do_sample=False,num_beams=1,temperature=1.,top_p=1.,top_k=50,max_new_tokens=448,pad_token_id=tok.pad_token_id,eos_token_id=tok.eos_token_id)
      ts=gen[0,inp['input_ids'].shape[1]:].tolist();grams=[tuple(ts[i:i+12]) for i in range(max(0,len(ts)-11))]
      x={'row_id':row_id,'training_recall_only':True,'prompt_sha256':sha(render(row).encode()),'answer':tok.decode(ts,skip_special_tokens=True),'generated_tokens':len(ts),'eos_reached':bool(ts and ts[-1]==tok.eos_token_id),'repeat12_fraction':(len(grams)-len(set(grams)))/len(grams) if grams else 0.0}
    except Exception as exc:x={'row_id':row_id,'error':repr(exc)}
    finally:del inp,gen;torch.cuda.empty_cache()
    rows.append(x);print(stage+' TRAINING RECALL ONLY',json.dumps(x,ensure_ascii=False),flush=True)
  finally:model.config.use_cache=previous_cache;torch.cuda.empty_cache()
  return rows
 r['before_smoke']=run_recall('BEFORE');save()
 assert len(r['before_smoke'])==3 and all('error' not in x for x in r['before_smoke']),'Before recall diagnostic failed; no training started'

 # Test the longest real training sequence with backward, without optimizer updates.
 # This is an early memory/gradient feasibility check, not a model comparison.
 assert int(model.config.max_position_embeddings)==context_limit
 model.train();model.zero_grad(set_to_none=True);torch.cuda.empty_cache();torch.cuda.reset_peak_memory_stats()
 longest=max(range(len(tr)),key=lambda i:len(tr[i]['input_ids']))
 batch={k:v.to('cuda:0') for k,v in coll([tr[longest]]).items()}
 r['memory_preflight']={'row':data[longest]['id'],'padded_tokens':int(batch['input_ids'].shape[1]),'passed':False,'supervised_logits_positions':int(batch['labels'].ne(-100).sum()),'attention':'sdpa','vram_before_backward':list(torch.cuda.mem_get_info())};save()
 # Confirm the frozen prefix has no autograd graph on the longest row.
 prefix_grad=[]
 def prefix_hook(module, inputs, output):
  value=output[0] if isinstance(output,(tuple,list)) else output
  prefix_grad.append(bool(value.requires_grad))
 hook=core.model.layers[first-1].register_forward_hook(prefix_hook)
 try:loss=selective_loss(model,batch)
 finally:hook.remove()
 assert prefix_grad and not any(prefix_grad),('Frozen prefix unexpectedly tracks gradients',prefix_grad)
 r['memory_preflight']['frozen_prefix_no_grad']=True
 assert torch.isfinite(loss).item();loss.backward();torch.cuda.synchronize()
 assert all(p.grad is not None and torch.isfinite(p.grad).all().item() for p in params.values()) and all(p.grad is None for n,p in all_params.items() if n not in params)
 r['memory_preflight'].update(passed=True,loss=float(loss.detach().cpu()),peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved(),total_vram_bytes=torch.cuda.get_device_properties(0).total_memory)
 del loss,batch;model.zero_grad(set_to_none=True);torch.cuda.empty_cache();set_seed(42)
 assert all(torch.equal(initial[n],p.detach().cpu()) for n,p in all_params.items()),'Preflight changed weights'
 print('LONGEST ROW FORWARD/BACKWARD VERIFIED:',r['memory_preflight'],flush=True);save();torch.cuda.reset_peak_memory_stats()
 args=TrainingArguments(output_dir=str(out/'trainer'),per_device_train_batch_size=1,gradient_accumulation_steps=4,num_train_epochs=1,learning_rate=1e-5,lr_scheduler_type='cosine',warmup_ratio=.05,optim='adamw_torch',max_grad_norm=1.,fp16=False,bf16=False,gradient_checkpointing=False,save_strategy='no',logging_steps=5,report_to=[],seed=42,data_seed=42,remove_unused_columns=False,dataloader_num_workers=0,disable_tqdm=True,label_names=['labels'])
 class SelectiveTrainer(Trainer):
  def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):
   return selective_loss(model,inputs,num_items_in_batch,return_outputs)
 r['training_arguments']=args.to_dict();trainer=SelectiveTrainer(model=model,args=args,train_dataset=tr,data_collator=coll)
 assert trainer.accelerator.num_processes==1
 trainer.model_accepts_loss_kwargs=True  # Trainer supplies supervised-token count over the accumulation window.
 r['loss_implementation']='selective shifted logits; token-count normalized over gradient accumulation';save()
 print('===== ACTUAL V5 CONTINUATION TRAINING =====',flush=True);r['training_started']=True;save();result=trainer.train()
 r['training_peak_allocated_bytes']=torch.cuda.max_memory_allocated();r['training_peak_reserved_bytes']=torch.cuda.max_memory_reserved();r['metrics']=result.metrics;r['log_history']=trainer.state.log_history;r['global_step']=trainer.state.global_step
 assert r['global_step']==12 and math.isfinite(float(result.training_loss));assert all(math.isfinite(x['loss']) for x in r['log_history'] if 'loss' in x)
 assert all(torch.isfinite(p).all().item() for p in params.values());r['changed_trainable_tensors']=sum(not torch.equal(initial[n],p.detach().cpu()) for n,p in params.items());assert 0<r['changed_trainable_tensors']<=48;assert all(torch.equal(initial[n],p.detach().cpu()) for n,p in all_params.items() if n not in params);r['frozen_adapter_tensors_unchanged']=96
 model.gradient_checkpointing_disable();model.config.use_cache=True;model.save_pretrained(str(out/'ADAPTER'),safe_serialization=True)
 new=load_file(str(out/'ADAPTER'/'adapter_model.safetensors'),device='cpu');assert len(new)==144
 for n,p in all_params.items():
  k=n.replace('.default.weight','.weight');assert k in new and torch.equal(p.detach().cpu().to(new[k].dtype),new[k]),('save mismatch',n)
 del new
 r['adapter_files']={p.name:fh(p) for p in (out/'ADAPTER').iterdir() if p.is_file()};r['training_completed']=True;save()
 assert all(fh(SRC/k)==v for k,v in pins.items()) and fh(a.parent_zip)==PARENT_SHA and all(fh(V5/k)==v for k,v in parent_hashes.items());r['source_files_unchanged']=True;r['status']='TRAINING_COMPLETE';save()
 # Save all raw answers; comparison is diagnostic only, not an independent evaluation.
 del trainer,result;torch.cuda.empty_cache();model.eval()
 r['smoke']=run_recall('AFTER')
 def metrics(rows):
  valid=[x for x in rows if 'error' not in x]
  return {'generated':len(valid),'eos':sum(x['eos_reached'] for x in valid),'length_limited':sum(x['generated_tokens']==448 and not x['eos_reached'] for x in valid),'repeat12_mean':sum(x['repeat12_fraction'] for x in valid)/len(valid) if valid else None}
 before=metrics(r['before_smoke']);after=metrics(r['smoke']);r['recall_comparison']={'before':before,'after':after,'scope':'same 3 training recall rows; not independent; semantic review required'}
 r['recall_diagnostic_nonregression']=bool(before['generated']==after['generated']==3 and after['eos']>=before['eos'] and after['repeat12_mean']<=before['repeat12_mean'])
 r['cumulative_personal_steps']=12+r['global_step'];r['additional_epoch_auto_approved']=False
 print('RECALL COMPARISON',json.dumps(r['recall_comparison'],ensure_ascii=False),flush=True);save()
except Exception as exc:r['status']='FAILED';r['error']=repr(exc);traceback.print_exc()
finally:
 save();dest=out.with_suffix('.zip')
 with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED) as z:
  for f in sorted(out.rglob('*')):
   if f.is_file() and not ({'trainer','PARENT_ADAPTER'} & set(f.relative_to(out).parts)):z.write(f,str(f.relative_to(out)))
 print('===== V5 CONTINUATION RESULT =====',flush=True)
 for k in ('status','training_completed','global_step','metrics','changed_trainable_tensors','source_files_unchanged','release_approved'):print(k.upper(),r.get(k),flush=True)
 print('ADAPTER DIRECTORY:',out/'ADAPTER',flush=True);print('RESULT ZIP:',dest,flush=True);print('ZIP SHA256:',fh(dest),flush=True);print('RESULT SHA256:',fh(out/'RESULT.json'),flush=True)
sys.exit(0 if r['status']=='TRAINING_COMPLETE' else 1)
