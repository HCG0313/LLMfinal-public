"""Step 6-4 review-only cash flow and return-on-capital extension."""
import json
from dataclasses import replace
from decimal import Decimal as D, localcontext, ROUND_HALF_EVEN, DecimalException
import finance_core as c
import accounting_engine as old

ENGINE_VERSION='6.4.1'
NEW_IDS=frozenset(('K06','K09','K10','K11','K12','K13','K14','K15','K16','K17','K48','K53'))
IMPLEMENTED=old.IMPLEMENTED | NEW_IDS
# These are caller declarations, never evidence verification.
FLAGS={
 'K06':('operating_nwc_scope_confirmed',),
 'K09':('all_reconciliations_included','operating_nwc_scope_confirmed'),
 'K10':('cash_capex_basis_confirmed',),
 'K11':('nonfinancial_business','operating_nwc_scope_confirmed','simple_tax_model_confirmed'),
 'K12':('common_profit_and_claims_confirmed','operating_nwc_scope_confirmed','net_borrowing_signed_confirmed'),
 'K13':('common_equity_basis_confirmed',),
 'K14':('nonfinancial_business','operating_capital_scope_confirmed'),
 'K15':('nonfinancial_business','operating_capital_scope_confirmed','wacc_period_basis_confirmed'),
 'K16':('comparable_periods_and_scope','operating_capital_scope_confirmed'),
 'K17':('stable_marginal_return_scenario',),
 'K48':('nonrecurring_items_confirmed','same_pretax_operating_scope'),
 'K53':('consolidated_income_and_assets_confirmed',),
}
BASE_CONTEXT=('entity','scope','start','end','currency','period_unit','value_basis')
Q_FIELDS=('value','unit','scale','currency','evidence_kind','source_ref','entity','scope','start','end','time_role')

def ratio01(n,field):
    if not D(0)<=n<=D(1): c.fail('RATIO_OUT_OF_RANGE','inputs.'+field)

def adapter_tax(a,r):
    path='inputs.tax'; c.fields(a,Q_FIELDS,path)
    if (a['entity'],a['scope'],a['start'],a['end'])!=(r.entity,r.scope,r.start,r.end): c.fail('SCOPE_MISMATCH',path)
    if a['time_role']!='period': c.fail('TIME_ROLE_MISMATCH',path)
    if a['currency'] is not None: c.fail('CURRENCY_NOT_ALLOWED',path)
    if a['unit'] not in ('ratio','percent') or a['scale']!='1': c.fail('UNIT_MISMATCH',path)
    if a['evidence_kind'] not in ('reported','assumption','derived'): c.fail('MISSING_PROVENANCE',path)
    ref=c.string(a['source_ref'],path+'.source_ref',500)
    n=c.decimal_input(a['value'],path+'.value')
    if a['unit']=='percent': n/=100
    ratio01(n,'tax')
    return c.Quantity('tax',n,'ratio',None,a['evidence_kind'],ref,'period')

def prepare(obj,k):
    c.fields(obj,('schema_version','request_id','formula_id','context','inputs'),'request')
    ctx=obj['context']; flags=FLAGS[k]; extras=flags+ (('nopat_basis',) if k=='K14' else ())
    if k=='K14' and type(ctx) is dict and ctx.get('nopat_basis')=='ebit_tax': extras+=('simple_tax_model_confirmed',)
    c.fields(ctx,BASE_CONTEXT+extras,'context')
    for f in extras:
        if f!='nopat_basis' and ctx[f] is not True: c.fail('APPLICABILITY_UNCONFIRMED','context.'+f)
    base=dict(obj,context={f:ctx[f] for f in BASE_CONTEXT})
    variant=None
    if k=='K14':
        variant=ctx['nopat_basis']
        if variant not in ('direct_nopat','ebit_tax'): c.fail('INVALID_NOPAT_BASIS','context.nopat_basis')
        if variant=='ebit_tax':
            c.fields(obj['inputs'],('ebit','tax','avg_ic'),'inputs')
            base['inputs']={'nopat':obj['inputs']['ebit'],'avg_ic':obj['inputs']['avg_ic']}
    r=c.validate_request(base)
    if k!='K06' and (r.period_unit=='not_applicable' or r.start==r.end): c.fail('INVALID_PERIOD','context')
    if k=='K53' and r.scope!='consolidated': c.fail('CONSOLIDATED_SCOPE_REQUIRED','context.scope')
    if variant=='ebit_tax':
        tax=adapter_tax(obj['inputs']['tax'],r)
        qs=tuple(replace(q,name='ebit') if q.name=='nopat' else q for q in r.quantities)+(tax,)
        r=replace(r,quantities=qs)
    return replace(r,request_hash=c.sha(obj)),variant

def execute(obj):
    k=obj.get('formula_id') if type(obj) is dict else None
    if type(k) is not str or k not in NEW_IDS: return old.execute(obj)
    with localcontext() as ctx:
        ctx.prec=50;ctx.rounding=ROUND_HALF_EVEN
        r,variant=prepare(obj,k);v=r.values();extra=[];meta={};formula=c.REQUIREMENTS[k]['formula']
        pos=old.require_positive; nn=old.require_nonnegative
        if k=='K06':
            nn(v,'op_current_assets','op_current_liabilities');n=v['op_current_assets']-v['op_current_liabilities']
            w=['Operating NWC excludes cash and interest-bearing financing liabilities; negative NWC is possible.']
        elif k=='K09':
            n=v['net_income']+v['noncash']+v['other_recon']-v['delta_nwc']
            extra=[('cfo_minus_net_income',n-v['net_income'],'same_currency_units',r.currency)]
            w=['Indirect CFO reconciliation: signed adjustments; positive increase in operating NWC consumes cash. No claim that all underlying adjustments were verified.']
        elif k=='K10':
            nn(v,'capex');n=v['cfo']-v['capex'];w=['Simple reported CFO less cash CAPEX; not FCFF, FCFE or owner earnings. No automatic normalization.']
        elif k=='K11':
            nn(v,'da','capex');ratio01(v['tax'],'tax')
            if v['ebit']<0: c.fail('LOSS_TAX_MODEL_REQUIRED','inputs.ebit')
            nopat=v['ebit']*(1-v['tax']);n=nopat+v['da']-v['capex']-v['delta_nwc']
            extra=[('nopat',nopat,'same_currency_units',r.currency)]
            w=['Simplified nonfinancial FCFF; no debt financing cash flow; discount using compatible WACC. Negative EBIT requires a separate reviewed tax model.']
        elif k=='K12':
            nn(v,'da','capex');n=v['ni']+v['da']-v['capex']-v['delta_nwc']+v['net_borrowing']
            w=['Common equity FCFE; net borrowing equals new borrowing less repayments; use compatible cost of common equity.']
        elif k=='K13':
            pos(v,'avg_common_equity');n=v['ni_common']/v['avg_common_equity'];w=['ROE uses positive average common equity; leverage and repurchases affect comparability.']
        elif k=='K14':
            pos(v,'avg_ic')
            if variant=='ebit_tax':
                if v['ebit']<0: c.fail('LOSS_TAX_MODEL_REQUIRED','inputs.ebit')
                nopat=v['ebit']*(1-v['tax']);formula='EBIT*(1-tax)/Avg_operating_invested_capital'
                extra=[('nopat',nopat,'same_currency_units',r.currency)]
            else: nopat=v['nopat']
            n=nopat/v['avg_ic'];meta={'nopat_basis':variant}
            w=['ROIC uses positive average operating invested capital. NOPAT and exclusions must share operating scope; direct negative NOPAT is allowed.']
        elif k=='K15':
            pos(v,'avg_ic');nn(v,'wacc');charge=v['wacc']*v['avg_ic'];n=v['nopat']-charge
            extra=[('capital_charge',charge,'same_currency_units',r.currency)]
            w=['Economic profit is not accounting net income; WACC and NOPAT period basis and average capital must be compatible.']
        elif k=='K16':
            pos(v,'delta_ic');n=v['delta_nopat']/v['delta_ic'];w=['Incremental ROIC requires comparable periods and adjusted scope; association is not proof of causality.']
        elif k=='K17':
            ratio01(v['reinvest_rate'],'reinvest_rate');n=v['reinvest_rate']*v['marginal_roic'];w=['Conditional stable marginal return and reinvestment scenario, not a guaranteed growth forecast.']
        elif k=='K48':
            nn(v,'verified_gain','verified_loss')
            for q in r.quantities:
                if q.name in ('verified_gain','verified_loss') and q.value!=0 and q.evidence_kind=='assumption': c.fail('UNVERIFIED_NONRECURRING_ITEM','inputs.'+q.name)
            n=v['reported_ebit']-v['verified_gain']+v['verified_loss']
            extra=[('reported_ebit',v['reported_ebit'],'same_currency_units',r.currency)]
            w=['Nonrecurrence and evidence are caller declarations, not independently verified. Do not remove recurring costs; retain reported EBIT.']
        elif k=='K53':
            pos(v,'avg_assets');n=v['net_income']/v['avg_assets'];w=['ROA uses consolidated net income and average total assets, not after-tax EBIT or invested capital.']
        w.append('Applicability and source evidence are declared, not independently verified; no automatic annualization.')
        if any(q.evidence_kind=='assumption' for q in r.quantities): w.append('Includes assumed inputs; results are conditional.')
        p=c.build_result(r,{'value':n},w).payload()
        p['results'] += [{'name':name,'value':c.canonical(value),'unit':unit,'currency':cur} for name,value,unit,cur in extra]
        p.update(engine_version=ENGINE_VERSION,formula=formula,**meta)
        p['result_sha256']=c.sha(p);return p

def handle_json(text):
    try: return execute(c.parse_json(text))
    except c.ContractError as exc: return dict(c.error_payload(exc),engine_version=ENGINE_VERSION)
    except DecimalException: return dict(c.error_payload(c.ContractError('ARITHMETIC_ERROR','result')),engine_version=ENGINE_VERSION)

if __name__=='__main__':
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument('request');a=p.parse_args()
    with Path(a.request).open('rb') as f: raw=f.read(c.MAX_JSON_BYTES+1)
    try: text=raw.decode('utf-8')
    except UnicodeDecodeError: text='\ud800'
    result=handle_json(text);print(json.dumps(result,ensure_ascii=True,indent=2));raise SystemExit(0 if result['status']=='ok' else 2)
