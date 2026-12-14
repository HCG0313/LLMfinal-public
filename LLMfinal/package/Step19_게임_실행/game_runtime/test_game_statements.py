import copy,json,subprocess,tempfile,unittest
from pathlib import Path
from game_statements import FIN,LAYOUT,statement_snapshot,statement_fact
from SCHOOL_GAME import SchoolGame
from independent_mentors import messages_for,analyze_independent
from compact_context import compact_reports
from test_independent_mentors import Fake

class StatementTests(unittest.TestCase):
 def test_browser_parity_every_day(self):
  with tempfile.TemporaryDirectory() as d:
   g=SchoolGame(d);dates=[g.tape[k]['date'] for k in sorted(g.tape)]
   js="const fs=require('fs'),vm=require('vm');let ctx={window:{}};vm.runInNewContext(fs.readFileSync('web/fictional-financials.js','utf8'),ctx);const dates=JSON.parse(fs.readFileSync(0,'utf8'));console.log(JSON.stringify(dates.flatMap(date=>['LUMI','MORW','WIDE'].map(symbol=>({date,symbol,rows:ctx.window.FictionalFinancials.available({market_context:{trading_date:date}},symbol).rows})))));"
   result=json.loads(subprocess.check_output(['node','-e',js],input=json.dumps(dates).encode(),cwd=Path(__file__).parent))
   self.assertEqual(len(result),len(dates)*3)
   for x in result:
    r=statement_snapshot(x['symbol'],x['date']);self.assertEqual(r['periods'],[{k:v[k] for k in ('year','published')} for v in x['rows']]);
    for k,group in r['groups'].items():
     self.assertEqual(len(group['rows']),len(LAYOUT[k][1]) if x['rows'] else 0)
     for row in group['rows']:self.assertEqual(row['values'],[v[row['key']] for v in x['rows']])
 def test_disclosure_boundary_and_mutation(self):
  for symbol in FIN:
   for row in FIN[symbol]:
    from datetime import date,timedelta
    pub=row['published'];prior=str(date.fromisoformat(pub)-timedelta(days=1));before=statement_snapshot(symbol,prior);self.assertNotIn(row['year'],[p['year'] for p in before['periods']]);self.assertIn(row['year'],[p['year'] for p in statement_snapshot(symbol,pub)['periods']]);v=row['revenue'];row['revenue']=999999999
    try:self.assertEqual(before,statement_snapshot(symbol,prior))
    finally:row['revenue']=v
 def test_all_fields(self):
  for symbol in FIN:
   r=statement_snapshot(symbol,'2022-02-18');self.assertEqual(sum(len(g['rows']) for g in r['groups'].values()),46);self.assertEqual(len({row['key'] for g in r['groups'].values() for row in g['rows']}),44);self.assertTrue(all(len(row['values'])==3 for g in r['groups'].values() for row in g['rows']));self.assertIn('백만 가상 달러',statement_fact(r));self.assertIn('유형자산 취득 -',statement_fact(r))
 def test_cashflow_and_balance_identities(self):
  for rows in FIN.values():
   for r in rows:
    self.assertEqual(r['assets'],r['liabilities']+r['equity']);self.assertEqual(r['gross'],r['revenue']-r['cost']);self.assertEqual(r['operating'],r['gross']-r['opex']);self.assertEqual(r['net'],r['pretax']-r['tax']);self.assertEqual(r['fcf'],r['cfo']+r['capex']);self.assertEqual(r['cash_change'],r['cfo']+r['cfi']+r['cff']);self.assertEqual(r['cash'],r['opening_cash']+r['cash_change']);self.assertEqual(r['cfo'],r['net']+r['depreciation']+r['working_capital']+r['other_operating'])
 def test_fund_and_missing(self):
  for symbol,date,status in [('WIDE','2022-04-01','not_applicable'),('LUMI','2019-01-01','not_disclosed'),('unknown','2022-04-01','not_disclosed')]:
   r=statement_snapshot(symbol,date);self.assertEqual(r['status'],status);self.assertFalse(r['periods']);self.assertFalse(any(g['rows'] for g in r['groups'].values()))
 def test_both_prompts_and_saved_result(self):
  with tempfile.TemporaryDirectory() as d:
   g=SchoolGame(d);s=g.create('demo');g.begin(s,'demo');c=g.llm_case(s);m=messages_for(c,'buffett');self.assertEqual(m[1],messages_for(c,'shadow')[1]);payload=json.loads(m[1]['content'].splitlines()[0]);self.assertEqual(payload['공개 재무 범위'],compact_reports(c)['공개 재무 범위']);self.assertEqual(payload['시점별 차트 근거'],c['market_fact']);self.assertNotIn(c['statement_fact'],c['rag_query']);self.assertEqual([p['year'] for p in c['financial_statements']['periods']],[2019,2020]);f=Fake();r=analyze_independent(f,c);self.assertEqual(r['financial_statements'],c['financial_statements']);self.assertEqual(r['statement_fact_provided'],compact_reports(c)['공개 재무 범위']);self.assertEqual(len(f.calls),2)
if __name__=='__main__':unittest.main()
