"""Read-only V10 school training preflight. Never loads the 4B model or starts training."""
import argparse
import hashlib
import importlib
import importlib.metadata as md
import json
from pathlib import Path

STAGES = {
    'STEP_B11_6_1_SCHOOL_V10_ADVANCED_DATASET_20261214_193145_044708': 'aa51a0b33752685da68fad3d6c7e218a9b1ad6cbce255eebbbdd6b99e0446e12',
    'STEP_B11_4_SCHOOL_QLORA_20261214_183633_7rwdRW': '82e91d18763d28f088ff75cd8c3fe774f95c18ae5bd547474eaa1d397bcd8d86',
    'STEP_B9_4_3_SCHOOL_COMPACT_MENTOR_20261212_212752_949778': '5d39a6248a01f3173b29c59c41e18229552f603d269f36773d739dcd3ff154c4',
    'STEP_B8_2_2_SCHOOL_CORRECTION_DESIGN_20261212_202743_770630': '32cbd4f693ebfa354eb9d86c471cfffbc80afae6ca3bdb96ad74f41ad5a7c3cc',
    'STEP_B11_3_SCHOOL_TARGETED_FINANCIAL_SFT_DATASET_20261214_183000_667539': 'b35e5ab4c265d85b5298cf28aa25b687061aaf4f97d233f6ec1351e93518d2ed',
    'STEP_B8_3_4_4_SCHOOL_EXTENDED_LINEAGE_20261212_205024_571054': 'c90b3fbbd9fe6f537728c3bb46ff552013fce4d0d500009d2a0a57b612d31806',
    'STEP_B11_5_3_SCHOOL_RETENTION_20261214_191923_FmlSyB': '28785ecc217c8e50b3d5600e82d30552d756e879fbfb08b451e0c01d8136d9ea',
}
DATA = next(iter(STAGES))
MODEL_PINS = '_UPGRADE_STAGE_STEP19_9_6_2_V07_20261211/MODEL_PINS.json'
MODEL_PINS_SHA = '859a6ca9ec4bb1831ab4a8a497a456f2969f36f5b45271d8d7ed1afb82aba591'
PACKAGES = {'torch':'2.3.0','transformers':'4.53.3','peft':'0.16.0','bitsandbytes':'0.46.1','accelerate':'1.8.1','safetensors':'0.5.3'}
TEMPLATE_SHA = 'a55ee1b1660128b7098723e0abcd92caa0788061051c62d51cbe87d9cf1974d8'


def check(path, expected):
    try:
        with path.open('rb') as f:
            actual = hashlib.file_digest(f, 'sha256').hexdigest()
        return {'status':'match' if actual == expected else 'mismatch','sha256':actual}
    except FileNotFoundError:
        return {'status':'missing'}
    except OSError as exc:
        return {'status':'unreadable','error_type':type(exc).__name__}


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def all_match(items, count):
    return len(items) == count and all(v['status'] == 'match' for v in items.values())


def preflight(root):
    manifests, payload = {}, {}
    for stage, expected in STAGES.items():
        folder = root/'outputs'/stage
        manifests[stage] = check(folder/'MANIFEST.json', expected)
        if manifests[stage]['status'] == 'match':
            for name, digest in read(folder/'MANIFEST.json')['files'].items():
                payload[stage+'/'+name] = check(folder/name, digest)
    pins_file = check(root/MODEL_PINS, MODEL_PINS_SHA)
    source = root/'step15-probe.iX9mF8xW'
    models = {}
    if pins_file['status'] == 'match':
        for name, expected in read(root/MODEL_PINS)['source_pins'].items():
            models[name] = check(source/name, expected)
    deps = {}
    for name, expected in PACKAGES.items():
        try:
            actual = md.version(name)
            deps[name] = {'expected':expected,'actual':actual,'match':actual == expected}
            try:
                importlib.import_module(name)
                deps[name]['import_ok'] = True
            except Exception as exc:
                deps[name].update(import_ok=False,error_type=type(exc).__name__)
        except md.PackageNotFoundError:
            deps[name] = {'expected':expected,'actual':None,'match':False,'import_ok':False}
    gpu = {'cuda_available':False,'bf16_supported':False,'free_bytes':None,'total_bytes':None,'minimum_free_bytes':10*1024**3,'passed':False}
    try:
        import torch
        gpu['cuda_available'] = torch.cuda.is_available()
        if gpu['cuda_available']:
            # Match original training target cuda:0, not a different current device.
            with torch.cuda.device(0):
                gpu['device'] = torch.cuda.get_device_name(0)
                gpu['bf16_supported'] = bool(torch.cuda.is_bf16_supported())
                gpu['free_bytes'],gpu['total_bytes'] = torch.cuda.mem_get_info()
                gpu['passed'] = gpu['bf16_supported'] and gpu['free_bytes'] >= gpu['minimum_free_bytes']
    except Exception as exc:
        gpu['error_type'] = type(exc).__name__
    tokens = {'status':'blocked','matches':0,'expected':252}
    source_ok = all_match(models,12) and pins_file['status']=='match'
    data_ok = all_match(manifests,7) and all_match(payload,82)
    if source_ok and data_ok and deps['transformers']['match'] and deps['transformers']['import_ok']:
        try:
            from transformers import AutoTokenizer
            tok = AutoTokenizer.from_pretrained(str(source/'base'), local_files_only=True, trust_remote_code=False)
            if hashlib.sha256(tok.chat_template.encode('utf-8')).hexdigest()!=TEMPLATE_SHA or tok.eos_token_id!=151645 or tok.pad_token_id!=151643:
                raise ValueError('tokenizer contract')
            rows=read(root/'outputs'/DATA/'V10_TRAIN_ROWS.json')
            stored=read(root/'outputs'/DATA/'V10_TOKENIZED_ROWS.json')
            fm={r['id']:r for r in stored}
            if not len(rows)==len(stored)==len(fm)==252 or set(fm)!={r['id'] for r in rows}:
                raise ValueError('row inventory')
            def enc(s):
                return tok(s,add_special_tokens=False,truncation=False)['input_ids']
            supervised=0
            for r in rows:
                prompt=tok.apply_chat_template([{'role':'system','content':r['system']},{'role':'user','content':r['question']}],tokenize=False,add_generation_prompt=True,enable_thinking=False)
                answer=r['answer']+'<|im_end|>'
                a,b=enc(prompt),enc(answer); ids=a+b
                if not (ids==enc(prompt+answer) and b[-1]==151645 and b.count(151645)==1 and 151643 not in ids and 0<len(a)<=4096 and 1<len(b)<=512 and len(ids)<=4608 and fm[r['id']]=={'id':r['id'],'input_ids':ids,'attention_mask':[1]*len(ids),'labels':[-100]*len(a)+b}):
                    raise ValueError('token row mismatch')
                tokens['matches']+=1
                supervised+=len(b)
            if supervised!=21853: raise ValueError('assistant token count')
            tokens.update(status='pass',assistant_tokens=supervised)
        except Exception as exc:
            tokens.update(status='fail',error_type=type(exc).__name__)
    ready = source_ok and data_ok and all(v['match'] and v['import_ok'] for v in deps.values()) and gpu['passed'] and tokens['status']=='pass'
    return {'status':'PREFLIGHT_PASS' if ready else 'PREFLIGHT_BLOCKED','manifests':manifests,'payload':payload,'model_pins_file':pins_file,'model_files':models,'packages':deps,'gpu':gpu,'tokenization':tokens,'training_executed':False,'base_model_loaded':False,'checkpoint_written':False}


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--llm-root',type=Path,default=Path.home()/'LLM')
    args=p.parse_args()
    r=preflight(args.llm_root)
    print(json.dumps(r,indent=2,allow_nan=False))
    raise SystemExit(r['status']!='PREFLIGHT_PASS')
