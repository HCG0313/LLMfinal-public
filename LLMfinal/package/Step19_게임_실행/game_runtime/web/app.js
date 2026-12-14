'use strict';
const $=id=>document.getElementById(id);
const usd=n=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(Number(n));
let session=null,modelState='loading',chapters=[],notes=[],viewKey='',polling=false,toastTimer;
const icons=()=>window.lucide?.createIcons();
function node(tag,text,className){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(className)e.className=className;return e}
function notify(message){$('errorToast').textContent=message;$('errorToast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('errorToast').hidden=true,6500)}
async function api(path,body){const res=await fetch(path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const data=await res.json();if(!res.ok)throw Error(data.error||'요청에 실패했습니다.');return data}
function storageGet(){try{return localStorage.getItem('investor-king-session-v1')}catch{return null}}
function storageSet(id){try{localStorage.setItem('investor-king-session-v1',id)}catch{notify('브라우저 저장이 차단되어 새로고침 시 이어하기가 어려울 수 있습니다.')}}
function readySubmit(){const selected=document.querySelector('input[name="choice"]:checked');$('submitBtn').disabled=!session||modelState!=='ready'||!selected||$('reason').value.trim().length<5||session.phase!=='deciding'}
function readyNext(){const r=session?.last_decision;$('nextBtn').disabled=!r||['queued','running'].includes(r.mentor_status)||$('revision').value.trim().length<5}
async function modelPoll(){try{const m=await api('/api/model');modelState=m.status;$('modelStatus').textContent=m.status==='ready'?'로컬 LLM 연결됨':m.status==='loading'?'로컬 LLM 로딩 중':'모델 연결 오류';$('modelStatus').classList.toggle('ready',m.status==='ready');readySubmit();if(m.status==='loading')setTimeout(modelPoll,2000);if(m.status==='error')notify(m.error)}catch{$('modelStatus').textContent='서버 연결 끊김';modelState='error';readySubmit();setTimeout(modelPoll,4000)}}
function render(){
 if(!session)return;
 const c=session.scenario,last=session.last_decision,newKey=session.stage_index+':'+session.phase+':'+(last?.id||'');
 $('equity').textContent=usd(session.equity);$('cash').textContent=usd(session.cash);
 const change=Number(session.change);$('accountChange').textContent=(change>=0?'+':'−')+usd(Math.abs(change))+' · 가상 평가 변동';
 $('accountChange').style.color=change<0?'var(--berry)':'var(--mint)';
 $('holdings').replaceChildren();
 for(const [key,name] of Object.entries(session.symbols)){
  const row=node('div',undefined,'holding-row'),top=node('div',undefined,'holding-top');top.append(node('strong',key),node('span',session.holdings[key]+'주'));
  const sub=node('div',undefined,'holding-sub');sub.append(node('span',name),node('span',usd(session.prices[key])));
  const bar=node('div',undefined,'allocation'),fill=node('span');fill.style.width=(Number(session.holdings[key])*Number(session.prices[key])/Number(session.equity)*100)+'%';bar.append(fill);row.append(top,sub,bar);$('holdings').append(row)
 }
 $('progressText').textContent=Math.min(session.stage_index+1,6)+' / 6';$('chapterList').replaceChildren();
 chapters.forEach((c,i)=>{const li=node('li',undefined,i<session.stage_index?'done':i===session.stage_index?'current':'');li.append(node('span',i<session.stage_index?'✓':String(i+1).padStart(2,'0')),node('div',c.chapter));$('chapterList').append(li)});
 $('season').textContent=session.phase==='finished'?'시즌 01 · 기록을 남겼습니다':c.season;window.GameArt.set(c);
 $('sceneCaption').textContent=session.phase==='finished'?'첫 시즌이 끝났습니다. 당신의 선택 이유가 노트에 남았어요.':session.phase==='feedback'?'다음 자료가 도착했습니다. 선택의 이유를 다시 읽어 봅니다.':'책상 앞에 앉았습니다. 새로운 질문이 도착했어요.';
 $('decisionView').parentElement.hidden=session.phase==='finished';$('ending').hidden=session.phase!=='finished';
 if(session.phase==='finished'){renderEnding();viewKey=newKey;return}
 if(newKey!==viewKey){
  $('chapterNo').textContent='CHAPTER '+String(session.stage_index+1).padStart(2,'0');$('caseTitle').textContent=c.title;$('story').textContent=c.story;$('question').textContent=c.question;
  $('facts').replaceChildren(...c.facts.map(([a,b])=>{const e=node('div');e.append(node('div',a,'fact-label'),node('div',b,'fact-value'));return e}));
  $('choiceForm').hidden=session.phase!=='deciding';$('feedbackSection').hidden=session.phase!=='feedback';
  if(session.phase==='deciding'){
   $('choices').replaceChildren();c.choices.forEach((choice,i)=>{
    const label=node('label',undefined,'choice'),radio=document.createElement('input');radio.type='radio';radio.name='choice';radio.value=choice.id;radio.required=true;radio.addEventListener('change',readySubmit);
    const content=node('span',undefined,'choice-content'),action=choice.action;
    let effect='수량 변화 없음 · 이유를 기록합니다';
    if(action.symbol){effect=`${action.symbol} ${Math.abs(action.quantity)}주 ${action.quantity>0?'가상 매수':'가상 매도'} · 비용 $1.00`;if(action.quantity<0&&session.holdings[action.symbol]<-action.quantity){radio.disabled=true;effect='보유 수량이 부족합니다'}}
    content.append(node('span',choice.label,'choice-label'),node('span',effect,'choice-effect'));label.append(radio,content);$('choices').append(label)
   });$('reason').value='';$('reasonCount').textContent='0 / 600';
  }else{
   $('chosenLabel').textContent=last.choice_label;$('chosenReason').textContent=last.reason;
   $('tradeReceipt').textContent=last.trade?`${last.trade.symbol} ${Math.abs(last.trade.quantity)}주 ${last.trade.quantity>0?'가상 매수':'가상 매도'} · 가격 ${usd(last.trade.price)} · 비용 ${usd(last.trade.fee)}`:'가상 계좌 수량을 유지했습니다.';
   $('newEvidence').textContent=c.new_evidence;$('revision').value=last.revision||'';
   $('nextBtn').textContent=session.stage_index===5?'시즌 마무리':'다음 사건';
  }
  viewKey=newKey;
 }
 renderMentor();readySubmit();readyNext();icons();
 if(last&&['queued','running'].includes(last.mentor_status))startPoll();
}
function renderMentor(){
 const box=$('mentorResult');box.replaceChildren();const r=session.last_decision;
 $('mentorEmpty').hidden=session.phase==='feedback';if(session.phase!=='feedback')return;
 const state=node('div',undefined,'generation-state');box.append(state);
 if(['queued','running'].includes(r.mentor_status)){
  state.append(node('h4',r.mentor_status==='queued'?'생성 순서를 기다리는 중':'가치 중심 LLM이 답변을 생성하는 중'));
  const bars=node('div',undefined,'loading-bars');bars.append(node('span'),node('span'),node('span'));state.append(bars,node('p','이 컴퓨터의 모델에서 처리하고 있습니다. 선택과 거래는 이미 한 번 기록되었습니다.'));return;
 }
 if(r.mentor_status==='error'){
  state.append(node('h4','생성을 완료하지 못했습니다.'),node('p',r.mentor_error));const retry=node('button','같은 선택으로 다시 요청','secondary-btn');retry.style.marginTop='15px';retry.onclick=async()=>{retry.disabled=true;try{session=await api('/api/retry',{session_id:session.id});render()}catch(e){notify(e.message);retry.disabled=false}};state.append(retry);return;
 }
 const out=r.model_output;if(!out)return;
 state.append(node('h4','초안 생성 완료 · 의미 검토 대기'),node('p','아래 자료는 검색된 근거입니다. 모델 생성문은 오류 가능성이 있어 정상 멘토 피드백으로 승인되지 않았습니다.'));
 const meta=node('div',`Qwen 0.5B + Buffett LoRA v3\n로컬 CPU · ${out.elapsed_seconds}초 · ${out.generated_tokens}토큰`,'generation-meta');meta.style.whiteSpace='pre-line';state.append(meta);
 const list=node('div',undefined,'source-list');
 out.retrieved_notes.forEach(n=>{const item=node('div',undefined,'source-item');item.append(node('span',n.id,'source-code'),node('p',n.statement));if(n.source_url){const a=node('a',n.source_id);a.href=n.source_url;a.target='_blank';a.rel='noopener noreferrer';item.append(a)}list.append(item)});state.append(list);
 const details=node('details',undefined,'raw-disclosure');details.append(node('summary','미검토 LLM 원문 보기'));
 details.append(node('p','교육용 실험 출력입니다. 잘못된 판단·출처 귀속이 포함될 수 있으며 투자 조언이 아닙니다.','raw-warning'),node('pre',out.raw_answer,'raw-text'));
 const diagnostics=out.validation.checks_passed?'형식·참조 ID 점검 통과 / 의미 정확성은 미검증':'형식·참조 점검 미충족 / 의미 정확성은 미검증';details.append(node('p',diagnostics,'generation-meta'));state.append(details);
}
function startPoll(){if(polling)return;polling=true;setTimeout(async()=>{try{session=await api('/api/session/'+session.id);render()}catch(e){notify(e.message)}finally{polling=false;if(session.phase==='feedback'&&['queued','running'].includes(session.last_decision.mentor_status))startPoll()}},1600)}
function journalEntry(r,i){const div=node('section',undefined,'journal-entry');div.append(node('h3',String(i+1).padStart(2,'0')+' · '+r.chapter),node('p',r.choice_label),node('span','처음의 이유','journal-label'),node('p',r.reason),node('span','새 자료를 본 뒤','journal-label'),node('p',r.revision||'아직 기록하지 않았습니다.'));return div}
function renderEnding(){
 $('endingStats').replaceChildren();for(const [value,label] of [[session.decisions.length+'회','선택과 이유 기록'],[session.decisions.filter(r=>r.revision).length+'회','판단의 수정·유지 기록'],[usd(session.equity),'마지막 가상 평가액 · 실력 점수 아님']]){const d=node('div');d.append(node('strong',value),node('span',label));$('endingStats').append(d)}
 $('endingJournal').replaceChildren(...session.decisions.map(journalEntry));
}
function openDrawer(title,eyebrow){$('drawerTitle').textContent=title;$('drawerEyebrow').textContent=eyebrow;$('drawerBody').replaceChildren();$('drawer').showModal()}
$('evidenceBtn').onclick=()=>{
 openDrawer('근거 서랍','REVIEWED SOURCE NOTES');
 $('drawerBody').append(node('p','현재 검토된 공개 자료입니다. 당시 시점의 정보만 재현한 역사 시뮬레이션은 아닙니다.','muted'));
 const ids=session.scenario.topic_ids;
 notes.filter(n=>ids.includes(n.id)).forEach(n=>{const d=node('section',undefined,'evidence-card');d.append(node('h3',n.id+' · '+(n.kind==='system_policy_not_investor_statement'?'게임의 학습 원칙':'공개 자료 기반 정리')),node('p',n.statement));
  if(n.source_url){const a=node('a',`${n.source_id} · 원문 ${n.line_start}–${n.line_end}줄`);a.href=n.source_url;a.target='_blank';a.rel='noopener noreferrer';d.append(a)}else d.append(node('span','투자자의 실제 인용이 아닌 게임 정책','muted'));$('drawerBody').append(d)});
};
$('journalBtn').onclick=()=>{openDrawer('나의 복기 노트','SEASON 01 JOURNAL');if(!session.decisions.length)$('drawerBody').append(node('p','아직 기록한 선택이 없습니다.','muted'));else $('drawerBody').append(...session.decisions.map(journalEntry))};
$('closeDrawer').onclick=()=>$('drawer').close();$('drawer').onclick=e=>{if(e.target===$('drawer'))$('drawer').close()};
$('restartBtn').onclick=$('newSeasonBtn').onclick=()=>$('restartDialog').showModal();$('cancelRestart').onclick=()=>$('restartDialog').close();
$('confirmRestart').onclick=async()=>{try{session=await api('/api/session',{});storageSet(session.id);viewKey='';$('restartDialog').close();render();window.scrollTo({top:0,behavior:'smooth'})}catch(e){notify(e.message)}};
$('reason').addEventListener('input',()=>{$('reasonCount').textContent=$('reason').value.length+' / 600';readySubmit()});$('revision').addEventListener('input',readyNext);
$('choiceForm').onsubmit=async e=>{e.preventDefault();if($('submitBtn').disabled)return;const choice=document.querySelector('input[name="choice"]:checked');$('submitBtn').disabled=true;
 try{session=await api('/api/choice',{session_id:session.id,choice:choice.value,reason:$('reason').value});render();if(innerWidth<=1100)$('mentorPanel').scrollIntoView({behavior:'smooth',block:'start'})}catch(e){notify(e.message);readySubmit()}};
$('nextBtn').onclick=async()=>{$('nextBtn').disabled=true;try{session=await api('/api/next',{session_id:session.id,revision:$('revision').value});render();$('caseTitle').scrollIntoView({behavior:'smooth',block:'start'})}catch(e){notify(e.message);readyNext()}};
$('exportBtn').onclick=()=>{const blob=new Blob([JSON.stringify(session,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),a=node('a');a.href=url;a.download='투자왕_시즌기록_'+session.id.slice(0,8)+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
async function init(){icons();modelPoll();try{
 const [cases,evidence]=await Promise.all([api('/api/cases'),api('/api/evidence')]);chapters=cases.chapters;notes=evidence.notes;
 const id=storageGet();if(id){try{session=await api('/api/session/'+id)}catch(e){if(!e.message.includes('찾을 수'))throw e;notify('이전 세이브를 찾을 수 없어 새 시즌을 시작합니다.')}}
 if(!session)session=await api('/api/session',{});storageSet(session.id);render();
 }catch(e){notify(e.message)}}
init();
