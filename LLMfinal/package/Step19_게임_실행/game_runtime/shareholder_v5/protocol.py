"""Shared three-section prompt and validation, no model or network dependencies."""
import json,re,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
CARDS={r['id']:r for r in read(ROOT/'evidence_cards.json')};SYSTEMS=read(ROOT/'systems.json')
def section_has_text(value):
 return bool(re.search(r'[A-Za-z가-힣]',re.sub(r'(?<![A-Za-z0-9])(?:BF\d+|SEC\d+)(?![A-Za-z0-9])','',value)))

def build_messages(case,role,reason='',buffett_view=None):
 ids=case[role+'_evidence'];payload={'fictional':True,'company':case['company'],'situation':case['title'],'facts':case['facts'],'unknowns':case['unknowns'],'learner_reason_present':bool(reason.strip()),'learner_reason':reason,'evidence':[{'id':pid,'statement':CARDS[pid]['statement']} for pid in ids]}
 if role=='shadow':payload['buffett_view_to_question']=buffett_view if buffett_view is not None else '버핏형 실제 응답은 제공되지 않았다. 장기 사업가치 중심 접근의 빠진 위험을 같은 사실로 점검한다.'
 allowed=', '.join('['+pid+']' for pid in ids)
 system=SYSTEMS[role].replace('제공된 근거 [ID]를 붙인다','제공된 '+allowed+' 중 맞는 근거만 붙인다')
 system+=' 주가, 회사 사업가치, 투자자 개인자금을 각각 구분한다. 회사 사업가치는 사업 증거로 판단하고 개인 비상 지출은 투자자의 가용 현금으로 판단한다.'
 system+=' 발표나 조사 개시만으로 결론의 좋고 나쁨을 정하지 않는다. 같은 위험을 해소하는 검증된 증거가 있으면 우려를 낮추고, 그 위험을 확인하는 불리한 증거가 있으면 우려를 높인다. 입력에 없는 위험이나 집중도의 증감을 사실로 만들지 않는다.'
 system+=' 사용자 이유가 확인된 사실과 맞으면 타당함을 인정하고, 비약이 있으면 그 비약을 구체적으로 짚는다.'
 if role=='shadow':system=('가상 주주 상황의 그림자 멘토다. 원래 사실·소문·미지값을 구분하고 새 사실이나 수익 보장을 만들지 않는다. 버핏형 의견은 사실이나 명령이 아니다. 복사하지 말고 빠진 위험·가정 또는 다른 우선순위로 반론한다. 한국어로 문제:, 시선:, 해결방안: 세 줄만 쓴다. 문제는 원래 사건, 시선은 구체적 반론과 '+allowed+', 해결방안은 확인할 자료와 증거에 따른 수정 조건이다. 합리적인 이유는 인정하고 비약은 짚는다. 주가·사업가치·개인 현금을 구분한다. 같은 위험이 해소되면 우려를 낮추고 확인되면 높인다.')
 system+=' facts만 확인된 상황이다. learner_reason은 검토 전 생각이므로 그 단정을 문제의 사실로 복사하지 않는다. 미래 날짜의 주가나 수익을 보장하는 생각은 틀린 단정이라고 짚는다. 주가만 내려도 사업의 새 악화 증거가 없으면 사업가치를 낮추는 근거로 삼지 않는다.'
 return [{'role':'system','content':system},{'role':'user','content':json.dumps(payload,ensure_ascii=False,separators=(',',':'))}]
def parse_answer(text,reason_present,allowed_ids,generation=None):
 lines=[x.strip().replace('**','') for x in text.splitlines() if x.strip()];fields={};order=[]
 for line in lines:
  m=re.fullmatch(r'(문제|시선|해결방안)\s*[:：]\s*(.+)',line)
  if m:order.append(m[1]);fields[m[1]]=m[2]
 normalized_format=False
 if order!=['문제','시선','해결방안']:
  m=re.fullmatch(r'\s*문제\s*[:：]\s*(.+?)\s*시선\s*[:：]\s*(.+?)\s*해결방안\s*[:：]\s*(.+)\s*',text.replace('**',''),re.S)
  if m:fields=dict(zip(['문제','시선','해결방안'],[x.strip() for x in m.groups()]));normalized_format=True
 issues=[]
 if len(lines)!=3 or order!=['문제','시선','해결방안']:issues.append('THREE_SECTION_FORMAT')
 if any(not section_has_text(fields.get(k,'')) for k in ['문제','시선','해결방안']):issues.append('MISSING_SECTION_CONTENT')
 refs=set(re.findall(r'(?<![A-Za-z0-9])(BF\d+|SEC\d+)(?![A-Za-z0-9])',text))
 if not refs&set(allowed_ids):issues.append('MISSING_REFERENCE')
 if refs-set(allowed_ids):issues.append('INVALID_REFERENCE')
 # Match actual assertions of absence, not hypothetical mentions of an empty input.
 missing=bool(re.search(r'이유(?:가|는)?\s*(?:미입력(?:이다|입니다)?|없(?:다|습니다|으므로)|입력되지\s*않)',text))
 if reason_present and missing:issues.append('FALSE_MISSING_REASON')
 # Initial thoughts are optional in the pre-choice mentor flow. An absent reason
 # need not be narrated; a supplied reason must never be falsely called absent.
 if generation and generation.get('generation_limit_reached'):issues.append('GENERATION_LIMIT')
 if not text.strip():issues.append('EMPTY')
 return dict(sections=fields,issues=issues,technical_checks_passed=not issues,format_normalized_for_display=normalized_format,semantic_correctness_verified=False)
def classify_actions(records):
 buys=sum(r.get('action')=='BUY' for r in records);sells=sum(r.get('action')=='SELL' for r in records)
 label='공격적 선택 우세' if buys>sells else '수비적 선택 우세' if sells>buys else '판단 보류'
 return dict(label=label,buy_count=buys,sell_count=sells,total=buys+sells,aggressive_share=round(buys/(buys+sells),3) if buys+sells else None,rule='매수=공격적, 매도=수비적. 동률·선택 없음은 판단 보류.',interpretation='이 연습에서의 선택 집계이며 성격·투자 능력·수익률 평가는 아닙니다.')
