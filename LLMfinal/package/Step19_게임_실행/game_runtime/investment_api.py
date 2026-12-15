"""Authenticated game routes and serialized real dual-mentor generation."""
import time,uuid
from threading import Thread
from typing import Literal
from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel,ConfigDict,Field
from investment_game import Game,GameError
from investment_opinions import opposition_status

class Input(BaseModel):
 model_config=ConfigDict(extra='forbid')
class New(Input):
 session_id:str|None=None
 season_mode:Literal['short','full','demo']='short'
class Session(Input):
 session_id:str=Field(pattern=r'^[a-f0-9]{32}$')
class Begin(Session):
 season_mode:Literal['short','full','demo']='short'
 first_case_id:str=Field(default='SH01',max_length=20)
class Mentor(Session):
 event_id:str=Field(max_length=60)
 question:str=Field(default='',max_length=400)
 reason:str=Field(default='',max_length=400)
 request_id:str=Field(pattern=r'^[A-Za-z0-9_-]{8,80}$')
class Ack(Session):
 event_id:str=Field(max_length=60)
 role:Literal['buffett','shadow']
class Choice(Session):
 event_id:str=Field(max_length=60)
 choice:Literal['A','B']
 question:str=Field(default='',max_length=400)
 reason:str=Field(default='',max_length=400)
 request_id:str=Field(pattern=r'^[A-Za-z0-9_-]{8,80}$')
class Advance(Session):
 revision:int=Field(ge=0)

class JobConflict(GameError):
 pass

def install(app,state,auth,gpu_lock,game=None):
 game=game or Game()
 game.recover_interrupted_jobs()
 def queue(sid,reason='',rid=None,event_id=None):
  rid=rid or 'auto-'+uuid.uuid4().hex
  with game.lock:
   s=game.load(sid)
   if s['phase']!='debate':raise GameError('현재 사건에서 멘토 의견을 요청해 주세요.')
   eid=game.event(s)['id']
   if event_id and event_id!=eid:raise GameError('현재 사건과 다른 요청입니다.')
   previous=s['mentor_requests'].get(rid)
   if previous:
    if previous!={'event_id':eid,'reason':reason}:raise GameError('같은 요청 번호에 다른 입력을 보낼 수 없습니다.')
    return s
   if s['mentor_job']['status']=='running':raise JobConflict('현재 사건의 의견을 생성 중입니다. 완료 후 다시 요청해 주세요.')
   def unavailable(message):
    # Preserve a completed opinion and its acknowledgements on rejected regeneration.
    if s['mentor_job']['status']=='ready':raise JobConflict(message)
    job={'status':'not_requested','error':message}
    if s['mentor_job']!=job or s['seen']:
     s['mentor_job']=job;s['seen']=[];s['revision']+=1;game.save(s)
    return s
   service=state.get('v5')
   if not service:return unavailable('로컬 LLM을 준비 중입니다. 연결 후 다시 생성해 주세요.')
   if not gpu_lock.acquire(blocking=False):return unavailable('다른 의견을 생성 중입니다. 잠시 뒤 다시 생성해 주세요.')
   try:
    case=game.llm_case(s);token=uuid.uuid4().hex;decision_day=s['day'];event_index=s['event_index'];started=time.monotonic()
    s['mentor_requests'][rid]={'event_id':eid,'reason':reason};s['seen']=[];s['mentor_job']={'status':'running','token':token,'request_id':rid,'event_id':eid,'decision_day':decision_day,'reason':reason,'started_at':time.time(),'active_role':'buffett'};s['revision']+=1;game.save(s)
   except BaseException:gpu_lock.release();raise
  def current(saved):
   job=saved['mentor_job']
   return (job.get('token')==token and job.get('status')=='running'
           and job.get('request_id')==rid and job.get('event_id')==eid
           and job.get('decision_day')==decision_day and saved['day']==decision_day
           and saved['event_index']==event_index and saved['phase']=='debate'
           and game.event(saved)['id']==eid)
  def failed(saved,message):
   if current(saved):
    saved['mentor_job'].update(status='error',error=message,active_role=None,elapsed_seconds=round(time.monotonic()-started,2))
    saved['seen']=[];saved['revision']+=1
  def run():
   try:
    def progress(update):
     def apply_progress(saved):
      if current(saved):
       saved['mentor_job'].update(result=update,active_role=update.get('active_role'));saved['revision']+=1
     game.mutate(sid,apply_progress)
    result=service.analyze(case,reason,response_format='problem_opinion',on_progress=progress)
    result['response_format']='problem_opinion'
    result['opposition']=opposition_status(result)
    complete=result['actual_llm_generations']>=2 and result['opposition']['passed']
    def apply(s):
     if current(s):
      failures=[role+': '+', '.join(m.get('validation',{}).get('issues',[])) for role,m in result.get('mentors',{}).items() if m and not m.get('validation',{}).get('technical_checks_passed')]
      failures+=list(result.get('runtime_errors',{}).values())
      s['mentor_job'].update(status='ready' if complete else 'error',result=result,active_role=None,elapsed_seconds=round(time.monotonic()-started,2),error=None if complete else '의견 생성 검사에 실패했습니다. '+('; '.join(failures) or '두 멘토의 의견 생성이 완료되지 않았습니다.')+' 다시 생성해 주세요.');s['revision']+=1
    game.mutate(sid,apply)
   except Exception as exc:
    game.mutate(sid,lambda saved:failed(saved,str(exc)))
   finally:gpu_lock.release()
  try:
   Thread(target=run,daemon=True,name='investment-mentors').start()
  except Exception:
   try:
    return game.mutate(sid,lambda saved:failed(saved,'멘토 작업을 시작하지 못했습니다. 다시 생성해 주세요.'))
   finally:gpu_lock.release()
  return s
 def answer(action):
  try:return action()
  except GameError as exc:return JSONResponse({'error':str(exc)},status_code=409 if isinstance(exc,JobConflict) or '같은 요청' in str(exc) or '최신' in str(exc) else 400)
 @app.get('/api/model')
 def model():
  return {'status':'ready' if state.get('v5') else ('error' if state.get('error') else 'loading'),'model':state.get('label','Qwen3-4B · 가치 중심 LoRA / 그림자 기본 모델'),'active_role_models':getattr(state.get('v5'),'loaded',{}),'experimental':True,'mode':'integrated_investment','detail':state.get('status','')}
 @app.get('/api/duel/catalog')
 def catalog():return [{k:c[k] for k in ['id','title','category']} for c in game.catalog.values()]
 @app.get('/api/duel/sources')
 def sources():return {'notes':game.bank['notes']}
 @app.get('/api/duel/session/{sid}')
 def session(sid:str,request:Request):
  auth(request);return answer(lambda:game.public(game.load(sid)))
 @app.post('/api/duel/new')
 def new(data:New,request:Request):
  auth(request,True);return game.public(game.create(data.season_mode))
 @app.post('/api/duel/begin')
 def begin(data:Begin,request:Request):
  auth(request,True)
  def run():
   s=game.mutate(data.session_id,lambda s:game.begin(s,data.season_mode,data.first_case_id))
   return game.public(s)
  return answer(run)
 @app.post('/api/duel/mentors')
 def mentors(data:Mentor,request:Request):
  auth(request,True);return answer(lambda:game.public(queue(data.session_id,data.question.strip() or data.reason,data.request_id,data.event_id)))
 @app.post('/api/duel/ack')
 def ack(data:Ack,request:Request):
  auth(request,True);return answer(lambda:game.public(game.mutate(data.session_id,lambda s:game.ack(s,data.event_id,data.role))))
 @app.post('/api/duel/choose')
 def choose(data:Choice,request:Request):
  auth(request,True);return answer(lambda:game.public(game.mutate(data.session_id,lambda s:game.choose(s,data.event_id,data.choice,data.reason,data.request_id))))
 @app.post('/api/duel/advance')
 def advance(data:Advance,request:Request):
  auth(request,True)
  def run():
   s=game.mutate(data.session_id,lambda s:game.advance(s,data.revision))
   return game.public(s)
  return answer(run)
 return game
