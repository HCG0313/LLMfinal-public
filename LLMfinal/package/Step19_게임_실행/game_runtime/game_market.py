"""Point-in-time chart facts from the same tape used by the browser; not a valuation model."""
from decimal import Decimal as D, ROUND_HALF_UP
import hashlib,json


def fmt(x):
    return str(x.quantize(D('.01'),rounding=ROUND_HALF_UP)) if x is not None else None


def snapshot_market(tape,day,symbol):
    # Do not inspect any future bar, even if the server already holds the full tape.
    history=[{'day':d,'date':tape[d]['date'],**{k:tape[d]['bars'][symbol][k] for k in ('open','high','low','close','volume','source_symbol')}} for d in sorted(tape) if d<=day and symbol in tape[d]['bars']]
    if not history or history[-1]['day']!=day:raise ValueError('Current chart bar unavailable')
    for r in history:
        for k in ('open','high','low','close'):
            x=D(str(r[k]));assert x.is_finite() and x>0,'Invalid chart price'
        assert D(r['low'])<=min(D(r['open']),D(r['close']))<=max(D(r['open']),D(r['close']))<=D(r['high']),'Invalid OHLC'
    last=history[-1];closes=[D(r['close']) for r in history];n=len(closes);c=closes[-1]
    def ma(k):return fmt(sum(closes[-k:],D(0))/k) if n>=k else None
    def change(k):return fmt((c/closes[-k-1]-1)*100) if n>k else None
    recent=history[-20:]
    def valid_volume(v):return isinstance(v,int) and not isinstance(v,bool) and v>=0
    volume=last['volume'] if valid_volume(last['volume']) else None
    return {'schema':'game_market_context_v1','symbol':symbol,'as_of':last['date'],'day':day,'visible_bars':n,'price_unit':'fictional_USD_per_share','volume_unit':'historical_benchmark_shares','benchmark':last['source_symbol'],'ohlc':{k:fmt(D(last[k])) for k in ('open','high','low','close')},'previous_close':fmt(closes[-2]) if n>=2 else None,'return_pct':{str(k):change(k) for k in (1,5,20)},'sma':{str(k):ma(k) for k in (5,20)},'range_last_up_to_20':{'bars':len(recent),'low':fmt(min(D(r['low']) for r in recent)),'high':fmt(max(D(r['high']) for r in recent))},'benchmark_volume':volume,'visible_history_sha256':hashlib.sha256(json.dumps(history,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'valuation_verified':False}


def market_fact(r):
    def show(v):return v if v is not None else '미확인'
    o=r['ohlc'];ret=r['return_pct'];ma=r['sma'];rg=r['range_last_up_to_20']
    v=r['benchmark_volume'];v=fmt(D(v)/1000000)+'백만 주' if v is not None else '미확인'
    return (f"{r['as_of']} D-{r['day']} {r['symbol']} 차트(가격 단위: 주당 가상 달러): 시가 {o['open']}, 고가 {o['high']}, 저가 {o['low']}, 종가 {o['close']}, 전일 종가 {show(r['previous_close'])}. "
            f"종가 수익률(%): 1일 {show(ret['1'])}, 5일 {show(ret['5'])}, 20일 {show(ret['20'])}. 종가 이동평균: 5일 {show(ma['5'])}, 20일 {show(ma['20'])}. 최근 {rg['bars']}일 저가~고가 {rg['low']}~{rg['high']}. "
            f"거래량 {v}(실제 기준 종목 {r['benchmark']}, 가상 기업 거래량 아님). 과거 환산 가격이며 가상 사건의 실제 결과나 내재가치 증거가 아님.")
