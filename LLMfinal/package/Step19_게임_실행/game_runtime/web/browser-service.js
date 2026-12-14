'use strict';
// The hosted edition stores only this browser's choices. It does not imitate LLM inference.
(()=>{
 const nativeFetch=window.fetch.bind(window),clone=x=>structuredClone(x),key='investment-perspectives-llm-preview-v1';
 const data=nativeFetch('/game-data.json').then(r=>{if(!r.ok)throw Error('게임 자료를 불러오지 못했습니다.');return r.json();});
 let sessions={};try{sessions=JSON.parse(localStorage.getItem(key)||'{}');}catch{sessions={};}
 const persist=()=>localStorage.setItem(key,JSON.stringify(sessions));
 const get=id=>{if(!Object.hasOwn(sessions,id))throw Error('세이브를 찾을 수 없습니다.');return sessions[id];};
 const publicView=(record,bank)=>{
  const template=clone(record.phase==='lobby'?bank.lobby:bank.events[record.index]);
  Object.assign(template,{id:record.id,phase:record.phase,revision:record.revision,decisions:clone(record.decisions),reflection:clone(record.reflection),reflection_summary:[]});
  const counts=new Map();for(const r of record.decisions){const label=bank.priorities[r.event_id][r.choice==='A'?0:1];counts.set(label,(counts.get(label)||0)+1);}
  template.reflection_summary=[...counts].map(([label,count])=>({label,count}));
  return template;
 };
 const response=(status,value)=>new Response(JSON.stringify(value),{status,headers:{'Content-Type':'application/json'}});
 window.fetch=async(input,options={})=>{
  const url=new URL(typeof input==='string'?input:input.url,location.href);
  if(url.origin!==location.origin||!url.pathname.startsWith('/api/'))return nativeFetch(input,options);
  try{
   const bank=await data,path=url.pathname;
   if(path==='/api/model'){const h=await (await nativeFetch('/llm-preview/health',{cache:'no-store'})).json();return response(200,{status:h.ready?'ready':'loading',model:'Qwen3-4B · '+(h.adapter||'학습 및 준비 중'),experimental:true,offline:true,production_ready:false});}
   if(path==='/api/duel/sources')return response(200,{notes:bank.notes});
   if(path.startsWith('/api/duel/session/'))return response(200,publicView(get(path.split('/').at(-1)),bank));
   const v=JSON.parse(options.body||'{}');
   if(path==='/api/duel/new'){
    const id=crypto.randomUUID().replaceAll('-','');const r={id,index:0,phase:'lobby',revision:0,decisions:[],reflection:null};sessions[id]=r;persist();return response(201,publicView(r,bank));
   }
   const r=get(v.session_id);
   if(path==='/api/duel/begin'){if(r.phase==='lobby'){r.phase='debate';r.revision++;}}
   else if(path==='/api/duel/choose'){
    const event=bank.events[r.index].event;
    const old=r.decisions.find(x=>x.request_id===v.request_id);
    if(old){if(old.event_id!==v.event_id||old.choice!==v.choice||old.reason!==(v.reason||''))throw Error('같은 요청에 다른 선택을 보낼 수 없습니다.');return response(200,publicView(r,bank));}
    if(r.phase!=='debate'||event.id!==v.event_id||!['A','B'].includes(v.choice))throw Error('현재 상황의 선택이 필요합니다.');
    if(typeof v.request_id!=='string'||!/^[a-zA-Z0-9_-]{8,80}$/.test(v.request_id))throw Error('요청 ID 오류');
    const reason=v.reason??'';if(typeof reason!=='string'||reason.length>400)throw Error('이유는 400자 이내입니다.');
    const i=v.choice==='A'?0:1,[question,choices,labels,feedback]=bank.cases[event.id];
    r.decisions.push({id:crypto.randomUUID(),request_id:v.request_id,event_id:event.id,day:event.day,choice:v.choice,title:choices[i],reason,tendency:labels[i],side:'reflection',symbol:event.symbol,quantity:0,equity_after:'100.00',mentor_acknowledgements:[],created_at:new Date().toISOString()});
    r.reflection={choice:v.choice,label:labels[i],feedback:feedback[i],alternative:feedback[1-i],reason_received:!!reason.trim(),origin:'authored_educational_feedback_not_llm',financial_outcome:null};r.phase='outcome';r.revision++;
   }else if(path==='/api/duel/advance'){
    if(v.revision!==r.revision||r.phase!=='outcome')throw Error('최신 선택 결과에서 진행해 주세요.');
    if(r.index===bank.events.length-1)r.phase='complete';else{r.index++;r.phase='debate';r.reflection=null;}r.revision++;
   }else return response(400,{error:'이 체험판은 선택 탐색만 지원합니다. 실제 LLM·주문·계좌 연결은 없습니다.'});
   persist();return response(200,publicView(r,bank));
  }catch(e){return response(400,{error:e.message});}
 };
 addEventListener('DOMContentLoaded',()=>{const p=document.createElement('p');p.className='hosted-notice';p.textContent='비공개 연구 시연 · 기존 교육용 해설과 실제 LLM 분석을 구분합니다.';document.querySelector('header').after(p);});
})();
