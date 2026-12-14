"""6-5 review-only valuation extension. Unchanged 6-4 routes delegated."""
import json
from dataclasses import replace
from decimal import Decimal as D, localcontext, ROUND_HALF_EVEN, DecimalException
from fractions import Fraction as F
import finance_core as c
import cashflow_engine as prior

ENGINE_VERSION='6.5.1'
NEW_IDS=frozenset(('K18','K19','K20','K21','K22','K23','K24','K25','K26','K54'))
IMPLEMENTED=prior.IMPLEMENTED|NEW_IDS
FLAGS={
 'K18':('period_rate_compatible','risk_and_nominal_real_basis_confirmed'),
 'K19':('period_rate_compatible','risk_and_nominal_real_basis_confirmed','terminal_excluded_from_explicit_flows'),
 'K20':('period_rate_compatible','risk_and_nominal_real_basis_confirmed','normalized_next_cashflow','sustainable_growth_and_reinvestment_confirmed'),
 'K21':('market_value_weights','two_claim_model_no_preferred','tax_shield_basis_confirmed','consistent_capital_structure_and_rate_period'),
 'K22':('operating_ev_basis_confirmed','nonoverlapping_bridge_components','same_valuation_date_confirmed'),
 'K23':('conservative_value_basis_confirmed','same_valuation_date_confirmed'),
 'K24':('common_eps_basis_confirmed','earnings_period_basis_confirmed'),
 'K25':('nonfinancial_business','ev_ebitda_scope_confirmed','earnings_period_basis_confirmed'),
 'K26':('common_equity_basis_confirmed','same_valuation_date_confirmed'),
 'K54':('common_fcfe_basis_confirmed','earnings_period_basis_confirmed'),
}
BASE=prior.BASE_CONTEXT
CLAIM_PAIRS=(('FCFF','WACC'),('FCFE','KE'))

def prepare(obj,k):
    c.fields(obj,('schema_version','request_id','formula_id','context','inputs'),'request')
    ctx=obj['context']; extras=FLAGS[k]
    if k in ('K19','K20'): extras+=('cashflow_basis','discount_basis')
    if k=='K19': extras+=('horizon_mode','terminal_period','cashflow_timing')
    c.fields(ctx,BASE+extras,'context')
    for field in FLAGS[k]:
        if ctx[field] is not True: c.fail('APPLICABILITY_UNCONFIRMED','context.'+field)
    if k in ('K19','K20') and (ctx['cashflow_basis'],ctx['discount_basis']) not in CLAIM_PAIRS:
        c.fail('DISCOUNT_BASIS_MISMATCH','context.discount_basis')
    base=dict(obj,context={f:ctx[f] for f in BASE})
    seq=None
    if k=='K19':
        mode=ctx['horizon_mode']; timing=ctx['cashflow_timing']; t=ctx['terminal_period']
        if timing!='period_end': c.fail('UNSUPPORTED_TIMING','context.cashflow_timing')
        if type(t) is not int or not 1<=t<=c.MAX_PERIODS: c.fail('INVALID_TERMINAL_PERIOD','context.terminal_period')
        if mode=='two_period':
            if t!=2: c.fail('INVALID_TERMINAL_PERIOD','context.terminal_period')
        elif mode=='series':
            ins=obj['inputs'];c.fields(ins,('cashflows','terminal_value','rate'),'inputs')
            flows=ins['cashflows']
            if type(flows) is not list or not 1<=len(flows)<=c.MAX_PERIODS: c.fail('INVALID_CASHFLOW_SERIES','inputs.cashflows')
            if len(flows)!=t: c.fail('INVALID_TERMINAL_PERIOD','context.terminal_period')
            # Validate each actual flow under the unchanged K19 money/time-role contract.
            seq=[]
            for flow in flows:
                proxy=dict(base,inputs={'cf1':flow,'cf2':flow,'tv2':ins['terminal_value'],'rate':ins['rate']})
                r=c.validate_request(proxy);seq.append(r.values()['cf1'])
            return replace(r,request_hash=c.sha(obj)),tuple(seq)
        else: c.fail('INVALID_HORIZON_MODE','context.horizon_mode')
    r=c.validate_request(base)
    if k in ('K21','K24','K25','K54') and r.period_unit=='not_applicable': c.fail('PERIOD_UNIT_REQUIRED','context.period_unit')
    if k in ('K24','K25','K54') and r.start==r.end: c.fail('INVALID_PERIOD','context')
    return replace(r,request_hash=c.sha(obj)),seq

def rate_ok(n):
    if n<=-1: c.fail('INVALID_DISCOUNT_RATE','inputs.rate')

def dec(f):
    return D(f.numerator)/D(f.denominator)

def execute(obj):
    k=obj.get('formula_id') if type(obj) is dict else None
    if type(k) is not str or k not in NEW_IDS: return prior.execute(obj)
    with localcontext() as ctx:
        ctx.prec=50;ctx.rounding=ROUND_HALF_EVEN
        r,seq=prepare(obj,k);v=r.values();q={n:F(x) for n,x in v.items()};extra=[];meta={};formula=c.REQUIREMENTS[k]['formula']
        pos=prior.old.require_positive;nn=prior.old.require_nonnegative
        def add(name,amount,unit='same_currency_units'):
            extra.append({'name':name,'value':c.canonical(dec(amount)), 'unit':unit,'currency':r.currency if unit=='same_currency_units' else None})
        if k=='K18':
            rate_ok(v['rate']);n=q['cashflow']/(1+q['rate'])**int(v['periods']);w=['Single period-count present value; rate must match risk, timing and nominal/real basis. Fractional periods not supported in this version.']
        elif k=='K19':
            rate_ok(v['rate']);flows=tuple(map(F,seq)) if seq is not None else (q['cf1'],q['cf2']);t=len(flows);d=1+q['rate'];pv=sum((cf/d**i for i,cf in enumerate(flows,1)),F(0));tv=q['tv2']/d**t;n=pv+tv
            add('pv_explicit_cashflows',pv);add('pv_terminal_value',tv)
            meta={'cashflow_basis':obj['context']['cashflow_basis'],'discount_basis':obj['context']['discount_basis'],'terminal_period':t,'horizon_mode':obj['context']['horizon_mode']}
            formula='sum(CF_t/(1+r)^t)+TV_N/(1+r)^N';w=['Period-end DCF; explicit flows exclude terminal value; terminal value is discounted exactly once. Claim and rate basis are caller declarations.']
        elif k=='K20':
            pos(v,'cf_next');rate_ok(v['rate'])
            if v['growth']<=-1 or v['rate']<=v['growth']: c.fail('INVALID_GORDON_SPREAD','inputs.growth')
            spread=q['rate']-q['growth'];n=q['cf_next']/spread;add('rate_growth_spread',spread,'ratio_decimal')
            meta={f:obj['context'][f] for f in ('cashflow_basis','discount_basis')};w=['Value at end of explicit horizon, not time zero. Uses positive normalized next-period cash flow and conditional sustainable growth.']
            if spread<=F(5,1000): w.append('NEAR_ZERO_SPREAD: spread <= 0.5 percentage points; high sensitivity, not a reliable point valuation.')
        elif k=='K21':
            nn(v,'market_equity','market_debt','ke','kd');prior.ratio01(v['tax'],'tax');total=q['market_equity']+q['market_debt']
            if total<=0: c.fail('NONPOSITIVE_DENOMINATOR','inputs.market_equity+market_debt')
            we=q['market_equity']/total;wd=q['market_debt']/total;after=q['kd']*(1-q['tax']);n=we*q['ke']+wd*after
            add('equity_weight',we,'ratio_decimal');add('debt_weight',wd,'ratio_decimal');add('after_tax_debt_cost',after,'ratio_decimal')
            w=['Two-claim market-value WACC, decimal ratio. Tax shield and capital structure are declared; no preferred stock. Not a FCFE discount rate. Negative capital costs excluded in this version.']
        elif k=='K22':
            nn(v,'excess_cash','other_assets','debt','preferred','nci','other_claims');nonop=q['excess_cash']+q['other_assets'];claims=q['debt']+q['preferred']+q['nci']+q['other_claims'];n=q['operating_ev']+nonop-claims
            add('nonoperating_assets',nonop);add('noncommon_claims',claims);w=['Operating value to common equity bridge: only excluded nonoperating assets and claims; no double counting. Negative residual is a model output, not a negative market share price.']
        elif k=='K23':
            pos(v,'value_lower');nn(v,'price');n=(q['value_lower']-q['price'])/q['value_lower'];w=['Margin relative to positive conservative value, not upside relative to price; no automatic buy threshold.']
        elif k=='K24':
            pos(v,'eps');nn(v,'price');n=q['price']/q['eps'];w=['Conventional PER requires positive earnings; historical and forecast EPS are not interchangeable.']
        elif k=='K25':
            pos(v,'ebitda');nn(v,'enterprise_value');n=q['enterprise_value']/q['ebitda'];w=['Restricted nonfinancial EV/EBITDA domain: positive EBITDA, nonnegative EV. EBITDA is not cash flow after capital expenditure or financing.']
        elif k=='K26':
            pos(v,'book_equity');nn(v,'market_equity');n=q['market_equity']/q['book_equity'];w=['Positive common book equity required. Book value is not intrinsic value.']
        elif k=='K54':
            pos(v,'market_equity');n=q['fcfe']/q['market_equity'];w=['Common FCFE yield, not dividend yield or simple CFO minus CAPEX yield; negative results allowed.']
        w.append('Applicability and source evidence are declared, not independently verified; no automatic annualization.')
        # Series flows are not all in the proxy quantities, so inspect the original validated inputs.
        inputs=obj['inputs']; entries=([*inputs['cashflows'],inputs['terminal_value'],inputs['rate']] if seq is not None else list(inputs.values()))
        if any(a['evidence_kind']=='assumption' for a in entries): w.append('Includes assumed inputs; results are conditional.')
        p=c.build_result(r,{'value':dec(n)},w).payload();p['results']+=extra;p.update(engine_version=ENGINE_VERSION,formula=formula,**meta);p['result_sha256']=c.sha(p);return p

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
