"""Unconstrained, independent actual generations; format checks are not financial review."""
import copy,json,re,uuid
from difflib import SequenceMatcher
from decimal import Decimal
from finance_grounding import prompt_instruction,prompt_extra,diagnose
from rag_connection import digest
from generation_quality import inspect_output,restore_and_verify_adapters
from compact_context import compact_reports

def question_topic(question):
 q=question.casefold()
 if re.search(r'현금흐름|fcf|잉여현금|설비투자',q):return '잉여현금흐름 FCF 설비투자', 'fcf'
 if re.search(r'이자|차입|부채|상환|지급|유동',q):
  metric='current_ratio' if '유동' in q else 'interest_coverage' if '이자' in q else 'net_debt' if '순차입' in q else 'interest_debt'
  return '차입 상환이 가능한지 이자보상배율과 유동성 점검',metric
 if re.search(r'마진|이익률',q):return '이익률과 수익성 지속 여부', 'gross_margin' if '매출총' in q else 'operating_margin'
 if re.search(r'소문|횡령|경영진',q):return '경영진 신뢰와 사실 확인', None
 if re.search(r'가치|적정|저평가|고평가|안전마진',q):return '장기 수익력과 현재 가격 대비 내재가치', None
 return '',None

def question_evidence(case,role,question):
 ref=case.get('finance_reference') or {}
 metrics=ref.get('metrics',{})
 _,requested=question_topic(question)
 primary=requested or ('fcf' if role=='buffett' else 'interest_coverage')
 calculator=dict(metrics[primary],year=ref['year'],key=primary) if primary in metrics else None
 notes=case.get('development_reference_notes',[])
 preferred='principle' if role=='buffett' else 'historical'
 note=next((n for n in notes if n.get('lane')==preferred),notes[0] if notes else None)
 return {'calculator':calculator,'rag':{k:note.get(k) for k in ('id','title','body','source_year')} if note else None}

def question_brief(case,role,question,retry):
 focus=('질문에 답하고 장기 수익력이나 가격과의 관계를 설명하세요.' if role=='buffett' else '질문에 답하고 어떤 위험이나 추가 확인 항목이 판단을 바꿀지 설명하세요.')
 system='한국어 존댓말 두 문장만 쓰세요. '+focus+' 계산값은 화면에 이미 있으므로 숫자나 연도를 다시 쓰지 마세요. 투자 가치를 묻는 경우, 가격 판단은 유보하고 확인된 사업 신호 또는 주의할 위험을 설명하세요. 확인하지 않은 사실을 쓰지 마세요. 참고 원칙을 판단에 연결한 경우 둘째 문장 안에 [R]을 표시하세요. 서론, 제목, 목록, 반복 없이 답하세요.'
 if retry:system+=' 같은 결론이어도 그대로 되풀이하지 말고 이 역할만의 판단 기준과 한 가지 구체적인 근거를 설명하세요.'
 evidence=question_evidence(case,role,question)
 calc=evidence['calculator']
 _,requested=question_topic(question)
 metric_label={'fcf':'잉여현금흐름','interest_coverage':'이자보상배율'}
 if calc:
  value=Decimal(calc['value'])
  relation=('영업이익이 이자비용을 웃돕니다' if value>1 else '영업이익이 이자비용을 웃돌지 않습니다') if calc['key']=='interest_coverage' else ('설비투자 후 현금이 남습니다' if value>0 else '설비투자 후 남는 현금이 없습니다') if calc['key']=='fcf' else '화면에 표시한 가상 재무 지표입니다'
  metric=f"{metric_label.get(calc['key'],calc['label'])}: {relation}"
  system+=' 제공된 계산 근거가 있으면 그 지표가 무엇을 보여 주는지 설명하고, 그 지표만으로 알 수 없는 것을 짚으세요.'
 else:metric='미산출'
 inputs={'질문':question,'역할':'가치 중심 멘토' if role=='buffett' else '그림자 멘토','확인 사실':[str(x) for x in case.get('mentor_event_facts',case['facts']) if not str(x).startswith('가상 계좌')],'미확인':case['unknowns'],'가치평가':'내재가치 미산출. 현재 가격이 싼지 비싼지 판단할 수 없음.','계산 근거':metric,'[R] 참고 원칙·사례(기업 사실 아님)':evidence['rag']}
 if requested and re.search(r'얼마|몇\s*(?:배|퍼센트|%)|계산해',question):
  # Exact-value questions already have a calculator response on the card.
  label=metric_label.get(requested,calc['label'] if calc else '요청한 지표')
  inputs={'질문':f'{label} 계산 결과가 의미하는 바와 이 지표만으로 알 수 없는 것은 무엇인가요?','계산 근거':metric,'[R] 참고 원칙·사례(기업 사실 아님)':evidence['rag']}
  system=focus+' 한국어 존댓말 두 문장만 쓰세요. 계산값은 별도로 표시합니다. 수치와 연도를 생략하고, 제공된 지표의 의미와 한계를 설명하세요.'
  if retry:system+=' 계산값을 다시 제시하지 마세요. 지표의 의미만 말하세요.'
 return [{'role':'system','content':system},{'role':'user','content':json.dumps(inputs,ensure_ascii=False,separators=(',',':'))}]

def messages_for(case,role,reason='',retry=False):
 if reason.strip():return question_brief(case,role,reason,retry)
 persona=('가치투자 교육 멘토: 장기 현금 창출력, 경쟁우위, 가치 대비 가격.' if role=='buffett' else '위험 분석 교육 멘토: 하방 위험, 유동성, 불확실성, 기회비용.')
 system=persona+' 한국어 존댓말로 실제 의견을 첫 줄에 제시하세요. 매수·보유·매도·판단 유보 중 자유 판단이며 두 멘토의 결론이 같아도 됩니다. 아래 네 제목마다 한 문장, 총 네 문장으로 답하고 끝내세요: '+', '.join(HEADINGS[role])+'. 제공된 사건과 공개 연도·수치·단위만 근거로 쓰세요. 사용자 질문에 먼저 직접 답하세요. 질문에 포함된 가정은 확인된 사실이 아닙니다. 내재가치가 제공되지 않으면 저평가·고평가를 단정하지 마세요. 수치 재계산이나 미제공 연도·전망·기준값을 만들지 마세요. 미확인 가치나 경쟁우위를 확정하지 마세요. 구체적 재검토 조건을 제시하세요. 실제 버핏의 발언으로 표현하지 마세요.'
 if case.get('market_fact'):system+=' 차트는 보조 정보이며 가격 변동은 기업가치나 인과의 증거가 아닙니다.'
 if case.get('finance_reference'):system+=' '+prompt_instruction(case['finance_reference'])
 if case.get('valuation_analysis'):system+=' 전체 FCF와 주당 FCFE를 혼동하지 마세요.'
 if case.get('development_reference_notes'):system+=' 참고 원칙·사례는 현재 기업 사실이 아니며 적용 근거와 차이를 구분하세요.'
 if retry:system+=' 이번에는 투자 의견 한 문장과 핵심 근거 두 문장, 재검토 조건 한 문장만 작성하고 끝내세요. 지시문을 복사하지 마세요.'
 payload={'기업':case['company'],'사건':case['title'],'확인된 상황 및 가상자료':case.get('mentor_event_facts',case['facts']),'미확인 정보':case['unknowns'],'게임 거래 가능 조건':case.get('trade_choices',{}),'사용자 질문':reason,'참고 원칙(기업 사실 아님)':[{'title':x['title'],'body':x['body'],'source_year':x.get('source_year'),'lane':x.get('lane','principle')} for x in case.get('development_reference_notes',[])]}
 payload.update(compact_reports(case))
 return [{'role':'system','content':system},{'role':'user','content':json.dumps(payload,ensure_ascii=False,separators=(',',':'))+'\n위 질문에 직접 답하고 판단을 바꿀 조건을 제시하세요. 질문이 비어 있으면 현재 사건에 대한 의견을 주세요.'}]

# Display-only segmentation. No fabricated sections, no forced conclusions, no summary model.
HEADINGS={'buffett':('투자 의견','기업·재무 분석','가격·가치 판단','판단 변경 조건'),'shadow':('투자 의견','상황 분석','위험 요인','판단 변경 조건')}
def display_sections(raw,role):
 headings=HEADINGS[role]
 pattern=r'(?m)^\s*(?:#{1,4}[ \t]+)?(?:[①②③④]|[1-4][.)])?[ \t]*(?:\*\*)?('+ '|'.join(re.escape(k) for k in headings)+r')(?:\*\*)?[ \t]*(?:[:：](?:\*\*)?[ \t]*|(?=\n|$))'
 matches=list(re.finditer(pattern,raw))
 if tuple(m.group(1) for m in matches)!=headings or raw[:matches[0].start()].strip():return []
 blocks=[{'heading':m.group(1),'text':raw[m.end():matches[i+1].start() if i+1<len(matches) else len(raw)].strip()} for i,m in enumerate(matches)]
 return blocks if all(b['text'] for b in blocks) else []

def validate(g,messages=None):
 if not isinstance(g,dict) or not isinstance(g.get('answer'),str):
  return {'technical_checks_passed':False,'issues':['INVALID_GENERATION_OUTPUT'],'generation_quality':{},'semantic_correctness_verified':False}
 text=g['answer'].strip();issues=[]
 if len(text)<20:issues.append('EMPTY_OR_TOO_SHORT')
 if g.get('actual_local_llm_generation') is not True:issues.append('NO_ACTUAL_GENERATION')
 if g.get('generation_limit_reached') is not False or not (g.get('stopped_by_eos') is True or (g.get('brief_answer') is True and g.get('stopped_at_brief_boundary') is True)):issues.append('INCOMPLETE_GENERATION')
 if g.get('brief_answer') and re.search(r'\d',text):issues.append('BRIEF_UNCHECKED_NUMBER')
 if g.get('brief_answer') and re.search(r'(?:매수|투자)\s*가치가?\s*(?:있습니다|없습니다)|(?:내재가치|적정가)(?:를|보다)\s*(?:초과|상회|하회)|(?:저평가|고평가)(?:입니다|되었|됐|되어)',text):issues.append('UNSUPPORTED_VALUATION')
 if g.get('debate_choice_assigned_by_game') or g.get('opposing_prefix_constrained'):issues.append('FORCED_CHOICE')
 sentences=[re.sub(r'\s+','',s) for s in re.split(r'[.!?。！？\n]+',text) if len(s.strip())>=12]
 if len(set(sentences))!=len(sentences):issues.append('REPEATED_SENTENCE')
 quality=inspect_output(text,g,messages);issues.extend(quality['issues'])
 return {'technical_checks_passed':not issues,'issues':issues,'generation_quality':quality,'semantic_correctness_verified':False}

def answer_overlap(first,second):
 def lines(raw):
  normalized=re.sub(r'\[R\]|[^\w.!?。！？\n]', '',raw,flags=re.I)
  return [s for s in re.split(r'[.!?。！？\n]+',normalized) if len(s)>=16]
 a,b=lines(first),lines(second)
 return any(SequenceMatcher(None,x,y,autojunk=False).ratio()>=.86 for x in a for y in b)

def role_validation(g,adapter,messages=None):
 v=validate(g,messages)
 if isinstance(g,dict) and (g.get('independent_generation') is not True or g.get('adapters_disabled_during_generation') is not (adapter=='base')):
  v=dict(v,technical_checks_passed=False,issues=v['issues']+['ROLE_ADAPTER_CONTRACT'])
 return v


def independent_status(result):
 mentors=(result or {}).get('mentors',{});issues=[]
 for role in ('buffett','shadow'):
  m=mentors.get(role) or {};g=m.get('generation') or {}
  if (m.get('validation',{}).get('technical_checks_passed') is not True or not m.get('raw_answer')
      or m.get('role')!=role or not isinstance(m.get('adapter'),str)
      or not role_validation(dict(g,answer=m.get('raw_answer','')),m.get('adapter'))['technical_checks_passed']):issues.append(role+'_INVALID')
  if m.get('assigned_choice') is not None:issues.append(role+'_FORCED_CHOICE')
 if (result or {}).get('shadow_uses_generated_buffett_view') is not False:issues.append('DEPENDENT_INPUT')
 if (result or {}).get('runtime_errors'):issues.append('GENERATION_ERROR')
 return {'passed':not issues,'choices':{'buffett':None,'shadow':None},'issues':issues,'contract':'independent_completion_v3','semantic_correctness_verified':False}

def analyze_independent(service,case,reason='',on_progress=None):
 result=dict(analysis_id=uuid.uuid4().hex,model_id=service.model_id,model_revision=service.ns['MODEL_REVISION7'],case_id=case['id'],case={k:case[k] for k in ['id','title','company','facts','unknowns']},mentors={},runtime_errors={},actual_llm_generations=0,shadow_uses_generated_buffett_view=False,shadow_input_buffett_view=None,shadow_evidence_independent_of_buffett_claims=True,unreviewed_research_only=True,prewritten_answer_substitution=False,response_format='problem_opinion',opposition_contract_version=3,uses_evidence_cards=False)
 if case.get('rag_delivery_audit'):
  result['rag_delivery_audit']=copy.deepcopy(case['rag_delivery_audit'])
 if case.get('finance_reference'):
  result['finance_reference']=copy.deepcopy(case['finance_reference'])
 result['prompt_context_revision']='direct_question_grounded_v3' if reason.strip() else 'direct_question_v2'
 result['source_fact_snapshots']={k:case[k] for k in ('statement_fact','trend_fact','market_fact','valuation_fact') if k in case}
 compact=compact_reports(case)
 if case.get('market_analysis'):
  result['market_analysis']=copy.deepcopy(case['market_analysis']);result['market_fact_provided']=case['market_fact']
 if case.get('financial_statements'):
  result['financial_statements']=copy.deepcopy(case['financial_statements']);result['statement_fact_provided']=compact.get('공개 재무 범위')
 if case.get('financial_trends'):
  result['financial_trends']=copy.deepcopy(case['financial_trends']);result['trend_fact_provided']=compact.get('계산된 핵심 재무 추세')
 if case.get('valuation_analysis'):
  result['valuation_analysis']=copy.deepcopy(case['valuation_analysis']);result['valuation_fact_provided']=compact.get('가치평가 상태')
 def publish(role):
  if on_progress:on_progress(dict(copy.deepcopy(result),active_role=role))
 with service.ns['MENTOR_LOCK_FINAL']:
  try:
   for role in ('buffett','shadow'):
    attempts=[];publish(role)
    brief=bool(reason.strip())
    evidence=question_evidence(case,role,reason) if brief else None
    first=(result['mentors'].get('buffett') or {}).get('raw_answer','') if role=='shadow' else ''
    try:
     for i in range(2):
      messages=messages_for(case,role,reason,bool(i))
      opts={'brief_answer':True} if brief else {}
      limit=(128 if i==0 else 150) if brief else (256 if i==0 else 320)
      g=service.generate(messages,service.loaded[role],max_new_tokens=limit,independent=True,**opts)
      if not isinstance(g,dict) or not isinstance(g.get('answer'),str):raise ValueError('Invalid generation output')
      result['actual_llm_generations']+=int(g.get('actual_local_llm_generation') is True)
      v=role_validation(g,service.loaded[role],messages);attempts.append({'raw_answer':g['answer'],'validation':v,'generation':{k:x for k,x in g.items() if k!='answer'}})
      attempts[-1]['prompt_audit']={'user_message_sha256':digest(messages[1]),'full_messages_sha256':digest(messages),'selected_notes_sha256':(case.get('rag_delivery_audit') or {}).get('selected_notes_sha256'),'model_use_verified':False,'messages':copy.deepcopy(messages),'content_chars':sum(len(m['content']) for m in messages)}
      if case.get('finance_reference'):
       attempts[-1]['finance_diagnostic']=diagnose(g['answer'],case['finance_reference'])
      if brief:
       calc=evidence['calculator']
       matches=[m for m in attempts[-1].get('finance_diagnostic',{}).get('mentions',[]) if m['status']=='literal_match' and calc and m['metric']==calc['key']]
       attempts[-1]['question_grounding']=dict(evidence,calculator_matches=matches,rag_cited=bool(evidence['rag'] and re.search(r'\[R\]',g['answer'],re.I)),overlaps_other_mentor=bool(first and answer_overlap(first,g['answer'])))
      if v['technical_checks_passed'] and not attempts[-1].get('question_grounding',{}).get('overlaps_other_mentor'):break
    except Exception as exc:result['runtime_errors'][role]=str(exc)
    if attempts:
     x=attempts[-1];v=x['validation'];raw=x['raw_answer']
     if role in result['runtime_errors']:v=dict(v,technical_checks_passed=False,issues=v['issues']+['GENERATION_ERROR'])
     result['mentors'][role]={'role':role,'adapter':service.loaded[role],'adapter_sha256':service.role_metadata[role].get('adapter_sha256'),'uses_trained_lora':service.loaded[role]!='base','raw_answer':raw,'display_sections':display_sections(raw,role) if v['technical_checks_passed'] else [],'sections_unreviewed':{'문제':case['title'],'의견':raw},'recommended_choice':None,'assigned_choice':None,'validation':v,'generation':x['generation'],'generation_attempts':attempts,'evidence_provided':[],'uses_evidence_cards':False,'semantic_review_completed':False,'approved_answer':None}
     if 'finance_diagnostic' in x:result['mentors'][role]['finance_diagnostic']=x['finance_diagnostic']
     if 'question_grounding' in x:result['mentors'][role]['question_grounding']=x['question_grounding']
    else:result['mentors'][role]=None
    publish(None)
  finally:
   restore_and_verify_adapters(service)
 result['opposition']=independent_status(result)
 return result
