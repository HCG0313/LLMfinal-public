"""Step 6-3 review-only deterministic accounting engine. No external packages."""
import json
from dataclasses import replace
from decimal import Decimal, localcontext, ROUND_HALF_EVEN, DecimalException
import finance_core as c

ENGINE_VERSION = '6.3.1'
IMPLEMENTED = frozenset(('K01','K02','K03','K04','K05','K07','K08'))
D = Decimal


def require_nonnegative(values, *names):
    for name in names:
        if values[name] < 0:
            c.fail('NEGATIVE_NOT_SUPPORTED','inputs.'+name)


def require_positive(values, name):
    if values[name] <= 0:
        c.fail('NONPOSITIVE_DENOMINATOR','inputs.'+name)


def cash_request(obj):
    """Validate explicit cash scope and restricted-cash extension without changing 6-2."""
    c.fields(obj, ('schema_version','request_id','formula_id','context','inputs'), 'request')
    ctx = obj['context']
    c.fields(ctx, ('entity','scope','start','end','currency','period_unit','value_basis','cash_definition','components_non_overlapping'), 'context')
    definition = ctx['cash_definition']
    if definition not in ('including_restricted','unrestricted_only'):
        c.fail('INVALID_CASH_DEFINITION','context.cash_definition')
    if ctx['components_non_overlapping'] is not True:
        c.fail('CASH_COMPONENTS_UNCONFIRMED','context.components_non_overlapping')
    expected = list(c.REQUIREMENTS['K02']['inputs'])
    if definition == 'including_restricted':
        expected.append('restricted_cash_end')
    c.fields(obj['inputs'],expected,'inputs')
    base = dict(obj, context={k:v for k,v in ctx.items() if k not in ('cash_definition','components_non_overlapping')},inputs={k:obj['inputs'][k] for k in c.REQUIREMENTS['K02']['inputs']})
    request = c.validate_request(base)
    if request.period_unit == 'not_applicable' or request.start == request.end:
        c.fail('INVALID_PERIOD','context')
    restricted = None
    if definition == 'including_restricted':
        a = obj['inputs']['restricted_cash_end']; path = 'inputs.restricted_cash_end'
        c.fields(a,('value','unit','scale','currency','evidence_kind','source_ref','entity','scope','start','end','time_role'),path)
        if (a['entity'],a['scope'],a['start'],a['end']) != (request.entity,request.scope,request.start,request.end): c.fail('SCOPE_MISMATCH',path)
        if a['time_role'] != 'end': c.fail('TIME_ROLE_MISMATCH',path)
        if a['currency'] != request.currency: c.fail('CURRENCY_MISMATCH',path)
        if a['unit'] != 'money': c.fail('UNIT_MISMATCH',path)
        if type(a['scale']) is not str or a['scale'] not in c.SCALES: c.fail('INVALID_SCALE',path)
        if a['evidence_kind'] not in ('reported','assumption','derived'): c.fail('MISSING_PROVENANCE',path)
        source = c.string(a['source_ref'],path+'.source_ref',500)
        restricted = c.decimal_input(a['value'],path+'.value') * c.SCALES[a['scale']]
        if abs(restricted)>c.MAX_INPUT: c.fail('OUT_OF_RANGE',path)
        if restricted<0: c.fail('NEGATIVE_NOT_SUPPORTED',path)
        request = replace(request, quantities=request.quantities+(c.Quantity('restricted_cash_end',restricted,'money',request.currency,a['evidence_kind'],source,'end'),))
    return replace(request, request_hash=c.sha(obj)), definition, restricted


def finalize(result, extra=(), **metadata):
    # Only values from trusted calculation functions reach this adapter.
    p = result.payload()
    p['results'] += [{'name':name,'value':c.canonical(value),'unit':unit,'currency':currency} for name,value,unit,currency in extra]
    p.update(engine_version=ENGINE_VERSION,formula=c.REQUIREMENTS[result.formula_id]['formula'],**metadata)
    p['result_sha256'] = c.sha(p)
    return p


def execute(obj):
    with localcontext() as ctx:
        ctx.prec = 50; ctx.rounding = ROUND_HALF_EVEN
        if type(obj) is dict and obj.get('formula_id') == 'K02':
            r, definition, restricted = cash_request(obj)
        else:
            r = c.validate_request(obj)
        k = r.formula_id; v = r.values()
        if k not in IMPLEMENTED:
            return {'schema_version':c.VERSION,'engine_version':ENGINE_VERSION,'status':'not_implemented','formula_id':k,'request_id':r.request_id,'request_sha256':r.request_hash,'results':[],'input_contract_valid':True}
        if k in ('K03','K04','K05','K08') and (r.period_unit=='not_applicable' or r.start==r.end):
            c.fail('INVALID_PERIOD','context')
        warnings=[]; extra=(); meta={}
        if k=='K01':
            require_nonnegative(v,'assets','liabilities'); n=v['assets']-v['liabilities']
            warnings=['Accounting identity alone does not establish solvency.']
            if n<0: warnings.append('Negative equity is possible; investigate liabilities and asset quality.')
        elif k=='K02':
            require_nonnegative(v,'begin'); n=sum((v[a] for a in ('begin','cfo','cfi','cff','fx_other')),D(0))
            if n<0: c.fail('NEGATIVE_ENDING_CASH','result.value')
            if restricted is not None and restricted>n: c.fail('RESTRICTED_CASH_EXCEEDS_TOTAL','inputs.restricted_cash_end')
            available=n-(restricted if restricted is not None else D(0))
            extra=(('unrestricted_cash_end',available,'same_currency_units',r.currency),)
            meta={'cash_definition':definition,'components_non_overlapping_declared':True}
            warnings=['Cash scope and non-overlap are declared, not independently verified.', 'Unrestricted cash is not necessarily discretionary cash; payment timing and liquidity buffers are not assessed.']
        elif k=='K03':
            require_positive(v,'revenue');require_nonnegative(v,'cogs');n=(v['revenue']-v['cogs'])/v['revenue']
            warnings=['Gross margin is not operating margin or cash flow. Negative gross margin is possible.']
        elif k=='K04':
            require_positive(v,'revenue');n=v['operating_income']/v['revenue']
            warnings=['Operating margin is not net margin or cash flow.']
        elif k=='K05':
            require_positive(v,'weighted_shares');n=v['profit_common']/v['weighted_shares']
            warnings=['Basic EPS requires profit attributable to common shares and period-weighted shares, not diluted EPS or ending shares.']
        elif k=='K07':
            require_nonnegative(v,'current_assets');require_positive(v,'current_liabilities');n=v['current_assets']/v['current_liabilities']
            warnings=['Current ratio does not measure payment timing or establish liquidity sufficiency.']
        elif k=='K08':
            require_nonnegative(v,'cogs','inv_begin','inv_end');avg=(v['inv_begin']+v['inv_end'])/2
            if avg<=0: c.fail('NONPOSITIVE_DENOMINATOR','inputs.average_inventory')
            n=v['cogs']/avg
            warnings=['Turnover refers to the declared reporting period; no automatic annualization. Seasonality and industry matter.']
        # 6-2 adapter preserves canonical raw precision and validates output shape.
        if any(q.evidence_kind=='assumption' for q in r.quantities): warnings.append('Includes assumed inputs; results are conditional.')
        return finalize(c.build_result(r,{'value':n},warnings),extra,**meta)


def handle_json(text):
    try:
        return execute(c.parse_json(text))
    except c.ContractError as e:
        return dict(c.error_payload(e),engine_version=ENGINE_VERSION)
    except DecimalException:
        return dict(c.error_payload(c.ContractError('ARITHMETIC_ERROR','result')),engine_version=ENGINE_VERSION)


if __name__=='__main__':
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument('request');a=p.parse_args()
    with Path(a.request).open('rb') as f: raw=f.read(c.MAX_JSON_BYTES+1)
    try: text=raw.decode('utf-8')
    except UnicodeDecodeError: text='\ud800'
    result=handle_json(text)
    print(json.dumps(result,ensure_ascii=True,indent=2))
    raise SystemExit(0 if result['status']=='ok' else 2)
