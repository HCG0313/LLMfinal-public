import http.cookiejar,json,time,urllib.request,uuid
from pathlib import Path
root=Path('v07_short_answer_20261209')
base='http://127.0.0.1:8767'
op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def req(route,payload=None):
 q=urllib.request.Request(base+route, None if payload is None else json.dumps(payload,ensure_ascii=False).encode(),{'Origin':base,'Content-Type':'application/json'})
 with op.open(q,timeout=8) as r:return json.load(r)
for _ in range(150):
 try:
  model=req('/api/model')
 except (OSError,urllib.error.URLError):
  time.sleep(2); continue
 if model['status']=='ready':break
 if model['status']=='error':raise RuntimeError(model)
 time.sleep(2)
else:raise TimeoutError('model startup')
with op.open(base+'/?demo=1',timeout=8):pass
s=req('/api/duel/new',{'season_mode':'demo'})
sid=s['id']
s=req('/api/duel/begin',{'session_id':sid,'season_mode':'demo','first_case_id':'SH17'})
results=[]
for question in ('이 기업에 투자 가치가 있냐?','잉여현금흐름은 얼마고 그 수치는 어떻게 해석해?'):
 t=time.monotonic()
 s=req('/api/duel/mentors',dict(session_id=sid,event_id=s['event']['id'],question=question,request_id=uuid.uuid4().hex))
 while s['mentor_job']['status']=='running' and time.monotonic()-t<420:
  time.sleep(1);s=req('/api/duel/session/'+sid)
 job=s['mentor_job'];r=job.get('result',{})
 row={'question':question,'status':job['status'],'error':job.get('error'),'elapsed_seconds':job.get('elapsed_seconds'),'case_id':r.get('case_id'),'model':model,'actual_llm_generations':r.get('actual_llm_generations'),'rag_question_topic_matched':r.get('rag_question_topic_matched'),'mentors':{k:{key:a.get(key) for key in ('raw_answer','generation','validation','question_grounding')} for k,a in r.get('mentors',{}).items() if a}}
 results.append(row)
 (root/'V07_GROUNDED_QUESTION_RESULTS.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(row,ensure_ascii=False),flush=True)
