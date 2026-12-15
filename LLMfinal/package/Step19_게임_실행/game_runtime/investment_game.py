"""Persistent virtual investment game. Prices and accounting never depend on LLM text."""
import copy,hashlib,json,re,threading,uuid
from datetime import datetime,timezone
from decimal import Decimal,ROUND_HALF_UP,DecimalException
from pathlib import Path

ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parent/'transfer_review_20261126/snapshot/project'
LAB=ROOT/'shareholder_v5'
D=Decimal
DEMO_PLAN=(('SH17',3),('SH01',4),('SH41',8))
DEMO_TITLES={
 'SH17':('실적 호재로 주가 상승','실적이 좋아지고 주가도 올랐어요. 더 살까요, 일부 팔까요?'),
 'SH01':('CEO 횡령 소문과 주가 하락','CEO 횡령 소문에 주가가 내려갔어요. 더 살까요, 일부 팔까요?'),
 'SH41':('시장 전체 급락','시장 전체가 급락했어요. 더 살까요, 일부 팔까요?')}
def money(value):return D(str(value)).quantize(D('.01'),rounding=ROUND_HALF_UP)
def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def now():return datetime.now(timezone.utc).isoformat()
class GameError(ValueError):pass

TRADE_FEE=D(1)

def checked_amount(value,label,*,cents=False,nonnegative=False,positive=False):
 try:
  if isinstance(value,bool):raise ValueError('boolean')
  amount=D(str(value))
  if not amount.is_finite() or (nonnegative and amount<0) or (positive and amount<=0) or (cents and amount!=money(amount)):
   raise ValueError('invalid amount')
 except (ValueError,TypeError,DecimalException) as exc:
  raise GameError('잘못된 가상 계좌 수치: '+label) from exc
 return amount

class Game:
 def __init__(self,directory=None):
  self.directory=Path(directory or ROOT/'investment_sessions');self.directory.mkdir(exist_ok=True)
  self.lock=threading.RLock();self.bank=read(ROOT/'web/game-data.json')
  self.catalog={c['id']:c for c in read(LAB/'case_catalog.json')}
  data=PROJECT/'data/market';proof=read(data/'VERIFIED.json')
  for name,key in [('prices.json','prices_sha256'),('news.json','news_sha256')]:
   assert hashlib.sha256((data/name).read_bytes()).hexdigest()==proof[key]
  feed=read(data/'prices.json');self.feed=feed;self.news=read(data/'news.json');self.tape={}
  anchor=feed['dates'].index(feed['anchor_date'])
  for index,date in enumerate(feed['dates']):
   bars={}
   for symbol,spec in feed['assets'].items():
    source=feed['observations'][symbol][date];factor=D(str(spec['start']))/D(str(feed['observations'][symbol][feed['anchor_date']]['close']))
    bars[symbol]={k:str((D(str(source[k]))*factor).quantize(D('.0001'),rounding=ROUND_HALF_UP)) for k in ['open','high','low','close']}
    bars[symbol].update(t=index-anchor,date=date,volume=source['volume'],source_symbol=spec['benchmark'],source_close=str(source['close']))
   self.tape[index-anchor]=dict(day=index-anchor,date=date,bars=bars,indices={k:copy.deepcopy(feed['observations'][k][date]) for k in feed['indices']})
  self.default_cases=['SH01','SH02','SH17','SH35','SH51','SH58']

 def path(self,sid):
  if not re.fullmatch(r'[a-f0-9]{32}',sid):raise GameError('잘못된 세이브 번호입니다.')
  return self.directory/(sid+'.json')
 def load(self,sid):
  with self.lock:
   path=self.path(sid)
   if not path.exists():raise GameError('세이브를 찾을 수 없습니다. 새 시즌을 시작해 주세요.')
   return read(path)
 def save(self,s):
  path=self.path(s['id']);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(path)
 def mutate(self,sid,action):
  with self.lock:
   s=self.load(sid);action(s);self.save(s);return copy.deepcopy(s)
 def recover_interrupted_jobs(self):
  from investment_opinions import opposition_status
  with self.lock:
   for path in self.directory.glob('*.json'):
    if not re.fullmatch(r'[a-f0-9]{32}',path.stem):continue
    s=self.load(path.stem)
    if s['mentor_job']['status']=='running':
     s['mentor_job']={'status':'not_requested','error':'서버 재시작으로 의견 생성이 중단됐습니다. 다시 생성해 주세요.'};s['seen']=[];s['revision']+=1;self.save(s)
    elif s['phase']=='debate' and s['mentor_job'].get('result') and not opposition_status(s['mentor_job']['result'])['passed']:
     s['mentor_job'].update(status='not_requested',error='의견 생성 검사를 적용했습니다. 두 멘토 의견을 다시 생성해 주세요.');s['seen']=[];s['revision']+=1;self.save(s)
 def plan(self,mode,first):
  if mode=='demo':return [dict(kind='shareholder',case_id=cid,day=day) for cid,day in DEMO_PLAN]
  original=[{'kind':'original','index':i,'day':v['day']} for i,v in enumerate(self.bank['events'])]
  if mode=='full':
   free=[d for d in range(1,73) if d not in {r['day'] for r in original}]
   cases=[first]+[k for k in self.catalog if k!=first]
   extra=[dict(kind='shareholder',case_id=k,day=d) for k,d in zip(cases,free)]
  else:
   cases=[first]+[k for k in self.default_cases if k!=first]
   extra=[dict(kind='shareholder',case_id=k,day=d) for k,d in zip(cases[:6],[4,12,24,36,52,66])]
  return sorted(original+extra,key=lambda r:r['day'])
 def create(self,mode='short'):
  if mode not in ['short','full','demo']:raise GameError('없는 게임 구성입니다.')
  s=dict(id=uuid.uuid4().hex,schema_version=2,revision=0,day=0,phase='lobby',event_index=0,seen=[],cash='5000.00',initial_equity='15000.00',realized_pnl='0.00',fees='0.00',decisions=[],mentor_requests={},mentor_job={'status':'not_requested'},equity_history=[{'day':0,'equity':'15000.00'}],season_mode=mode,plan=self.plan(mode,'SH01'))
  s['positions']={k:{'qty':0,'basis':'0.00'} for k in self.feed['assets']}
  for symbol,qty,basis in [('LUMI',80,5120),('MORW',60,2880),('WIDE',20,2000)]:s['positions'][symbol]={'qty':qty,'basis':str(money(basis))}
  with self.lock:self.save(s)
  return s
 def end_day(self,s):return s['plan'][-1]['day']+1 if s.get('season_mode')=='demo' else 72
 def account(self,s,positions=None,cash=None):
  positions=s['positions'] if positions is None else positions;cash=money(s['cash'] if cash is None else cash);rows=[]
  for symbol,p in positions.items():
   price=D(self.tape[s['day']]['bars'][symbol]['close']);value=money(price*p['qty']);basis=money(p['basis'])
   rows.append(dict(symbol=symbol,name=self.feed['assets'][symbol]['name'],qty=p['qty'],average_cost=str(money(basis/p['qty'])) if p['qty'] else None,price=str(money(price)),value=str(value),basis=str(basis),unrealized_pnl=str(value-basis)))
  market=sum((D(p['value']) for p in rows),D(0));equity=money(cash+market)
  for p in rows:p['weight']=float(D(p['value'])/equity*100) if equity else 0
  return dict(cash=str(cash),equity=str(equity),market_value=str(market),realized_pnl=s['realized_pnl'],unrealized_pnl=str(sum((D(p['unrealized_pnl']) for p in rows),D(0))),total_pnl=str(equity-D(s['initial_equity'])),fees=s['fees'],cash_weight=float(cash/equity*100) if equity else 0,positions=rows)
 def verify_trade_account(self,s):
  """Validate the actual ledger, never the no-trade counterfactual."""
  for key in ('cash','initial_equity','realized_pnl','fees'):
   checked_amount(s[key],key,cents=True,nonnegative=key!='realized_pnl',positive=key=='initial_equity')
  if set(s['positions'])!=set(self.feed['assets']):raise GameError('가상 계좌 종목 목록 불일치')
  for symbol,p in s['positions'].items():
   qty=p['qty'];basis=checked_amount(p['basis'],symbol+' basis',cents=True,nonnegative=True)
   if type(qty) is not int or qty<0 or (qty==0 and basis!=0):raise GameError('가상 계좌 보유 수량 또는 원가 오류')
   checked_amount(self.tape[s['day']]['bars'][symbol]['close'],symbol+' price',positive=True)
  a=self.account(s)
  if D(a['equity'])!=D(a['cash'])+D(a['market_value']) or D(a['total_pnl'])!=D(a['realized_pnl'])+D(a['unrealized_pnl']):
   raise GameError('가상 계좌 회계 등식 불일치')
  return a
 def event(self,s):
  spec=s['plan'][s['event_index']]
  if spec['kind']=='original':
   e=copy.deepcopy(self.bank['events'][spec['index']]['event'])
  else:
   c=self.catalog[spec['case_id']];symbols={'CEO':'LUMI','공시':'MORW','실적':'LUMI','자본배분':'MORW','사업사건':'LUMI','시장':'WIDE','포트폴리오':'WIDE','판단습관':'LUMI'};symbol=symbols[c['category']]
   e=dict(id=c['id'],title=c['title'],question=c['title']+' — 매수와 매도 중 무엇을 택할까요?',symbol=symbol,body=' '.join(c['facts']),facts=c['facts'],sources=c['buffett_evidence'],scenario_notice='가상 주주 사건입니다. 미국 기준 기업의 실제 공시나 당일 주가 변동의 원인이 아닙니다.',story={'happened':' '.join(c['facts']),'impact':'이 사건을 검토해 가상 계좌의 보유 수량을 조정합니다. 이후 공개되는 시장 가격이 손익에 반영됩니다.','unknown':' · '.join(c['unknowns']),'decision':'두 멘토가 짚은 문제와 각자의 의견을 듣고 A/B 중 선택하세요.'},buffett={'choice':'A','thesis':'','evidence':'','risk':'','revision':''},shadow={'choice':'B','thesis':'','evidence':'','risk':'','revision':''},shareholder_case_id=c['id'],category=c['category'])
  if s.get('season_mode')=='demo':e['title'],e['question']=DEMO_TITLES[spec['case_id']]
  e['day']=spec['day'];symbol=e['symbol'];price=checked_amount(self.tape[s['day']]['bars'][symbol]['close'],symbol+' price',positive=True);cash=checked_amount(s['cash'],'cash',cents=True,nonnegative=True);held=s['positions'][symbol]['qty'];affordable=max(0,int((cash-TRADE_FEE)/price))
  if type(held) is not int or held<0:raise GameError('가상 계좌 보유 수량 오류')
  buy=min(affordable,max(1,int(cash*D('.10')/price))) if affordable else 0;sell=(max(1,held//2) if held else 0)
  can_sell=sell>0 and cash+money(price*sell)>=TRADE_FEE
  e['choices']={'A':dict(title=f'{self.feed["assets"][symbol]["name"]} {buy}주 매수',side='buy',symbol=symbol,quantity=buy,price=str(price),available=buy>0,unavailable_reason='주문 가능 현금 부족' if not buy else ''),'B':dict(title=f'{self.feed["assets"][symbol]["name"]} {sell}주 매도',side='sell',symbol=symbol,quantity=sell,price=str(price),available=can_sell,unavailable_reason='매도할 보유 주식 없음' if not sell else '매도 대금 및 현금으로 수수료를 충당할 수 없습니다.' if not can_sell else '')}
  return e
 def begin(self,s,mode='short',first='SH01'):
  if s['phase']!='lobby':return
  if mode not in ['short','full','demo'] or first not in self.catalog:raise GameError('없는 시즌 또는 주주 상황입니다.')
  s['season_mode']=mode;s['plan']=self.plan(mode,first);s['day']=s['plan'][0]['day'];s['phase']='debate';s['revision']+=1;self.sample(s)
 def sample(self,s):
  row={'day':s['day'],'equity':self.account(s)['equity']}
  if s['equity_history'][-1]['day']==s['day']:s['equity_history'][-1]=row
  else:s['equity_history'].append(row)
 def result(self,s):
  if not s['decisions']:return None
  r=s['decisions'][-1];a=self.account(s);without=self.account(s,r['_before_positions'],r['_before_cash'])
  return dict(account_change=str(money(D(a['equity'])-D(r['equity_before']))),choice_difference=str(money(D(a['equity'])-D(without['equity']))),no_trade_equity=without['equity'],decision_day=r['day'],valuation_day=s['day'],realized_pnl=a['realized_pnl'],unrealized_pnl=a['unrealized_pnl'])
 def summary(self,s):
  a=self.account(s);first=s['decisions'][0] if s['decisions'] else None
  starting_positions=first['_before_positions'] if first else s['positions']
  starting_cash=first['_before_cash'] if first else s['cash']
  without=self.account(s,starting_positions,starting_cash)
  initial=D(s['initial_equity']);final=D(a['equity']);buys=sum(r['side']=='buy' for r in s['decisions']);sells=sum(r['side']=='sell' for r in s['decisions'])
  label='공격적 선택 우세' if buys>sells else '수비적 선택 우세' if sells>buys else '판단 보류'
  feedback=(f'총 {buys+sells}번 중 매수를 {buys}번 선택했습니다. 이번 게임에서는 기회를 잡으려는 공격적인 선택이 더 많았습니다.' if buys>sells else f'총 {buys+sells}번 중 매도를 {sells}번 선택했습니다. 이번 게임에서는 위험을 줄이려는 수비적인 선택이 더 많았습니다.' if sells>buys else '매수와 매도 횟수가 같아 공격·수비 중 한쪽이 우세하다고 판단하기 어렵습니다.' if buys+sells else '아직 선택이 없어 성향을 판단하지 않았습니다.')
  changes=[dict(symbol=symbol,name=self.feed['assets'][symbol]['name'],initial_qty=starting_positions[symbol]['qty'],final_qty=p['qty'],quantity_change=p['qty']-starting_positions[symbol]['qty']) for symbol,p in s['positions'].items() if p['qty'] or starting_positions[symbol]['qty']]
  return dict(initial_equity=str(initial),final_equity=a['equity'],total_pnl=a['total_pnl'],total_return_pct=round(float((final-initial)/initial*100),2) if initial else None,initial_cash=str(money(starting_cash)),final_cash=a['cash'],cash_change=str(money(D(a['cash'])-D(starting_cash))),no_trade_equity=without['equity'],choice_effect=str(money(final-D(without['equity']))),market_only_change=str(money(D(without['equity'])-initial)),realized_pnl=a['realized_pnl'],unrealized_pnl=a['unrealized_pnl'],fees=a['fees'],buy_count=buys,sell_count=sells,label=label,feedback=feedback,positions_changes=changes,interpretation='매수·매도 횟수에 따른 이번 게임의 선택 경향입니다. 손익은 성향 분류에 사용하지 않습니다.')
 def choose(self,s,event_id,choice,reason,rid):
  # Stage the whole transaction; leave the caller's state untouched on any failure.
  candidate=copy.deepcopy(s)
  self._choose(candidate,event_id,choice,reason,rid)
  if candidate!=s:s.clear();s.update(candidate)
 def _choose(self,s,event_id,choice,reason,rid):
  if choice not in ['A','B']:raise GameError('A 또는 B 중 선택해 주세요.')
  if not isinstance(rid,str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,80}',rid):raise GameError('잘못된 요청 번호입니다.')
  for old in s['decisions']:
   if old['request_id']==rid:
    if (event_id,choice,reason)!=(old['event_id'],old['choice'],old['reason']):raise GameError('같은 요청 번호에 다른 선택을 보낼 수 없습니다.')
    return
  if s['phase']!='debate' or event_id!=self.event(s)['id']:raise GameError('현재 사건의 선택이 필요합니다.')
  if set(s['seen'])!={'buffett','shadow'}:raise GameError('실제 두 LLM 의견을 생성하고 각각 확인해 주세요.')
  from investment_opinions import opposition_status
  if s['mentor_job'].get('status')!='ready' or not opposition_status(s['mentor_job'].get('result'))['passed']:raise GameError('두 멘토의 의견 생성 검사을 먼저 완료해 주세요.')
  if not isinstance(reason,str) or len(reason)>400:raise GameError('이유는 400자 이내입니다.')
  e=self.event(s)
  if choice not in e['choices']:raise GameError('없는 선택입니다.')
  c=e['choices'][choice]
  if not c['available']:raise GameError(c['unavailable_reason'])
  before=self.verify_trade_account(s)
  qty=c['quantity'];symbol=c['symbol'];price=checked_amount(c['price'],'order price',positive=True)
  if type(qty) is not int or qty<=0 or symbol!=e['symbol'] or c['side']!=('buy' if choice=='A' else 'sell') or price!=D(self.tape[s['day']]['bars'][symbol]['close']):
   raise GameError('가상 거래 주문 정보 불일치')
  positions=copy.deepcopy(s['positions']);old_cash=s['cash'];p=s['positions'][symbol];gross=money(price*qty);fee=TRADE_FEE
  if c['side']=='buy':
   if gross+fee>D(s['cash']):raise GameError('주문 가능 현금이 부족합니다.')
   p['qty']+=qty;p['basis']=str(money(D(p['basis'])+gross+fee));s['cash']=str(money(D(s['cash'])-gross-fee))
  elif c['side']=='sell':
   if qty>p['qty']:raise GameError('보유 수량보다 많이 팔 수 없습니다.')
   if D(s['cash'])+gross<fee:raise GameError('매도 대금 및 현금으로 수수료를 충당할 수 없습니다.')
   removed=money(p['basis']) if qty==p['qty'] else money(D(p['basis'])*qty/p['qty']);p['qty']-=qty;p['basis']=str(money(D(p['basis'])-removed));s['cash']=str(money(D(s['cash'])+gross-fee));s['realized_pnl']=str(money(D(s['realized_pnl'])+gross-fee-removed))
  s['fees']=str(money(D(s['fees'])+fee));record=dict(id=uuid.uuid4().hex,request_id=rid,event_id=event_id,day=s['day'],choice=choice,title=c['title'],reason=reason,side=c['side'],symbol=c['symbol'],quantity=qty,price=c['price'],fee=str(fee),equity_before=before['equity'],mentor_acknowledgements=list(s['seen']),mentor_analysis_id=s['mentor_job']['result']['analysis_id'],created_at=now(),_before_positions=positions,_before_cash=old_cash)
  self.verify_trade_account(s);self.sample(s);s['day']=min(self.end_day(s),s['day']+1);self.verify_trade_account(s);self.sample(s);record['equity_after']=self.account(s)['equity'];record['valuation_day']=s['day'];s['decisions'].append(record);s['phase']='complete' if s['day']==self.end_day(s) else 'outcome';s['revision']+=1
 def advance(self,s,revision):
  if revision!=s['revision'] or s['phase'] not in ['outcome','running']:raise GameError('최신 선택 결과에서 진행해 주세요.')
  upcoming=s['event_index']+1
  if s.get('season_mode')=='demo':
   if upcoming>=len(s['plan']):raise GameError('시연의 모든 선택을 완료했습니다.')
   for day in range(s['day']+1,s['plan'][upcoming]['day']+1):s['day']=day;self.sample(s)
   s['event_index']=upcoming;s['phase']='debate';s['seen']=[];s['mentor_job']={'status':'not_requested'};s['revision']+=1;return
  if upcoming<len(s['plan']) and s['day']>=s['plan'][upcoming]['day']:
   s['event_index']=upcoming;s['phase']='debate';s['seen']=[];s['mentor_job']={'status':'not_requested'}
  else:
   s['day']=min(72,s['day']+1);self.sample(s)
   if upcoming<len(s['plan']) and s['day']>=s['plan'][upcoming]['day']:
    s['event_index']=upcoming;s['phase']='debate';s['seen']=[];s['mentor_job']={'status':'not_requested'}
   else:s['phase']='complete' if s['day']==72 else 'running'
  s['revision']+=1
 def ack(self,s,event_id,role):
  if s['phase']!='debate' or self.event(s)['id']!=event_id or role not in ['buffett','shadow']:raise GameError('현재 사건의 멘토를 확인해 주세요.')
  from investment_opinions import opposition_status
  m=(s['mentor_job'].get('result',{}).get('mentors',{}) or {}).get(role)
  if s['mentor_job'].get('status')!='ready' or not opposition_status(s['mentor_job'].get('result'))['passed']:raise GameError('두 멘토의 의견 생성 검사가 아직 완료되지 않았습니다.')
  if role not in s['seen']:s['seen'].append(role);s['revision']+=1
 def llm_case(self,s):
  from service import custom_case
  e=self.event(s);a=self.account(s);symbol=e['symbol']
  if e.get('shareholder_case_id'):
   c=copy.deepcopy(self.catalog[e['shareholder_case_id']])
  else:c=custom_case(e['title'],' '.join(e['facts']),e.get('story',{}).get('unknown',''))
  c['company']=self.feed['assets'][e['symbol']]['name'];c['question']=e.get('question',e['title']);c['facts']=list(c['facts'])+[f'가상 계좌 D-{s["day"]}: 현재 종가 {e["choices"]["A"]["price"]} 가상 달러/주, 해당 보유 {s["positions"][symbol]["qty"]}주, 주문 가능 현금 {a["cash"]} 가상 달러, 총자산 {a["equity"]} 가상 달러.']
  c['trade_choices']={k:{f:v for f,v in choice.items() if f in ['side','quantity','available','unavailable_reason']} for k,choice in e['choices'].items()}
  return c
 def public(self,s):
  visible=copy.deepcopy(self.tape[s['day']]);history=[copy.deepcopy(self.tape[d]) for d in sorted(self.tape) if d<=s['day']];base=copy.deepcopy(self.bank['lobby']);world=base['world'];date=visible['date']
  for c in world['companies']:
   symbol=c['symbol'];mark=float(visible['bars'][symbol]['close']);prior=float(self.tape[s['day']-1]['bars'][symbol]['close']);c.update(price=mark,change=(mark/prior-1)*100,published_day=s['day'],series=[{'day':r['day'],'value':float(r['bars'][symbol]['close'])} for r in history])
  for x in world['indices']:
   key={'S&P500':'SP500','SPX':'SP500','DJI':'DOW','IXIC':'NASDAQ'}.get(x['symbol'],x['symbol']);bar=visible['indices'][key];prior=self.tape[s['day']-1]['indices'][key]['close'];x.update(value=bar['close'],change=(bar['close']/prior-1)*100,series=[{'day':r['day'],'value':r['indices'][key]['close']} for r in history])
  world['news']=[]
  for n in self.news:
   if n['published_at'][:10]>date or (n['published_at'][:10]==date and n['published_at'][11:16]>'17:00'):continue
   nd=max((d for d,r in self.tape.items() if r['date']<=n['published_at'][:10]),default=-15);world['news'].append(dict(n,day=nd,kind='historical_official_release'))
  world['exercise_news']=[];decisions=[{k:v for k,v in r.items() if not k.startswith('_')} for r in s['decisions']]
  buys=sum(r['side']=='buy' for r in decisions);sells=sum(r['side']=='sell' for r in decisions)
  base.update(id=s['id'],revision=s['revision'],experience='investment',day=s['day'],phase=s['phase'],event_index=s['event_index'],event_count=len(s['plan']),end_day=self.end_day(s),event=None if s['phase']=='lobby' else self.event(s),seen=s['seen'],account=self.account(s),market=visible['bars'],history=history,world=world,equity_history=s['equity_history'],decisions=decisions,last_result=self.result(s),coaching=None,shadow_coaching=None,diagnostics={},mentor_job=copy.deepcopy(s['mentor_job']),dialogue_origin='actual_local_llm',reflection=None,reflection_summary=[],profile={'buy_count':buys,'sell_count':sells,'label':'공격적 선택 우세' if buys>sells else '수비적 선택 우세' if sells>buys else '판단 보류'},scenario_pool_count=len(self.catalog),season_mode=s['season_mode'])
  base['market_context'].update(trading_date=date,as_of_et=date+'T17:00:00',label='미국 과거 시장 · 가상 투자게임')
  base['summary']=self.summary(s) if s['phase']=='complete' else None
  return base
