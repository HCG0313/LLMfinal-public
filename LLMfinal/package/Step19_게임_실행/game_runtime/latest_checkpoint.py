"""Require exact pinned personal V04 digests. Never select newest by mtime."""
import hashlib,json,re,zipfile
from pathlib import Path

def digest(data):return hashlib.sha256(data).hexdigest()
def file_digest(path):
 with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def require(condition,message):
 if not condition:raise RuntimeError(message)

def load_latest_checkpoint(archive,adapter,pins):
 p=pins['step19_7'];archive=Path(archive);adapter=Path(adapter)
 archive_sha=p['archive_sha256'];result_sha=p['result_sha256']
 require(all(isinstance(x,str) and re.fullmatch('[0-9a-f]{64}',x) for x in (archive_sha,result_sha)), 'Final Step19-7 ZIP/RESULT SHA256 pins required')
 require(archive.name==p['archive'] and file_digest(archive)==archive_sha,'Step19-7 archive mismatch')
 with zipfile.ZipFile(archive) as z:
  require(len(z.namelist())==len(set(z.namelist())) and z.testzip() is None,'Step19-7 ZIP integrity failure')
  raw=z.read('RESULT.json');require(digest(raw)==result_sha,'Step19-7 RESULT hash mismatch');r=json.loads(raw)
  require(r.get('status')=='TRAINING_COMPLETE' and r.get('training_completed') is True and r.get('source_files_unchanged') is True and r.get('training_started') is True,'Incomplete checkpoint')
  require(r.get('training_stage')=='19-7' and r.get('training_revision')=='V04_LIGHT_TOP12_ONE_EPOCH' and r.get('global_step')==p['global_step']==12 and r.get('cumulative_personal_steps')==p['cumulative_personal_steps']==24 and r.get('changed_trainable_tensors')==48 and r.get('frozen_adapter_tensors_unchanged')==96 and r.get('trainable_parameters')==983040 and r.get('adapter_parameters_total')==2949120 and r.get('trainable_layers')==list(range(24,36)),'Wrong training revision or adapter')
  require(r.get('source_pins')==pins['source_pins'] and r.get('parent_zip_sha256')==p['parent_zip_sha256'] and r.get('parent_result_sha256')==p['parent_result_sha256'] and r.get('dataset_original_parent_sha256')==p['dataset_original_parent_sha256'] and r.get('package_sha256')==p['package_sha256'] and r.get('dataset_archive_sha256')==p['dataset_archive_sha256'],'Training lineage mismatch')
  require(r.get('memory_preflight',{}).get('passed') is True and r.get('memory_preflight',{}).get('frozen_prefix_no_grad') is True and r.get('selective_loss_parity',{}).get('passed') is True,'Missing preflight verification')
  require(all(r.get('tokens',{}).get(k)==v for k,v in {'rows':48,'total':54966,'assistant':6423,'max':3991,'max_input':3784,'max_assistant':217}.items()),'Token statistics differ from V04 log')
  require(r.get('release_approved') is False,'Unexpected release status')
  for name,expected in p['payload_pins'].items():require(digest(z.read(name))==expected,'Embedded source mismatch: '+name)
  require(r.get('data_sha256')==p['payload_pins']['TRAIN.json'],'Training row hash mismatch')
  require(r.get('adapter_files')==p['adapter_files'],'Adapter file pins mismatch')
  for name,expected in p['adapter_files'].items():require(digest(z.read('ADAPTER/'+name))==expected,'Adapter member mismatch: '+name)
  data={name:z.read('ADAPTER/'+name) for name in ('adapter_config.json','adapter_model.safetensors')}
  cfg=json.loads(data['adapter_config.json']);require(cfg['r']==8 and cfg['lora_alpha']==16 and set(cfg['target_modules'])=={'q_proj','v_proj'},'Adapter config differs')
  adapter.mkdir(exist_ok=True)
  for name,blob in data.items():
   dest=adapter/name
   if dest.exists():require(file_digest(dest)==digest(blob),'Existing adapter differs: '+name)
   else:dest.write_bytes(blob)
 print('STEP19-7 V04 LIGHT CHECKPOINT VERIFIED:',archive_sha,'RESULT:',result_sha,flush=True)
 return adapter
