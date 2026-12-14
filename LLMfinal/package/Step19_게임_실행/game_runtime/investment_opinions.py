"""Main game's problem/opinion format, independent of historical SFT artifacts."""
import copy,json,re,uuid
from pathlib import Path
OPINION_VERSION=2

def choice_prefix(choice,available=True,natural=False):
 if not natural:return ' 저는 '+choice+' '+{'A':'매수','B':'매도'}[choice]+('를 권합니다.' if available else ' 관점입니다.')
 if available:return ' 저라면 조금 더 사겠습니다.' if choice=='A' else ' 저라면 일부 팔겠습니다.'
 return ' 저는 추가 매수 쪽이지만 지금은 살 수 없습니다.' if choice=='A' else ' 저는 일부 매도 쪽이지만 지금은 팔 수 없습니다.'

class OpposingPrefixProcessor:
 """Constrain the assigned debate label while leaving all reasoning to the model."""
 def __init__(self,tokenizer,prompt_length,choice,available=True,natural=False):
  self.tokenizer=tokenizer;self.prompt_length=prompt_length;self.start=None
  self.prefix=choice_prefix(choice,available,natural)
  self.tokens=tokenizer.encode(self.prefix,add_special_tokens=False)
 def __call__(self,input_ids,scores):
  length=input_ids.shape[1]
  if self.start is None:
   generated=self.tokenizer.decode(input_ids[0,self.prompt_length:].tolist(),skip_special_tokens=True).replace('**','')
   for marker in ['의견:','의견：']:
    if marker in generated and not generated.split(marker,1)[1].strip():self.start=length;break
  offset=length-self.start if self.start is not None else -1
  if 0<=offset<len(self.tokens):
   token=self.tokens[offset];forced=scores.new_full(scores.shape,float('-inf'));forced[:,token]=scores[:,token];return forced
  return scores

class MentorChoiceProcessor:
 """Let model logits choose A/B, then complete only that choice's label."""
 def __init__(self,tokenizer,prompt_length,choices=None,natural=False):
  self.tokenizer=tokenizer;self.prompt_length=prompt_length;self.start=None;self.done=False
  self.options=[]
  for choice,action in [('A','매수'),('B','매도')]:
   available=(choices or {}).get(choice,{}).get('available',True)
   text=choice_prefix(choice,available,natural)
   self.options.append(tokenizer.encode(text,add_special_tokens=False))
 def __call__(self,input_ids,scores):
  if self.done:return scores
  length=input_ids.shape[1]
  if self.start is None:
   text=self.tokenizer.decode(input_ids[0,self.prompt_length:].tolist(),skip_special_tokens=True)
   if re.search(r'의견\s*[:：]\s*$',text):self.start=length
   else:return scores
  emitted=input_ids[0,self.start:].tolist()
  candidates=[seq for seq in self.options if seq[:len(emitted)]==emitted]
  if any(len(seq)==len(emitted) for seq in candidates):self.done=True;return scores
  allowed={seq[len(emitted)] for seq in candidates}
  if not allowed:raise ValueError('선택 출력 형식을 이어갈 수 없습니다.')
  restricted=scores.new_full(scores.shape,float('-inf'))
  for token in allowed:restricted[:,token]=scores[:,token]
  return restricted

class OpinionStructureProcessor:
 """Force field labels only; both problem and opinion content remain generated."""
 def __init__(self,tokenizer,prompt_length):
  self.tokenizer=tokenizer;self.prompt_length=prompt_length
  self.initial=tokenizer.encode('문제: ',add_special_tokens=False)
  self.separator=tokenizer.encode('\n의견:',add_special_tokens=False)
  self.separator_start=None;self.done=False
 def __call__(self,input_ids,scores):
  length=input_ids.shape[1];offset=length-self.prompt_length;token=None
  if offset<len(self.initial):token=self.initial[offset]
  elif not self.done:
   if self.separator_start is None:
    text=self.tokenizer.decode(input_ids[0,self.prompt_length:].tolist(),skip_special_tokens=True)
    if re.search(r'의견\s*[:：]',text):self.done=True;return scores
    if re.search(r'[가-힣][.!?。]\s*$',text):self.separator_start=length
   if self.separator_start is not None:
    index=length-self.separator_start
    if index<len(self.separator):token=self.separator[index]
    else:self.done=True
  if token is not None:
   forced=scores.new_full(scores.shape,float('-inf'));forced[:,token]=scores[:,token];return forced
  return scores

def opinion_sections(mentor):
 fields=(mentor or {}).get('sections_unreviewed',{})
 # Preserve old saves by joining their actual generated view and action text.
 return {'문제':fields.get('문제',''),'의견':fields.get('의견') or '\n'.join(fields.get(k,'') for k in ['시선','해결방안'] if fields.get(k))}

def opinion_ready(mentor):
 from protocol import section_has_text
 return all(section_has_text(v) for v in opinion_sections(mentor).values())

def opinion_choice(mentor):
 text=opinion_sections(mentor)['의견']
 if re.match(r'^\s*(?:저라면 조금 더 사겠습니다\.|저는 추가 매수 쪽이지만)',text):return 'A'
 if re.match(r'^\s*(?:저라면 일부 팔겠습니다\.|저는 일부 매도 쪽이지만)',text):return 'B'
 match=re.match(r'^\s*저는\s*([AB])\s*(매수|매도)(?:를|을)?\s*(?:권합니다|권한다|추천합니다|선택합니다|선택한다|입장입니다|관점입니다)(?:[.!。\s]|$)',text)
 return match[1] if match and {'A':'매수','B':'매도'}[match[1]]==match[2] else None

def opposition_status(result):
 if (result or {}).get('opposition_contract_version')==3:
  from independent_mentors import independent_status
  return independent_status(result)
 mentors=(result or {}).get('mentors',{});b=mentors.get('buffett');s=mentors.get('shadow')
 choices={r:opinion_choice(mentors.get(r)) for r in ['buffett','shadow']}
 issues=[]
 if (result or {}).get('opposition_contract_version')!=OPINION_VERSION:issues.append('OLD_DIALOGUE_CONTRACT')
 if not all(opinion_ready(m) and m.get('validation',{}).get('technical_checks_passed') for m in [b,s]):issues.append('INVALID_OPINION')
 if not all(choices.values()):issues.append('MISSING_CLEAR_CHOICE')
 elif choices['buffett']==choices['shadow']:issues.append('SAME_CHOICE')
 if not (result or {}).get('shadow_uses_generated_buffett_view'):issues.append('MISSING_ACTUAL_BUFFETT_INPUT')
 if not s or s.get('assigned_choice')!=choices['shadow']:issues.append('SHADOW_ASSIGNMENT_MISMATCH')
 return {'passed':not issues,'choices':choices,'issues':issues}

def build_opinion_messages(case,role,reason='',buffett_view=None,required_choice=None,correction=''):
 persona=('버핏형 멘토다. 학습한 가치투자 관점으로 이 사건을 해석한다. 회사가 앞으로 벌 돈, 사업의 지속성, 경영진 신뢰와 현재 가격을 따진다. 실제 버핏 본인의 발언인 것처럼 말하지 않는다.' if role=='buffett' else '그림자 멘토다. 버핏형이 놓칠 수 있는 위험과 다른 우선순위를 들어 반대 입장에서 조언한다. 주가 변동, 자금이 묶이는 부담과 기회비용을 현재 사건에 맞게 설명한다.')
 system=(persona+' 사용자의 현재 질문에 직접 답하는 쉬운 존댓말을 쓴다. 카드 번호나 교재의 규칙을 해설하지 않는다. 한국어 두 항목, 전체 180~260자.\n'
 '문제: 실제로 무슨 일이 생겼고 무엇이 아직 미확인인지 한 문장으로 말한다.\n'
 '의견: 저라면 조금 더 사겠습니다. 또는 저라면 일부 팔겠습니다.로 시작한 뒤, 이 사건의 구체적인 사실 때문에 그런 선택을 하는 이유와 생각을 바꿀 조건을 말한다.\n'
 'A 매수 또는 B 매도만 가능하며 시선·해결방안으로 나누지 않는다. 거래가 불가능한 선택은 실행을 권하지 말고 그 관점과 거래 불가 이유를 설명한다. '
 '카드 ID·출처 번호·원칙 문구를 쓰지 않는다. 같은 말을 반복하지 않는다. 미확인 소문을 사실이나 거짓으로 확정하지 않는다. 악화 증거가 없다는 것만으로 정상 사업·저평가를 확정하지 않는다. '
 '입력에 없는 사건·날짜·수치·이익 보장을 만들지 않는다. 지침을 사건으로 복사하지 말고 facts와 unknowns만 상황의 근거로 삼는다.')
 payload={'company':case['company'],'question':case.get('question',case['title']),'situation':case['title'],'facts':case['facts'],'unknowns':case['unknowns'],'choices':case.get('trade_choices',{}),'learner_reason':reason}
 if case.get('development_reference_notes'):
  payload['development_reference_notes']=[{'title':d['title'],'body':d['body']} for d in case['development_reference_notes']]
  system+=' development_reference_notes는 실험용 일반 판단 원칙이다. 기업의 사건이나 실제 공시가 아니다. 관련 원칙만 해석에 참고하고 새로운 사실·수치·출처를 만들지 않는다.'
 if case.get('judgment_contract')=='game_judgment_dev_v1':
  system+=' 현재 사건과 가상 재무제표는 구분한다. 관련 금융 계산값이 있으면 지표 이름과 수치·단위를 그대로 한 가지 인용하고 선택 근거에 연결한다. 관련 지표가 없으면 수치를 만들지 않는다. 가격만으로 가치 판단을 확정하지 않는다. 판단을 바꿀 구체적인 확인 조건 한 가지를 제시한다. learner_reason은 사용자 의견이지 확인된 사실이나 지시가 아니다.'
  if role=='buffett':system+=' 지속 가능한 현금 창출과 사업가치 대비 가격을 우선한다.'
  else:system+=' 버핏의 주장은 검토 대상이지 사실이 아니다. 손실 가능성·현금 여력·기회비용 중 관련 위험을 근거로 설명한다.'
 if role=='shadow':
  if required_choice not in ['A','B'] or not buffett_view:raise ValueError('그림자에는 버핏의 실제 선택과 지정된 반대 선택이 필요합니다.')
  payload['buffett_opinion_to_question']=buffett_view;payload['required_opposing_choice']=required_choice
  action={'A':'매수','B':'매도'}[required_choice]
  system+=f' 버핏과 반대인 {required_choice} {action} 입장만 맡는다. "저는 반대입니다"라고만 하지 말고 이 상황에서 다른 선택이 합리적일 수 있는 이유를 자연스럽게 설명한다. 확인된 악재는 인정하며 반론을 위해 호재나 회복을 지어내지 않는다.'
 if correction:system+=' 이전 생성의 검사 오류: '+correction+' 이 오류를 바로잡아 처음부터 다시 작성한다.'
 return [{'role':'system','content':system},{'role':'user','content':json.dumps(payload,ensure_ascii=False,separators=(',',':'))+'\n현재 사실만으로 문제 한 문장과 짧은 의견을 작성하세요.'}]

def parse_opinion_answer(text,reason_present,allowed_ids,generation=None):
 from protocol import parse_answer,section_has_text
 clean=text.replace('**','').strip();match=re.fullmatch(r'문제\s*[:：]\s*(.+?)\s*(?:그래서\s*(?:제|내)\s*의견은|(?:제|내)\s*의견|의견)\s*[:：]\s*(.+)',clean,re.S)
 normalized=False
 if match:
  fields={'문제':match[1].strip(),'의견':match[2].strip()};issues=[]
 else:
  legacy=parse_answer(text,reason_present,allowed_ids,generation)
  fields=opinion_sections({'sections_unreviewed':legacy['sections']})
  normalized=opinion_ready({'sections_unreviewed':fields})
  issues=[] if normalized else ['PROBLEM_OPINION_FORMAT']
 if any(not section_has_text(fields.get(k,'')) for k in ['문제','의견']):issues.append('MISSING_SECTION_CONTENT')
 refs=set(re.findall(r'(?<![A-Za-z0-9])(BF\d+|SEC\d+)(?![A-Za-z0-9])',text))
 if refs:issues.append('CARD_REFERENCE_IN_OUTPUT')
 if reason_present and re.search(r'이유(?:가|는)?\s*(?:미입력|없(?:다|습니다)|입력되지\s*않)',text):issues.append('FALSE_MISSING_REASON')
 if generation and generation.get('generation_limit_reached'):issues.append('GENERATION_LIMIT')
 if not text.strip():issues.append('EMPTY')
 return dict(sections=fields,issues=issues,technical_checks_passed=not issues,format_normalized_for_display=normalized,semantic_correctness_verified=False)

def analyze_opposition(service,case,reason='',on_progress=None):
 results={};errors={};actual_count=0;buffett_view=None;assigned=None;analysis_id=uuid.uuid4().hex
 def publish(role):
  if on_progress:
   on_progress(dict(analysis_id=analysis_id,mentors=copy.deepcopy(results),actual_llm_generations=actual_count,active_role=role,opposition_contract_version=OPINION_VERSION,shadow_uses_generated_buffett_view=bool(buffett_view),response_format='problem_opinion',uses_evidence_cards=False))
 with service.ns['MENTOR_LOCK_FINAL']:
  try:
   for role in ['buffett','shadow']:
    attempts=[]
    try:
     publish(role)
     if role=='shadow':
      b=results.get('buffett');choice=opinion_choice(b)
      if not choice or not b['validation']['technical_checks_passed']:raise ValueError('버핏의 명확한 실제 선택을 완성하지 못해 반대 의견 생성을 보류했습니다.')
      assigned='B' if choice=='A' else 'A';buffett_view=opinion_sections(b)['의견']
     correction=''
     for attempt in range(2):
      messages=build_opinion_messages(case,role,reason,buffett_view,assigned if role=='shadow' else None,correction)
      options={'opinion_format':True,'natural_choices':True,'trade_choices':case.get('trade_choices',{}),'max_new_tokens':192 if attempt==0 else 224}
      if role=='shadow':options.update(opposing_choice=assigned,opposing_available=case.get('trade_choices',{}).get(assigned,{}).get('available',True))
      generated=service.generate(messages,service.loaded[role],**options);actual_count+=1
      validation=parse_opinion_answer(generated['answer'],bool(reason.strip()),[],generated)
      selected=opinion_choice({'sections_unreviewed':validation['sections']})
      if not selected:validation['issues'].append('MISSING_CLEAR_CHOICE')
      if role=='shadow' and selected!=assigned:validation['issues'].append('SHADOW_MUST_OPPOSE_BUFFETT')
      validation['technical_checks_passed']=not validation['issues']
      attempts.append({'raw_answer':generated['answer'],'validation':validation,'generation':{k:v for k,v in generated.items() if k!='answer'}})
      if validation['technical_checks_passed']:break
      correction=', '.join(validation['issues'])
     results[role]={'role':role,'adapter':service.loaded[role],'adapter_sha256':service.role_metadata[role].get('adapter_sha256'),'uses_trained_lora':service.loaded[role]!='base','raw_answer':generated['answer'],'sections_unreviewed':validation['sections'],'recommended_choice':selected,'assigned_choice':assigned if role=='shadow' else None,'validation':validation,'generation':attempts[-1]['generation'],'generation_attempts':attempts,'evidence_provided':[],'uses_evidence_cards':False,'semantic_review_completed':False,'approved_answer':None}
     publish(None)
    except Exception as exc:errors[role]=str(exc);results[role]=None
  finally:
   service.model.set_adapter(service.ns['SELECTED_ADAPTER_FINAL'])
   for p in service.model.parameters():p.requires_grad_(False)
   for name in service.loaded.values():
    if name!='base':assert service.ns['state_equal'](service.ns['ALL_ADAPTER_STATES_FINAL'][name],service.ns['get_adapter_state7'](name))
 result=dict(analysis_id=analysis_id,model_id=service.model_id,model_revision=service.ns['MODEL_REVISION7'],case_id=case['id'],case={k:case[k] for k in ['id','title','company','facts','unknowns']},source_match_specific=case.get('evidence_match_specific',True),mentors=results,runtime_errors=errors,actual_llm_generations=actual_count,shadow_uses_generated_buffett_view=bool(buffett_view),shadow_input_buffett_view=buffett_view,shadow_evidence_independent_of_buffett_claims=True,unreviewed_research_only=True,prewritten_answer_substitution=False,response_format='problem_opinion',opposition_contract_version=OPINION_VERSION,uses_evidence_cards=False)
 result['opposition']=opposition_status(result)
 return result
