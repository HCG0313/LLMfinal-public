"""Read-only audit of the original V10 B12 training evidence; no model training."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import random
import zipfile

B12_SHA = '3009c9c778325adf046cd1444eb03f63f69b5be62e7570e5e69ce27addab8df4'


# Path-independent original evidence, also expected in the redacted public archive.
PUBLIC_PINS = {
    'V10_TRAIN_ROWS.json': 'e79479d198669ecb1c909f08e7c508adea8ae5ddab76396670208a8cff78a678',
    'V10_TOKENIZED_ROWS.json': 'b86123661a3bda80361d52cdd4ae623b92b00a33d65dcef3e106b20748d09714',
    'TRAINING_CONFIG.json': '58b9e4f6663551ae22cabe8ab9a6f2fc4f858c062a10e8bb4da0c6f302201538',
    'TRAINING_HISTORY.json': 'e39933c326569d40deade2994349e943643071c39506d9393e4e99d01100723e',
    'ROW_LOSS_HISTORY.json': 'aee897c5fc4e47e62c7ceeda2b2c7e63da624be02372d92830d7b4998f4bafbd',
    'TRAINING_ORDER_EPOCH_1.json': '7506e48cc7fe6ae08576b117d69e5af0c67a8c33056523eb0d2a997a8f25eaed',
    'TRAINING_ORDER_EPOCH_2.json': 'b15dd2eee57a9f382382e1783b11582f20b4642dce246d2250c248db8f3fb664',
    'FIXED_TRAINING_PROBE_IDS.json': '9c47c044fafa34b1b22a38761af1a08e9a88eac0e87f506e465be189f33bb625',
    'WEIGHT_DELTA_REPORT.json': 'dbe279ee4b384b023e41bc1dc3692196f8f539faec4ff4ee52931fd0b4f98e56',
    'LOSS_EQUIVALENCE_CHECK.json': 'd706333c730d5176cfe758ed23912f06d470f745e1187962f0a08eabdbba5817',
    'RUN_V10_TRAINING.py': '53797597ad9bb95281d6727765966c80aadfee1b92b24aca7f5d1f2fcacf2cb9',
}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def audit(archive, source=None, tokenize=False, *, public=False, tokenizer_dir=None):
    import numpy as np
    from safetensors.numpy import load
    archive_sha = digest(archive)
    require(not public or (source is None and not tokenize), 'public mode cannot verify original source files or tokenizer')
    if not public:
        require(archive_sha == B12_SHA, 'original B12 archive SHA-256')
    with zipfile.ZipFile(archive) as z:
        public_manifest = None
        if public:
            public_manifest = json.loads(z.read('PUBLIC_MANIFEST.json'))
            names = z.namelist()
            require(len(names) == len(set(names)) and set(names) == set(public_manifest) | {'PUBLIC_MANIFEST.json'}, 'public archive inventory')
        checked = set()
        def member(stage, name):
            matches = [n for n in z.namelist() if n.startswith('outputs/' + stage) and n.endswith('/' + name)]
            require(len(matches) == 1, stage + '/' + name)
            raw = z.read(matches[0])
            if public:
                record = public_manifest[matches[0]]
                require(len(raw) == record['bytes'] and sha(raw) == record['sha256'], 'public member manifest: '+name)
                if name in PUBLIC_PINS:
                    require(sha(raw) == PUBLIC_PINS[name], 'original member hash: '+name)
                    checked.add(name)
            return raw
        def read(stage, name):
            return json.loads(member(stage, name))
        train, data, parent, old = 'STEP_B11_6_2_SCHOOL_V10_QLORA_FIXED_', 'STEP_B11_6_1_', 'STEP_B11_4_', 'STEP_B9_4_3_'
        pins = None if public else read(train, 'SOURCE_PINS.json')
        if public:
            member(train, 'RUN_V10_TRAINING.py')
        cfg = read(train, 'TRAINING_CONFIG.json')
        rows, features = read(data, 'V10_TRAIN_ROWS.json'), read(data, 'V10_TOKENIZED_ROWS.json')
        row_map = {r['id']: r for r in rows}
        require(len(rows) == len(features) == len(row_map) == 252 and set(row_map) == {r['id'] for r in features}, 'row inventory')
        require(Counter(r['dataset_group'] for r in rows) == {'v09_replay': 111, 'financial_knowledge': 55, 'historical_judgment': 50, 'advanced_correction': 36}, 'dataset groups')
        counts = {}
        for row in features:
            ids, labels = row['input_ids'], row['labels']
            start = next(i for i, t in enumerate(labels) if t != -100)
            require(0 < start <= 4096 and 1 < len(ids)-start <= 512 and len(ids) <= 4608 and labels == [-100]*start + ids[start:] and row['attention_mask'] == [1]*len(ids) and ids[-1] == 151645 and ids[start:].count(151645) == 1 and 151643 not in ids, row['id'])
            counts[row['id']] = len(ids)-start
        require(sum(counts.values()) == 21853, 'assistant token count')
        require(cfg['seed'] == 20261214 and cfg['epochs'] == 2 and cfg['gradient_accumulation'] == 4 and cfg['micro_batch_size'] == 1 and cfg['learning_rate'] == 2e-5, 'training settings')
        history, row_history = read(train, 'TRAINING_HISTORY.json'), read(train, 'ROW_LOSS_HISTORY.json')
        require(len(history) == 126 and len(row_history) == 504, 'history size')
        for epoch in (1, 2):
            order = list(features)
            random.Random(cfg['seed']+epoch).shuffle(order)
            if epoch == 1:
                longest = max(order, key=lambda r: len(r['input_ids']))
                order.remove(longest)
                order.insert(0, longest)
            ids = [r['id'] for r in order]
            require(ids == read(train, f'TRAINING_ORDER_EPOCH_{epoch}.json'), 'epoch order')
            offset = (epoch-1)*252
            for i, rid in enumerate(ids):
                record = row_history[offset+i]
                require(record['id'] == rid and record['epoch'] == epoch and record['assistant_tokens'] == counts[rid] and record['dataset_group'] == row_map[rid]['dataset_group'] and math.isfinite(record['mean_loss']), 'row history')
            for i in range(0, 252, 4):
                idx = (epoch-1)*63+i//4
                rec = history[idx]
                group = row_history[offset+i:offset+i+4]
                total = sum(counts[r] for r in ids[i:i+4])
                loss = sum(r['mean_loss']*r['assistant_tokens'] for r in group)/total
                require(rec['step'] == idx+1 and rec['epoch'] == epoch and rec['processed_rows'] == offset+i+4 and rec['assistant_tokens'] == total and math.isclose(rec['loss'], loss, rel_tol=1e-12, abs_tol=1e-12) and math.isfinite(rec['gradient_norm']), 'optimizer history')
        probe = []
        for group in sorted({r['dataset_group'] for r in rows}):
            eligible = sorted((r for r in features if row_map[r['id']]['dataset_group'] == group), key=lambda r: r['id'])
            probe.extend(r['id'] for r in random.Random(cfg['seed']).sample(eligible, 3))
        require(probe == read(train, 'FIXED_TRAINING_PROBE_IDS.json'), 'fixed probe order')
        specs = [(old, 'V04_LIGHT_ADAPTER', 'f64e948a0ede5cf9926bc89a1c617fcc70d261dd8593dd7b797d81f70aa50072'), (parent, 'V09_FINANCIAL_PILOT', '4fe33bad7cea065295ac9811814698c9ec0647ed423ecbd35a08ce1d62e9f700'), (train, 'V10_FINANCIAL_EPOCH1', 'c7ccc4a72ee84156c4f425f2a22c0ee1360c7f917bba8919eed09d6b4519fb0e'), (train, 'V10_FINANCIAL_ADVANCED', '45e1476e5baf096bbd658c5e56824ddf535217397fe3350898e3938b2cf88e4e')]
        if public:
            specs = specs[1:]
        states, configs = [], []
        for stage, name, expected in specs:
            raw = member(stage, name+'/adapter_model.safetensors')
            require(sha(raw) == expected, name+' weight SHA-256')
            state = load(raw)
            config = read(stage, name+'/adapter_config.json')
            require(len(state) == 144 and sum(a.size for a in state.values()) == 2949120 and all(a.dtype == np.float32 and np.isfinite(a).all() for a in state.values()), name+' tensor inventory')
            require(config['r'] == 8 and config['lora_alpha'] == 16 and set(config['target_modules']) == {'q_proj', 'v_proj'}, name+' LoRA configuration')
            states.append(state)
            configs.append(config)
        parent_index = 0 if public else 1
        # The public archive may redact the historical local base-model path.
        def settings(config):
            return {k:v for k,v in config.items() if not public or k != 'base_model_name_or_path'}
        require(all(settings(config) == settings(configs[parent_index]) for config in configs[parent_index+1:]), 'V09/V10 configuration identity')
        parent_state = states[parent_index]
        require(all(s.keys() == parent_state.keys() and all(s[k].shape == parent_state[k].shape for k in s) for s in states), 'tensor shapes')
        changes = [sum(not np.array_equal(a[k], b[k]) for k in a) for a,b in zip(states,states[1:])]
        require(changes == [144]*(len(states)-1), 'checkpoint tensor changes')
        delta = {r['tensor']:r for r in read(train, 'WEIGHT_DELTA_REPORT.json')}
        require(delta.keys() == parent_state.keys(), 'delta inventory')
        for key in delta:
            diff = states[-1][key]-parent_state[key]
            rec = delta[key]
            require(rec['changed'] and np.count_nonzero(diff) == rec['changed_elements'] and math.isclose(float(np.linalg.norm(diff)), rec['l2_delta'], rel_tol=1e-5) and float(np.max(np.abs(diff))) == rec['max_absolute_delta'], key+' delta')
        result = {'status':'PUBLIC_ARCHIVED_TRAINING_AUDIT_PASS' if public else 'ARCHIVED_TRAINING_AUDIT_PASS','archive_sha256':archive_sha,'rows':252,'assistant_tokens_per_epoch':21853,'max_sequence':max(len(r['input_ids']) for r in features),'epoch_order_matches':504,'row_history_matches':504,'optimizer_history_matches':126,'fixed_probe_matches':12,'checkpoints_verified':len(states),'tensors_per_checkpoint':144,'parameters_per_checkpoint':2949120,'changed_tensors_adjacent':changes,'final_delta_matches':144,'stored_loss_equivalence':read(train,'LOSS_EQUIVALENCE_CHECK.json'),'recorded_packages':cfg['packages'],'model_source_pins_verified':0,'tokenizer_reexecuted':False,'training_executed':False}
        if public:
            require(checked == set(PUBLIC_PINS), 'original evidence pin inventory')
            result.update(original_member_pins_verified=len(checked), original_archive_verified=False,
                          public_full_manifest_verified=False, scope='selected public training evidence; no original source or GPU execution')
        if source is not None:
            for name, expected in pins['base_model_pins'].items():
                require(digest(source/name) == expected, 'model source pin: '+name)
            result['model_source_pins_verified'] = len(pins['base_model_pins'])
        if tokenize or tokenizer_dir is not None:
            import transformers
            require(transformers.__version__ == cfg['packages']['transformers'], 'exact Transformers version required')
            if public:
                stage = Path(__file__).resolve().parents[2] / 'package' / 'Step19_게임_실행'
                model_pins = json.loads((stage / 'MODEL_PINS.json').read_bytes())['source_pins']
                filenames = ('config.json', 'merges.txt', 'tokenizer.json', 'tokenizer_config.json', 'vocab.json')
                for name in filenames:
                    require(digest(tokenizer_dir / name) == model_pins['base/' + name], 'tokenizer file: ' + name)
                result['public_tokenizer_only_pins_verified'] = len(filenames)
                result['scope'] = 'public training evidence and local tokenizer replay; no model weights loaded or GPU execution'
            else:
                require(source is not None, 'exact source required')
                tokenizer_dir = source / 'base'
            tok = transformers.AutoTokenizer.from_pretrained(str(tokenizer_dir), local_files_only=True, trust_remote_code=False)
            require(sha(tok.chat_template.encode()) == 'a55ee1b1660128b7098723e0abcd92caa0788061051c62d51cbe87d9cf1974d8' and tok.eos_token_id == 151645 and tok.pad_token_id == 151643, 'tokenizer contract')
            fmap = {r['id']:r for r in features}
            def enc(text):
                return tok(text, add_special_tokens=False, truncation=False)['input_ids']
            for row in rows:
                prompt = tok.apply_chat_template([{'role':'system','content':row['system']},{'role':'user','content':row['question']}], tokenize=False, add_generation_prompt=True, enable_thinking=False)
                answer = row['answer']+'<|im_end|>'
                a,b = enc(prompt),enc(answer)
                ids = a+b
                require(ids == enc(prompt+answer) and fmap[row['id']] == {'id':row['id'],'input_ids':ids,'attention_mask':[1]*len(ids),'labels':[-100]*len(a)+b}, 'retokenize: '+row['id'])
            result['tokenizer_reexecuted'] = True
            result['retokenized_rows'] = len(rows)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--b12', type=Path, required=True)
    parser.add_argument('--public', action='store_true', help='audit selected public B12 evidence; no private original archive required')
    parser.add_argument('--source', type=Path, help='original step15-probe directory containing base and v5')
    parser.add_argument('--tokenize', action='store_true', help='repeat tokenizer only after all model source hashes match')
    parser.add_argument('--public-tokenizer-dir', type=Path,
                        help='with --public, verify the five pinned tokenizer files and replay the chat template on CPU')
    args = parser.parse_args()
    if args.tokenize and not args.source:
        parser.error('--tokenize requires --source')
    if args.public and (args.source or args.tokenize):
        parser.error('--public cannot be combined with --source or --tokenize')
    if args.public_tokenizer_dir and not args.public:
        parser.error('--public-tokenizer-dir requires --public')
    try:
        print(json.dumps(audit(args.b12, args.source, args.tokenize, public=args.public,
                               tokenizer_dir=args.public_tokenizer_dir), indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, StopIteration, ImportError, zipfile.BadZipFile) as exc:
        parser.exit(1, f'FAIL: {exc}\n')


if __name__ == '__main__':
    main()
