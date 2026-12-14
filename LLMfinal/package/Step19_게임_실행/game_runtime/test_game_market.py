"""Actual chart data parity and point-in-time contract tests, no model inference."""
import copy,json,subprocess,tempfile,unittest,sys,types
from pathlib import Path
from decimal import Decimal as D
from game_market import snapshot_market,market_fact
from investment_game import Game
from independent_mentors import messages_for,analyze_independent
from SCHOOL_GAME import SchoolGame
from test_independent_mentors import Fake

class TestMarket(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.g=SchoolGame(cls.tmp.name)
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def test_all_browser_parity(self):
  g=self.g;history=[g.tape[d] for d in sorted(g.tape)];symbols=list(g.feed['assets'])
  # Execute the existing browser's actual prepare() on exactly the same history.
  js="const fs=require('fs'),c=require('./web/duel-chart.js'),p=JSON.parse(fs.readFileSync(0,'utf8'));console.log(JSON.stringify(p.history.flatMap(d=>p.symbols.map(s=>{const r=c.prepare(p.history,d.day,s,'all').at(-1);return {day:d.day,s,r}}))));"
  out=json.loads(subprocess.check_output(['node','-e',js],input=json.dumps({'history':history,'symbols':symbols}).encode(),cwd=Path(__file__).resolve().parent))
  self.assertEqual(len(out),len(history)*len(symbols))
  for x in out:
   a=snapshot_market(g.tape,x['day'],x['s']);b=x['r']
   for k in ('open','high','low','close'):self.assertLessEqual(abs(D(a['ohlc'][k])-D(b[k])),D('.005'))
   for k in (5,20):
    v=a['sma'][str(k)];w=b['ma'+str(k)];self.assertEqual(v is None,w is None)
    if w is not None:self.assertLessEqual(abs(float(v)-w),.005000001)
   self.assertEqual(a['benchmark_volume'],b['volume'])
   if b['previous'] is not None:
    self.assertLessEqual(abs(float(a['return_pct']['1'])-(float(b['close'])/float(b['previous'])-1)*100),.005000001)
   for k in (5,20):
    rows=[r['bars'][x['s']] for r in history if r['day']<=x['day']];actual=a['return_pct'][str(k)]
    self.assertEqual(actual is None,len(rows)<=k)
    if len(rows)>k:self.assertLessEqual(abs(float(actual)-(float(rows[-1]['close'])/float(rows[-k-1]['close'])-1)*100),.005000001)
 def test_future_mutation_no_effect(self):
  g=self.g;day=3;before=snapshot_market(g.tape,day,'LUMI');t=copy.deepcopy(g.tape)
  for d in t:
   if d>day:t[d]['bars']['LUMI']={'invalid_future_data':True}
  self.assertEqual(before,snapshot_market(t,day,'LUMI'))
 def test_early_history_missing_not_fabricated(self):
  r=snapshot_market(self.g.tape,3,'LUMI');self.assertEqual(r['ohlc']['close'],'59.87');self.assertEqual(r['return_pct']['1'],'2.08');self.assertEqual(r['sma']['5'],'61.45');self.assertIsNone(r['sma']['20']);self.assertIsNone(r['return_pct']['20']);self.assertEqual(r['visible_bars'],19)
  self.assertIn('20일 미확인',market_fact(r));self.assertIn('가상 기업 거래량 아님',market_fact(r))
 def test_fund_market_available(self):
  r=snapshot_market(self.g.tape,8,'WIDE');self.assertEqual(r['symbol'],'WIDE');self.assertIsNotNone(r['sma']['20']);self.assertFalse(r['valuation_verified'])
 def test_school_case_and_same_payload(self):
  # PEFT is unnecessary for building an actual game case; local environment lacks it.
  if 'peft' not in sys.modules:
   try:import peft
   except ImportError:
    for name in ['peft','peft.tuners','peft.tuners.lora','peft.tuners.lora.layer']:sys.modules[name]=types.ModuleType(name)
    sys.modules['peft.tuners.lora.layer'].LoraLayer=type('LoraLayer',(),{})
  g=self.g;s=g.create('demo');g.begin(s,'demo');c=g.llm_case(s)
  self.assertEqual(c['market_analysis']['symbol'],g.event(s)['symbol']);self.assertNotIn(c['market_fact'],c['rag_query']);self.assertIn('가상 달러/주',c['facts'][-3]);m=messages_for(c,'buffett');self.assertEqual(m[1],messages_for(c,'shadow')[1]);self.assertIn(c['market_fact'],m[1]['content']);self.assertIn('차트는 보조 정보',m[0]['content'])
  r=analyze_independent(Fake(),c);self.assertEqual(r['market_analysis'],c['market_analysis']);self.assertEqual(r['market_fact_provided'],c['market_fact']);self.assertTrue(r['opposition']['passed'])
 def test_no_market_facts_legacy_compatible(self):
  c={'company':'가상','title':'시험','facts':[],'unknowns':[]};self.assertNotIn('시점별 차트 근거',messages_for(c,'buffett')[1]['content'])
if __name__=='__main__':unittest.main()
