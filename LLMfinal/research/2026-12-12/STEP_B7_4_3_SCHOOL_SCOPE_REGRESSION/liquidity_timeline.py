"""Review-only K36 ordered scenario wrapper. Not a financing forecast."""
from fractions import Fraction as F
from decimal import Decimal as D, localcontext, ROUND_HALF_EVEN, DecimalException
import finance_engine as e
import finance_core as c
import json

def execute(obj):
    c.fields(obj,('schema_version','timeline_id','steps'),'timeline')
    if obj['schema_version']!='6.7.1':c.fail('VERSION_MISMATCH','timeline.schema_version')
    tid=c.string(obj['timeline_id'],'timeline.timeline_id',80);steps=obj['steps']
    if type(steps) is not list or not 1<=len(steps)<=120:c.fail('INVALID_TIMELINE_LENGTH','timeline.steps')
    identity=None;last=None;balance=F(0);rows=[];shortfalls=[];cash_deficits=[];ids=set()
    with localcontext() as ctx:
        ctx.prec=50;ctx.rounding=ROUND_HALF_EVEN
        def val(x):return c.canonical(D(x.numerator)/D(x.denominator))
        for i,x in enumerate(steps):
            if type(x) is not dict or x.get('formula_id')!='K36':c.fail('K36_REQUIRED','timeline.steps')
            # Validate each snapshot and its applicability, domain and provenance first.
            a=e.execute(x);r=e.prepare(x,'K36');v={k:F(n) for k,n in r.values().items()};cur=(r.entity,r.scope,r.currency)
            if r.start!=r.end:c.fail('SINGLE_DATE_REQUIRED','timeline.steps')
            if i==0:identity=cur;balance=v['available_cash']
            elif cur!=identity or r.end<=last:c.fail('TIMELINE_SCOPE_OR_ORDER','timeline.steps')
            elif v['available_cash']!=0:c.fail('OPENING_CASH_ONLY_FIRST_STEP','timeline.steps')
            if r.request_id in ids:c.fail('DUPLICATE_REQUEST_ID','timeline.steps')
            ids.add(r.request_id);last=r.end;balance+=v['certain_inflows']-v['mandatory_outflows'];surplus=balance-v['required_buffer']
            if surplus<0:shortfalls.append(r.end)
            if balance<0:cash_deficits.append(r.end)
            rows.append(dict(date=r.end,request_sha256=a['request_sha256'],cash_balance=val(balance),buffer_surplus=val(surplus),buffer_shortfall=surplus<0,cash_deficit=balance<0))
        out=dict(status='ok',schema_version='6.7.1',timeline_id=tid,request_sha256=c.sha(obj),currency=identity[2],steps=rows,ever_buffer_shortfall=bool(shortfalls),buffer_shortfall_dates=shortfalls,ever_cash_deficit=bool(cash_deficits),cash_deficit_dates=cash_deficits,evidence_status='input_provenance_declared_not_verified',warnings=['Initial cash only in first step; subsequent steps contain incremental flows, not repeated opening balances.','Signed hypothetical cash balance assumes all mandatory payments; negative cash indicates unmet funding need, not feasible borrowing. A later inflow does not erase an earlier shortfall.','Within-date ordering is not modeled; split dates or use conservative assumptions.'])
        out['result_sha256']=c.sha(out);return out

def handle_json(text):
    try:return execute(c.parse_json(text))
    except c.ContractError as exc:return c.error_payload(exc)
    except DecimalException:return c.error_payload(c.ContractError('ARITHMETIC_ERROR','result'))

if __name__=='__main__':
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument('request');a=p.parse_args()
    with Path(a.request).open('rb') as f:raw=f.read(c.MAX_JSON_BYTES+1)
    try:text=raw.decode('utf-8')
    except UnicodeDecodeError:text='\ud800'
    r=handle_json(text);print(json.dumps(r,ensure_ascii=True,indent=2));raise SystemExit(0 if r['status']=='ok' else 2)
