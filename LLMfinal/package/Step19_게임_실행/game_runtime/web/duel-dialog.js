'use strict';
window.EventDialog=(()=>{
  const dialog=document.querySelector('#event-dialog'),scroll=document.querySelector('#event-scroll');
  const content=document.querySelector('#event-content'),heading=document.querySelector('#event-question');
  const questions={
    overnight:'보도만 확인된 급락, 보유 주식을 줄일까요?',
    tightening:'긴축 충격 속에서 WIDE를 더 살까요, 현금을 지킬까요?',
    cashflow:'필수 지출이 빠진 실적, 지금 투자해도 될까요?',
    damage:'고객 이탈이 확인됐다면, 기존 보유 판단을 바꿀까요?',
    capital:'매출은 늘어도 자본 수익성이 낮다면, 계속 보유할까요?',
    allocation:'마지막 자금, 분산에 둘까요 회복에 집중할까요?'
  };
  let key=null,dismissed=null,entranceTimer,pendingFocus=null,currentState=null;
  let replayTimer=null,replayDays=[],replayIndex=0,replayDay=null,replayPlaying=false;
  function pauseReplay(){clearTimeout(replayTimer);replayTimer=null;replayPlaying=false;updateReplayControls();}
  function updateReplayControls(){
    const status=content.querySelector('#replay-status'),button=content.querySelector('#replay-toggle');
    if(status)status.textContent=`${replayDay===null?'현재':replayDay<0?'시작 전':`D-${replayDay}`} · ${replayPlaying?'재생 중':replayIndex>=replayDays.length-1?'재생 완료':'일시정지'}`;
    if(button){button.textContent=replayPlaying?'일시정지':'재생';button.setAttribute('aria-pressed',String(replayPlaying));}
  }
  function tickReplay(){
    if(!dialog.open||document.hidden){pauseReplay();return;}
    replayDay=replayDays[replayIndex];paintMarket();updateReplayControls();
    if(replayIndex>=replayDays.length-1){pauseReplay();return;}
    replayTimer=setTimeout(()=>{replayIndex++;tickReplay();},650);
  }
  function playReplay(restart=false){
    pauseReplay();if(!replayDays.length)return;
    if(restart||replayIndex>=replayDays.length-1)replayIndex=0;
    replayPlaying=true;tickReplay();
  }
  const numeric=value=>value!==null&&value!==undefined&&value!==''&&Number.isFinite(Number(value));
  function marketRows(state){
    return (state.history||[]).filter(r=>r.day<=state.day&&r.bars?.[state.event.symbol]).slice(-32).map(r=>({day:r.day,...r.bars[state.event.symbol]}));
  }
  function paintMarket(){
    if(!dialog.open||!currentState)return;
    const canvas=content.querySelector('#scenario-chart');
    if(!canvas||typeof canvas.getContext!=='function')return;
    if(window.MarketChart){
      window.MarketChart.mount(canvas,{history:currentState.history,day:replayDay??currentState.day,symbol:currentState.event.symbol,name:currentState.universe?.[currentState.event.symbol]?.name,replay:currentState.market_context?.mode==='us_2022_v1'});
      return;
    }
    const rows=marketRows(currentState),width=Math.floor(canvas.clientWidth),height=Math.floor(canvas.clientHeight);
    if(!width||!height)return;
    const status=content.querySelector('.scenario-chart-status');
    if(!rows.length||rows.some(r=>['open','high','low','close'].some(k=>!numeric(r[k])))){
      canvas.dataset.status='unavailable';status.textContent='차트 자료 미확인';return;
    }
    status.textContent='';const dpr=Math.min(devicePixelRatio||1,2);canvas.width=width*dpr;canvas.height=height*dpr;
    const c=canvas.getContext('2d');c.scale(dpr,dpr);c.fillStyle='#101713';c.fillRect(0,0,width,height);
    let low=Math.min(...rows.map(r=>+r.low)),high=Math.max(...rows.map(r=>+r.high));
    const range=Math.max(high-low,Math.abs(high)*.03,.01);low-=range*.14;high+=range*.14;
    const right=width-62,top=12,bottom=height-18,y=v=>bottom-(v-low)/(high-low)*(bottom-top);
    c.font='10px Consolas';
    for(let i=0;i<4;i++){const value=low+(high-low)*i/3,py=y(value);c.strokeStyle='#2d3b31';c.beginPath();c.moveTo(5,py);c.lineTo(right,py);c.stroke();c.fillStyle='#9aaca0';c.fillText(value.toFixed(2),right+7,py+3);}
    const step=(right-5)/Math.max(rows.length,12);
    rows.forEach((r,i)=>{const x=5+step*(i+.5),prior=rows[i-1]?.close??r.open;
      c.fillStyle=c.strokeStyle=(+r.close===+r.open?+r.close>=+prior:+r.close>=+r.open)?'#46cf9d':'#f07c85';
      c.beginPath();c.moveTo(x,y(+r.high));c.lineTo(x,y(+r.low));c.stroke();
      c.fillRect(x-step*.3,Math.min(y(+r.open),y(+r.close)),Math.max(2,step*.6),Math.max(2,Math.abs(y(+r.close)-y(+r.open))));
    });
    const pixels=c.getImageData(0,0,canvas.width,canvas.height).data,colors=new Set();
    for(let i=0;i<pixels.length;i+=16)colors.add(`${pixels[i]},${pixels[i+1]},${pixels[i+2]}`);
    canvas.dataset.pixelColors=colors.size;canvas.dataset.lastDay=currentState.day;canvas.dataset.bars=rows.length;canvas.dataset.status='rendered';
  }
  function show(){
    if(!key||dialog.open)return;
    dismissed=null;dialog.showModal();document.body.classList.add('event-open');
    dialog.classList.add('event-entering');clearTimeout(entranceTimer);
    entranceTimer=setTimeout(()=>dialog.classList.remove('event-entering'),650);
    heading.focus({preventScroll:true});paintMarket();
  }
  function dismiss(){pauseReplay();dismissed=key;dialog.close();document.body.classList.remove('event-open');}
  document.addEventListener('visibilitychange',()=>{if(document.hidden)pauseReplay();});
  document.querySelector('#event-market').addEventListener('click',dismiss);
  dialog.addEventListener('cancel',event=>{event.preventDefault();dismiss();});
  dialog.addEventListener('close',()=>document.body.classList.toggle('event-open',dialog.open));
  return {
    reopen:show,
    paintMarket,
    marketRows,
    update(state,ui){
      currentState=state;
      if(state.phase!=='debate'||state.experience==='reflection'){
        pauseReplay();replayDay=null;
        key=null;dismissed=null;pendingFocus=null;content.replaceChildren();
        if(dialog.open)dialog.close();
        document.body.classList.remove('event-open');return;
      }
      const next=state.id+':'+state.event.id,fresh=key!==next,top=fresh?0:scroll.scrollTop;
      const focusRole=document.activeElement?.dataset?.ack;
      if(fresh){
        pauseReplay();key=next;dismissed=null;pendingFocus=null;
        replayDays=(state.history||[]).filter(r=>r.day<=state.day&&r.bars?.[state.event.symbol]).slice(-7).map(r=>r.day);
        replayIndex=replayDays.length-1;replayDay=null;
      }
      else if(focusRole)pendingFocus=focusRole;
      const e=state.event,a=state.account,esc=ui.esc;
      heading.textContent=e.question||questions[e.id]||'이 상황에서 어떤 선택을 하겠습니까?';
      document.querySelector('#event-sequence').textContent=`사건 ${String(state.event_index+1).padStart(2,'0')} / ${state.event_count} · D-${state.day}`;
      dialog.dataset.eventId=e.id;
      const indices=(state.world?.indices||[]).map(i=>`<div><span>${esc(i.name)}</span><strong class="num">${numeric(i.value)?Number(i.value).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2}):'미확인'}</strong><small class="${!numeric(i.change)?'muted':Number(i.change)>=0?'up':'down'}">${!numeric(i.change)?'변동 미확인':`${Number(i.change)>=0?'+':''}${Number(i.change).toFixed(2)}%`}</small></div>`).join('');
      const rows=marketRows(state),previous=rows.at(-2)?.close,price=state.market[e.symbol].close;
      const change=numeric(price)&&numeric(previous)&&Number(previous)>0?(Number(price)/Number(previous)-1)*100:null;
      const replay=state.market_context?.mode==='us_2022_v1',asset=state.universe?.[e.symbol];
      const marketHTML=`<section class="scenario-market" aria-label="현재 사건의 주가와 시장 지표"><div class="scenario-quote"><span>${esc(asset?.name||e.symbol)} <small>${esc(replay?asset?.benchmark+' 등락 기준':'가상 종목')}</small></span><div><strong class="num">${numeric(price)?ui.cash(price):'미확인'}</strong><span class="${change===null?'muted':change>=0?'up':'down'}">${change===null?'변동 미확인':`${change>=0?'+':''}${change.toFixed(2)}%`}</span></div></div>${ui.mentorQuestionHTML(true)}<div class="scenario-chart-wrap"><canvas id="scenario-chart" aria-label="현재 거래일까지의 가상 종목 가격" role="img"></canvas><span class="scenario-chart-status" role="status"></span></div><div class="scenario-market-caption"><span>${replay?'미국 등락 기반 가상 가격':'가상 가격'} · 일봉(막대 하나가 하루)</span><span>D-${state.day}</span></div><div class="scenario-indices">${indices}</div></section>`;
      content.innerHTML=`<div class="event-stage"><section class="stage-center"><div class="scenario-title"></div>${marketHTML}<section class="event-context"><div id="event-summary">${window.FictionalFinancials.markup(state,e.symbol)}</div></section></section>
      <aside class="stage-mentor stage-left" aria-label="가치 중심 멘토 의견">${ui.mentorPanel('buffett',true)}</aside><aside class="stage-mentor stage-right" aria-label="그림자 멘토 의견">${ui.mentorPanel('shadow',true)}</aside><section class="stage-choice">${ui.choicesHTML()}</section><div class="stage-foot">${ui.sourceHTML()}${ui.diagnosticHTML()}<div class="event-provenance">두 멘토 의견은 실제 로컬 LLM 생성입니다. 검토 전 출력이며 사실·근거와 대조해 주세요.</div></div></div>`;
      content.querySelector('.scenario-title').appendChild(heading);
      if(window.MarketChart){
        const market=content.querySelector('.scenario-market'),wrap=content.querySelector('.scenario-chart-wrap');
        market.dataset.marketChart='scenario';wrap.insertAdjacentHTML('beforebegin',window.MarketChart.markup());
        wrap.insertAdjacentHTML('afterend','<div class="scenario-replay"><div><strong>사건까지의 가격 흐름</strong><small>공개된 일봉 재생 · 장중 실시간 아님</small></div><span id="replay-status" role="status"></span><button type="button" id="replay-toggle">재생</button><button type="button" id="replay-restart" title="처음부터 다시 재생" aria-label="처음부터 다시 재생"><i data-lucide="rotate-ccw"></i></button></div>');
        content.querySelector('#replay-toggle').addEventListener('click',()=>replayPlaying?pauseReplay():playReplay());
        content.querySelector('#replay-restart').addEventListener('click',()=>playReplay(true));
        updateReplayControls();
      }
      const context=content.querySelector('.event-context');
      window.FictionalFinancials.mount(context.querySelector('#event-summary'),state,e.symbol);

      scroll.scrollTop=top;
      if(!dialog.open&&dismissed!==key)show();
      else if(dialog.open&&pendingFocus&&!ui.busy){
        const nextRole=['buffett','shadow'].find(role=>!state.seen.includes(role));
        content.querySelector(nextRole?`[data-ack="${nextRole}"]`:'input[name="choice"]:not(:disabled)')?.focus({preventScroll:true});
        pendingFocus=null;
      }
      if(fresh&&!matchMedia('(prefers-reduced-motion: reduce)').matches)playReplay(true);
    }
  };
})();
