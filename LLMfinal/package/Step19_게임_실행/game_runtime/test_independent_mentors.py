import sys,types,unittest,threading,tempfile,json,hashlib,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'shareholder_v5'))
from independent_mentors import messages_for,analyze_independent,validate,independent_status
from investment_opinions import opposition_status
from investment_game import Game,GameError
from SCHOOL_GAME import SchoolGame,load_continued_adapter,PINS
from unittest.mock import patch
C={'id':'S','title':'시험 사건','company':'가상 회사','facts':['영업현금흐름 20, 설비투자 24'],'unknowns':['경쟁우위 변화'],'development_reference_notes':[]}
class Dummy:
 def set_adapter(self,x):pass
 def parameters(self):return []
class Fake:
 model_id='fixture';model=Dummy();loaded={'buffett':'latest','shadow':'base'};role_metadata={'buffett':{},'shadow':{}}
 ns={'MENTOR_LOCK_FINAL':threading.RLock(),'MODEL_REVISION7':'fixture','SELECTED_ADAPTER_FINAL':'latest','state_equal':lambda a,b:a==b,'ALL_ADAPTER_STATES_FINAL':{'latest':{}},'get_adapter_state7':lambda a:{}}
 def __init__(self,fail=False,repeat=False):self.calls=[];self.fail=fail;self.repeat=repeat
 def generate(self,m,a,**kw):
  self.calls.append((m,a,kw));assert kw['independent'] and kw['max_new_tokens'] in ((128,150) if kw.get('brief_answer') else (256,320))
  if self.fail and a=='latest':raise ValueError('fixture failure')
  t='저라면 보유하겠습니다. 추가 자료를 확인하겠습니다.'
  if self.repeat:t='가격과 기업가치를 반드시 구분하여 판단해야 합니다. '*3
  return dict(answer=t,actual_local_llm_generation=True,stopped_by_eos=True,generation_limit_reached=False,debate_choice_assigned_by_game=None,opposing_prefix_constrained=False,independent_generation=True,adapters_disabled_during_generation=a=='base')
class Tests(unittest.TestCase):
 def test_same_conclusion(self):
  f=Fake();r=analyze_independent(f,C)
  self.assertTrue(opposition_status(r)['passed']);self.assertEqual(len(f.calls),2);self.assertEqual(f.calls[0][0][1],f.calls[1][0][1]);self.assertFalse(r['shadow_uses_generated_buffett_view']);self.assertEqual(r['mentors']['buffett']['raw_answer'],r['mentors']['shadow']['raw_answer'])
 def test_first_failure_does_not_block_shadow(self):
  f=Fake(fail=True);r=analyze_independent(f,C);self.assertEqual(len(f.calls),2);self.assertIsNotNone(r['mentors']['shadow']);self.assertFalse(opposition_status(r)['passed'])
 def test_repeat_retries_and_preserves_raw(self):
  f=Fake(repeat=True);r=analyze_independent(f,C);self.assertEqual(len(f.calls),4);self.assertFalse(opposition_status(r)['passed']);self.assertIn('REPEATED_SENTENCE',r['mentors']['buffett']['validation']['issues']);self.assertEqual(len(r['mentors']['shadow']['generation_attempts']),2)
 def test_incomplete_and_fake_generation_fail(self):
  self.assertFalse(validate({'answer':'실제 출력이 아닌 테스트용 긴 의견입니다.','stopped_by_eos':False})['technical_checks_passed'])
 def test_forced_choice_rejected(self):
  r=analyze_independent(Fake(),C);r['mentors']['shadow']['assigned_choice']='B';self.assertFalse(independent_status(r)['passed'])
 def test_game_accepts_same_conclusion(self):
  with tempfile.TemporaryDirectory() as d:
   game=Game(d);s=game.create('demo');game.begin(s,'demo');e=game.event(s);s['mentor_job']={'status':'ready','result':analyze_independent(Fake(),C)}
   for role in ('buffett','shadow'):game.ack(s,e['id'],role)
   game.choose(s,e['id'],'A','','fixture-request-123');self.assertEqual(s['phase'],'outcome')
 def test_role_metadata_mismatch_rejected(self):
  class WrongRole(Fake):
   def generate(self,m,a,**kw):
    result=super().generate(m,a,**kw)
    if a=='base':result['adapters_disabled_during_generation']=False
    return result
  f=WrongRole();r=analyze_independent(f,C)
  self.assertEqual(len(f.calls),3);self.assertFalse(r['opposition']['passed'])
  self.assertIn('ROLE_ADAPTER_CONTRACT',r['mentors']['shadow']['validation']['issues'])
  r=analyze_independent(Fake(),C);r['mentors']['shadow']['generation']['independent_generation']=False
  self.assertFalse(independent_status(r)['passed'])
 def test_malformed_output_preserves_other_role(self):
  class BadOutput(Fake):
   def generate(self,m,a,**kw):
    result=super().generate(m,a,**kw)
    return None if a=='latest' else result
  f=BadOutput();r=analyze_independent(f,C)
  self.assertIsNone(r['mentors']['buffett']);self.assertIsNotNone(r['mentors']['shadow'])
  self.assertFalse(r['opposition']['passed']);self.assertIn('buffett',r['runtime_errors'])
 def test_changed_adapter_fails_inference_completion(self):
  f=Fake();f.ns=dict(f.ns,get_adapter_state7=lambda name:{'changed':1})
  with self.assertRaisesRegex(RuntimeError,'Adapter weights changed'):
   analyze_independent(f,C)
  self.assertEqual(len(f.calls),2)
 def test_runtime_error_cannot_be_marked_ready(self):
  r=analyze_independent(Fake(),C);r['runtime_errors']['shadow']='fixture failure'
  self.assertFalse(independent_status(r)['passed'])
 def test_checkpoint_hash_and_lineage(self):
  h=lambda b:hashlib.sha256(b).hexdigest()
  cfg=json.dumps({'r':8,'lora_alpha':16,'target_modules':['q_proj','v_proj']}).encode();w=b'fixture only';parent='a'*64
  result=json.dumps(dict(status='TRAINING_COMPLETE',training_completed=True,source_files_unchanged=True,global_step=54,changed_trainable_tensors=144,source_pins=PINS['source_pins'],parent_zip_sha256=parent,adapter_files={'adapter_config.json':h(cfg),'adapter_model.safetensors':h(w)})).encode()
  with tempfile.TemporaryDirectory() as d:
   d=Path(d);z=d/'fixture.zip'
   with zipfile.ZipFile(z,'w') as f:f.writestr('RESULT.json',result);f.writestr('ADAPTER/adapter_config.json',cfg);f.writestr('ADAPTER/adapter_model.safetensors',w)
   with patch.dict(PINS,step18_6={'archive_sha256':h(z.read_bytes()),'result_sha256':h(result),'global_step':54,'parent_zip_sha256':parent}):
    self.assertEqual(load_continued_adapter(z,d/'extracted'),d/'extracted');(d/'extracted/adapter_model.safetensors').write_bytes(b'wrong')
    with self.assertRaises(RuntimeError):load_continued_adapter(z,d/'extracted')
if __name__=='__main__':unittest.main()
