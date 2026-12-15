"""Independent reference BPE replay; not the original HF chat-template execution."""
import argparse
import hashlib
import json
import unicodedata
from functools import lru_cache
from pathlib import Path
import zipfile
import regex

B12_SHA='3009c9c778325adf046cd1444eb03f63f69b5be62e7570e5e69ce27addab8df4'
TOKENIZER_SHA='aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4'

def verify(path, expected):
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=expected:
            raise ValueError('SHA-256 mismatch: '+path.name)

def replay(archive, tokenizer):
    verify(archive,B12_SHA)
    verify(tokenizer,TOKENIZER_SHA)
    cfg=json.loads(tokenizer.read_text(encoding='utf-8'))
    model=cfg['model']
    vocab=model['vocab']; ranks={tuple(pair):i for i,pair in enumerate(model['merges'])}
    bytes_=list(range(33,127))+list(range(161,173))+list(range(174,256)); chars=bytes_[:]
    for b in range(256):
        if b not in bytes_:
            chars.append(256+len(bytes_)-188); bytes_.append(b)
    # GPT-2 ByteLevel alphabet: 188 initially visible byte values.
    byte_map=dict(zip(bytes_,map(chr,chars)))
    pre=regex.compile(cfg['pre_tokenizer']['pretokenizers'][0]['pattern']['Regex'])
    specials={x['content']:x['id'] for x in cfg['added_tokens']}
    split=regex.compile('('+'|'.join(regex.escape(x) for x in sorted(specials,key=len,reverse=True))+')')
    @lru_cache(maxsize=65536)
    def bpe(piece):
        word=[byte_map[b] for b in piece.encode('utf-8')]
        while len(word)>1:
            pairs=list(zip(word,word[1:]))
            pair=min(pairs,key=lambda x:ranks.get(x,float('inf')))
            if pair not in ranks: break
            out=[]; i=0
            while i<len(word):
                if i+1<len(word) and (word[i],word[i+1])==pair:
                    out.append(word[i]+word[i+1]); i+=2
                else: out.append(word[i]); i+=1
            word=out
        return tuple(vocab[x] for x in word)
    def encode(s):
        out=[]
        for part in split.split(s):
            if part in specials: out.append(specials[part]); continue
            norm=unicodedata.normalize('NFC',part)
            pieces=pre.findall(norm)
            if ''.join(pieces)!=norm: raise ValueError('pretokenizer coverage')
            for piece in pieces:out.extend(bpe(piece))
        return out
    with zipfile.ZipFile(archive) as z:
        def read(name):
            matches=[n for n in z.namelist() if n.startswith('outputs/STEP_B11_6_1_') and n.endswith('/'+name)]
            if len(matches)!=1: raise ValueError('ambiguous '+name)
            return json.loads(z.read(matches[0]))
        rows=read('V10_TRAIN_ROWS.json'); stored=read('V10_TOKENIZED_ROWS.json')
    feature={r['id']:r for r in stored}
    if not len(rows)==len(stored)==len(feature)==252:raise ValueError('row inventory')
    counts={'prompt':0,'answer':0,'joint':0,'full_feature':0}; failures=[]; total=0; assistant=0
    for r in rows:
        # Observed two-message, non-thinking format; not a substitute for the pinned Jinja template.
        prompt=f"<|im_start|>system\n{r['system']}<|im_end|>\n<|im_start|>user\n{r['question']}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
        answer=r['answer']+'<|im_end|>'
        a,b=encode(prompt),encode(answer); ids=a+b; f=feature[r['id']]
        start=next(i for i,x in enumerate(f['labels']) if x!=-100)
        checks={'prompt':a==f['input_ids'][:start], 'answer':b==f['input_ids'][start:], 'joint':encode(prompt+answer)==ids, 'full_feature':f=={'id':r['id'],'input_ids':ids,'attention_mask':[1]*len(ids),'labels':[-100]*len(a)+b}}
        for k,ok in checks.items(): counts[k]+=int(ok)
        if not all(checks.values()): failures.append({'id':r['id'],'checks':checks})
        total+=len(ids); assistant+=len(b)
    return {'scope':'independent reference BPE; observed two-message prompt format, not original AutoTokenizer or Jinja execution','archive_sha256':B12_SHA,'tokenizer_sha256':TOKENIZER_SHA,'rows':len(rows),'matches':counts,'total_tokens':total,'assistant_tokens':assistant,'failures':failures,'original_template_verified':False,'training_executed':False}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--b12',type=Path,required=True); p.add_argument('--tokenizer',type=Path,required=True); a=p.parse_args()
    r=replay(a.b12,a.tokenizer); print(json.dumps(r,indent=2)); raise SystemExit(bool(r['failures']))
