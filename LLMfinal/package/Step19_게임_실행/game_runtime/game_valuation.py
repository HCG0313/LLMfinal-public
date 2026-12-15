"""Educational reverse DCF from current price; no inferred shares or forecasts."""
from decimal import Decimal as D, localcontext, ROUND_HALF_UP
import json
from game_finance import handle_json, TIME_ROLES, require_financial_date

# Illustrative assumptions, NOT estimated cost of equity or company forecasts.
SCENARIOS=(('보수 가정','0.12','0','0'),('중간 가정','0.10','0.03','0.02'),('낙관 가정','0.08','0.05','0.02'))
TARGET=D('0.25') # educational example, no universal buy rule

def number(x):
    if isinstance(x,bool):raise ValueError('Boolean is not a financial input')
    v=D(str(x))
    if not v.is_finite():raise ValueError('Nonfinite input')
    return v

def shown(x):return str(x.quantize(D('.0001'),rounding=ROUND_HALF_UP))

def factor(rate,growth,terminal_growth):
    """5-year end-of-year common FCFE/share DCF factor per $1 of year-1 FCFE/share."""
    r,g,t=map(number,(rate,growth,terminal_growth))
    if not (r>0 and r>t and g>-1 and t>-1):raise ValueError('Invalid discount/growth assumptions')
    with localcontext() as ctx:
        ctx.prec=45
        flows=[(1+g)**i for i in range(5)]
        terminal=flows[-1]*(1+t)/(r-t)
        return sum((cf/(1+r)**i for i,cf in enumerate(flows,1)),D(0))+terminal/(1+r)**5

def conditional_value(symbol,as_of,price,fcfe_per_share_year1,rate,growth,terminal_growth):
    """Explicit hypothetical FCFE input only, never infer it from CFO-CAPEX. No live API."""
    require_financial_date(as_of)
    p,c=map(number,(price,fcfe_per_share_year1))
    if symbol not in ('LUMI','MORW') or p<=0 or c<=0:raise ValueError('Unsupported positive normalized common FCFE scenario')
    with localcontext() as ctx:
        ctx.prec=40
        value=c*factor(rate,growth,terminal_growth)
        # K23 requires declared same-date conservative value basis. This is a hypothetical
        # conditional conservative input only, not a verified conservative estimate.
        context={'entity':symbol,'scope':'hypothetical_common_share_scenario','start':as_of,'end':as_of,'currency':'USD','period_unit':'not_applicable','value_basis':'money_per_share','conservative_value_basis_confirmed':True,'same_valuation_date_confirmed':True}
        inputs={k:{'value':format(v.quantize(D('.00000001')),'f'),'unit':'money_per_share','scale':'1','currency':'USD','evidence_kind':'assumption','source_ref':'Explicit educational scenario, not actual conservative intrinsic value','entity':symbol,'scope':context['scope'],'start':as_of,'end':as_of,'time_role':TIME_ROLES['K23'][k]} for k,v in [('value_lower',value),('price',p)]}
        request={'schema_version':'6.2.1','request_id':'GAME-HYPOTHETICAL-K23','formula_id':'K23','context':context,'inputs':inputs}
        result=handle_json(json.dumps(request))
        if result['status']!='ok':raise ValueError('K23 rejected scenario: '+str(result.get('error_code')))
        return {'status':'hypothetical_only','value_per_share':shown(value),'conditional_margin_pct':shown(D(result['results'][0]['value'])*100),'request':request,'calculation':result,'actual_intrinsic_value':None,'actual_margin_pct':None}

def valuation_snapshot(market,statements,trends):
    symbol,as_of=market['symbol'],market['as_of'];require_financial_date(as_of)
    if any(x['symbol']!=symbol or x['as_of']!=as_of for x in (statements,trends)):raise ValueError('Valuation scope/date mismatch')
    p=number(market['ohlc']['close'])
    if p<=0 or market['price_unit']!='fictional_USD_per_share':raise ValueError('Invalid price basis')
    out={'schema':'game_reverse_dcf_v1','symbol':symbol,'as_of':as_of,'price_per_share':shown(p),'unit':'fictional USD per common share','status':'not_applicable' if symbol=='WIDE' else 'insufficient_disclosures','actual_intrinsic_value':None,'actual_margin_pct':None,'actual_price_assessment':None,'missing':['발행주식수','정규화된 보통주 귀속 미래 FCFE 및 전망','검증된 자기자본 할인율·성장률'],'scenarios':[],'target_margin_example_pct':'25.00','assumption_note':'5년 기말 FCFE, 6년차 이후 영구성장. 예시 할인율/성장률 및 25%는 개발자가 선택한 가정이며 실제 기업 전망 또는 버핏의 고정 매수 기준 아님.'}
    if statements['status']!='ok' or trends['status']!='ok' or symbol not in ('LUMI','MORW'):return out
    # Use ONLY the current market price, never transform historical total CFO-CAPEX into FCFE/share.
    with localcontext() as ctx:
        ctx.prec=40
        required_value=p/(1-TARGET)
        out['status']='reverse_scenarios_only';out['required_value_for_example_margin']=shown(required_value)
        out['latest_disclosed_year']=trends['annual'][-1]['year'];out['latest_simple_fcf_million']=trends['annual'][-1]['amounts']['fcf']
        for name,r,g,t in SCENARIOS:
            f=factor(r,g,t)
            out['scenarios'].append({'name':name,'discount_pct':shown(D(r)*100),'explicit_growth_pct':shown(D(g)*100),'terminal_growth_pct':shown(D(t)*100),'required_year1_fcfe_per_share_at_price':shown(p/f),'required_year1_fcfe_per_share_for_example_margin':shown(required_value/f)})
    return out

def valuation_fact(report):
    if report['status']=='not_applicable':return '분산펀드: 개별기업 DCF/안전마진 적용 불가.'
    if report['status']!='reverse_scenarios_only':return '공개자료 부족: 실제 내재가치와 안전마진 미산출.'
    lines=[f"가격 역산(주당 가상 달러): 현재가 {report['price_per_share']}. 실제 내재가치·안전마진 미산출(발행주식수, 미래 보통주 FCFE, 검증 할인율 미제공). 25% 예시 안전마진에 필요한 가정 가치 {report['required_value_for_example_margin']}. ", '5년 DCF 역산 가정: 할인율/1→5년 FCFE 성장률/영구성장률, 현재가 정당화에 필요한 1년차 주당 FCFE / 예시 25% 안전마진에 필요한 1년차 주당 FCFE:']
    for x in report['scenarios']:
        lines.append(f"{x['name']} {x['discount_pct']}/{x['explicit_growth_pct']}/{x['terminal_growth_pct']}%: {x['required_year1_fcfe_per_share_at_price']} / {x['required_year1_fcfe_per_share_for_example_margin']}")
    lines.append('전부 가정 역산 필요액이며 예상 실적·적정가·실제 안전마진 아님. 기업 전체 단순 FCF와 주당 FCFE 비교 금지. 25%는 예시이지 매수 규칙 아님.')
    return '\n'.join(lines)
