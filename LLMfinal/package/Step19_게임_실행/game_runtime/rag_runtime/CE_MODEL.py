"""Pinned public model download; no project data used by downloader."""
import hashlib, json, sys
from pathlib import Path
REPO='BAAI/bge-reranker-v2-m3'
REV='b9a8f459d786a86f171264d4b075572506495226'
WEIGHT_SHA='d9e3e081faff1eefb84019509b2f5558fd74c1a05a2c7db22f74174fcedb5286'
FILES=('config.json','model.safetensors','tokenizer.json','tokenizer_config.json','special_tokens_map.json','sentencepiece.bpe.model','README.md')
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def verify(p):
    p=Path(p); assert p.name==REV, 'wrong revision'
    out={name:sha(p/name) for name in FILES}
    if out['model.safetensors']!=WEIGHT_SHA:raise ValueError('official weight hash mismatch')
    return out
if __name__=='__main__':
    from huggingface_hub import snapshot_download
    p=Path(snapshot_download(repo_id=REPO,revision=REV,allow_patterns=list(FILES),max_workers=2))
    verify(p)
    print(str(p),flush=True)
