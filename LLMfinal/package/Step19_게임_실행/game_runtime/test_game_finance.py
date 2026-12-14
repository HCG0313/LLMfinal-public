import sys,unittest,tempfile
from decimal import Decimal as D
from pathlib import Path
from game_finance import FIN,snapshot,prompt_fact
class FinanceTests(unittest.TestCase):
 def test_all_disclosed_rows(self):
  for symbol,rows in FIN.items():
   for i,r in enumerate(rows):
    with self.subTest(symbol=symbol,year=r['year']):
     report=snapshot(symbol,r['published']);self.assertEqual(report['year'],r['year']);self.assertEqual(len(report['calculations']),6+(i>0))
     out={x['formula_id']:D(x['result']['results'][0]['value']) for x in report['calculations']}
     expected={'K01':D(r['equity'])*1000000,'K03':D(r['gross'])/D(r['revenue']),'K04':D(r['operating'])/D(r['revenue']),'K07':D(r['current_assets'])/D(r['current_liabilities']),'K10':D(r['fcf'])*1000000,'K34':D(r['operating'])/D(r['interest'])}
     if i:expected['K08']=D(r['cost'])*2/D(rows[i-1]['inventory']+r['inventory'])
     for k,v in expected.items():self.assertLess(abs(out[k]-v),D('1e-23'),k)
     self.assertIn('가상',prompt_fact(report));self.assertTrue(all(x['result']['status']=='ok' for x in report['calculations']))
 def test_disclosure_cutoff(self):
  for symbol in FIN:
   self.assertEqual(snapshot(symbol,'2022-02-17')['year'],2020)
   self.assertEqual(snapshot(symbol,'2022-02-18')['year'],2021)
   self.assertEqual(snapshot(symbol,'2019-01-01')['status'],'not_disclosed')
 def test_fund(self):
  r=snapshot('WIDE','2022-04-01');self.assertEqual(r['status'],'not_applicable');self.assertIsNone(prompt_fact(r))
 def test_missing_metrics_not_inferred(self):
  ids={x['formula_id'] for x in snapshot('LUMI','2022-04-01')['calculations']};self.assertFalse(ids&{'K05','K13','K14','K15','K23','K24','K35','K53'})
 def test_source_inconsistency_blocks(self):
  row=FIN['LUMI'][0];original=row['equity'];row['equity']+=1
  try:
   with self.assertRaises(ValueError):snapshot('LUMI',row['published'])
  finally:row['equity']=original
if __name__=='__main__':unittest.main(verbosity=2)
