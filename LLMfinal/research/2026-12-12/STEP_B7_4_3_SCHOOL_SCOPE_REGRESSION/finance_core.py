"""Step 6-2: strict shared contract, not a financial formula implementation."""
from dataclasses import dataclass
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
from pathlib import Path
from datetime import date
import hashlib
import json
import re
from contextvars import ContextVar

VERSION = '6.2.1'
ROOT = Path(__file__).resolve().parent
REQUIREMENTS = {r['knowledge_id']: r for r in json.loads((ROOT/'CALCULATOR_REQUIREMENTS_55.json').read_text(encoding='utf-8'))}
SCALES = {'1': 1, '1000': 1000, '10000': 10000, '1000000': 1000000, '100000000': 100000000, '1000000000': 1000000000}
CURRENCIES = frozenset(('KRW','USD','EUR','JPY','GBP','CNY','HKD','CAD','AUD','CHF'))
NUMBER = re.compile(r'-?(?:0|[1-9][0-9]{0,23})(?:\.[0-9]{1,18})?\Z', re.ASCII)
MAX_INPUT = Decimal('1e24')
MAX_RESULT = Decimal('1e60')
MAX_PERIODS = 120
MAX_JSON_BYTES = 65536
# Private call-local permission: exact field path and value, set only by trusted bridge.
_INTERNAL_VALUES = ContextVar("verified_internal_values", default=())
_INTERNAL_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]{0,23})(?:\.[0-9]{1,120})?\Z", re.ASCII)

class ContractError(ValueError):
    def __init__(self, code, field):
        super().__init__(f'{code}: {field}')
        self.code, self.field = code, field

def fail(code, field):
    raise ContractError(code, field)

def fields(obj, required, path):
    if type(obj) is not dict:
        fail('INVALID_OBJECT', path)
    if set(required)-obj.keys():
        fail('MISSING_FIELD',path+'.'+sorted(set(required)-obj.keys())[0])
    if obj.keys()-set(required):
        fail('UNKNOWN_FIELD',path)

def string(value, field, limit=256):
    if type(value) is not str or not value.strip() or len(value)>limit or any(ord(c)<32 or 0xD800<=ord(c)<=0xDFFF for c in value):
        fail('INVALID_TEXT',field)
    return value

def decimal_input(value, field):
    permitted = type(value) is str and (field, value) in _INTERNAL_VALUES.get()
    pattern = _INTERNAL_NUMBER if permitted else NUMBER
    if type(value) is not str or not pattern.fullmatch(value):
        fail('INVALID_DECIMAL',field)
    n=Decimal(value)
    if n.copy_abs()>MAX_INPUT:
        fail('OUT_OF_RANGE',field)
    if permitted and len(n.as_tuple().digits)>50:
        # Fixed notation may add insignificant terminal zeros to integral results.
        digits = n.as_tuple().digits
        end = len(digits)
        while end>1 and digits[end-1]==0: end-=1
        if end>50: fail('INTERNAL_PRECISION_LIMIT',field)
    return n

def canonical(n):
    if not n.is_finite() or abs(n)>MAX_RESULT or abs(n.as_tuple().exponent)>120 or len(n.as_tuple().digits)>120:
        fail('INVALID_RESULT','result')
    if n==0: return '0'
    s=format(n,'f')
    return s.rstrip('0').rstrip('.') if '.' in s else s

def sha(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')).hexdigest()

def parse_json(text):
    if type(text) is not str or len(text)>MAX_JSON_BYTES or any(0xD800<=ord(c)<=0xDFFF for c in text) or len(text.encode('utf-8'))>MAX_JSON_BYTES:
        fail('INVALID_JSON_SIZE','request')
    def pairs(items):
        result={}
        for k,v in items:
            if k in result: fail('DUPLICATE_KEY','request')
            result[k]=v
        return result
    def bad_constant(_): fail('INVALID_JSON_NUMBER','request')
    try:
        return json.loads(text,object_pairs_hook=pairs,parse_constant=bad_constant)
    except (ValueError,RecursionError) as e:
        if isinstance(e,ContractError): raise
        fail('INVALID_JSON','request')

def iso(value,field):
    if type(value) is not str or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value,re.ASCII): fail('INVALID_DATE',field)
    try: return date.fromisoformat(value)
    except ValueError: fail('INVALID_DATE',field)

@dataclass(frozen=True)
class Quantity:
    name: str
    value: Decimal
    unit: str
    currency: str | None
    evidence_kind: str
    source_ref: str
    time_role: str

@dataclass(frozen=True)
class ValidatedRequest:
    formula_id: str
    request_id: str
    entity: str
    scope: str
    start: str
    end: str
    currency: str | None
    period_unit: str
    value_basis: str
    quantities: tuple
    request_hash: str
    def values(self): return {q.name:q.value for q in self.quantities}

# Time roles describe intended meaning, not verification of the underlying facts.
TIME_ROLES = {
 'K01': {'assets':'end','liabilities':'end'},
 'K02': {'begin':'begin'}, 'K05': {'weighted_shares':'period_average'},
 'K06': {'op_current_assets':'end','op_current_liabilities':'end'},
 'K07': {'current_assets':'end','current_liabilities':'end'},
 'K08': {'inv_begin':'begin','inv_end':'end'},
 'K13': {'avg_common_equity':'period_average'},'K14':{'avg_ic':'period_average'},'K15':{'avg_ic':'period_average'},
 'K16': {'delta_nopat':'comparison_delta','delta_ic':'comparison_delta'},
 'K18': {'cashflow':'future','rate':'assumption','periods':'horizon'},
 'K19': {'cf1':'future','cf2':'future','tv2':'future','rate':'assumption'},
 'K20': {'cf_next':'future','rate':'assumption','growth':'assumption'},
 'K21': {'market_equity':'end','market_debt':'end','ke':'assumption','kd':'assumption','tax':'assumption'},
 'K22': {k:'end' for k in REQUIREMENTS['K22']['inputs']},
 'K23': {'value_lower':'end','price':'end'},'K24':{'price':'end'},
 'K25': {'enterprise_value':'end'},'K26':{'market_equity':'end','book_equity':'end'},
 'K27':{'intrinsic_equity':'end','shares':'end','buyback_shares':'scenario','price':'scenario'},
 'K28':{'intrinsic_equity':'end','shares':'end','new_shares':'scenario','issue_price':'scenario','fees':'scenario'},
 'K30':{'initial':'begin','cf1':'future','cf2':'future','rate':'assumption'},
 'K31':{'r1':'subperiod_1','r2':'subperiod_2','r3':'subperiod_3'},
 'K35':{'debt':'end','unrestricted_cash':'end'},
 'K36':{'available_cash':'begin','certain_inflows':'future','mandatory_outflows':'future','required_buffer':'scenario'},
 'K37':{'face':'future','annual_coupon':'future','yield':'assumption','years':'horizon'},
 'K38':{'modified_duration':'end','delta_yield':'scenario'},
 'K40':{'avg_float':'period_average'},'K41':{'prob_success':'assumption','gain':'scenario','loss_signed':'scenario'},
 'K42':{'w1':'end','w2':'end','w3':'end'},'K43':{'pd':'assumption','lgd':'assumption','ead':'scenario'},
 'K44':{'gross_return':'assumption','fee':'assumption','years':'horizon'},
 'K52':{'start':'begin','end':'end','years':'horizon'},'K53':{'avg_assets':'period_average'},
 'K54':{'market_equity':'end'},'K55':{'net_debt':'end'}
}

def validate_request(obj):
    fields(obj,('schema_version','request_id','formula_id','context','inputs'),'request')
    if obj['schema_version']!=VERSION: fail('VERSION_MISMATCH','schema_version')
    rid=string(obj['request_id'],'request_id',80)
    kid=string(obj['formula_id'],'formula_id',8)
    r=REQUIREMENTS.get(kid)
    if r is None: fail('UNKNOWN_FORMULA','formula_id')
    if r['kind']!='numerical': fail('QUALITATIVE_ONLY','formula_id')
    c=obj['context']
    fields(c,('entity','scope','start','end','currency','period_unit','value_basis'),'context')
    entity=string(c['entity'],'context.entity'); scope=string(c['scope'],'context.scope')
    start=iso(c['start'],'context.start'); end=iso(c['end'],'context.end')
    if start>end: fail('INVALID_PERIOD','context')
    currency=c['currency']
    if currency is not None and (type(currency) is not str or currency not in CURRENCIES): fail('UNSUPPORTED_CURRENCY','context.currency')
    if c['period_unit'] not in ('year','quarter','month','day','not_applicable'): fail('INVALID_PERIOD_UNIT','context.period_unit')
    if kid in ('K37','K44','K52') and c['period_unit']!='year': fail('PERIOD_UNIT_MISMATCH','context.period_unit')
    if kid in ('K18','K19','K20','K30','K31') and c['period_unit']=='not_applicable': fail('PERIOD_UNIT_REQUIRED','context.period_unit')
    basis=c['value_basis']
    if basis not in ('not_applicable','money','money_per_share'): fail('INVALID_VALUE_BASIS','context.value_basis')
    if (kid=='K23')!=(basis!='not_applicable'): fail('VALUE_BASIS_MISMATCH','context.value_basis')
    units=r['input_units']; fields(obj['inputs'],units,'inputs')
    quantities=[]
    with localcontext() as ctx:
        ctx.prec=50; ctx.rounding=ROUND_HALF_EVEN
        for name,expected in units.items():
            a=obj['inputs'][name]; path='inputs.'+name
            fields(a,('value','unit','scale','currency','evidence_kind','source_ref','entity','scope','start','end','time_role'),path)
            if (a['entity'],a['scope'],a['start'],a['end'])!=(entity,scope,c['start'],c['end']): fail('SCOPE_MISMATCH',path)
            role=TIME_ROLES.get(kid,{}).get(name,'period')
            if a['time_role']!=role: fail('TIME_ROLE_MISMATCH',path)
            if a['evidence_kind'] not in ('reported','assumption','derived'): fail('MISSING_PROVENANCE',path)
            source=string(a['source_ref'],path+'.source_ref',500)
            n=decimal_input(a['value'],path+'.value')
            if type(a['scale']) is not str or a['scale'] not in SCALES: fail('INVALID_SCALE',path)
            scale=SCALES[a['scale']]; unit=a['unit']; cur=a['currency']
            target={'same_currency_units':'money','currency_per_share':'money_per_share','ratio_decimal':'ratio','shares':'shares','period_count':'period_count','duration_years':'duration_years','same_value_basis':basis}[expected]
            if target in ('money','money_per_share'):
                if currency is None or cur!=currency: fail('CURRENCY_MISMATCH',path)
                if unit!=target or (target=='money_per_share' and scale!=1): fail('UNIT_MISMATCH',path)
                n*=scale
            else:
                if cur is not None: fail('CURRENCY_NOT_ALLOWED',path)
                if target=='ratio':
                    if unit not in ('ratio','percent') or scale!=1: fail('UNIT_MISMATCH',path)
                    if unit=='percent': n/=100
                else:
                    if unit!=target or (target!='shares' and scale!=1): fail('UNIT_MISMATCH',path)
                    n*=scale
                if target=='period_count' and (n!=n.to_integral_value() or not 0<=n<=MAX_PERIODS): fail('INVALID_PERIOD_COUNT',path)
                if target=='duration_years' and not 0<=n<=MAX_PERIODS: fail('INVALID_DURATION',path)
            if abs(n)>MAX_INPUT: fail('OUT_OF_RANGE',path)
            quantities.append(Quantity(name,n,target,cur,a['evidence_kind'],source,role))
    if not any(q.currency for q in quantities) and currency is not None: fail('CURRENCY_NOT_ALLOWED','context.currency')
    return ValidatedRequest(kid,rid,entity,scope,c['start'],c['end'],currency,c['period_unit'],basis,tuple(quantities),sha(obj))

@dataclass(frozen=True)
class CalculatorResult:
    formula_id: str
    request_id: str
    request_hash: str
    fields: tuple
    warnings: tuple
    evidence_status: str
    def payload(self):
        return {'schema_version':VERSION,'status':'ok','formula_id':self.formula_id,'request_id':self.request_id,'request_sha256':self.request_hash,'results':[{'name':k,'value':v,'unit':u,'currency':c} for k,v,u,c in self.fields],'warnings':list(self.warnings),'evidence_status':self.evidence_status}
    def to_dict(self):
        p=self.payload(); return dict(p,result_sha256=sha(p))

# Internal output adapter ONLY. A future trusted formula module must compute the values.
# Never pass LLM-provided numeric answers to this function as verified calculations.
def build_result(request, values, warnings=()):
    r=REQUIREMENTS[request.formula_id]; fields(values,r['required_output_fields'],'result')
    unit=r['required_output_unit']; cur=request.currency if unit in ('same_currency_units','currency_per_share') else None
    result=[]
    for k in r['required_output_fields']:
        v=values[k]
        if type(v) is not Decimal: fail('INVALID_RESULT','result.'+k)
        result.append((k,canonical(v),unit,cur))
    return CalculatorResult(request.formula_id,request.request_id,request.request_hash,tuple(result),tuple(string(w,'warning') for w in warnings),'input_provenance_declared_not_verified')

def error_payload(exc):
    return {'schema_version':VERSION,'status':'error','error_code':exc.code,'field':exc.field,'results':[]}

def handle_json(text):
    """No public calculation is enabled in Step 6-2."""
    try:
        req=validate_request(parse_json(text))
        return {'schema_version':VERSION,'status':'not_implemented','formula_id':req.formula_id,'request_id':req.request_id,'request_sha256':req.request_hash,'results':[],'input_contract_valid':True}
    except ContractError as e:
        return error_payload(e)

# Display only, never replace the canonical raw value.
def display_value(raw, unit, places=2):
    if type(places) is not int or not 0<=places<=8: fail('INVALID_DISPLAY_PRECISION','places')
    n=Decimal(raw)
    if not n.is_finite() or abs(n)>MAX_RESULT: fail('INVALID_RESULT','display')
    with localcontext() as c:
        c.prec=80; c.rounding=ROUND_HALF_EVEN
        if unit=='ratio_decimal': n*=100
        n=n.quantize(Decimal(1).scaleb(-places))
        if n==0: n=abs(n)
        return format(n,'f')+('%' if unit=='ratio_decimal' else '')
