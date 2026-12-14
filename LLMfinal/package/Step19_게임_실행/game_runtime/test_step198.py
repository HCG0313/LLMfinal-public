import unittest,tempfile,zipfile,json,hashlib
from pathlib import Path
from independent_mentors import display_sections,messages_for,HEADINGS,analyze_independent
from test_independent_mentors import Fake,C
from latest_checkpoint import load_latest_checkpoint
from SCHOOL_GAME import PINS
class Tests(unittest.TestCase):
 def test_style_preserves_identical_facts(self):
  a,b=(messages_for(C,role) for role in ('buffett','shadow'))
  self.assertEqual(a[1],b[1]);self.assertIn('기업·재무 분석',a[0]['content']);self.assertIn('위험 요인',b[0]['content'])
 def test_sections_both_roles(self):
  for role,hs in HEADINGS.items():
   raw='\n'.join(f'**{h}:** 실제 생성 문장 {i}입니다.' for i,h in enumerate(hs))
   self.assertEqual(display_sections(raw,role),[dict(heading=h,text=f'실제 생성 문장 {i}입니다.') for i,h in enumerate(hs)])
 def test_no_invented_sections(self):
  for raw in ['일반적인 자유 서술 답변입니다.', '기업·재무 분석: 수치가 없습니다.\n투자 의견: 보류합니다.', '\n'.join(h+': ' for h in HEADINGS['buffett']), '투자 의견: 보류\n기업·재무 분석: 분석']:
   self.assertEqual(display_sections(raw,'buffett'),[])
 def test_raw_fallback(self):
  m=analyze_independent(Fake(),C)['mentors']['buffett'];self.assertEqual(m['raw_answer'],m['sections_unreviewed']['의견']);self.assertEqual(m['display_sections'],[])
 def test_loader(self):
  h=lambda x:hashlib.sha256(x).hexdigest();p0=PINS['step19_7'];payload={k:k.encode() for k in p0['payload_pins']};p=dict(p0,payload_pins={k:h(v) for k,v in payload.items()});pins=dict(PINS,step19_7=p)
  cfg=json.dumps(dict(r=8,lora_alpha=16,target_modules=['q_proj','v_proj'])).encode();w=b'test fixture not actual weights';readme=b'fixture readme';p['adapter_files']={'adapter_config.json':h(cfg),'adapter_model.safetensors':h(w),'README.md':h(readme)}
  r=dict(status='TRAINING_COMPLETE',training_started=True,training_completed=True,source_files_unchanged=True,training_stage='19-7',training_revision='V04_LIGHT_TOP12_ONE_EPOCH',global_step=12,cumulative_personal_steps=24,changed_trainable_tensors=48,frozen_adapter_tensors_unchanged=96,trainable_parameters=983040,adapter_parameters_total=2949120,trainable_layers=list(range(24,36)),source_pins=pins['source_pins'],parent_zip_sha256=p['parent_zip_sha256'],parent_result_sha256=p['parent_result_sha256'],dataset_original_parent_sha256=p['dataset_original_parent_sha256'],package_sha256=p['package_sha256'],dataset_archive_sha256=p['dataset_archive_sha256'],memory_preflight={'passed':True,'frozen_prefix_no_grad':True},selective_loss_parity={'passed':True},tokens=dict(rows=48,total=54966,assistant=6423,max=3991,max_input=3784,max_assistant=217),release_approved=False,data_sha256=p['payload_pins']['TRAIN.json'],adapter_files=p['adapter_files'].copy())
  with tempfile.TemporaryDirectory() as td:
   z=Path(td)/p['archive'];dest=Path(td)/'adapter'
   def write():
    raw=json.dumps(r).encode()
    with zipfile.ZipFile(z,'w') as f:
     for k,v in payload.items():f.writestr(k,v)
     f.writestr('RESULT.json',raw);f.writestr('ADAPTER/adapter_config.json',cfg);f.writestr('ADAPTER/adapter_model.safetensors',w);f.writestr('ADAPTER/README.md',readme)
    p.update(archive_sha256=h(z.read_bytes()),result_sha256=h(raw))
   write();self.assertEqual(load_latest_checkpoint(z,dest,pins),dest)
   for field,bad in [('archive_sha256','0'*64),('result_sha256','0'*64),('archive_sha256',None)]:
    orig=p[field];p[field]=bad
    with self.assertRaises(RuntimeError):load_latest_checkpoint(z,dest,pins)
    p[field]=orig
   for field,bad in [('training_completed',False),('parent_zip_sha256','0'*64),('training_revision','V05_LIGHT_TARGETED_CORRECTION'),('frozen_adapter_tensors_unchanged',95),('cumulative_personal_steps',36),('release_approved',True)]:
    orig=r[field];r[field]=bad;write()
    with self.assertRaises(RuntimeError):load_latest_checkpoint(z,dest,pins)
    r[field]=orig
   write();(dest/'adapter_model.safetensors').write_bytes(b'corrupt')
   with self.assertRaises(RuntimeError):load_latest_checkpoint(z,dest,pins)
if __name__=='__main__':unittest.main()
