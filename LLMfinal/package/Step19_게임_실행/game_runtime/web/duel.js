'use strict';
const $=s=>document.querySelector(s);
let activeMode=new URLSearchParams(window.location.search).get('demo')==='1'?'demo':'game';
const modeKey=mode=>mode==='demo'?'investor-three-case-demo-v1':'investor-integrated-investment-v2';
let KEY=modeKey(activeMode),llmRuntime=null;
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const cash=x=>'$'+Number(x).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
const unitPrice=x=>'$'+Number(x).toLocaleString('en-US',{minimumFractionDigits:4,maximumFractionDigits:4});
const signed=x=>(Number(x)>=0?'+':'-')+cash(Math.abs(Number(x)));
const tone=x=>Number(x)>=0?'up':'down', icon=n=>`<i data-lucide="${n}"></i>`;
const assetName=key=>state?.universe?.[key]?.name||key;
const replaying=()=>state?.market_context?.mode==='us_2022_v1';
const dayLabel=value=>window.DuelLanguage.day(value);
let state=null,sources=[],busy=false,selected=null,symbol='LUMI',chartMode='price',reason='',mentorQuestion='',auto=false,diagTimer=null;
let toastTimer,requestId=null,coachingTimer=null,mentorTimer=null,caseCatalog=[];
function notify(message){$('#toast').textContent=message;$('#toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('#toast').hidden=true,6500);}
function updateRuntimeLabel(){
  const label=document.getElementById('llm-runtime');
  if(label&&llmRuntime)label.textContent=`${llmRuntime.model} · ${llmRuntime.status==='ready'?'연결됨':llmRuntime.status==='error'?'연결 오류':'준비 중'} · 출력 검토 대기`;
  if(llmRuntime?.status==='loading')setTimeout(async()=>{try{const r=await fetch('/api/model');if(r.ok){llmRuntime=await r.json();updateRuntimeLabel();}}catch(_){/* Keep the last observed model state. */}},2000);
}
async function api(action,value={},get=false){
  if(action==='new')value={season_mode:activeMode==='demo'?'demo':'short',...value};
  const options=get?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({session_id:state?.id,...value})};
  let response=await fetch('/api/duel/'+action,options);
  if(response.status===401){await fetch('/index.html',{cache:'no-store'});response=await fetch('/api/duel/'+action,options);}
  const result=await response.json();if(!response.ok)throw new Error(result.error||(typeof result.detail==='string'?result.detail:'연결 오류'));return result;
}
function adopt(next){
  if(state?.id!==next.id||state?.event?.id!==next.event?.id){selected=null;reason='';mentorQuestion='';requestId=null;symbol=next.event?.symbol||'LUMI';}
  state=window.DuelLanguage.present(next);localStorage.setItem(KEY,state.id);render();
}
async function act(action,value={}){
  if(busy)return;busy=true;render();
  try{adopt(await api(action,value));}catch(e){
    auto=false;notify(e.message);
    if(state){try{adopt(await api('session/'+state.id,{},true));}catch(_){/* Keep the last visible state if the server is offline. */}}
  }
  finally{busy=false;render();}
}
function mentorProgressText(){
 const job=state.mentor_job||{};
 if(job.status!=='running')return job.status==='ready'?'두 LLM 생성 완료 · 각 멘토의 의견 확인 후 거래를 선택하세요.':job.error||'LLM 의견을 먼저 생성해 주세요.';
 const elapsed=job.started_at?Math.max(0,Math.floor(Date.now()/1000-job.started_at)):0;
 const firstDone=job.result?.mentors?.buffett?.validation?.technical_checks_passed;
 return `${firstDone?'가치 중심 의견 완료 · 그림자 의견 생성 중':'가치 중심 의견 생성 중 · 이후 그림자 생성'}${elapsed?` · ${elapsed}초 경과`:''}`;
}
function mentorOpinionMarkup(m,fields,job){
 const blocks=m?.display_sections;
 const expected=m?.role==='buffett'?['기업·재무 분석','가격·가치 판단','투자 의견','판단 변경 조건']:['상황 분석','위험 요인','투자 의견','판단 변경 조건'];
 if(job.result?.opposition_contract_version===3&&Array.isArray(blocks)&&blocks.length===4&&blocks.every((b,i)=>b.heading===expected[i]&&typeof b.text==='string'&&b.text.trim())){
  return `<dt>제공된 상황</dt><dd>${esc(fields['문제'])}</dd>`+blocks.map(b=>`<dt class="mentor-analysis-heading">${esc(b.heading)}</dt><dd>${esc(b.text)}</dd>`).join('');
 }
 return ['문제','의견'].map(k=>`<dt>${k==='의견'?'멘토의 실제 의견':job.result?.opposition_contract_version===3?'제공된 상황':k}</dt><dd>${esc(k==='의견'&&m.question_grounding?fields[k].replace(/\s*\[R\]/gi,''):fields[k])}</dd>`).join('');
}
// Display diagnostics separately from the raw mentor opinion; no trade/decision changes.
function financeReviewMarkup(m,ref){
 const d=m?.finance_diagnostic;
 if(!d||!ref)return '';
 const flagged=(d.mentions||[]).filter(x=>x.status!=='literal_match');
 const status=d.review_flags?'수치·단위·연도 확인 필요 · 아래 계산 근거와 비교하세요.':d.matched?'일부 명시 수치 일치 · 의미 정확성 미검증':'검사 가능한 명시 수치 미검출 · 내용 미검증';
 return `<p class="mentor-model" role="${d.review_flags?'status':'note'}"><strong>${esc(status)}</strong></p><details class="mentor-raw" ${d.review_flags?'open':''}><summary>금융 계산 근거 및 수치 표현 검토</summary><p>${esc(ref.year?`${ref.year}년 공개 가상 자료 · ${ref.symbol} · ${ref.as_of} 기준`:'개별 기업 재무 계산 자료 없음')}</p>${flagged.map(x=>`<p>${esc(x.span)} · ${esc(x.expected?`${x.expected.label}: ${x.expected.value} ${x.expected.unit} (최신 공개 연도)`:'비교 기준 미산출')} · 검토 필요</p>`).join('')}${Object.values(ref.metrics||{}).map(x=>`<p>${esc(x.label)}: ${esc(x.value)} ${esc(x.unit)}</p>`).join('')}<p>이 검사는 제한된 수치 표현만 비교하며 판단·정확성·매매를 승인하지 않습니다.</p></details>`;
}
// Display saved raw attempts and technical issues, never rewrite generated advice.
function generationReviewMarkup(m){
 const attempts=m?.generation_attempts;
 if(!Array.isArray(attempts)||!attempts.length||!attempts.some(a=>a?.validation?.generation_quality))return '';
 const labels={EMPTY_OR_TOO_SHORT:'답변 부족',NO_ACTUAL_GENERATION:'실제 생성 확인 실패',INCOMPLETE_GENERATION:'정상 종료 미확인',FORCED_CHOICE:'선택 강제 탐지',REPEATED_SENTENCE:'문장 반복',REPEATED_SPAN:'구간 반복',INSTRUCTION_COPY:'지시문 재출력 의심',GENERATION_ERROR:'생성 오류',BRIEF_UNCHECKED_NUMBER:'확인되지 않은 숫자 표현',UNSUPPORTED_VALUATION:'근거 없는 가치평가 단정'};
 return `<details class="mentor-raw"><summary>생성 안정성 검사 · ${attempts.length}회 시도</summary>${attempts.map((a,i)=>`<p><strong>${i+1}차</strong> · ${a.validation?.technical_checks_passed?'기술 검사 통과':esc((a.validation?.issues||[]).map(x=>labels[x]||x).join(' / '))} · ${a.generation?.stopped_by_eos?'정상 종료':a.generation?.stopped_at_brief_boundary?'두 문장 완료':'종료 미확인'}</p><p style="white-space:pre-wrap">${esc(a.raw_answer)}</p>`).join('')}<p>반복과 지시문 복사 의심을 검사하며 금융 판단의 정확성은 승인하지 않습니다.</p></details>`;
}
function mentorEvidenceMarkup(m,job){
 const g=m.question_grounding;
 if(!g){
  const notes=job.result?.hybrid_rag?.notes||[];
  const context=[job.result?.valuation_fact_provided,job.result?.trend_fact_provided,job.result?.statement_fact_provided,job.result?.market_fact_provided].filter(Boolean);
  return notes.length||context.length?`<details class="mentor-raw"><summary>검색 참고 자료 및 재무 입력</summary>${notes.map(n=>`<p><strong>${esc(n.title)}</strong><br>${esc(n.body)}</p>`).join('')}${context.map(value=>`<p style="white-space:pre-wrap">${esc(value)}</p>`).join('')}</details>`:'';
 }
 const calc=g.calculator,note=g.rag;
 const calcStatus=m.finance_diagnostic?.review_flags?'답변 수치 확인 필요':g.calculator_matches?.length?'답변 수치 일치':'검산된 값';
 const ragStatus=g.rag_cited?'답변에 참고 자료 표시 있음':'답변에 참고 자료 표시 없음';
 const scope=job.result?.rag_question_topic_matched?'질문 주제와 사건으로 검색':'사건으로 검색';
 const calcLine=calc?`<p><strong>금융 계산기</strong> · ${esc(calc.year)}년 가상 재무<br>${esc(calc.label)} ${esc(calc.value)} ${esc(calc.unit)} · ${calcStatus}</p>`:'<p>금융 계산기 · 해당 지표 미산출</p>';
 const ragLine=note?`<p><strong>RAG</strong> · ${scope} · ${ragStatus}</p><details class="mentor-raw"><summary>${esc(note.title)}</summary><p>${esc(note.id)} · ${esc(note.body)}</p></details>`:'<p>RAG · 연결할 참고 자료 없음</p>';
 const overlap=g.overlaps_other_mentor?'<p>재생성 후에도 두 의견의 일부 문장이 유사합니다.</p>':'';
 return `${overlap}<details class="mentor-raw" open><summary>질문에 사용한 입력과 답변 대조</summary>${calcLine}${ragLine}</details>`;
}
function mentorPanel(role,stage=false){
 const shadow=role==='shadow',name=shadow?'그림자':'가치 중심',job=state.mentor_job||{},m=job.result?.mentors?.[role],seen=state.seen.includes(role);
 const hasText=value=>/[A-Za-z가-힣]/.test(String(value||'').replace(/(?<![A-Za-z0-9])(?:BF\d+|SEC\d+)(?![A-Za-z0-9])/g,''));
 const original=m?.sections_unreviewed||{},fields={'문제':original['문제']||'','의견':original['의견']||[original['시선'],original['해결방안']].filter(Boolean).join('\n')};
 const ready=[2,3].includes(job.result?.opposition_contract_version)&&m&&job.status==='ready'&&job.result?.opposition?.passed&&['문제','의견'].every(k=>hasText(fields[k]));
 const displayable=ready||[2,3].includes(job.result?.opposition_contract_version)&&m?.validation?.technical_checks_passed&&['running','error'].includes(job.status)&&['문제','의견'].every(k=>hasText(fields[k]));
 const body=displayable?`<p class="mentor-model">실제 Qwen3-4B · ${m.uses_trained_lora?'가치 중심 LoRA':'기본 모델 · 그림자 역할'}<br>${job.result?.opposition_contract_version===3?'독립 분석 · 선택 강제 없음':(m.recommended_choice==='A'?'매수':'매도')+' 의견'+(shadow?' · 반대 관점':'')}<br>${dayLabel(job.decision_day)} 계좌 기준 의견 · 출력 형식 확인 · 내용 검토 전${job.status==='running'?'<br>먼저 완성된 의견입니다. 두 의견 완료 후 선택할 수 있습니다.':''}</p><dl class="argument">${mentorOpinionMarkup(m,fields,job)}</dl>${mentorEvidenceMarkup(m,job)}<details class="mentor-raw"><summary>실제 LLM 원문</summary><p>${esc(m.raw_answer)}</p></details>`:`${m?.raw_answer?`<details class="mentor-raw"><summary>검사 미통과 · 실제 생성 원문</summary><p>${esc(m.raw_answer)}</p></details>`:''}<p class="thesis">${job.status==='running'?esc(mentorProgressText()):job.error?esc(job.error):job.status==='ready'?'문제와 의견이 충분하지 않습니다. 두 LLM 의견을 다시 생성해 주세요.':'사건과 현재 계좌를 바탕으로 실제 LLM 의견을 생성합니다.'}</p>`;
 return `<article class="mentor ${shadow?'shadow':''} ${stage?'stage-character':''}"><div class="mentor-heading"><canvas width="${stage?96:32}" height="${stage?120:40}" data-portrait="${role}" aria-label="${name} 도트 초상"></canvas><div><h3>${name}</h3><small>${shadow?'위험 · 독립 검토':'장기 사업가치 · 가격'}</small></div></div>${m?.question_grounding?'':financeReviewMarkup(m,job.result?.finance_reference)}${!displayable&&m?.question_grounding?mentorEvidenceMarkup(m,job):''}${body}${generationReviewMarkup(m)}${state.phase==='debate'?`<button class="ack ${seen?'done':''}" data-ack="${role}" ${busy||seen||!ready?'disabled':''}>${seen?'의견 확인 완료':'이 멘토 의견 확인'}</button>`:''}</article>`;
}
function mentorQuestionHTML(inDialog=false){
 const id=inDialog?'scenario-mentor-question':'mentor-question';
 const disabled=busy||state.mentor_job?.status==='running';
 return `<form class="mentor-question" data-mentor-question><label for="${id}">두 멘토에게 질문하기</label><div class="mentor-question-row"><textarea id="${id}" maxlength="400" required rows="2" placeholder="이 기업에 투자 가치가 있나요?" ${disabled?'disabled':''}>${esc(mentorQuestion)}</textarea><button type="submit" class="primary" ${disabled?'disabled':''}>두 멘토에게 묻기</button></div></form>`;
}
function sourceHTML(){return '';}
function diagnosticHTML(){
  if(llmRuntime?.experimental)return '';
  return '<section class="diagnostic"><details id="diagnostic-details"><summary>실험 AI 판단 · 실제 모델 출력</summary><p>작성된 대사와 별개로, 같은 구조화 사건을 공유 LLM과 두 정책 출력층에 입력합니다. 자유 문장 생성이나 A/B 거래 결정이 아닙니다. 아직 게임 멘토로 승인되지 않은 연구 후보입니다.</p><div id="diagnostic-result"></div></details></section>';
}
function marketContextHTML(){
  const c=state.market_context;if(!c)return '';
  return `<section class="market-context"><div><strong>${esc(c.label)}</strong><span>${esc(c.price_label)} · ${esc(c.news_label)}</span></div><details><summary>데이터·가상 이름 대응표</summary><p>${esc(c.note)}</p>${replaying()?`<div class="benchmark-list">${Object.values(state.universe).map(a=>`<div><span>${esc(a.name)} (가상)</span><a href="${esc(a.source_url)}" target="_blank" rel="noopener noreferrer">${esc(a.benchmark)} · ${esc(a.benchmark_name)}</a></div>`).join('')}</div><p>자료 수집: ${esc(c.retrieved_at_kst)} · 미국 거래일: ${esc(c.trading_date)} · 배당·환율·실제 주문은 미반영</p>`:''}</details>${!replaying()?'<button id="us-season" class="primary">미국 과거 시즌 시작</button>':''}</section>`;
}
function situationHTML(s=state){
  const e=s.event;if(!e)return '<section class="news current-situation"><h3>현재 상황</h3><p>시즌을 시작하면 사건과 확인된 정보를 여기에 정리합니다.</p></section>';
  const held=s.account.positions.find(p=>p.symbol===e.symbol)?.qty??0;
  return `<section class="news current-situation" aria-label="현재 상황"><div class="section-head"><h3>현재 상황</h3><small>${esc(dayLabel(s.day))}</small></div><strong>${esc(e.title)}</strong><p class="situation-summary">${esc(e.story?.happened||e.body)}</p><dl><dt>확인된 내용</dt><dd>${e.facts.map(f=>esc(f)).join('<br>')}</dd><dt>아직 모르는 점</dt><dd>${esc(e.story?.unknown||'향후 가격과 투자 결과는 아직 알 수 없습니다.')}</dd><dt>내 계좌</dt><dd>${esc(assetName(e.symbol))} ${held}주 · 현금 ${cash(s.account.cash)}</dd></dl></section>`;
}
function newsHTML(){return situationHTML();}
function sidebarDecisionHTML(){
  if(state.experience==='reflection')return reflectionHTML();
  if(state.phase==='complete'||state.phase==='outcome'&&![2,3].includes(state.mentor_job?.result?.opposition_contract_version))return choicesHTML();
  if(state.phase==='debate')return `<section class="pending-event"><div class="eyebrow">의사결정 대기 · 사건 ${state.event_index+1}</div><h3>${esc(state.event.title)}</h3><p>멘토 확인 ${state.seen.length}/2 · 선택 미완료</p><button id="open-event" class="primary">${icon('messages-square')}멘토 의견과 선택</button></section>`;
  return `${mentorQuestionHTML()}<div class="mentors">${mentorPanel('buffett')}${mentorPanel('shadow')}</div>${sourceHTML()}${choicesHTML()}${diagnosticHTML()}`;
}
function reflectionHTML(){
  if(state.phase==='lobby')return '<p class="reflection-intro">서로 다른 의견을 듣고 선택해보세요. 수익 대신 판단의 기준을 돌아봅니다.</p>';
  const result=state.reflection,complete=state.phase==='complete';
  if(result)return `<section class="reflection-result" tabindex="-1"><div class="eyebrow">${complete?'선택 탐색 완료':'선택 직후 피드백'} · ${state.decisions.length} / ${state.event_count}</div><h2>${esc(result.label)}</h2><p>${esc(result.feedback)}</p><div class="reflection-counter"><h3>반대편에서 살펴보면</h3><p>${esc(result.alternative)}</p></div><p class="muted">${result.reason_received?'기록한 이유도 선택 일지에서 함께 확인할 수 있어요. 아래 해석은 선택지에 대한 설명이며, 입력 이유를 분석한 결과는 아니에요.':'이유를 기록하지 않아, 고른 선택지에 대해서만 해석했어요.'}</p><h3>지금까지의 선택에서 드러난 기준</h3><ul>${state.reflection_summary.map(x=>`<li>${esc(x.label)} <strong>${x.count}회</strong></li>`).join('')}</ul><p class="reflection-limit">작성된 교육용 피드백 · LLM 생성 아님. ${state.decisions.length}개의 답변만으로 투자 성향을 확정하거나 수익을 예측할 수는 없어요.</p>${complete?'<button id="finish-reset" class="primary">다시 탐색하기</button>':`<button id="reflection-next" class="primary" ${busy?'disabled':''}>${state.decisions.length===state.event_count?'전체 선택 돌아보기':'다음 상황'}${icon('arrow-right')}</button>`}</section>`;
  return `<section class="reflection-context"><div class="eyebrow">상황 ${state.event_index+1} / ${state.event_count} · 투자 판단 탐색</div><h2>${esc(state.event.question||state.event.title)}</h2>${window.EventScene?.markup(state)||''}<p class="reflection-limit">가정 속에서 어떻게 대응할지 고르는 연습이에요. 실제 보유나 매매, 자산 변화는 발생하지 않아요.</p></section><label class="reflection-reason-label">어떤 점이 가장 중요했나요? <small>선택 사항</small><textarea class="reflection-reason" maxlength="400" placeholder="선택하기 전에 내 이유를 짧게 남겨보세요.">${esc(reason)}</textarea></label><div class="mentors">${mentorPanel('buffett')}${mentorPanel('shadow')}</div>${sourceHTML()}`;
}
function choicesHTML(){
  if(state.phase==='lobby')return '';
  const e=state.event,a=state.account,done=state.decisions.at(-1);
  if(state.phase==='debate'){
    const unlocked=state.seen.length===2&&state.mentor_job?.status==='ready'&&state.mentor_job?.result?.opposition?.passed;
  return `<section class="llm-controls"><p role="status">${esc(mentorProgressText())}</p><button type="button" data-generate ${busy||state.mentor_job?.status==='running'?'disabled':''}>${state.mentor_job?.result?'LLM 의견 다시 생성':'두 LLM 의견 생성'}</button></section><section class="choices"><div class="choice-head"><h3>당신의 선택</h3><span class="gate">멘토 확인 ${state.seen.length}/2 · ${unlocked?'선택 가능':'선택 잠김'}</span></div>${['A','B'].filter(k=>e.choices[k]).map(k=>{
      const c=e.choices[k];return `<label class="option ${!unlocked||!c.available?'disabled':''}"><input type="radio" name="choice" value="${k}" ${selected===k?'checked':''} ${!unlocked||busy||!c.available?'disabled':''}><span class="option-letter">${k}</span><span><strong>${esc(c.title)}</strong><small>${!c.available?esc(c.unavailable_reason):`${esc(assetName(c.symbol))} ${c.quantity}주 · 체결 기준 ${unitPrice(c.price)} · 수수료 $1.00`}</small></span></label>`;
    }).join('')}<textarea class="reason" maxlength="400" aria-label="선택 이유" placeholder="선택 이유 (선택 사항, 400자 이내)" ${!unlocked||busy?'disabled':''}>${esc(reason)}</textarea><button class="primary commit" id="commit" ${!unlocked||!selected||busy?'disabled':''}>${icon('check')}이 선택으로 진행</button></section>`;
  }
  const res=state.last_result;
  return `<section class="outcome"><div class="eyebrow">${state.phase==='complete'?'SEASON COMPLETE':'선택 기록'}</div><h3>${state.phase==='complete'?(state.season_mode==='demo'?'3가지 상황 시연 완료':`${state.end_day}거래일, 이번 시즌의 마침표`):esc(done?.choice)+' · '+esc(done?.title)}</h3>
  ${done?`<p>${esc(assetName(done.symbol))} ${done.side==='hold'?'수량 유지':`${done.quantity}주 ${done.side==='buy'?'매수':'매도'}`} · 가상 체결가 ${unitPrice(done.price)} · 수수료 ${cash(done.fee)}</p>`:''}
  <p class="trade-timing">D-${done?.day} 체결 → D-${state.day} 종가 평가 · 실현 손익 ${signed(a.realized_pnl)} · 평가 손익 ${signed(a.unrealized_pnl)}</p><div class="metric ${tone(a.total_pnl)}">${signed(a.total_pnl)} <small>시즌 누적 손익</small></div>
  ${res?`<p>직전 선택 이후 계좌 변화 <span class="${tone(res.account_change)}">${signed(res.account_change)}</span><br>같은 가격 경로에서 직전 거래를 하지 않았을 때와의 차이 <span class="${tone(res.choice_difference)}">${signed(res.choice_difference)}</span></p>`:''}
  <p class="muted">거래 수수료는 건당 $1입니다. 손익은 실제 보유 수량과 같은 미국 과거 가격 경로로 계산합니다. LLM의 의견이나 선택의 정답 여부가 가격을 바꾸지 않습니다.</p>
  ${state.phase!=='complete'?`<div class="next-tools"><button id="step" ${busy||auto?'disabled':''}>${icon('step-forward')}다음 거래일</button><button id="auto" class="primary" ${busy&&!auto?'disabled':''}>${icon(auto?'pause':'fast-forward')}${auto?'진행 멈추기':'다음 사건까지'}</button></div>`:'<button id="finish-reset" class="primary">'+icon('rotate-ccw')+'새 시즌</button>'}</section>`;
}
function render(){
  if(!state)return;
  const s=state,a=s.account,e=s.event,lobby=s.phase==='lobby',active=s.world.companies.find(c=>c.symbol===symbol),quote=active?.price||s.market[symbol].close;
  $('#market-subtitle').textContent=replaying()?'미국 과거 시장 재현 · 두 개의 관점':'가상 시장 · 두 개의 관점';
  $('.header-tools .fictional').textContent=s.market_context?.label||'가상 계좌 · 교육용';
  $('#market-footer').firstChild.textContent=replaying()?'지수는 실제 미국 과거 값, 종목은 미국 등락률 기반 가상 가격입니다. 가상 체결이며 실시간·투자 성과 검증 서비스가 아닙니다. ':'기존 가상 시즌입니다. 현재 저장의 가격은 미국 실제 등락률이 아니며, 새 시즌에서 과거 재현을 시작합니다. ';
  $('#app').setAttribute('aria-busy',String(busy));
  $('#app').innerHTML=`${marketContextHTML()}<section class="indices" aria-label="시장 지수">${s.world.indices.map(x=>`<div class="index"><span class="name">${esc(x.name)} <small>${esc(x.symbol)}</small></span><strong class="num">${Number(x.value).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})}</strong><span class="change ${tone(x.change)}">${x.change>=0?'+':''}${x.change.toFixed(2)}%</span></div>`).join('')}</section>
  <section class="event-band"><div class="event-copy"><div class="eyebrow">${lobby?esc(s.market_context?.label||'새 가상 시즌'):`사건 ${s.event_index+1} / ${s.event_count} · ${s.phase==='debate'?'의사결정 대기':s.phase==='complete'?'시즌 종료':'시장 진행'}`}</div><h2>${lobby?'두 멘토, 하나의 계좌. 선택은 당신에게.':esc(e.title)}</h2><p>${lobby?'한빛반도체 80주, 다온클라우드 60주, 미국500분산펀드 20주와 현금 $5,000. 가상 자산 $15,000으로 시작합니다.':esc(e.story?.happened||e.body)}</p></div><div class="event-meta"><span class="mono"><span class="status-dot"></span>${esc(dayLabel(s.day))}<br><small>${s.season_mode==='demo'?'시연 3상황':`시즌 ${s.end_day}거래일`}</small></span>${lobby?`<button id="enter" class="primary" ${busy?'disabled':''}>${icon('log-in')}접속하기</button>`:''}</div></section>
  <div class="workspace"><div class="market-column"><section class="chart-section"><div class="chart-toolbar"><div><div class="chart-title">${chartMode==='price'?esc(s.universe[symbol].name):'계좌 평가액'}</div><div class="chart-quote num">${cash(chartMode==='price'?quote:a.equity)}${chartMode==='price'&&active?`<small class="${tone(active.change)}">${active.change>=0?'+':''}${active.change.toFixed(2)}%</small>`:''}</div></div><div class="segmented" aria-label="차트 종류"><button data-chart="price" class="${chartMode==='price'?'active':''}">주가</button><button data-chart="equity" class="${chartMode==='equity'?'active':''}">내 자산</button></div></div><div class="chart-box"><canvas id="price-chart" aria-label="현재 시점까지 공개된 가상 가격 차트" role="img"></canvas></div><div class="chart-caption"><span>가상 달러 · ${chartMode==='price'?'일봉(막대 하나가 하루의 가격 움직임)':'종가 평가(거래가 끝난 가격으로 계산)'}</span><span>${chartMode==='price'&&s.history[0].day<0?'시작 전':dayLabel(0)} → ${dayLabel(s.day)}</span></div><div class="company-list">${s.world.companies.map(c=>`<button class="company ${symbol===c.symbol?'active':''}" data-symbol="${c.symbol}" aria-pressed="${symbol===c.symbol}"><span class="company-name">${esc(c.name)}<small>${c.symbol} · ${esc(c.sector)}</small></span><span class="num">${cash(c.price)}</span><span class="num company-change ${tone(c.change)}">${c.change>=0?'+':''}${c.change.toFixed(2)}%</span></button>`).join('')}</div></section>
  <section class="account"><div class="section-head"><h3>내 계좌</h3><small>차입 없음 · 실주문 없음</small></div><div class="account-totals"><div><span>총자산</span><strong class="num">${cash(a.equity)}</strong></div><div><span>누적 손익</span><strong class="num ${tone(a.total_pnl)}">${signed(a.total_pnl)}</strong></div><div><span>주문 가능 현금</span><strong class="num">${cash(a.cash)}</strong></div></div><div class="table-wrap"><table><thead><tr><th>보유 자산</th><th>수량</th><th>평가액</th><th>평가 손익</th></tr></thead><tbody>${a.positions.filter(p=>p.qty).map(p=>`<tr><td>${p.symbol}</td><td class="num">${p.qty}</td><td class="num">${cash(p.value)}</td><td class="num ${tone(p.unrealized_pnl)}">${signed(p.unrealized_pnl)}</td></tr>`).join('')}</tbody></table></div><small>실현 손익 ${signed(a.realized_pnl)} · 누적 수수료 ${cash(a.fees)}</small></section>
  ${newsHTML()}</div>
  <aside class="decision-column"><div class="section-head"><h3>멘토 라운지</h3><small>가치와 위험의 독립 분석</small></div><div class="studio"><canvas id="duel-studio" width="480" height="134" aria-label="가치 중심과 그림자 멘토의 도트 투자실"></canvas><span class="studio-tag">LUMEN INVESTMENT ROOM · ${lobby?'대기 중':'ON AIR'}</span></div>${sidebarDecisionHTML()}</aside></div>
  <section class="journal"><div class="section-head"><h3>선택 일지</h3><small>${s.decisions.length} / ${s.event_count}개의 결정</small></div>${s.decisions.length?s.decisions.map(r=>`<div class="journal-row"><span class="mono">${dayLabel(r.day)}</span><div><strong>${r.choice} · ${esc(r.title)}</strong><p>${esc(r.reason||'이유를 기록하지 않았습니다.')}</p><p>${r.mentor_acknowledgements.length}명의 멘토 의견 확인 · ${esc(r.side)} ${r.quantity}주</p></div><span class="num">선택 직후 ${cash(r.equity_after)}</span></div>`).join(''):'<p class="muted">아직 기록된 선택이 없습니다.</p>'}</section>`;
  // Keep the account and both decision gates intact while changing visual order.
  $('#app').insertAdjacentHTML('afterbegin',`<section class="portfolio-bar" aria-label="멘토와 내 자산"><div class="portfolio-mentor"><canvas width="48" height="60" data-portrait="buffett" aria-label="가치 중심 멘토"></canvas><div><small>나의 멘토</small><strong>가치 중심 멘토</strong><span>가치 투자 · 교육용 캐릭터</span></div></div><div class="portfolio-metric"><span>내 총자산</span><strong class="num">${cash(a.equity)}</strong></div><div class="portfolio-metric"><span>누적 손익</span><strong class="num ${tone(a.total_pnl)}">${signed(a.total_pnl)}</strong></div><div class="portfolio-metric"><span>보유 현금</span><strong class="num">${cash(a.cash)}</strong></div><div class="portfolio-day"><span>투자 여정</span><strong>${esc(dayLabel(s.day))}</strong><small>${s.decisions.length} / ${s.event_count} 결정</small></div></section>`);
  $('.chart-section').insertAdjacentHTML('afterend',heatmapHTML());
  $('#app').append($('.market-context'));
  if(s.experience==='reflection'){
    $('#market-subtitle').textContent='두 관점으로 알아보는 나의 투자 판단';
    $('.event-copy h2').textContent=lobby?'수익보다, 나의 판단을 알아보는 시간':s.phase==='debate'?'두 의견을 듣고 선택해보세요':'내 선택을 돌아보세요';
    $('.event-copy p').textContent='상황별 선택 → 즉시 피드백 → 판단 경향 돌아보기 · 실제 거래 없음';
    $('.portfolio-bar').classList.add('reflection-portfolio');
    $('.portfolio-day small').textContent=`${s.decisions.length} / ${s.event_count} 응답`;
    $('.event-meta .mono').innerHTML=`<strong>${s.decisions.length} / ${s.event_count}</strong><br><small>투자 판단 탐색</small>`;
    $('.account').hidden=true;
    $('.decision-column>.section-head h3').textContent='나의 투자 판단 탐색';
    $('.journal .section-head h3').textContent='나의 선택 기록';
    document.querySelectorAll('.journal-row').forEach((row,i)=>{row.querySelectorAll('p')[1].textContent=s.decisions[i].tendency;row.querySelector(':scope>.num').textContent='거래 없음';});
    $('#enter')?.replaceChildren(document.createTextNode('접속해서 시작하기'));
  }
  if(lobby){
    $('.event-copy').insertAdjacentHTML('beforeend',`<div class="season-config"><label>게임 구성<select id="season-mode">${activeMode==='demo'?'<option value="demo" selected>시연 3상황 · 실적 호재 / CEO 소문 / 시장 급락</option>':''}<option value="short" ${s.season_mode==='short'?'selected':''}>핵심 12사건 · 주주 상황 6개 포함</option><option value="full" ${s.season_mode==='full'?'selected':''}>전체 70사건 · 주주 상황 64개 모두 포함</option></select></label><label>이번 시즌 첫 주주 사건<select id="first-case">${caseCatalog.map(c=>`<option value="${esc(c.id)}">${esc(c.category)} · ${esc(c.title)}</option>`).join('')}</select></label><small id="season-help"></small></div>`);
    const configure=()=>{
      const demo=activeMode==='demo';
      $('#season-mode').closest('label').style.display=demo?'none':'';$('#first-case').disabled=demo;$('#first-case').closest('label').style.display=demo?'none':'';
      $('#season-help').textContent=demo?'실적 호재 → CEO 횡령 소문 → 시장 전체 급락. 세 번 선택하면 손익과 선택 성향을 확인합니다.':'모든 주주 상황은 실제 가상 계좌 거래와 같은 가격 경로에 연결됩니다.';
      $('#enter').textContent=demo?'3상황 시연 시작':'접속하기';
      $('.event-meta small').textContent=demo?'시연 3상황':'시즌 72거래일';
    };
    $('#season-mode').addEventListener('change',configure);configure();
  }
  if(s.season_mode==='demo'){
    $('#auto')?.remove();
    if($('#step'))$('#step').textContent='다음 시연 상황';
    if(s.phase==='complete')$('.outcome').insertAdjacentHTML('beforeend',`<div class="choice-profile"><strong>3번의 선택: ${esc(s.profile.label)}</strong><span>매수 ${s.profile.buy_count}회 · 매도 ${s.profile.sell_count}회</span><small>매수·매도 횟수 기준이며 손익은 성향 집계에서 제외합니다.</small></div>`);
  }
  $('.account').insertAdjacentHTML('beforeend',`<div class="choice-profile"><strong>${esc(s.profile.label)}</strong><span>매수 ${s.profile.buy_count}회 · 매도 ${s.profile.sell_count}회</span><small>매수=공격적 · 매도=수비적 · 동률은 판단 보류. 손익은 집계에서 제외합니다.</small></div>`);
  const chartTitle=$('.chart-title');
  const chartSection=$('.chart-section');
  chartSection.dataset.marketChart='main';
  if(chartMode==='price'&&window.MarketChart){
    $('.chart-box').insertAdjacentHTML('beforebegin',window.MarketChart.markup(true));
    $('.chart-box').insertAdjacentElement('afterend',$('.chart-section .market-chart-tools'));
    $('.chart-section').append($('.chart-section .chart-volume-origin'),$('.chart-section .chart-terms'));
  }
  document.querySelectorAll('.company[data-symbol]').forEach(button=>{
    const key=button.dataset.symbol,small=button.querySelector('small');
    small.textContent=replaying()?`가상 기업 · ${s.universe[key].benchmark} 등락률 기준`:'가상 기업';
  });

  const held=a.positions;
  $('.account tbody').innerHTML=held.map(p=>`<tr><td>${esc(p.name||assetName(p.symbol))}</td><td class="num">${p.qty}</td><td class="num">${cash(p.value)}</td><td class="num ${tone(p.unrealized_pnl)}">${signed(p.unrealized_pnl)}</td></tr>`).join('');
  document.querySelectorAll('.account tbody tr').forEach((row,i)=>{row.cells[0].textContent=held[i].name;});
  if(chartMode==='price'){
    const select=document.createElement('select');select.id='chart-symbol';select.setAttribute('aria-label','차트 자산');
    select.style.cssText='font:inherit;color:inherit;background:#151a17;border:1px solid #344137;border-radius:3px;max-width:100%;padding:3px 6px';
    select.innerHTML=Object.entries(s.universe).map(([key,v])=>`<option value="${key}" ${key===symbol?'selected':''}>${esc(v.name)}</option>`).join('');
    chartTitle.replaceChildren(select);select.addEventListener('change',()=>{symbol=select.value;render();});
  }
  if(s.experience==='reflection'&&!lobby){
    $('.workspace').prepend($('.decision-column'));
    $('.decision-column').classList.add('reflection-active');
    $('.event-band').hidden=true;
    const context=$('.reflection-context'),result=$('.reflection-result');
    const stage=document.createElement('div');stage.className='reflection-stage';
    const center=document.createElement('section');center.className='reflection-stage-center';
    const left=document.createElement('aside');left.className='reflection-stage-left';left.setAttribute('aria-label','가치 중심 의견과 선택');
    const right=document.createElement('aside');right.className='reflection-stage-right';right.setAttribute('aria-label','그림자 의견과 선택');
    if(context){
      const mentors=$('.decision-column .mentors');
      left.append(mentors.children[0]);right.append(mentors.children[0]);mentors.remove();
      const title=context.querySelector(':scope>h2');center.append(title,$('.chart-section'),context,$('.reflection-reason-label'));
    }else{
      left.innerHTML=mentorPanel('buffett',true);right.innerHTML=mentorPanel('shadow',true);
      center.append($('.chart-section'),result);
    }
    stage.append(left,center,right);$('.decision-column').prepend(stage);
    const chart=$('.chart-section');chart.insertAdjacentHTML('beforeend','<div class="reflection-chart-replay"><span>공개된 과거 구간 반복 재생 · 미래/실시간 아님</span><button type="button" id="reflection-replay" title="가격 흐름 다시 보기">'+icon('rotate-ccw')+'다시 재생</button><button type="button" id="reflection-pause" title="재생을 멈추고 현재 시점 보기">'+icon('pause')+'멈추기</button></div>');
    if(result){
      const chosen=s.decisions.at(-1),event=s.event;
      window.LocalLLM?.mount(result,chosen);
      result.querySelector('h2').insertAdjacentHTML('afterend',`<section class="situation-explainer" aria-label="현재 상황 설명표"><h3>어떤 상황에서 내린 선택인가요?</h3><dl><div><dt>상황</dt><dd>${esc(event.question||event.title)}</dd></div><div><dt>확인된 내용</dt><dd>${esc(event.facts.join(' · '))}</dd></div><div><dt>아직 모르는 점</dt><dd>${esc(event.story?.unknown||'앞으로의 가격과 투자 결과는 아직 알 수 없어요.')}</dd></div><div><dt>내 선택</dt><dd>${esc(chosen.choice)} · ${esc(chosen.title)}</dd></div><div><dt>내 이유</dt><dd>${esc(chosen.reason||'이유를 입력하지 않았어요.')}</dd></div></dl><p>선택에 대한 교육용 해설이에요. 실제 거래·수익 결과가 아닙니다.</p></section>`);
    }
  }
  window.EventDialog.update(s,{esc,cash,mentorPanel,sourceHTML,choicesHTML,situationHTML,diagnosticHTML,mentorQuestionHTML,busy});
  window.SeasonSummary.update(s,{esc,cash,signed,tone});updateModeButtons();
  if(s.phase==='complete')$('.outcome').insertAdjacentHTML('beforeend','<button type="button" id="show-summary" class="primary">전체 결과 다시 보기</button>');
  $('#show-summary')?.addEventListener('click',()=>window.SeasonSummary.open());
  window.lucide?.createIcons();window.DuelArt?.paint(s);drawChart();window.EventDialog.paintMarket();renderDiagnostic();renderCoaching();pollMentors();
  if(lobby&&chartMode==='price'){
    $('.chart-section').insertAdjacentHTML('beforeend',`<div class="lobby-market-playback"><span id="lobby-playback-status" role="status">과거 시장 흐름 · ${esc(dayLabel(s.day))}</span><button id="lobby-market-play" title="차트와 시장을 함께 다시 재생">${icon('play')}시장 흐름 재생</button><button id="lobby-market-stop" title="재생을 멈추고 현재 시점 보기">${icon('square')}현재로</button></div>`);
    const play=()=>window.MarketChart?.replay($('#price-chart'),{onFrame:(day,ended)=>paintLobbyMarket(s,day,ended)});
    $('#lobby-market-play').addEventListener('click',play);
    $('#lobby-market-stop').addEventListener('click',()=>window.MarketChart?.stopReplay($('#price-chart')));
    window.lucide?.createIcons();
    if(!matchMedia('(prefers-reduced-motion: reduce)').matches)play();
  }
  if(s.experience==='reflection'&&!lobby){
    $('#reflection-replay')?.addEventListener('click',()=>window.MarketChart?.replay($('#price-chart')));
    $('#reflection-pause')?.addEventListener('click',()=>window.MarketChart?.stopReplay($('#price-chart')));
    if(chartMode==='price'&&!matchMedia('(prefers-reduced-motion: reduce)').matches)window.MarketChart?.replay($('#price-chart'));
  }
  document.querySelectorAll('[data-mentor-question]').forEach(form=>{
    const field=form.querySelector('textarea');
    field.addEventListener('input',()=>{
      mentorQuestion=field.value;
      document.querySelectorAll('[data-mentor-question] textarea').forEach(other=>{if(other!==field)other.value=mentorQuestion;});
    });
    form.addEventListener('submit',event=>{
      event.preventDefault();
      const question=field.value.trim();
      if(!question){field.focus();return;}
      if(busy||state.mentor_job?.status==='running')return;
      act('mentors',{event_id:e.id,question,request_id:crypto.randomUUID()});
    });
  });
  document.querySelectorAll('[data-generate]').forEach(b=>b.addEventListener('click',()=>act('mentors',{event_id:e.id,question:mentorQuestion.trim(),request_id:crypto.randomUUID()})));
  $('#open-event')?.addEventListener('click',()=>window.EventDialog.reopen());
  $('#us-season')?.addEventListener('click',()=>$('#new-season').showModal());
  $('#enter')?.addEventListener('click',async()=>{await act('begin',{season_mode:$('#season-mode')?.value||'short',first_case_id:$('#first-case')?.value||'SH01'});if(state.experience==='reflection')$('.decision-column').scrollIntoView({block:'start'});});
  $('.reflection-reason')?.addEventListener('input',ev=>{reason=ev.target.value;requestId=null;});
  document.querySelectorAll('[data-reflect]').forEach(button=>button.addEventListener('click',async()=>{
    if(busy)return;requestId??=crypto.randomUUID();
    await act('choose',{event_id:e.id,choice:button.dataset.reflect,reason,request_id:requestId});
    $('.reflection-result')?.focus({preventScroll:true});$('.decision-column').scrollIntoView({block:'start'});
  }));
  $('#reflection-next')?.addEventListener('click',async()=>{await act('advance',{revision:s.revision});$('.decision-column').scrollIntoView({block:'start'});});
  document.querySelectorAll('[data-ack]').forEach(b=>b.addEventListener('click',()=>act('ack',{event_id:e.id,role:b.dataset.ack})));
  document.querySelectorAll('[data-symbol]').forEach(b=>b.addEventListener('click',()=>{symbol=b.dataset.symbol;chartMode='price';render();}));
  document.querySelectorAll('[data-chart]').forEach(b=>b.addEventListener('click',()=>{chartMode=b.dataset.chart;render();}));
  document.querySelectorAll('[name=choice]').forEach(x=>x.addEventListener('change',()=>{selected=x.value;requestId=null;$('#commit').disabled=false;}));
  $('.reason')?.addEventListener('input',ev=>{reason=ev.target.value;requestId=null;});
  $('#commit')?.addEventListener('click',()=>{requestId??=crypto.randomUUID();act('choose',{event_id:e.id,choice:selected,reason,request_id:requestId});});
  $('#step')?.addEventListener('click',()=>act('advance',{revision:s.revision}));
  $('#auto')?.addEventListener('click',()=>{if(auto){auto=false;render();}else{auto=true;runClock();}});
  $('#finish-reset')?.addEventListener('click',()=>$('#new-season').showModal());
}
function pollMentors(){
 clearTimeout(mentorTimer);if(state.phase!=='debate'||busy)return;
 if(state.mentor_job?.status==='not_requested')return;
 if(state.mentor_job?.status!=='running')return;
 const sid=state.id,event=state.event.id;
 mentorTimer=setTimeout(async()=>{try{const next=await api('session/'+sid,{},true);if(state.id===sid&&state.event?.id===event)adopt(next);}catch(e){notify(e.message);pollMentors();}},1800);
}
function paintLobbyMarket(snapshot,day,ended){
  const history=snapshot.history.filter(row=>row.day<=day),last=history.at(-1),prior=history.at(-2);
  if(!last)return;
  const changeFor=key=>{
    const value=last.bars?.[key]?.close,previous=prior?.bars?.[key]?.close;
    return value!==null&&value!==undefined&&Number(previous)>0?(Number(value)/Number(previous)-1)*100:null;
  };
  const caption=day<0?`시작 ${Math.abs(day)}거래일 전`:dayLabel(day);
  const status=$('#lobby-playback-status');if(status)status.textContent=`${$('#price-chart')?.dataset.replaying==='false'?'현재 시점 · 재생 정지':'과거 구간 반복 재생'} · ${caption} · 미래/실시간 아님`;
  const price=last.bars?.[symbol]?.close,change=changeFor(symbol),quote=$('.chart-quote');
  if(quote&&price!==undefined)quote.innerHTML=`${cash(price)}<small class="${change===null?'muted':tone(change)}">${change===null?'미확인':(change>=0?'+':'')+change.toFixed(2)+'%'}</small>`;
  document.querySelectorAll('.heatmap-tile').forEach(tile=>{
    const key=tile.dataset.symbol,change=changeFor(key);
    tile.style.setProperty('--tile-color',change===null?'#53616a':Math.abs(change)<.005?'#52616a':change>0?`hsl(151 35% ${Math.max(25,44-Math.abs(change)*2)}%)`:`hsl(356 43% ${Math.max(30,48-Math.abs(change)*2)}%)`);
    tile.querySelector('strong').textContent=change===null?'미확인':(change>=0?'+':'')+change.toFixed(2)+'%';
    tile.dataset.replayDay=day;
    tile.title=`${assetName(key)} · ${caption} · ${change===null?'미확인':change.toFixed(2)+'%'}`;
  });
  document.querySelectorAll('.indices .index').forEach((tile,i)=>{
    const series=snapshot.world.indices[i].series.filter(point=>point.day<=day),point=series.at(-1),previous=series.at(-2);
    const change=point&&Number(previous?.value)>0?(point.value/previous.value-1)*100:null;
    tile.querySelector('strong').textContent=point?Number(point.value).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2}):'미확인';
    const label=tile.querySelector('.change');label.className=`change ${change===null?'muted':tone(change)}`;label.textContent=change===null?'미확인':(change>=0?'+':'')+change.toFixed(2)+'%';tile.dataset.replayDay=day;
  });
  const map=$('.market-heatmap');map.dataset.replayDay=day;
  map.querySelector('.section-head small').textContent=`${caption} · 미국 과거 종목 등락 재현 · 타일 크기는 시가총액 아님`;
}
function heatmapHTML(){
  const groups=new Map();
  for(const company of state.world.companies){
    const sector=company.sector||'분산 투자';
    if(!groups.has(sector))groups.set(sector,[]);
    groups.get(sector).push(company);
  }
  return `<section class="market-heatmap" aria-label="가상 종목 등락 지도"><div class="section-head"><div><h3>시장을 한눈에</h3><small>게임 종목 · 전 거래일 대비 · 타일 크기는 시가총액이 아닙니다</small></div><div class="heatmap-legend"><span>하락</span><i></i><span>상승</span></div></div><div class="heatmap-groups">${[...groups].map(([sector,companies])=>`<div class="heatmap-sector" style="flex-grow:${companies.length}"><h4>${esc(sector)}</h4><div class="heatmap-tiles">${companies.map(c=>{
    const change=Number.isFinite(c.change)?c.change:null;
    const color=change===null?'#53616a':Math.abs(change)<.005?'#52616a':change>0?`hsl(151 35% ${Math.max(25,44-Math.abs(change)*2)}%)`:`hsl(356 43% ${Math.max(30,48-Math.abs(change)*2)}%)`;
    return `<button class="heatmap-tile ${symbol===c.symbol?'selected':''}" data-symbol="${esc(c.symbol)}" aria-pressed="${symbol===c.symbol}" style="--tile-color:${color}" title="${esc(c.name)} · ${change===null?'등락률 미확인':change.toFixed(2)+'%'}"><span>${esc(c.name)}</span><strong class="num">${change===null?'미확인':(change>=0?'+':'')+change.toFixed(2)+'%'}</strong><small>${esc(c.symbol)}</small></button>`;
  }).join('')}</div></div>`).join('')}</div></section>`;
}
function renderCoaching(){
  clearTimeout(coachingTimer);
  const target=$('#coaching-slot');if(!target)return;
  const opened=[...target.querySelectorAll('.llm-coaching')].flatMap(panel=>[...panel.querySelectorAll('details')].map((detail,index)=>detail.open?{role:panel.dataset.role,index}:null).filter(Boolean));
  target.innerHTML=window.DuelCoaching?.html(state,busy)||'';
  opened.forEach(item=>{const detail=target.querySelector(`[data-role="${item.role}"]`)?.querySelectorAll('details')[item.index];if(detail)detail.open=true;});
  window.lucide?.createIcons();
  document.querySelectorAll('[data-coach-role]').forEach(button=>button.addEventListener('click',()=>act('coach',{decision_id:state.decisions.at(-1).id,role:button.dataset.coachRole})));
  if(![state.coaching,state.shadow_coaching].some(job=>['queued','running'].includes(job?.status)))return;
  const sid=state.id,rid=state.decisions.at(-1)?.id;
  coachingTimer=setTimeout(async()=>{
    try{
      const next=await api('session/'+sid,{},true);
      if(state.id!==sid||state.decisions.at(-1)?.id!==rid)return;
      state.coaching=next.coaching;state.shadow_coaching=next.shadow_coaching;renderCoaching();
    }catch(e){target.innerHTML='<p class="down">피드백 상태를 가져오지 못했어요. 새로고침하면 저장된 결과를 다시 확인할 수 있어요.</p>';}
  },1500);
}
function renderDiagnostic(){
  const target=$('#diagnostic-result');if(!target)return;
  const job=state.diagnostics;
  if(!state.event){target.innerHTML='<p>접속 후 사건에서 요청할 수 있습니다.</p>';return;}
  if(job?.status==='pending'){target.innerHTML='<p role="status">로컬 연구 모델을 불러오고 판단 중…</p>';pollDiagnostic();return;}
  if(job?.status==='ready'){
    target.innerHTML=`<dl>${job.output.outputs.map(o=>`<div><dt>${o.role==='buffett'?'가치 중심 정책':'반대 정책'}</dt><dd>${esc(o.label)} <small>${esc(o.key)}</small></dd></div>`).join('')}</dl><p>실제 추론: ${esc(job.output.inference_at_kst)}<br>${esc(job.output.model_run)}<br>반대 결과 강제 없음 · 대사 생성 없음 · 가중치 학습 없음</p>`;return;
  }
  target.innerHTML=`${job?.status==='error'?`<p class="down">${esc(job.error)}</p>`:''}<button id="diagnose" ${state.phase!=='debate'?'disabled':''}>${icon('cpu')}${job?.status==='error'?'진단 다시 요청':'실험 AI 판단 보기'}</button>`;
  window.lucide?.createIcons();$('#diagnose')?.addEventListener('click',async()=>{
    $('#diagnose').disabled=true;try{state=window.DuelLanguage.present(await api('diagnose',{event_id:state.event.id}));renderDiagnostic();}catch(e){notify(e.message);renderDiagnostic();}
  });
}
function pollDiagnostic(){
  clearTimeout(diagTimer);const sid=state.id,event=state.event.id;
  diagTimer=setTimeout(async()=>{try{
    const next=await api('session/'+sid,{},true);
    if(state.id!==sid||state.event?.id!==event)return;
    state.diagnostics=next.diagnostics;renderDiagnostic();
  }catch(e){notify(e.message);}},1800);
}
async function runClock(){
  if(busy){auto=false;return;}
  while(auto&&['outcome','running'].includes(state.phase)){
    await act('advance',{revision:state.revision});
    if(!auto||state.phase!=='running')break;
    await new Promise(resolve=>setTimeout(resolve,450));
  }
  auto=false;render();
}
function drawChart(){
  const canvas=$('#price-chart');if(!canvas)return;
  if(chartMode==='price'&&window.MarketChart){
    window.MarketChart.mount(canvas,{history:state.history,day:state.day,symbol,name:assetName(symbol),replay:replaying()});return;
  }
  const width=Math.floor(canvas.clientWidth),height=Math.floor(canvas.clientHeight),dpr=devicePixelRatio||1;
  if(!width||!height)return;canvas.width=width*dpr;canvas.height=height*dpr;
  const ctx=canvas.getContext('2d');ctx.scale(dpr,dpr);ctx.fillStyle='#101612';ctx.fillRect(0,0,width,height);
  const rows=chartMode==='price'?state.history.slice(-50).map(r=>r.bars[symbol]):state.equity_history;
  const values=rows.flatMap(r=>chartMode==='price'?[+r.low,+r.high]:[+r.equity]);
  let low=Math.min(...values),high=Math.max(...values);const span=Math.max(high-low,high*.025);low-=span*.12;high+=span*.12;
  const left=8,right=width-70,top=14,bottom=height-22,y=v=>bottom-(v-low)/(high-low)*(bottom-top);
  ctx.font='10px Consolas';ctx.textAlign='left';
  for(let i=0;i<5;i++){const v=low+(high-low)*i/4,py=y(v);ctx.strokeStyle='#263229';ctx.beginPath();ctx.moveTo(left,py);ctx.lineTo(right,py);ctx.stroke();ctx.fillStyle='#8c9f93';ctx.fillText(v.toFixed(2),right+8,py+4);}
  const step=(right-left)/Math.max(rows.length,12);
  if(chartMode==='price')rows.forEach((r,i)=>{
    const x=left+step*(i+.5),up=+r.close>=+r.open;ctx.fillStyle=ctx.strokeStyle=up?'#46cf9d':'#f07c85';ctx.beginPath();ctx.moveTo(x,y(+r.high));ctx.lineTo(x,y(+r.low));ctx.stroke();ctx.fillRect(x-step*.3,Math.min(y(+r.open),y(+r.close)),Math.max(2,step*.6),Math.max(2,Math.abs(y(+r.open)-y(+r.close))));
  });else{ctx.strokeStyle='#e3be78';ctx.lineWidth=2;ctx.beginPath();rows.forEach((r,i)=>{const x=left+i*(right-left)/Math.max(rows.length-1,1);i?ctx.lineTo(x,y(+r.equity)):ctx.moveTo(x,y(+r.equity));});ctx.stroke();if(rows.length===1){ctx.fillStyle='#e3be78';ctx.fillRect(left,y(+rows[0].equity)-2,5,5);}}
  canvas.dataset.rendered='true';canvas.dataset.lastDay=state.day;canvas.dataset.bars=rows.length;
  const pixels=ctx.getImageData(0,0,canvas.width,canvas.height).data,colors=new Set();
  for(let i=0;i<pixels.length;i+=4)colors.add(`${pixels[i]},${pixels[i+1]},${pixels[i+2]}`);
  canvas.dataset.pixelColors=colors.size;
}
function updateModeButtons(){
  document.querySelectorAll('[data-mode]').forEach(button=>{
    button.setAttribute('aria-pressed',String(button.dataset.mode===activeMode));
    button.disabled=busy;button.onclick=()=>switchMode(button.dataset.mode);
  });
}
async function switchMode(mode){
  if(busy||mode===activeMode)return;
  auto=false;busy=true;clearTimeout(mentorTimer);window.SeasonSummary.close();updateModeButtons();
  const targetKey=modeKey(mode),sid=localStorage.getItem(targetKey);
  try{
    let resumed=null;
    if(sid){try{resumed=await api('session/'+sid,{},true);}catch(e){if(!/세이브/.test(e.message))throw e;}}
    if(resumed&&((mode==='demo')!==(resumed.season_mode==='demo'))){localStorage.setItem(targetKey+'-previous',sid);resumed=null;}
    const next=resumed||await api('new',{season_mode:mode==='demo'?'demo':'short'});
    activeMode=mode;KEY=targetKey;selected=null;reason='';requestId=null;
    history.replaceState(null,'',mode==='demo'?'/?demo=1':'/');
    adopt(next);
  }catch(e){notify(e.message);}
  finally{busy=false;render();}
}
async function init(){
  try{
    const runtimeResponse=await fetch('/api/model');
    if(!runtimeResponse.ok)throw new Error('모델 상태를 확인하지 못했습니다.');
    llmRuntime=await runtimeResponse.json();
    caseCatalog=await api('catalog',{},true);
    updateRuntimeLabel();
    sources=(await api('sources',{},true)).notes;
    const sid=localStorage.getItem(KEY);let resumed=null;
    if(sid){try{resumed=await api('session/'+sid,{},true);}catch(e){if(!/세이브/.test(e.message))throw e;localStorage.removeItem(KEY);}}
    adopt(resumed||await api('new'));
  }catch(e){$('#app').innerHTML='<div class="loading">거래소에 연결하지 못했습니다. 새로고침해 주세요.</div>';notify(e.message);}
}
$('#reset').addEventListener('click',()=>{auto=false;$('#new-season').showModal();});
$('#summary-restart').addEventListener('click',()=>{window.SeasonSummary.close();$('#new-season').showModal();});
$('#cancel-reset').addEventListener('click',()=>$('#new-season').close());
$('#confirm-reset').addEventListener('click',async()=>{if(busy)return;auto=false;clearTimeout(diagTimer);$('#new-season').close();await act('new');});
window.addEventListener('resize',()=>{drawChart();window.EventDialog.paintMarket();});
document.addEventListener('visibilitychange',()=>{
  if(document.hidden){auto=false;window.MarketChart?.stopReplay($('#price-chart'));}
  else if(!matchMedia('(prefers-reduced-motion: reduce)').matches){
    if($('#lobby-market-play'))$('#lobby-market-play').click();
    else if(chartMode==='price')$('#reflection-replay')?.click();
  }
});
init();
