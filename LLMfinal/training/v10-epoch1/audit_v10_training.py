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


def require(ok, label):
    if not ok:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def audit(archive, source=None, tokenize=False):
    import numpy as np
    from safetensors.numpy import load
    require(digest(archive) == B12_SHA, 'original B12 archive SHA-256')
    with zipfile.ZipFile(archive) as z:
        def member(stage, name):
            matches = [n for n in z.namelist() if n.startswith('outputs/' + stage) and n.endswith('/' + name)]
            require(len(matches) == 1, stage + '/' + name)
            return z.read(matches[0])
        def read(stage, name):
            return json.loads(member(stage, name))
        train, data, parent, old = 'STEP_B11_6_2_SCHOOL_V10_QLORA_FIXED_', 'STEP_B11_6_1_', 'STEP_B11_4_', 'STEP_B9_4_3_'
        pins = read(train, 'SOURCE_PINS.json')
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
        require(all(config == configs[1] for config in configs[2:]), 'V09/V10 configuration identity')
        require(all(s.keys() == states[1].keys() and all(s[k].shape == states[1][k].shape for k in s) for s in states), 'tensor shapes')
        changes = [sum(not np.array_equal(a[k], b[k]) for k in a) for a,b in zip(states,states[1:])]
        require(changes == [144,144,144], 'checkpoint tensor changes')
        delta = {r['tensor']:r for r in read(train, 'WEIGHT_DELTA_REPORT.json')}
        require(delta.keys() == states[1].keys(), 'delta inventory')
        for key in delta:
            diff = states[3][key]-states[1][key]
            rec = delta[key]
            require(rec['changed'] and np.count_nonzero(diff) == rec['changed_elements'] and math.isclose(float(np.linalg.norm(diff)), rec['l2_delta'], rel_tol=1e-5) and float(np.max(np.abs(diff))) == rec['max_absolute_delta'], key+' delta')
        result = {'status':'ARCHIVED_TRAINING_AUDIT_PASS','archive_sha256':B12_SHA,'rows':252,'assistant_tokens_per_epoch':21853,'max_sequence':max(len(r['input_ids']) for r in features),'epoch_order_matches':504,'row_history_matches':504,'optimizer_history_matches':126,'fixed_probe_matches':12,'checkpoints_verified':4,'tensors_per_checkpoint':144,'parameters_per_checkpoint':2949120,'changed_tensors_adjacent':changes,'final_delta_matches':144,'stored_loss_equivalence':read(train,'LOSS_EQUIVALENCE_CHECK.json'),'recorded_packages':cfg['packages'],'model_source_pins_verified':0,'tokenizer_reexecuted':False,'training_executed':False}
        if source is not None:
            for name, expected in pins['base_model_pins'].items():
                require(digest(source/name) == expected, 'model source pin: '+name)
            result['model_source_pins_verified'] = len(pins['base_model_pins'])
        if tokenize:
            import transformers
            require(source is not None and transformers.__version__ == cfg['packages']['transformers'], 'exact source and Transformers version required')
            tok = transformers.AutoTokenizer.from_pretrained(str(source/'base'), local_files_only=True, trust_remote_code=False)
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
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--b12', type=Path, required=True)
    parser.add_argument('--source', type=Path, help='original step15-probe directory containing base and v5')
    parser.add_argument('--tokenize', action='store_true', help='repeat tokenizer only after all model source hashes match')
    args = parser.parse_args()
    if args.tokenize and not args.source:
        parser.error('--tokenize requires --source')
    try:
        print(json.dumps(audit(args.b12, args.source, args.tokenize), indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, StopIteration, ImportError, zipfile.BadZipFile) as exc:
        parser.exit(1, f'FAIL: {exc}\n')


if __name__ == '__main__':
    main()
