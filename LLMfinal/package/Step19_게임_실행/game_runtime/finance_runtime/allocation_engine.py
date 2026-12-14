"""6-6 review-only capital allocation; prior routes delegated unchanged."""
import json
from dataclasses import replace
from decimal import Decimal as D, localcontext, ROUND_HALF_EVEN, DecimalException
from fractions import Fraction as F
import finance_core as c
import valuation_engine as prior
ENGINE_VERSION='6.6.1'
NEW_IDS=frozenset(('K27','K28','K29','K30'))
IMPLEMENTED=prior.IMPLEMENTED|NEW_IDS
FLAGS={
 'K27':('common_equity_and_shares_confirmed','cash_only_no_operating_value_change','no_transaction_costs','same_valuation_date_confirmed'),
 'K28':('common_equity_and_shares_confirmed','cash_only_no_operating_value_change','all_issue_fees_included','same_valuation_date_confirmed'),
 'K29':('common_dividends_and_income_confirmed','same_earnings_period_confirmed'),
 'K30':('incremental_cashflows_confirmed','period_rate_compatible','risk_and_nominal_real_basis_confirmed','all_project_cashflows_included'),
}
BASE=prior.BASE

def prepare(obj,k):
    c.fields(obj,('schema_version','request_id','formula_id','context','inputs'),'request')
    ctx=obj['context'];extras=FLAGS[k]
    if k=='K30': extras+=('horizon_mode','horizon_periods','cashflow_timing')
    c.fields(ctx,BASE+extras,'context')
    for field in FLAGS[k]:
        if ctx[field] is not True:c.fail('APPLICABILITY_UNCONFIRMED','context.'+field)
    base=dict(obj,context={f:ctx[f] for f in BASE});seq=None
    if k=='K30':
        t=ctx['horizon_periods'];mode=ctx['horizon_mode']
        if ctx['cashflow_timing']!='period_end':c.fail('UNSUPPORTED_TIMING','context.cashflow_timing')
        if type(t) is not int or not 1<=t<=c.MAX_PERIODS:c.fail('INVALID_HORIZON','context.horizon_periods')
        if mode=='two_period':
            if t!=2:c.fail('INVALID_HORIZON','context.horizon_periods')
        elif mode=='series':
            ins=obj['inputs'];c.fields(ins,('initial','cashflows','rate'),'inputs');flows=ins['cashflows']
            if type(flows) is not list or len(flows)!=t:c.fail('INVALID_CASHFLOW_SERIES','inputs.cashflows')
            seq=[]
            for flow in flows:
                proxy=dict(base,inputs={'initial':ins['initial'],'cf1':flow,'cf2':flow,'rate':ins['rate']})
                r=c.validate_request(proxy);seq.append(r.values()['cf1'])
            return replace(r,request_hash=c.sha(obj)),tuple(seq)
        else:c.fail('INVALID_HORIZON_MODE','context.horizon_mode')
    r=c.validate_request(base)
    if k=='K29' and (r.period_unit=='not_applicable' or r.start==r.end):c.fail('INVALID_PERIOD','context')
    return replace(r,request_hash=c.sha(obj)),seq

def execute(obj):
    k=obj.get('formula_id') if type(obj) is dict else None
    if type(k) is not str or k not in NEW_IDS:return prior.execute(obj)
    with localcontext() as ctx:
        ctx.prec=50;ctx.rounding=ROUND_HALF_EVEN
        r,seq=prepare(obj,k);v=r.values();q={n:F(x) for n,x in v.items()};extra=[];meta={};formula=c.REQUIREMENTS[k]['formula']
        pos=prior.prior.old.require_positive;nn=prior.prior.old.require_nonnegative
        def add(name,amount,unit='same_currency_units'):
            extra.append({'name':name,'value':c.canonical(prior.dec(amount)),'unit':unit,'currency':r.currency if unit in ('same_currency_units','currency_per_share') else None})
        if k in ('K27','K28'):
            pos(v,'shares');nn(v,'intrinsic_equity');before=q['intrinsic_equity']/q['shares']
            if k=='K27':
                nn(v,'buyback_shares','price')
                if q['buyback_shares']>=q['shares']:c.fail('INVALID_BUYBACK_SIZE','inputs.buyback_shares')
                if q['buyback_shares']>0 and q['price']<=0:c.fail('NONPOSITIVE_TRANSACTION_PRICE','inputs.price')
                cash=q['buyback_shares']*q['price'];remaining=q['shares']-q['buyback_shares'];equity=q['intrinsic_equity']-cash
                add('cash_outflow',cash)
                w=['Cash-only buyback scenario, no transaction costs or operating value change. Liquidity and financing capacity are not verified; not an EPS calculation.']
            else:
                nn(v,'new_shares','issue_price','fees')
                if q['new_shares']==0 and q['fees']!=0:c.fail('INCONSISTENT_ZERO_ISSUANCE','inputs.fees')
                if q['new_shares']>0 and q['issue_price']<=0:c.fail('NONPOSITIVE_TRANSACTION_PRICE','inputs.issue_price')
                gross=q['new_shares']*q['issue_price'];cash=gross-q['fees'];remaining=q['shares']+q['new_shares'];equity=q['intrinsic_equity']+cash
                add('gross_proceeds',gross);add('net_proceeds',cash)
                w=['Cash-only common-share issuance, net of fees. Ownership dilution differs from economic per-share dilution; future use of proceeds is not valued.']
                if cash<0:w.append('NEGATIVE_NET_PROCEEDS: issue fees exceed gross proceeds.')
            n=equity/remaining;add('before_value_per_share',before,'currency_per_share');add('change_per_share',n-before,'currency_per_share');add('post_shares',remaining,'shares');add('post_equity_residual',equity)
            meta['per_share_effect']='increase' if n>before else 'decrease' if n<before else 'unchanged'
            if equity<0:w.append('NEGATIVE_RESIDUAL: model output only, not a feasible negative market price or proof of funding.')
        elif k=='K29':
            pos(v,'ni_common');nn(v,'common_dividends');n=q['common_dividends']/q['ni_common'];w=['Common dividend payout ratio; not total payout including buybacks. Cash flow, restrictions and liquidity require separate analysis.']
            if n>1:w.append('PAYOUT_ABOVE_EARNINGS: above 100% is possible and does not by itself prove unsustainability.')
        else:
            
            if v['initial']<=0:c.fail('NONPOSITIVE_INITIAL_OUTLAY','inputs.initial')
            prior.rate_ok(v['rate']);flows=tuple(map(F,seq)) if seq is not None else (q['cf1'],q['cf2']);d=1+q['rate'];pv=sum((f/d**i for i,f in enumerate(flows,1)),F(0));n=pv-q['initial'];add('pv_future_cashflows',pv);add('initial_outlay',q['initial']);meta={'horizon_periods':len(flows),'horizon_mode':obj['context']['horizon_mode']};formula='-Initial+sum(CF_t/(1+r)^t)';w=['Period-end incremental project cash flows, constant compatible discount rate. Initial outlay strictly positive in this version. Compare feasible alternatives and risk separately.']
        w.append('Applicability and source evidence are declared, not independently verified; no automatic annualization.')
        ins=obj['inputs'];entries=[ins['initial'],*ins['cashflows'],ins['rate']] if seq is not None else list(ins.values())
        if any(a['evidence_kind']=='assumption' for a in entries):w.append('Includes assumed inputs; results are conditional.')
        p=c.build_result(r,{'value':prior.dec(n)},w).payload();p['results']+=extra;p.update(engine_version=ENGINE_VERSION,formula=formula,**meta);p['result_sha256']=c.sha(p);return p

def handle_json(text):
    try:return execute(c.parse_json(text))
    except c.ContractError as exc:return dict(c.error_payload(exc),engine_version=ENGINE_VERSION)
    except DecimalException:return dict(c.error_payload(c.ContractError('ARITHMETIC_ERROR','result')),engine_version=ENGINE_VERSION)

if __name__=='__main__':
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument('request');a=p.parse_args()
    with Path(a.request).open('rb') as f:raw=f.read(c.MAX_JSON_BYTES+1)
    try:text=raw.decode('utf-8')
    except UnicodeDecodeError:text='\ud800'
    result=handle_json(text);print(json.dumps(result,ensure_ascii=True,indent=2));raise SystemExit(0 if result['status']=='ok' else 2)
