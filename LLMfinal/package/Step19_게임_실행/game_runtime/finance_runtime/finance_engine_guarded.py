"""6-8 narrow public guard. Preserve the upstream engine and all successful output schemas."""
import argparse, json
from pathlib import Path
from decimal import DecimalException
import finance_core as c
import finance_engine as upstream
GUARD_VERSION='6.8.1'
def handle_json(text):
    try:
        obj=c.parse_json(text)
        if type(obj) is dict and obj.get('formula_id')=='K36':
            validated=upstream.prepare(obj,'K36')
            if validated.start!=validated.end:
                c.fail('SINGLE_DATE_REQUIRED','context')
        return upstream.execute(obj)
    except c.ContractError as exc:return dict(c.error_payload(exc),engine_version=upstream.ENGINE_VERSION)
    except DecimalException:return dict(c.error_payload(c.ContractError('ARITHMETIC_ERROR','result')),engine_version=upstream.ENGINE_VERSION)
def main():
    p=argparse.ArgumentParser();p.add_argument('request');a=p.parse_args()
    try:
        with Path(a.request).open('rb') as f: raw=f.read(c.MAX_JSON_BYTES+1)
    except OSError:
        r=dict(c.error_payload(c.ContractError('INPUT_FILE_ERROR','request')),engine_version=upstream.ENGINE_VERSION)
    else:
        try:text=raw.decode('utf-8')
        except UnicodeDecodeError:text='\ud800'
        r=handle_json(text)
    print(json.dumps(r,ensure_ascii=True,indent=2));raise SystemExit(0 if r['status']=='ok' else 2)
if __name__=='__main__':main()
