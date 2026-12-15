"""Stage an isolated V10 rerun. Training requires explicit --execute and a passing preflight."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys

SCRIPT_SHA = '53797597ad9bb95281d6727765966c80aadfee1b92b24aca7f5d1f2fcacf2cb9'
PREFLIGHT_SHA = '317912f74a157ecfd16e83a2166a6d2240ac34107669c54eddde95be0289b07e'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def safe_path(root, name):
    p = PurePosixPath(name)
    require(not p.is_absolute() and '..' not in p.parts and str(p) == name and '\\' not in name and ':' not in name, 'unsafe path: '+name)
    return root.joinpath(*p.parts)


def copy_verified(src, dst, expected):
    require(src.is_file(), 'missing input: '+str(src))
    dst.parent.mkdir(parents=True, exist_ok=True)
    with src.open('rb') as inp, dst.open('xb') as out:
        shutil.copyfileobj(inp, out, length=1024*1024)
    require(sha(dst) == expected, 'copied input hash mismatch: '+dst.name)


def run_preflight(tool, root, env):
    require(sha(tool) == PREFLIGHT_SHA, 'preflight code hash mismatch')
    proc = subprocess.run([sys.executable, '-I', '-B', str(tool), '--llm-root', str(root)], env=env, capture_output=True, text=True, encoding='utf-8')
    report = json.loads(proc.stdout)
    require((proc.returncode == 0) == (report['status'] == 'PREFLIGHT_PASS'), 'preflight exit/status mismatch')
    return report


def inventory(report):
    result = {'_UPGRADE_STAGE_STEP19_9_6_2_V07_20261211/MODEL_PINS.json': report['model_pins_file']['sha256']}
    result.update({'outputs/'+k+'/MANIFEST.json':v['sha256'] for k,v in report['manifests'].items()})
    result.update({'outputs/'+k:v['sha256'] for k,v in report['payload'].items()})
    result.update({'step15-probe.iX9mF8xW/'+k:v['sha256'] for k,v in report['model_files'].items()})
    require(len(result) == 102 and len(report['manifests']) == 7 and len(report['payload']) == 82 and len(report['model_files']) == 12, 'input inventory mismatch')
    return result


def verify_output(folder):
    require(not (folder/'FAILURE.json').exists(), 'training recorded a failure')
    manifest = json.loads((folder/'MANIFEST.json').read_text(encoding='utf-8'))['files']
    actual = {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file() and p != folder/'MANIFEST.json'}
    require(actual == set(manifest), 'output manifest inventory mismatch')
    for name, digest in manifest.items():
        require(sha(safe_path(folder,name)) == digest, 'output hash mismatch: '+name)
    summary = json.loads((folder/'SUMMARY.json').read_text(encoding='utf-8'))
    require(all(summary.get(k) == v for k,v in {'training_rows':252,'epochs':2,'processed_rows':504,'optimizer_steps':126,'assistant_tokens_processed':43706,'trainable_parameters':2949120,'total_adapter_tensors':144}.items()), 'training summary mismatch')
    require(summary.get('actual_training_executed') is True and summary.get('integrity_passed') is True and summary.get('production_approved') is False, 'training status mismatch')
    for name in ('V10_FINANCIAL_EPOCH1','V10_FINANCIAL_ADVANCED'):
        for member in ('adapter_config.json','adapter_model.safetensors'):
            require(name+'/'+member in manifest, 'missing checkpoint: '+name+'/'+member)
    return {'output_manifest_members':len(manifest),'output_manifest_sha256':sha(folder/'MANIFEST.json'),'checkpoint_hashes':{k:v for k,v in manifest.items() if k.endswith('/adapter_model.safetensors')},'summary':{k:summary[k] for k in ('optimizer_steps','processed_rows','assistant_tokens_processed','changed_adapter_tensors')}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--llm-root', type=Path, required=True)
    p.add_argument('--training-script', type=Path, required=True)
    p.add_argument('--workspace', type=Path, required=True)
    p.add_argument('--execute', action='store_true')
    args = p.parse_args()
    root, script, work = (x.resolve() for x in (args.llm_root,args.training_script,args.workspace))
    tool = Path(__file__).resolve().with_name('preflight_v10_training.py')
    require(os.name == 'posix', 'use the original Linux school environment')
    require(not work.exists() and work.parent.is_dir() and not work.is_relative_to(root) and not root.is_relative_to(work), 'workspace must be new, outside source, with existing parent')
    require(sha(script) == SCRIPT_SHA, 'original training script hash mismatch')
    env = os.environ.copy()
    env.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_DATASETS_OFFLINE='1')
    report = run_preflight(tool, root, env)
    print(json.dumps(report, indent=2), flush=True)
    if report['status'] != 'PREFLIGHT_PASS':
        return 1
    if not args.execute:
        print('PREFLIGHT_ONLY: no workspace created; --execute required for training')
        return 0
    files = inventory(report)
    size = sum(safe_path(root,k).stat().st_size for k in files)
    require(shutil.disk_usage(work.parent).free >= size+2*1024**3, 'insufficient free disk for isolated model copy and outputs')
    work.mkdir(exist_ok=False)
    staged = work/'LLM'
    for name, digest in files.items():
        copy_verified(safe_path(root,name),safe_path(staged,name),digest)
    output = staged/'outputs'/'V10_RETRAIN_RUN'
    copy_verified(script,output/'RUN_V10_TRAINING.py',SCRIPT_SHA)
    env.update(HOME=str(work), HF_HOME=str(work/'hf-cache'), XDG_CACHE_HOME=str(work/'cache'))
    final = run_preflight(tool,staged,env)
    (work/'PREFLIGHT.json').write_text(json.dumps(final,indent=2),encoding='utf-8')
    require(final['status']=='PREFLIGHT_PASS','isolated preflight blocked; no training launched')
    with (work/'TRAINING.log').open('x',encoding='utf-8') as log:
        proc = subprocess.run([sys.executable,'-I','-B','-u',str(output/'RUN_V10_TRAINING.py')],cwd=output,env=env,stdout=log,stderr=subprocess.STDOUT)
    require(proc.returncode==0,'training exited unsuccessfully; inspect TRAINING.log')
    result = verify_output(output)
    require(all(sha(safe_path(root,k))==v and sha(safe_path(staged,k))==v for k,v in files.items()),'source or staged input changed')
    result.update(status='RERUN_OUTPUT_VERIFIED',original_inputs_unchanged=True,staged_inputs_unchanged=True,training_process_exit_code=0,bitwise_reproduction_verified=False,production_approved=False)
    with (work/'RERUN_REPORT.json').open('x',encoding='utf-8') as f:
        json.dump(result,f,indent=2)
    print(json.dumps(result,indent=2))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError) as exc:
        print('BLOCKED:',exc,file=sys.stderr)
        raise SystemExit(1)
