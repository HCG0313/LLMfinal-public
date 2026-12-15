"""Compare V10 rerun outputs with pinned B12 evidence; never train or deploy."""
import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import zipfile

import numpy as np
from safetensors.numpy import load

B12_SHA = '3009c9c778325adf046cd1444eb03f63f69b5be62e7570e5e69ce27addab8df4'
STAGE = 'outputs/STEP_B11_6_2_SCHOOL_V10_QLORA_FIXED_20261214_193635_CciP9v/'
CHECKPOINTS = ('V10_FINANCIAL_EPOCH1', 'V10_FINANCIAL_ADVANCED')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verified_files(read, names):
    manifest = json.loads(read('MANIFEST.json'))['files']
    require(len(manifest) == 23 and set(names) == set(manifest) | {'MANIFEST.json'}, 'output inventory mismatch')
    files = {}
    for name, expected in manifest.items():
        p = PurePosixPath(name)
        require(not p.is_absolute() and '..' not in p.parts and str(p) == name and '\\' not in name and ':' not in name, 'unsafe member')
        raw = read(name)
        require(sha(raw) == expected, 'output hash mismatch: '+name)
        files[name] = raw
    return files


def reference(archive):
    with archive.open('rb') as f:
        require(hashlib.file_digest(f, 'sha256').hexdigest() == B12_SHA, 'B12 archive SHA-256 mismatch')
    with zipfile.ZipFile(archive) as z:
        names = [n[len(STAGE):] for n in z.namelist() if n.startswith(STAGE)]
        require(len(names) == len(set(names)), 'duplicate archive members')
        return verified_files(lambda n: z.read(STAGE+n), names)


def candidate(folder):
    require(folder.is_dir() and not folder.is_symlink(), 'candidate output directory required')
    paths = list(folder.rglob('*'))
    require(not any(p.is_symlink() for p in paths), 'symlink in candidate')
    names = [p.relative_to(folder).as_posix() for p in paths if p.is_file()]
    return verified_files(lambda n: (folder/n).read_bytes(), names)


def normalized_pins(raw):
    pins = json.loads(raw)
    previous = pins['previous_sources']
    stages = {PurePosixPath(k).name: v for k,v in previous.items()}
    require(len(stages) == len(previous) == 7, 'source pin inventory')
    return (stages, pins['base_model_pins'], pins['parent_adapter_pins'])


def tensor_metrics(a, b):
    require(a.keys() == b.keys() and len(a) == 144, 'tensor key mismatch')
    count = changed = changed_tensors = 0
    squared = base_squared = dot = other_squared = max_abs = 0.0
    for k in sorted(a):
        x, y = a[k], b[k]
        require(x.shape == y.shape and x.dtype == y.dtype == np.float32 and np.isfinite(x).all() and np.isfinite(y).all(), 'tensor contract: '+k)
        x, y = x.astype(np.float64).ravel(), y.astype(np.float64).ravel()
        d = y-x
        n = int(np.count_nonzero(d))
        count += x.size; changed += n; changed_tensors += int(n != 0)
        squared += float(d @ d); base_squared += float(x @ x); other_squared += float(y @ y); dot += float(x @ y)
        max_abs = max(max_abs, float(np.max(np.abs(d))))
    require(count == 2949120 and base_squared > 0 and other_squared > 0, 'parameter inventory or norm')
    return {'parameters':count, 'tensors':144, 'changed_elements':changed, 'changed_tensors':changed_tensors,
            'numeric_exact':changed == 0, 'l2':math.sqrt(squared), 'relative_l2':math.sqrt(squared/base_squared),
            'max_abs':max_abs, 'cosine':max(-1.0,min(1.0,dot/math.sqrt(base_squared*other_squared)))}


def compare(a, b, scope):
    j = json.loads
    for name in ('RUN_V10_TRAINING.py','TRAINING_CONFIG.json','TRAINING_ORDER_EPOCH_1.json','TRAINING_ORDER_EPOCH_2.json','FIXED_TRAINING_PROBE_IDS.json'):
        require(a[name] == b[name], 'training contract mismatch: '+name)
    require(normalized_pins(a['SOURCE_PINS.json']) == normalized_pins(b['SOURCE_PINS.json']), 'source pin mismatch')
    for f in (a,b):
        s = j(f['SUMMARY.json'])
        require(all(s.get(k)==v for k,v in {'training_rows':252,'epochs':2,'processed_rows':504,'optimizer_steps':126,'assistant_tokens_processed':43706,'trainable_parameters':2949120,'total_adapter_tensors':144,'changed_adapter_tensors':144}.items()), 'summary count mismatch')
        require(s.get('actual_training_executed') is True and s.get('integrity_passed') is True and s.get('production_approved') is False, 'summary status mismatch')
        require(all(v is True for v in j(f['INTEGRITY_RESULTS.json']).values()), 'integrity status mismatch')
    weights = {}
    for name in CHECKPOINTS:
        cfg = name+'/adapter_config.json'; key = name+'/adapter_model.safetensors'
        require(a[cfg] == b[cfg], 'adapter config mismatch: '+name)
        weights[name] = tensor_metrics(load(a[key]),load(b[key]))
        weights[name].update(reference_sha256=sha(a[key]),candidate_sha256=sha(b[key]),file_exact=a[key]==b[key])
    losses = {}
    for name, size, keys, value in (
        ('TRAINING_HISTORY.json',126,('step','epoch','processed_rows','assistant_tokens','learning_rate'),'loss'),
        ('ROW_LOSS_HISTORY.json',504,('epoch','id','dataset_group','assistant_tokens'),'mean_loss'),
        ('FIXED_TRAINING_LOSS_HISTORY.json',3,('stage','rows','assistant_tokens'),'mean_loss')):
        x,y = j(a[name]),j(b[name]); require(len(x)==len(y)==size,'history inventory: '+name)
        delta=[]
        for r,s in zip(x,y):
            require(all(r[k]==s[k] for k in keys),'history alignment: '+name)
            require(all(type(t) in (int,float) and math.isfinite(t) and t>=0 for t in (r[value],s[value])),'invalid loss: '+name)
            delta.append(abs(r[value]-s[value]))
        losses[name]={'aligned':size,'mean_abs_delta':sum(delta)/size,'max_abs_delta':max(delta),'reference_last':x[-1][value],'candidate_last':y[-1][value]}
    return {'scope':scope,'checkpoint_metrics':weights,'loss_metrics':losses,
            'checkpoint_files_exact':all(v['file_exact'] for v in weights.values()),
            'independent_run_provenance_verified':False,'semantic_performance_verified':False,
            'production_approved':False,'training_executed_by_tool':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--b12',type=Path,required=True)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--candidate',type=Path)
    mode.add_argument('--reference-self-test',action='store_true')
    args=p.parse_args()
    a=reference(args.b12)
    b=a if args.reference_self_test else candidate(args.candidate)
    print(json.dumps(compare(a,b,'reference_self_test' if args.reference_self_test else 'candidate_output_comparison'),indent=2,allow_nan=False))


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,KeyError,zipfile.BadZipFile) as exc:
        raise SystemExit('BLOCKED: '+str(exc))
