"""Accounting oracles and API contracts; model inference is verified separately."""
import copy,json,sys,threading,time,unittest,uuid
import itertools
from tempfile import TemporaryDirectory
from unittest.mock import patch
from pathlib import Path
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT/'shareholder_v5'))
from investment_game import Game,GameError,D
from investment_api import install
from fastapi import FastAPI,HTTPException
from fastapi.testclient import TestClient

def opposed_fixture(buffett='A',shadow='B'):
 return {'analysis_id':uuid.uuid4().hex,'actual_llm_generations':2,'test_double':True,'opposition_contract_version':2,'shadow_uses_generated_buffett_view':True,'mentors':{r:{'raw_answer':'contract fixture, not model output','sections_unreviewed':{'문제':'시험 사건','의견':'저는 '+choice+' '+{'A':'매수','B':'매도'}[choice]+'를 권합니다. 시험 근거를 확인합니다.'},'validation':{'technical_checks_passed':True},'assigned_choice':shadow if r=='shadow' else None} for r,choice in [('buffett',buffett),('shadow',shadow)]}}

class InvestmentTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.store=ROOT/'investment_test_data'/uuid.uuid4().hex;cls.store.mkdir(parents=True);cls.g=Game(cls.store)
 def ready(self,s):
  s['seen']=['buffett','shadow'];s['mentor_job']={'status':'ready','result':opposed_fixture()}
 def fixture(self):
  s=self.g.create();self.g.begin(s);s['cash']='1000.00';s['initial_equity']='1100.00'
  for p in s['positions'].values():p.update(qty=0,basis='0.00')
  s['positions']['LUMI']={'qty':10,'basis':'100.00'};self.ready(s)
  g=copy.copy(self.g);g.tape=copy.deepcopy(self.g.tape)
  for day,price in [(1,'10'),(2,'12'),(3,'8')]:g.tape[day]['bars']['LUMI']['close']=price
  return g,s
 def test_initial_portfolio_and_historical_cutoff(self):
  s=self.g.create();v=self.g.public(s)
  self.assertEqual(v['account']['equity'],'15000.00');self.assertEqual(v['account']['cash'],'5000.00')
  self.assertEqual(s['positions']['LUMI']['qty'],80)
  self.assertTrue(all(r['day']<=s['day'] for r in v['history']))
  self.assertTrue(all(n['day']<=s['day'] for n in v['world']['news']))
  self.assertNotIn('_tape',v)
 def test_buy_and_same_path_counterfactual(self):
  g,s=self.fixture();g.choose(s,g.event(s)['id'],'A','',uuid.uuid4().hex);a=g.account(s)
  self.assertEqual(s['positions']['LUMI'],{'qty':20,'basis':'201.00'})
  self.assertEqual(a['cash'],'899.00');self.assertEqual(a['equity'],'1139.00');self.assertEqual(a['total_pnl'],'39.00');self.assertEqual(g.result(s)['choice_difference'],'19.00')
 def test_sell_realized_and_mark_to_market(self):
  g,s=self.fixture();g.choose(s,g.event(s)['id'],'B','',uuid.uuid4().hex);a=g.account(s)
  self.assertEqual(a['cash'],'1049.00');self.assertEqual(a['realized_pnl'],'-1.00');self.assertEqual(a['unrealized_pnl'],'10.00');self.assertEqual(a['equity'],'1109.00');self.assertEqual(g.result(s)['choice_difference'],'-11.00')
 def test_only_ab_and_hold_rejected_without_mutation(self):
  g,s=self.fixture();before=copy.deepcopy(s)
  self.assertEqual(set(g.event(s)['choices']),{'A','B'})
  with self.assertRaises(GameError):g.choose(s,g.event(s)['id'],'C','',uuid.uuid4().hex)
  self.assertEqual(s,before)
 def test_buy_then_profitable_sale_and_loss_remaining(self):
  g,s=self.fixture();g.choose(s,g.event(s)['id'],'A','',uuid.uuid4().hex)
  s['phase']='debate';s['plan'][1]['day']=2;s['event_index']=1;self.ready(s)
  # Keep the next scenario on LUMI for an independent fixed-price accounting vector.
  s['plan'][1]={'kind':'shareholder','case_id':'SH01','day':2}
  g.choose(s,g.event(s)['id'],'B','',uuid.uuid4().hex);a=g.account(s)
  self.assertEqual(a['realized_pnl'],'18.50');self.assertEqual(a['unrealized_pnl'],'-20.50');self.assertEqual(a['equity'],'1098.00');self.assertEqual(a['total_pnl'],'-2.00')
  summary=g.summary(s)
  self.assertEqual(summary['no_trade_equity'],'1080.00');self.assertEqual(summary['choice_effect'],'18.00')
  self.assertEqual(summary['market_only_change'],'-20.00');self.assertEqual(summary['total_pnl'],'-2.00')
  self.assertEqual(g.result(s)['choice_difference'],'39.00')
  self.assertEqual(summary['buy_count'],1);self.assertEqual(summary['sell_count'],1);self.assertEqual(summary['label'],'판단 보류')
 def test_limits_and_read_before_choice(self):
  g,s=self.fixture();s['seen']=[]
  with self.assertRaises(GameError):g.choose(s,g.event(s)['id'],'A','',uuid.uuid4().hex)
  self.ready(s);s['cash']='0.00';before=copy.deepcopy(s)
  with self.assertRaises(GameError):g.choose(s,g.event(s)['id'],'A','',uuid.uuid4().hex)
  self.assertEqual(s,before)
  s['positions']['LUMI']={'qty':0,'basis':'0.00'}
  with self.assertRaises(GameError):g.choose(s,g.event(s)['id'],'B','',uuid.uuid4().hex)
 def test_idempotency_conflict_and_reload(self):
  s=self.g.create();self.g.begin(s);self.ready(s);self.g.save(s);rid=uuid.uuid4().hex;eid=self.g.event(s)['id']
  first=self.g.mutate(s['id'],lambda s:self.g.choose(s,eid,'A','test',rid));second=self.g.mutate(s['id'],lambda s:self.g.choose(s,eid,'A','test',rid))
  self.assertEqual(first,second);self.assertEqual(self.g.load(s['id']),first)
  with self.assertRaises(GameError):self.g.mutate(s['id'],lambda s:self.g.choose(s,eid,'B','test',rid))
  self.assertEqual(self.g.load(s['id']),first)
 def test_sale_fee_cannot_create_negative_cash(self):
  g,s=self.fixture();s['cash']='0.00';s['initial_equity']='1.00';s['positions']['LUMI']={'qty':1,'basis':'1.00'}
  g.tape[s['day']]['bars']['LUMI']['close']='0.25'
  event=g.event(s);self.assertFalse(event['choices']['B']['available'])
  before=copy.deepcopy(s)
  with self.assertRaisesRegex(GameError,'수수료'):g.choose(s,event['id'],'B','',uuid.uuid4().hex)
  self.assertEqual(s,before)
  # The execution guard also rejects an inconsistent availability flag.
  event['choices']['B']['available']=True
  with patch.object(g,'event',return_value=event):
   with self.assertRaisesRegex(GameError,'수수료'):g.choose(s,event['id'],'B','',uuid.uuid4().hex)
  self.assertEqual(s,before)
 def test_final_share_sale_with_fee_covered_by_cash(self):
  g,s=self.fixture();s['cash']='1.00';s['initial_equity']='2.00';s['positions']['LUMI']={'qty':1,'basis':'1.00'}
  g.tape[s['day']]['bars']['LUMI']['close']='0.25'
  event=g.event(s);self.assertTrue(event['choices']['B']['available'])
  g.choose(s,event['id'],'B','',uuid.uuid4().hex)
  self.assertEqual(s['positions']['LUMI'],{'qty':0,'basis':'0.00'})
  self.assertEqual(s['cash'],'0.25');self.assertEqual(s['realized_pnl'],'-1.75');self.assertEqual(s['fees'],'1.00')
  self.assertEqual(g.account(s)['total_pnl'],'-1.75')
 def test_malformed_account_rejected_without_change(self):
  for change in (lambda s:s.update(cash='NaN'),lambda s:s.update(fees='Infinity'),
                 lambda s:s.update(cash='-1.00'),lambda s:s.update(initial_equity='9999.00'),
                 lambda s:s['positions']['LUMI'].update(qty=True),
                 lambda s:s['positions']['MORW'].update(basis='1.00'),
                 lambda s:s['positions']['MORW'].update(qty=-1)):
   g,s=self.fixture();eid=g.event(s)['id'];change(s);before=copy.deepcopy(s)
   with self.assertRaises(GameError):g.choose(s,eid,'A','',uuid.uuid4().hex)
   self.assertEqual(s,before)
 def test_invalid_order_contract_rejected(self):
  for change in (dict(quantity=0),dict(quantity=True),dict(quantity=-1),dict(quantity=1.5),
                 dict(price='NaN'),dict(price='0'),dict(price='11'),dict(side='sell'),dict(symbol='MORW')):
   with self.subTest(change=change):
    g,s=self.fixture();event=g.event(s);event['choices']['A'].update(change);before=copy.deepcopy(s)
    with patch.object(g,'event',return_value=event):
     with self.assertRaises(GameError):g.choose(s,event['id'],'A','',uuid.uuid4().hex)
    self.assertEqual(s,before)
 def test_late_trade_failure_rolls_back_memory_and_save(self):
  g,s=self.fixture();g.save(s);before=copy.deepcopy(s);saved=g.path(s['id']).read_bytes();eid=g.event(s)['id'];sample=g.sample
  calls=[]
  def fail_second(candidate):
   calls.append(candidate['day'])
   if len(calls)%2==0:raise RuntimeError('fixture valuation failure')
   sample(candidate)
  with patch.object(g,'sample',side_effect=fail_second):
   with self.assertRaisesRegex(RuntimeError,'valuation failure'):g.choose(s,eid,'A','',uuid.uuid4().hex)
   self.assertEqual(s,before)
   with self.assertRaisesRegex(RuntimeError,'valuation failure'):
    g.mutate(s['id'],lambda x:g.choose(x,eid,'A','',uuid.uuid4().hex))
  self.assertEqual(g.path(s['id']).read_bytes(),saved)
  self.assertEqual(g.load(s['id']),before)
 def test_next_day_invalid_price_does_not_commit_trade(self):
  g,s=self.fixture();eid=g.event(s)['id'];before=copy.deepcopy(s)
  g.tape[s['day']+1]['bars']['LUMI']['close']='0'
  with self.assertRaises(GameError):g.choose(s,eid,'A','',uuid.uuid4().hex)
  self.assertEqual(s,before)
 def test_full_campaign_contains_all_64_cases(self):
  plan=self.g.plan('full','SH56');self.assertEqual(len(plan),70);self.assertEqual(len({r['case_id'] for r in plan if r['kind']=='shareholder'}),64)
  self.assertEqual(len({r['day'] for r in plan}),70)
 def test_restart_recovers_incomplete_generation_without_changing_account(self):
  s=self.g.create();self.g.begin(s);s['mentor_job']={'status':'running','token':'orphan'};s['seen']=['buffett'];self.g.save(s);before=self.g.account(s)
  self.g.recover_interrupted_jobs();after=self.g.load(s['id']);self.assertEqual(after['mentor_job']['status'],'not_requested');self.assertEqual(after['seen'],[]);self.assertEqual(self.g.account(after),before)
 def test_both_campaigns_finish_and_accounting_identity(self):
  for mode in ['short','full']:
   s=self.g.create();self.g.begin(s,mode)
   while s['phase']!='complete':
    if s['phase']=='debate':
     self.ready(s);e=self.g.event(s);action='A' if e['choices']['A']['available'] and (s['event_index']%2==0 or not e['choices']['B']['available']) else 'B';self.g.choose(s,e['id'],action,'',uuid.uuid4().hex)
    else:self.g.advance(s,s['revision'])
    a=self.g.account(s);self.assertEqual(D(a['total_pnl']),D(a['realized_pnl'])+D(a['unrealized_pnl']));self.assertGreaterEqual(D(a['cash']),0);self.assertTrue(all(p['qty']>=0 for p in a['positions']))
   self.assertEqual(s['day'],72);self.assertEqual(len(s['decisions']),len(s['plan']))

class DemoTests(unittest.TestCase):
 def setUp(self):self.g=Game(ROOT/'investment_test_data'/uuid.uuid4().hex)
 def test_fixed_three_familiar_cases_and_matching_market_direction(self):
  s=self.g.create('demo');self.g.begin(s,'demo','SH56')
  self.assertEqual([r['case_id'] for r in s['plan']],['SH17','SH01','SH41'])
  self.assertEqual([r['day'] for r in s['plan']],[3,4,8])
  self.assertEqual(self.g.public(s)['event_count'],3);self.assertEqual(self.g.public(s)['end_day'],9)
  self.assertGreater(D(self.g.tape[3]['bars']['LUMI']['close']),D(self.g.tape[2]['bars']['LUMI']['close']))
  self.assertLess(D(self.g.tape[4]['bars']['LUMI']['close']),D(self.g.tape[3]['bars']['LUMI']['close']))
  for index in ['SP500','NASDAQ']:self.assertLess(self.g.tape[8]['indices'][index]['close'],self.g.tape[7]['indices'][index]['close'])
 def test_all_eight_choice_paths_finish_after_three_trades_and_preserve_accounting(self):
  for choices in itertools.product('AB',repeat=3):
   with self.subTest(choices=choices):
    s=self.g.create('demo');self.g.begin(s,'demo')
    for i,choice in enumerate(choices):
     self.assertEqual(s['phase'],'debate');self.assertEqual(self.g.event(s)['id'],['SH17','SH01','SH41'][i])
     self.assertTrue(self.g.event(s)['choices'][choice]['available'])
     s['seen']=['buffett','shadow'];s['mentor_job']={'status':'ready','result':opposed_fixture()}
     self.g.choose(s,self.g.event(s)['id'],choice,'',uuid.uuid4().hex)
     a=self.g.account(s);self.assertEqual(D(a['total_pnl']),D(a['realized_pnl'])+D(a['unrealized_pnl']))
     if i<2:
      self.assertEqual(s['phase'],'outcome');self.g.advance(s,s['revision'])
     self.assertTrue(all(r['day']<=s['day'] for r in self.g.public(s)['history']))
    view=self.g.public(s);self.assertEqual(s['phase'],'complete');self.assertEqual(s['day'],9);self.assertEqual(len(s['decisions']),3)
    self.assertEqual(view['profile']['buy_count'],choices.count('A'));self.assertEqual(view['profile']['sell_count'],choices.count('B'))
    summary=view['summary'];self.assertEqual(summary['buy_count'],choices.count('A'));self.assertEqual(summary['sell_count'],choices.count('B'))
    self.assertEqual(summary['final_equity'],view['account']['equity']);self.assertEqual(summary['label'],view['profile']['label'])
    self.assertEqual(D(summary['total_pnl']),D(summary['choice_effect'])+D(summary['market_only_change']))
    self.assertIn('이번 게임',summary['feedback'])
    with self.assertRaises(GameError):self.g.advance(s,s['revision'])
 def test_new_demo_save_does_not_modify_existing_season(self):
  original=self.g.create();self.g.begin(original);self.g.save(original);before=self.g.path(original['id']).read_bytes()
  demo=self.g.create('demo');self.assertNotEqual(demo['id'],original['id'])
  self.assertEqual(self.g.path(original['id']).read_bytes(),before);self.assertEqual(self.g.load(original['id'])['season_mode'],'short')

class OpinionTests(unittest.TestCase):
 def test_opposite_directions_and_conditional_mentions(self):
  from investment_opinions import opposition_status,opinion_choice
  for b,s in [('A','B'),('B','A')]:self.assertTrue(opposition_status(opposed_fixture(b,s))['passed'])
  same=opposed_fixture('A','A');self.assertIn('SAME_CHOICE',opposition_status(same)['issues'])
  m={'sections_unreviewed':{'의견':'저는 A 매수를 권합니다. 악화가 확인되면 B 매도로 바꾸겠습니다.'}}
  self.assertEqual(opinion_choice(m),'A')
  m['sections_unreviewed']['의견']='저는 A 매도를 권합니다.';self.assertIsNone(opinion_choice(m))
  stale=opposed_fixture();stale['opposition_contract_version']=1
  self.assertIn('OLD_DIALOGUE_CONTRACT',opposition_status(stale)['issues'])
 def test_same_choice_cannot_be_acknowledged_or_traded(self):
  directory=self.enterContext(TemporaryDirectory(prefix='legacy-opinion-'))
  g=Game(directory);s=g.create();g.begin(s);s['mentor_job']={'status':'ready','result':opposed_fixture('A','A')};s['seen']=['buffett','shadow'];before=copy.deepcopy(s)
  with self.assertRaises(GameError):g.ack(s,g.event(s)['id'],'shadow')
  with self.assertRaises(GameError):g.choose(s,g.event(s)['id'],'A','',uuid.uuid4().hex)
  self.assertEqual(s,before);g.save(s);g.recover_interrupted_jobs();after=g.load(s['id'])
  self.assertEqual(after['mentor_job']['status'],'not_requested');self.assertEqual(after['cash'],s['cash']);self.assertEqual(after['positions'],s['positions'])
 def test_actual_orchestrator_retries_agreement_and_stops_repeated_failure(self):
  from investment_opinions import analyze_opposition
  from types import SimpleNamespace
  case={'id':'test','company':'가상 기업','title':'CEO 소문','facts':['진위 미확인'],'unknowns':['조사 결과'],'buffett_evidence':['BF40'],'shadow_evidence':['SEC01']}
  class FakeService:
   def __init__(self,answers):
    self.answers=iter(answers);self.messages=[];self.loaded={'buffett':'buffett_v5','shadow':'base'};self.role_metadata={'buffett':{},'shadow':{}};self.model_id='test-double'
    self.ns={'MENTOR_LOCK_FINAL':threading.Lock(),'SELECTED_ADAPTER_FINAL':'legacy','MODEL_REVISION7':'test','ALL_ADAPTER_STATES_FINAL':{'buffett_v5':{}},'get_adapter_state7':lambda name:{},'state_equal':lambda a,b:a==b}
    self.model=SimpleNamespace(set_adapter=lambda name:None,parameters=lambda:[])
   def generate(self,messages,adapter,**options):
    self.messages.append(messages);return {'answer':next(self.answers),'test_double':True,'generation_limit_reached':False}
  def answer(choice,reference):return '문제: 진위는 미확인입니다.\n의견: 저는 '+choice+' '+{'A':'매수','B':'매도'}[choice]+'를 권합니다. 추가 공시로 판단을 바꿉니다.'
  updates=[];f=FakeService([answer('A','BF40'),answer('A','SEC01'),answer('B','SEC01')]);result=analyze_opposition(f,case,on_progress=updates.append)
  self.assertTrue(result['opposition']['passed']);self.assertEqual(result['actual_llm_generations'],3)
  self.assertEqual(len(result['mentors']['shadow']['generation_attempts']),2)
  partial=next(u for u in updates if 'buffett' in u['mentors'] and 'shadow' not in u['mentors'])
  self.assertTrue(partial['mentors']['buffett']['validation']['technical_checks_passed'])
  self.assertNotIn('shadow',partial['mentors'])
  self.assertIn('B 매도 입장만',f.messages[1][0]['content'])
  f=FakeService([answer('B','BF40'),answer('B','SEC01'),answer('B','SEC01')]);result=analyze_opposition(f,case)
  self.assertFalse(result['opposition']['passed']);self.assertEqual(result['actual_llm_generations'],3)
 def test_assigned_choice_decoding_preserves_problem_and_free_reasoning(self):
  import torch
  from investment_opinions import OpposingPrefixProcessor
  class Characters:
   def encode(self,text,**kwargs):return [ord(c) for c in text]
   def decode(self,ids,**kwargs):return ''.join(chr(c) for c in ids)
  t=Characters();prompt='의견: 저는 B 매도를 권합니다. 역사 예시';ids=t.encode(prompt+'문제: 미확인 사건\n의견:');p=OpposingPrefixProcessor(t,len(prompt),'A')
  for token in t.encode(p.prefix):
   scores=torch.zeros((1,65536));scores[0,ord('B')]=10;out=p(torch.tensor([ids]),scores)
   self.assertEqual(out.argmax().item(),token);self.assertEqual(torch.isfinite(out).sum().item(),1);ids.append(token)
  scores=torch.zeros((1,65536));self.assertIs(p(torch.tensor([ids]),scores),scores)
  self.assertEqual(t.decode(ids)[len(prompt):],'문제: 미확인 사건\n의견:'+p.prefix)
 def test_natural_answers_need_no_cards_and_reject_card_numbers(self):
  from investment_opinions import parse_opinion_answer,opinion_choice
  answer='문제: 횡령 소문은 아직 확인되지 않았습니다.\n의견: 저라면 일부 팔겠습니다. 조사 결과를 기다리는 동안 가격이 더 흔들릴 수 있기 때문입니다. 의혹이 해소되면 다시 살지 보겠습니다.'
  parsed=parse_opinion_answer(answer,False,[])
  self.assertTrue(parsed['technical_checks_passed']);self.assertEqual(opinion_choice({'sections_unreviewed':parsed['sections']}),'B')
  self.assertIn('CARD_REFERENCE_IN_OUTPUT',parse_opinion_answer(answer+' [BF40]',False,['BF40'])['issues'])
 def test_natural_prompt_contains_current_question_but_no_evidence_cards(self):
  from investment_opinions import build_opinion_messages
  case={'title':'CEO 소문','question':'지금 팔아야 할까요?','company':'가상 회사','facts':['소문은 미확인'],'unknowns':['조사 결과'],'buffett_evidence':['BF40'],'shadow_evidence':['SEC01']}
  messages=build_opinion_messages(case,'buffett');joined=' '.join(m['content'] for m in messages)
  self.assertIn('지금 팔아야 할까요?',joined);self.assertNotIn('BF40',joined);self.assertNotIn('SEC01',joined)
  self.assertNotIn('evidence',messages[-1]['content']);self.assertNotIn('경영진의 위험을 없앨',joined)
 def test_natural_choice_wording_for_both_roles_and_unavailable_trades(self):
  from investment_opinions import choice_prefix,opinion_choice
  for choice in ['A','B']:
   for available in [True,False]:
    prefix=choice_prefix(choice,available,natural=True)
    self.assertNotIn(choice,prefix);self.assertEqual(opinion_choice({'sections_unreviewed':{'의견':prefix}}),choice)
 def test_structure_labels_preserve_generated_problem(self):
  import torch
  from investment_opinions import OpinionStructureProcessor
  class Characters:
   def encode(self,text,**kwargs):return [ord(c) for c in text]
   def decode(self,ids,**kwargs):return ''.join(chr(c) for c in ids)
  tok=Characters();ids=[];p=OpinionStructureProcessor(tok,0)
  for token in tok.encode('문제: '):
   out=p(torch.tensor([ids],dtype=torch.long),torch.zeros((1,65536)));self.assertEqual(out.argmax().item(),token);ids.append(token)
  numeric_ids=ids+tok.encode('64.');scores=torch.zeros((1,65536))
  self.assertIs(p(torch.tensor([numeric_ids]),scores),scores)
  ids.extend(tok.encode('현재 사건의 결론은 미정입니다.'))
  for token in tok.encode('\n의견:'):
   out=p(torch.tensor([ids]),torch.zeros((1,65536)));self.assertEqual(out.argmax().item(),token);ids.append(token)
  scores=torch.zeros((1,65536));self.assertIs(p(torch.tensor([ids]),scores),scores)
  self.assertEqual(tok.decode(ids),'문제: 현재 사건의 결론은 미정입니다.\n의견:')
 def test_model_selects_a_or_b_with_own_logits_then_reasoning_is_free(self):
  import torch
  from investment_opinions import MentorChoiceProcessor
  class Characters:
   def encode(self,text,**kwargs):return [ord(c) for c in text]
   def decode(self,ids,**kwargs):return ''.join(chr(c) for c in ids)
  tok=Characters()
  for choice,action in [('A','매수'),('B','매도')]:
   ids=tok.encode('문제: 가격은 64.00입니다.\n의견:');p=MentorChoiceProcessor(tok,0)
   expected=' 저는 '+choice+' '+action+'를 권합니다.'
   for token in tok.encode(expected):
    scores=torch.zeros((1,65536));scores[0,ord(choice)]=100
    out=p(torch.tensor([ids]),scores);self.assertEqual(out.argmax().item(),token);ids.append(token)
   scores=torch.zeros((1,65536));self.assertIs(p(torch.tensor([ids]),scores),scores)
  from investment_opinions import choice_prefix
  for choice in ['A','B']:
   ids=tok.encode('문제: 실제 사건입니다.\n의견:');p=MentorChoiceProcessor(tok,0,natural=True)
   target=choice_prefix(choice,natural=True)
   for token in tok.encode(target):
    scores=torch.zeros((1,65536));scores[0,token]=100
    out=p(torch.tensor([ids]),scores);self.assertEqual(out.argmax().item(),token);ids.append(token)
   scores=torch.zeros((1,65536));self.assertIs(p(torch.tensor([ids]),scores),scores)
 def test_old_saves_and_citation_only_gate(self):
  from investment_opinions import opinion_ready,opinion_sections
  old={'sections_unreviewed':{'문제':'소문 미확인','시선':'위험을 확인한다.','해결방안':'공시를 확인한다.'}}
  self.assertTrue(opinion_ready(old));self.assertEqual(opinion_sections(old)['의견'],'위험을 확인한다.\n공시를 확인한다.')
  self.assertFalse(opinion_ready({'sections_unreviewed':{'문제':'소문','의견':'[BF40]'}}))
 def test_actual_prompt_asks_for_opinion_and_ab(self):
  from investment_opinions import build_opinion_messages
  case={'company':'가상 기업','title':'CEO 소문','facts':['진위 미확인'],'unknowns':['조사 결과'],'buffett_evidence':['BF40'],'shadow_evidence':['SEC01'],'trade_choices':{'A':{'available':True},'B':{'available':True}}}
  messages=build_opinion_messages(case,'shadow','공시를 보고 판단','저는 A 매수를 권합니다. 버핏의 실제 주장',required_choice='B')
  self.assertIn('A 매수 또는 B 매도',messages[0]['content']);self.assertIn('시선·해결방안으로 나누지 않는다',messages[0]['content'])
  self.assertIn('버핏의 실제 주장',messages[-1]['content'])

class ApiTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.path=ROOT/'investment_test_data'/uuid.uuid4().hex;cls.path.mkdir(parents=True);cls.game=Game(cls.path)
  class Fake:
   loaded={'buffett':'test-double','shadow':'test-double'}
   calls=0
   def analyze(self,case,reason,response_format='three_section',on_progress=None):
    self.calls+=1
    assert response_format=='problem_opinion'
    return opposed_fixture()
  cls.fake=Fake();app=FastAPI()
  def auth(request,post=False):
   if request.headers.get('X-Test')!='yes':raise HTTPException(401)
   if post and request.headers.get('Origin')!='http://localhost:8767':raise HTTPException(403)
  install(app,{'v5':cls.fake},auth,threading.Lock(),cls.game);cls.client=TestClient(app);cls.headers={'X-Test':'yes','Origin':'http://localhost:8767'}
 def test_auth_catalog_lifecycle_and_model_gate(self):
  c=self.client;h=self.headers
  self.assertEqual(c.post('/api/duel/new',json={}).status_code,401)
  self.assertEqual(c.post('/api/duel/new',json={},headers=h|{'Origin':'https://invalid.example'}).status_code,403)
  bank=c.get('/api/duel/catalog').json();self.assertEqual(len(bank),64);self.assertEqual(set(bank[0]),{'id','title','category'})
  s=c.post('/api/duel/new',json={},headers=h).json();sid=s['id'];s=c.post('/api/duel/begin',json={'session_id':sid},headers=h).json()
  self.assertEqual(s['mentor_job']['status'],'not_requested')
  s=c.post('/api/duel/mentors',json={'session_id':sid,'event_id':s['event']['id'],'request_id':uuid.uuid4().hex},headers=h).json()
  deadline=time.monotonic()+5
  while s['mentor_job']['status']=='running' and time.monotonic()<deadline:s=c.get('/api/duel/session/'+sid,headers=h).json();time.sleep(.01)
  self.assertEqual(s['mentor_job']['status'],'ready');eid=s['event']['id'];rid=s['mentor_job']['request_id'];calls=self.fake.calls
  req={'session_id':sid,'event_id':eid,'reason':'','request_id':rid}
  self.assertEqual(c.post('/api/duel/mentors',json=req,headers=h).status_code,200);self.assertEqual(self.fake.calls,calls)
  self.assertEqual(c.post('/api/duel/mentors',json=req|{'reason':'different'},headers=h).status_code,409)
  choice={'session_id':sid,'event_id':eid,'choice':'A','reason':'','request_id':uuid.uuid4().hex}
  self.assertEqual(c.post('/api/duel/choose',json=choice,headers=h).status_code,400)
  self.assertEqual(c.post('/api/duel/choose',json=choice|{'quantity':10000},headers=h).status_code,422)
  self.assertEqual(c.post('/api/duel/choose',json=choice|{'choice':'C'},headers=h).status_code,422)
  for role in ['buffett','shadow']:self.assertEqual(c.post('/api/duel/ack',json={'session_id':sid,'event_id':eid,'role':role},headers=h).status_code,200)
  s=c.post('/api/duel/choose',json=choice,headers=h).json();self.assertEqual(s['day'],2);self.assertNotEqual(s['account']['equity'],'15000.00');self.assertEqual(s['profile']['buy_count'],1)
  again=c.post('/api/duel/choose',json=choice,headers=h).json();self.assertEqual(s,again)
  self.assertEqual(c.post('/api/duel/advance',json={'session_id':sid,'revision':0},headers=h).status_code,409)
  self.assertTrue(all(not any(k.startswith('_') for k in r) for r in s['decisions']))
 def test_demo_api_has_three_events_and_completion_profile(self):
  c=self.client;h=self.headers;s=c.post('/api/duel/new',json={'season_mode':'demo'},headers=h).json();sid=s['id']
  self.assertEqual(s['event_count'],3);self.assertEqual(s['season_mode'],'demo')
  s=c.post('/api/duel/begin',json={'session_id':sid,'season_mode':'demo'},headers=h).json()
  for index,choice in enumerate(['A','B','A']):
   self.assertEqual(s['mentor_job']['status'],'not_requested')
   s=c.post('/api/duel/mentors',json={'session_id':sid,'event_id':s['event']['id'],'request_id':uuid.uuid4().hex},headers=h).json()
   deadline=time.monotonic()+3
   while s['mentor_job']['status']=='running' and time.monotonic()<deadline:s=c.get('/api/duel/session/'+sid,headers=h).json();time.sleep(.01)
   self.assertEqual(s['mentor_job']['status'],'ready');self.assertEqual(s['event']['id'],['SH17','SH01','SH41'][index])
   for role in ['buffett','shadow']:s=c.post('/api/duel/ack',json={'session_id':sid,'event_id':s['event']['id'],'role':role},headers=h).json()
   s=c.post('/api/duel/choose',json={'session_id':sid,'event_id':s['event']['id'],'choice':choice,'request_id':uuid.uuid4().hex},headers=h).json()
   if index<2:s=c.post('/api/duel/advance',json={'session_id':sid,'revision':s['revision']},headers=h).json()
  self.assertEqual(s['phase'],'complete');self.assertEqual(s['profile']['label'],'공격적 선택 우세');self.assertEqual(s['profile']['buy_count'],2)

class ProgressApiTests(unittest.TestCase):
 def isolated_api(self,service):
  directory=self.enterContext(TemporaryDirectory())
  game=Game(directory);lock=threading.Lock();state={'v5':service}
  app=FastAPI();install(app,state,lambda *args:None,lock,game)
  return self.enterContext(TestClient(app)),game,lock,state
 def begin_session(self,client):
  sid=client.post('/api/duel/new',json={}).json()['id']
  return client.post('/api/duel/begin',json={'session_id':sid}).json()
 def mentor_request(self,s,rid=None,question=''):
  return {'session_id':s['id'],'event_id':s['event']['id'],'request_id':rid or uuid.uuid4().hex,'question':question}
 def finish_worker(self,lock):
  self.assertTrue(lock.acquire(timeout=5),'worker did not release GPU lock')
  lock.release()
 def test_busy_other_session_preserves_ready_opinion_and_ack(self):
  started=threading.Event();release=threading.Event()
  class Service:
   def __init__(self):self.calls=0
   def analyze(self,*args,**kw):
    self.calls+=1
    if self.calls==2:started.set();release.wait(5)
    return opposed_fixture()
  service=Service();client,game,lock,state=self.isolated_api(service)
  a=self.begin_session(client);b=self.begin_session(client)
  client.post('/api/duel/mentors',json=self.mentor_request(a)).raise_for_status();self.finish_worker(lock)
  for role in ('buffett','shadow'):
   client.post('/api/duel/ack',json={'session_id':a['id'],'event_id':a['event']['id'],'role':role}).raise_for_status()
  before=game.path(a['id']).read_bytes()
  try:
   client.post('/api/duel/mentors',json=self.mentor_request(b)).raise_for_status();self.assertTrue(started.wait(3))
   response=client.post('/api/duel/mentors',json=self.mentor_request(a,question='다른 질문'))
   self.assertEqual(response.status_code,409);self.assertEqual(game.path(a['id']).read_bytes(),before)
   self.assertEqual(service.calls,2)
  finally:release.set();self.finish_worker(lock)
  self.assertEqual(game.load(b['id'])['mentor_job']['status'],'ready')
 def test_same_request_replays_but_conflicting_running_request_fails(self):
  started=threading.Event();release=threading.Event()
  class Service:
   calls=0
   def analyze(self,*args,**kw):
    self.calls+=1;started.set();release.wait(5);return opposed_fixture()
  service=Service();client,game,lock,state=self.isolated_api(service);s=self.begin_session(client);req=self.mentor_request(s)
  try:
   client.post('/api/duel/mentors',json=req).raise_for_status();self.assertTrue(started.wait(3))
   before=game.path(s['id']).read_bytes()
   self.assertEqual(client.post('/api/duel/mentors',json=req).status_code,200)
   self.assertEqual(client.post('/api/duel/mentors',json=req|{'question':'다른 질문'}).status_code,409)
   self.assertEqual(client.post('/api/duel/mentors',json=self.mentor_request(s)).status_code,409)
   self.assertEqual(game.path(s['id']).read_bytes(),before);self.assertEqual(service.calls,1)
  finally:release.set();self.finish_worker(lock)
 def test_thread_start_failure_releases_lock_and_allows_retry(self):
  class Service:
   def analyze(self,*args,**kw):return opposed_fixture()
  client,game,lock,state=self.isolated_api(Service());s=self.begin_session(client)
  with patch('investment_api.Thread') as thread:
   thread.return_value.start.side_effect=RuntimeError('fixture start failure')
   response=client.post('/api/duel/mentors',json=self.mentor_request(s))
  self.assertEqual(response.status_code,200);job=response.json()['mentor_job']
  self.assertEqual(job['status'],'error');self.assertIsNone(job['active_role']);self.finish_worker(lock)
  client.post('/api/duel/mentors',json=self.mentor_request(s)).raise_for_status();self.finish_worker(lock)
  self.assertEqual(game.load(s['id'])['mentor_job']['status'],'ready')
 def test_stale_worker_cannot_replace_nonrunning_job_even_with_same_token(self):
  for fail in (False,True):
   with self.subTest(fail=fail):
    started=threading.Event();release=threading.Event()
    class Service:
     def analyze(self,case,reason,response_format,on_progress):
      started.set();release.wait(5);on_progress(opposed_fixture())
      if fail:raise RuntimeError('late failure')
      return opposed_fixture()
    client,game,lock,state=self.isolated_api(Service());s=self.begin_session(client)
    try:
     client.post('/api/duel/mentors',json=self.mentor_request(s)).raise_for_status();self.assertTrue(started.wait(3))
     def supersede(saved):
      saved['mentor_job'].update(status='error',error='newer state',active_role=None);saved['revision']+=1
     expected=game.mutate(s['id'],supersede)
    finally:release.set();self.finish_worker(lock)
    self.assertEqual(game.load(s['id']),expected)
 def test_generation_failure_clears_active_role_and_releases_lock(self):
  class Service:
   def __init__(self):self.calls=0
   def analyze(self,*args,**kw):
    self.calls+=1
    if self.calls==1:raise RuntimeError('fixture inference failure')
    return opposed_fixture()
  client,game,lock,state=self.isolated_api(Service());s=self.begin_session(client)
  client.post('/api/duel/mentors',json=self.mentor_request(s)).raise_for_status();self.finish_worker(lock)
  job=game.load(s['id'])['mentor_job'];self.assertEqual(job['status'],'error');self.assertIsNone(job['active_role']);self.assertGreaterEqual(job['elapsed_seconds'],0)
  self.assertEqual(game.load(s['id'])['seen'],[])
  client.post('/api/duel/mentors',json=self.mentor_request(s)).raise_for_status();self.finish_worker(lock)
  self.assertEqual(game.load(s['id'])['mentor_job']['status'],'ready')
 def test_queued_worker_uses_admitted_service_snapshot(self):
  class Service:
   calls=0
   def analyze(self,*args,**kw):
    self.calls+=1;return opposed_fixture()
  original=Service();replacement=Service();client,game,lock,state=self.isolated_api(original);s=self.begin_session(client)
  def swap_service(**kw):
   state['v5']=replacement
   return threading.Thread(**kw)
  with patch('investment_api.Thread',side_effect=swap_service):
   client.post('/api/duel/mentors',json=self.mentor_request(s)).raise_for_status()
  self.finish_worker(lock)
  self.assertEqual(original.calls,1);self.assertEqual(replacement.calls,0)
  self.assertEqual(game.load(s['id'])['mentor_job']['status'],'ready')
 def test_partial_opinion_visible_but_trading_and_ack_blocked(self):
  started=threading.Event();release=threading.Event();game=Game(ROOT/'investment_test_data'/uuid.uuid4().hex)
  class ProgressiveFake:
   def analyze(self,case,reason,response_format,on_progress):
    complete=opposed_fixture();partial=copy.deepcopy(complete);partial['mentors'].pop('shadow');partial['active_role']='shadow'
    on_progress(partial);started.set();release.wait(5);return complete
  app=FastAPI();install(app,{'v5':ProgressiveFake()},lambda *args:None,threading.Lock(),game);client=TestClient(app)
  sid=client.post('/api/duel/new',json={}).json()['id']
  try:
   s=client.post('/api/duel/begin',json={'session_id':sid}).json();self.assertFalse(started.is_set())
   self.assertEqual(client.post('/api/duel/mentors',json={'session_id':sid,'event_id':s['event']['id'],'request_id':uuid.uuid4().hex}).status_code,200);self.assertTrue(started.wait(2))
   s=client.get('/api/duel/session/'+sid).json();self.assertEqual(s['mentor_job']['status'],'running')
   self.assertIn('buffett',s['mentor_job']['result']['mentors']);self.assertNotIn('shadow',s['mentor_job']['result']['mentors'])
   self.assertEqual(client.post('/api/duel/ack',json={'session_id':sid,'event_id':s['event']['id'],'role':'buffett'}).status_code,400)
   self.assertEqual(client.post('/api/duel/choose',json={'session_id':sid,'event_id':s['event']['id'],'choice':'A','request_id':uuid.uuid4().hex}).status_code,400)
  finally:release.set()

if __name__=='__main__':
 suite=unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]);result=unittest.TextTestRunner(verbosity=2).run(suite)
 (ROOT/'investment_checks.json').write_text(json.dumps({'test_count':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'passed':result.wasSuccessful(),'api_tests_use_test_double':True,'real_model_inference_verified_separately':True},indent=2),encoding='utf-8')
 sys.exit(0 if result.wasSuccessful() else 1)
