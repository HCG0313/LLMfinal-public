"""Step 6-7 review-only returns and risk. Prior routes preserved."""
import json
from dataclasses import replace
from decimal import Decimal as D, localcontext, ROUND_HALF_EVEN, DecimalException
from fractions import Fraction as F
import finance_core as c
import allocation_engine as prior
ENGINE_VERSION='6.7.1'
NEW_IDS=frozenset(k for k,v in c.REQUIREMENTS.items() if v['implementation_stage']=='6-7')
IMPLEMENTED=prior.IMPLEMENTED|NEW_IDS
BASE=prior.BASE
FLAGS={
 'K31':('consecutive_nonoverlapping_periods','no_external_cashflows'),
 'K32':('same_period_and_currency_basis','consistent_tax_basis'),
 'K33':('loss_fraction_of_initial_value',),
 'K34':('same_period_and_interest_scope',),
 'K35':('interest_bearing_debt_definition_confirmed','lease_treatment_confirmed','unrestricted_cash_only','same_balance_date'),
 'K36':('same_payment_date','only_certain_inflows','no_double_counting','all_mandatory_outflows_and_buffer_included'),
 'K37':('annual_fixed_coupon_amount','annual_effective_yield','noncallable_no_default_assumption','coupon_date_no_accrued_interest'),
 'K38':('modified_not_macaulay_duration','parallel_yield_shift'),
 'K39':('earned_premium_denominator_for_both','consistent_gross_or_net_basis','investment_income_excluded'),
 'K40':('same_period_and_float_scope','signed_underwriting_loss_confirmed'),
 'K41':('two_mutually_exclusive_exhaustive_outcomes','same_payoff_period','probability_basis_confirmed'),
 'K42':('long_only_unlevered_complete_portfolio','same_weight_date'),
 'K43':('same_risk_horizon','simplified_ecl_only'),
 'K44':('constant_annual_return_and_asset_fee','year_end_fee','no_external_cashflows'),
 'K52':('no_external_cashflows','comparable_start_end_values','annual_horizon_confirmed'),
 'K55':('nonfinancial_business','net_debt_definition_confirmed','matching_scope_and_ebitda_period'),
}
WARN={
 'K31':'Three consecutive holding-period returns, compounded, not averaged; no external flows. A total loss is absorbing.',
 'K32':'Exact Fisher-style real return, not nominal minus inflation; matched periods and tax basis.',
 'K33':'Recovery to original value after a loss, not a forecast. Total loss has no finite recovery rate.',
 'K34':'EBIT interest coverage, not debt maturity coverage or cash liquidity; negative EBIT is possible.',
 'K35':'Interest-bearing debt minus unrestricted cash; lease treatment declared; negative net debt is valid.',
 'K36':'Single payment-date cash surplus after required buffer; only certain inflows; earlier dates must be tested separately.',
 'K37':'Annual fixed coupon amount, effective annual yield, redemption at face, on coupon date; no credit/call/accrued-interest adjustment.',
 'K38':'First-order modified duration approximation; project limit 1 percentage point, not a universal accuracy guarantee; convexity excluded.',
 'K39':'Simplified earned-premium denominator for both costs; not necessarily statutory combined ratio; excludes investment income.',
 'K40':'Signed underwriting loss over average float for the stated period; negative cost possible; float is not equity or unrestricted cash.',
 'K41':'Two exhaustive outcomes, signed losses; probability is a scenario assumption; expected value does not describe tail risk or justify a trade.',
 'K42':'Three complete long-only weights, no renormalization; concentration does not measure correlation or all portfolio risks.',
 'K43':'Simplified PD times LGD times EAD; not full IFRS 9 expected credit loss or regulatory capital.',
 'K44':'Constant annual gross return and year-end proportional asset fee, no flows; excludes taxes and fixed fees.',
 'K52':'Annual compound growth of positive endpoints, no external flows; not IRR or a measure of volatility.',
 'K55':'Net debt divided by positive EBITDA for a nonfinancial business; not years to repay debt.',
}
PERIOD_IDS={'K31','K32','K34','K39','K40','K41','K43','K55'}
def prepare(obj,k):
    c.fields(obj,('schema_version','request_id','formula_id','context','inputs'),'request')
    ctx=obj['context'];c.fields(ctx,BASE+FLAGS[k],'context')
    for f in FLAGS[k]:
        if ctx[f] is not True:c.fail('APPLICABILITY_UNCONFIRMED','context.'+f)
    base=dict(obj,context={f:ctx[f] for f in BASE})
    if k=='K52':
        # Only CAGR permits fractional years. Validate all other metadata through original core.
        c.fields(obj['inputs'],c.REQUIREMENTS[k]['inputs'],'inputs')
        a=obj['inputs']['years'];c.fields(a,('value','unit','scale','currency','evidence_kind','source_ref','entity','scope','start','end','time_role'),'inputs.years')
        years=c.decimal_input(a['value'],'inputs.years.value')
        if not D(0)<years<=c.MAX_PERIODS:c.fail('INVALID_CAGR_YEARS','inputs.years')
        base=dict(base,inputs=dict(obj['inputs'],years=dict(a,value='1')))
        r=c.validate_request(base)
        r=replace(r,quantities=tuple(replace(z,value=years) if z.name=='years' else z for z in r.quantities))
    else:r=c.validate_request(base)
    if k in PERIOD_IDS and (r.period_unit=='not_applicable' or r.start==r.end):c.fail('INVALID_PERIOD','context')
    if k=='K41' and obj['inputs']['prob_success']['evidence_kind']!='assumption':c.fail('PROBABILITY_ASSUMPTION_REQUIRED','inputs.prob_success')
    return replace(r,request_hash=c.sha(obj))
def execute(obj):
    k=obj.get('formula_id') if type(obj) is dict else None
    if type(k) is not str or k not in NEW_IDS:return prior.execute(obj)
    with localcontext() as ctx:
        ctx.prec=50;ctx.rounding=ROUND_HALF_EVEN
        r=prepare(obj,k);v=r.values();q={n:F(x) for n,x in v.items()};w=[WARN[k]];meta={};formula=c.REQUIREMENTS[k]['formula']
        def need(ok,f,code='DOMAIN_ERROR'):
            if not ok:c.fail(code,'inputs.'+f)
        def nn(*fields):
            for f in fields:need(q[f]>=0,f)
        def pos(*fields):
            for f in fields:need(q[f]>0,f,'NONPOSITIVE_DENOMINATOR')
        def bound(*fields):
            for f in fields:need(0<=q[f]<=1,f)
        def ret(*fields):
            for f in fields:need(q[f]>=-1,f)
        if k=='K31':
            ret('r1','r2','r3');n=(1+q['r1'])*(1+q['r2'])*(1+q['r3'])-1
        elif k=='K32':
            ret('nominal');need(q['inflation']>-1,'inflation');n=(1+q['nominal'])/(1+q['inflation'])-1
        elif k=='K33':
            need(0<=q['loss_fraction']<1,'loss_fraction','NO_FINITE_RECOVERY' if q['loss_fraction']==1 else 'DOMAIN_ERROR');n=q['loss_fraction']/(1-q['loss_fraction'])
        elif k=='K34':
            pos('interest');n=q['ebit']/q['interest']
            if n<1:w.append('COVERAGE_BELOW_ONE: EBIT is below interest expense.')
        elif k=='K35':nn('debt','unrestricted_cash');n=q['debt']-q['unrestricted_cash']
        elif k=='K36':
            nn(*q);n=q['available_cash']+q['certain_inflows']-q['mandatory_outflows']-q['required_buffer'];meta['buffer_shortfall']=n<0
            if n<0:w.append('BUFFER_SHORTFALL: cash is below required buffer at the declared payment date.')
        elif k=='K37':
            pos('face','years');nn('annual_coupon');need(q['yield']>-1,'yield');d=1+q['yield'];t=int(q['years']);n=sum((q['annual_coupon']/d**i for i in range(1,t+1)),F(0))+q['face']/d**t
        elif k=='K38':
            nn('modified_duration');need(abs(q['delta_yield'])<=F(1,100),'delta_yield','REPRICING_REQUIRED');n=-q['modified_duration']*q['delta_yield']
            if n<=-1:w.append('APPROXIMATION_UNRELIABLE: estimated loss at least 100%; reprice bond.')
        elif k=='K39':
            pos('earned_premium');nn('losses','expenses');n=(q['losses']+q['expenses'])/q['earned_premium']
            if n>1:w.append('UNDERWRITING_LOSS: simplified ratio above 100%, not insolvency.')
        elif k=='K40':pos('avg_float');n=q['underwriting_loss']/q['avg_float']
        elif k=='K41':
            bound('prob_success');nn('gain');need(q['loss_signed']<=0,'loss_signed');p=q['prob_success'];n=p*q['gain']+(1-p)*q['loss_signed']
        elif k=='K42':
            bound('w1','w2','w3');need(sum(q.values())==1,'weights','WEIGHTS_NOT_ONE');values={'hhi':sum(x*x for x in q.values()),'max_weight':max(q.values())}
        elif k=='K43':bound('pd','lgd');nn('ead');n=q['pd']*q['lgd']*q['ead']
        elif k=='K44':
            ret('gross_return');bound('fee');pos('years');n=((1+q['gross_return'])*(1-q['fee']))**int(q['years'])-1
        elif k=='K52':
            pos('start','end');
            # Non-rational roots are approximated at high precision. Stable near zero via extra precision.
            with localcontext() as high:
                high.prec=100;high.rounding=ROUND_HALF_EVEN
                if v['start']==v['end']:n=D(0)
                else:n=((v['end']/v['start'])**(D(1)/v['years']))-1
            n=+n;meta['numerical_method']='decimal_power_100_digit_working_precision'
        elif k=='K55':pos('ebitda');n=q['net_debt']/q['ebitda']
        else:raise RuntimeError('unregistered route')
        if k!='K42':values={'value':n}
        values={f:(D(x.numerator)/D(x.denominator) if isinstance(x,F) else x) for f,x in values.items()}
        w.append('Applicability and source evidence are declared, not independently verified; no automatic annualization.')
        if any(a['evidence_kind']=='assumption' for a in obj['inputs'].values()):w.append('Includes assumed inputs; results are conditional.')
        p=c.build_result(r,values,w).payload();p.update(engine_version=ENGINE_VERSION,formula=formula,**meta);p['result_sha256']=c.sha(p);return p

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
