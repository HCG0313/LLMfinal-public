'use strict';
(function(root){
  const scenes={
    overnight:{tag:'가격과 사업을 구분하기',steps:[
      {title:'가격이 움직였어요',icon:'chart',text:'차트에서 확인한 것은 이미 일어난 가격 변화예요. 가격이 내렸다고 회사의 사업도 같은 만큼 나빠졌다고 볼 수는 없어요.'},
      {title:'회사의 상태는 별도 확인',icon:'factory',text:'고객·이익·필수 지출 자료를 살펴봐야 해요. 확인할 자료가 없다면 빈칸을 추측으로 채우지 않아요.'},
      {title:'수량에 따라 영향이 달라져요',icon:'wallet',text:'계속 보유하면 이후 가격 변화도 받아요. 일부를 팔면 현금은 늘지만 반등에 참여하는 수량도 줄어요.'}]},
    tightening:{tag:'물가와 금리가 계좌에 닿는 과정',steps:[
      {title:'물가·금리 소식 도착',icon:'bank',text:'물가가 빠르게 오르면 중앙은행이 금리를 올릴 수 있어요. 물가 발표와 실제 금리 인상은 서로 다른 사건이에요.'},
      {title:'회사와 소비자의 부담',icon:'factory',text:'금리가 오르면 돈을 빌릴 때 내는 이자가 늘 수 있어요. 회사의 지출이 커지거나 소비가 줄면 미래 이익 기대도 달라질 수 있어요.'},
      {title:'가격 변화가 계좌에 반영',icon:'wallet',text:'기대가 바뀌면 주가도 움직일 수 있어요. 내 계좌에는 보유 수량만큼 반영돼요. 다만 이 소식만으로 하락 원인을 확정하지는 않아요.'}]},
    cashflow:{tag:'장부의 이익과 실제 남는 돈',steps:[
      {title:'이익 120, 비현금 비용 30',icon:'document',text:'장부상 이익과 그 시점에 현금이 나가지 않은 비용이 있어요. 이 둘을 합친 150이 모두 주주에게 남는 돈은 아니에요.'},
      {title:'사업에 꼭 필요한 지출',icon:'factory',text:'운영에 더 묶일 돈 20과 사업을 유지할 설비 지출을 빼야 해요. 지금은 유지 지출이 얼마인지 알려지지 않았어요.'},
      {title:'남는 돈은 아직 미확인',icon:'wallet',text:'모르는 지출을 0으로 넣으면 안 돼요. 정보를 더 확인할지, 불확실성을 감수할지가 이번 선택이에요.'}]},
    damage:{tag:'보유하던 이유가 달라졌을 때',steps:[
      {title:'고객 이탈이 확인됐어요',icon:'people',text:'이번 가상 기업 문제에서는 주요 고객이 떠났다는 자료가 확인됐어요. 단순한 주가 하락과 다른 정보예요.'},
      {title:'벌어들이는 비율이 감소',icon:'factory',text:'매출에서 본업 이익이 차지하는 비율의 가정이 19%에서 12%로 낮아졌어요. 고객을 붙잡는 힘을 다시 살펴봐야 해요.'},
      {title:'계속 보유할 근거 재점검',icon:'wallet',text:'회복을 기다릴지, 일부를 팔아 위험을 줄일지 선택해요. 회복은 아직 확인된 사실이 아니에요.'}]},
    capital:{tag:'성장과 좋은 투자는 같은 말일까요?',steps:[
      {title:'매출은 늘고 있어요',icon:'factory',text:'물건을 더 많이 팔아도 공장과 장비에 더 많은 돈이 들어가면 주주에게 남는 돈은 줄 수 있어요.'},
      {title:'새로 넣은 돈의 효율 감소',icon:'coins',text:'추가 자본 수익성의 가정이 18%에서 4%로 낮아졌어요. 넣은 돈에 비해 이익을 얼마나 내는지가 중요해요.'},
      {title:'확장 이후의 결과는 불확실',icon:'wallet',text:'효율이 회복될지 확인하거나 위험을 줄일 수 있어요. 매출 증가가 주가 상승을 보장하지는 않아요.'}]},
    allocation:{tag:'마지막 자금을 어디에 둘까요?',steps:[
      {title:'같은 돈, 다른 배분',icon:'coins',text:'여러 회사에 나누는 펀드와 한 회사의 회복에 더 투자하는 선택이 있어요.'},
      {title:'위험을 나누거나 집중',icon:'portfolio',text:'분산은 특정 회사 한 곳의 영향을 줄일 수 있어요. 집중은 그 회사가 잘돼도, 잘못돼도 영향을 더 크게 받아요.'},
      {title:'수익은 아직 정해지지 않음',icon:'wallet',text:'어느 쪽도 이익을 보장하지 않아요. 돈을 쓸 시점과 감당할 손실, 사업을 이해하는 정도를 함께 생각해요.'}]}
  };
  const fallback={tag:'선택 전에 확인할 것',steps:[{title:'사건 확인',icon:'document',text:'확인된 사실과 아직 모르는 것을 구분해요.'},{title:'사업에 미치는 영향',icon:'factory',text:'회사가 버는 돈과 꼭 써야 하는 돈이 어떻게 달라지는지 살펴봐요.'},{title:'내 계좌에 미치는 영향',icon:'wallet',text:'보유 수량과 현금에 따라 감수하는 위험이 달라져요.'}]};
  const getScene=id=>scenes[id]||fallback;
  function markup(id){
    const scene=getScene(id);
    return `<figure class="event-visual" data-storyboard="${Object.hasOwn(scenes,id)?id:'default'}"><div class="visual-heading"><h3>그림으로 보는 상황</h3><div class="visual-controls"><button type="button" data-visual="previous" title="이전 장면" aria-label="이전 장면"><i data-lucide="chevron-left"></i></button><button type="button" data-visual="play" title="설명 재생 또는 일시정지" aria-label="설명 일시정지"><i data-lucide="pause"></i></button><button type="button" data-visual="next" title="다음 장면" aria-label="다음 장면"><i data-lucide="chevron-right"></i></button><button type="button" data-visual="replay" title="그림 설명 다시 재생" aria-label="그림 설명 다시 재생"><i data-lucide="rotate-ccw"></i></button></div></div><div class="visual-topic">${scene.tag}</div><canvas width="576" height="152" role="img" aria-label="사건에서 회사와 계좌로 이어지는 영향"></canvas><div class="visual-steps" role="group" aria-label="그림 설명 단계">${scene.steps.map((s,i)=>`<button type="button" data-visual-step="${i}" aria-pressed="${i===0}"><span>${i+1}</span>${s.title}</button>`).join('')}</div><figcaption><strong class="visual-caption-title"></strong><p class="visual-caption-text"></p></figcaption><small class="visual-boundary">작동 원리를 설명한 그림 · 개별 등락의 원인 확정이나 미래 가격 예측 아님</small></figure>`;
  }
  const progress=new Map(),bound=new WeakSet();let current=null,raf=null;
  function reduced(){return root.matchMedia?.('(prefers-reduced-motion: reduce)').matches||false;}
  function mount(container,key){
    const el=container?.querySelector('[data-storyboard]');
    if(!el){current=null;if(raf)root.cancelAnimationFrame(raf);raf=null;return;}
    if(!progress.has(key))progress.set(key,{step:0,playing:!reduced(),elapsed:0,last:0,frame:0,phase:0});
    const state=progress.get(key),scene=getScene(el.dataset.storyboard);current={el,state,scene};
    if(!bound.has(el)){
      bound.add(el);
      const move=step=>{state.step=Math.max(0,Math.min(2,step));state.playing=false;state.elapsed=0;paint(el,state,scene);schedule();};
      el.querySelectorAll('[data-visual-step]').forEach(b=>b.addEventListener('click',()=>move(Number(b.dataset.visualStep))));
      el.querySelector('[data-visual="previous"]').addEventListener('click',()=>move(state.step-1));
      el.querySelector('[data-visual="next"]').addEventListener('click',()=>move(state.step+1));
      el.querySelector('[data-visual="play"]').addEventListener('click',()=>{state.playing=!state.playing;if(state.step===2&&state.elapsed===0&&state.playing)state.step=0;state.last=0;paint(el,state,scene);schedule();});
      el.querySelector('[data-visual="replay"]').addEventListener('click',()=>{Object.assign(state,{step:0,elapsed:0,last:0,playing:!reduced(),phase:0,painted:0});paint(el,state,scene);schedule();});
    }
    paint(el,state,scene);schedule();
  }
  function schedule(){if(!raf&&current?.state.playing&&!reduced())raf=root.requestAnimationFrame(tick);}
  function tick(time){
    raf=null;if(!current)return;
    const {el,state,scene}=current;
    if(!el.isConnected||!el.closest('dialog')?.open||document.hidden){state.last=0;return;}
    if(reduced()){state.playing=false;paint(el,state,scene);return;}
    const delta=state.last?Math.min(time-state.last,100):0;state.last=time;state.elapsed+=delta;state.phase+=delta;
    if(state.elapsed>=6000){state.elapsed=0;if(state.step<2)state.step++;else state.playing=false;}
    if(!state.painted||state.phase-state.painted>=90||!state.playing){state.frame++;state.painted=state.phase;paint(el,state,scene);}schedule();
  }
  const rect=(c,x,y,w,h,color)=>{c.fillStyle=color;c.fillRect(x,y,w,h);};
  function building(c,x,y,bank=false){
    rect(c,x+3,y+15,58,43,'#4d786e');rect(c,x,y+11,64,7,'#acd0bd');rect(c,x+9,y+3,46,8,'#d6bd77');
    for(let i=0;i<3;i++){rect(c,x+9+i*18,y+23,9,31,'#c8d4ba');rect(c,x+11+i*18,y+25,3,26,'#88a999');}
    rect(c,x-2,y+57,68,6,'#d2bc82');
    if(!bank){rect(c,x+5,y-4,10,17,'#75988b');rect(c,x+10,y+20,46,33,'#527c70');for(let i=0;i<3;i++)rect(c,x+14+i*15,y+27,8,10,'#d9d5a1');rect(c,x+31,y+43,12,14,'#223f37');}
  }
  function icon(c,kind,x,y,active){
    c.globalAlpha=active?1:.5;
    if(kind==='bank'||kind==='factory')building(c,x,y,kind==='bank');
    else if(kind==='wallet'){
      rect(c,x+1,y+23,65,40,'#537b9c');rect(c,x+5,y+17,56,8,'#b8c5bf');rect(c,x+47,y+36,23,17,'#bdd0de');rect(c,x+53,y+41,5,5,'#45677f');
      rect(c,x+16,y+3,20,17,'#dfc269');rect(c,x+20,y+6,12,10,'#f4de9b');
    }else if(kind==='document'||kind==='chart'){
      rect(c,x+7,y+4,50,59,'#c6d5ce');rect(c,x+12,y+10,40,47,'#213d35');
      if(kind==='document'){for(let i=0;i<4;i++)rect(c,x+17,y+17+i*9,30-i*3,3,'#d3e1d8');rect(c,x+33,y+45,15,5,'#e0c675');}
      else for(let i=0;i<5;i++){const h=[14,26,19,34,22][i];rect(c,x+17+i*6,y+50-h,3,h,i%2?'#f07c85':'#46cf9d');}
    }else if(kind==='coins'){
      for(let i=0;i<3;i++)for(let j=0;j<3-i;j++){rect(c,x+4+i*22,y+49-j*13,20,10,'#e2c36c');rect(c,x+7+i*22,y+51-j*13,14,4,'#fae3a3');}
    }else if(kind==='people'){
      for(let i=0;i<3;i++){rect(c,x+2+i*23,y+11,15,15,'#d0b195');rect(c,x+i*23,y+29,19,27,i===2?'#a2687a':'#688f89');}
    }else{
      for(let i=0;i<4;i++){const xx=x+(i%2)*34,yy=y+Math.floor(i/2)*32;rect(c,xx,yy,28,27,['#5b8e7b','#7297ae','#b89b5a','#a4778e'][i]);rect(c,xx+6,yy+7,5,5,'#e0e8da');rect(c,xx+17,yy+7,5,5,'#e0e8da');}
    }
    c.globalAlpha=1;
  }
  function paint(el,state,scene){
    const canvas=el.querySelector('canvas'),c=canvas.getContext('2d');c.imageSmoothingEnabled=false;
    c.clearRect(0,0,576,152);rect(c,0,0,576,152,'#12221b');
    for(let i=0;i<3;i++){
      const x=64+i*192,active=i===state.step;
      rect(c,x-30,119,124,2,active?'#d7c47d':'#344a3e');icon(c,scene.steps[i].icon,x,33,i<=state.step);
      c.fillStyle=active?'#e9ddae':'#90a89b';c.font='12px "Malgun Gothic", sans-serif';c.textAlign='center';c.fillText(['사건','회사·시장','내 계좌'][i],x+32,142);
      if(i<2){
        const start=x+78,end=x+176;c.fillStyle='#4b6556';c.fillRect(start,69,end-start,2);
        c.fillRect(end-5,65,5,10);
        if(i<=state.step){const offset=reduced()?45:(state.phase/25)%Math.max(1,end-start-8);rect(c,start+offset,66,7,7,'#dfc874');}
      }
    }
    c.textAlign='left';
    el.querySelector('.visual-caption-title').textContent=scene.steps[state.step].title;
    el.querySelector('.visual-caption-text').textContent=scene.steps[state.step].text;
    el.querySelectorAll('[data-visual-step]').forEach(b=>b.setAttribute('aria-pressed',String(Number(b.dataset.visualStep)===state.step)));
    const play=el.querySelector('[data-visual="play"]');play.setAttribute('aria-label',state.playing?'설명 일시정지':'설명 재생');play.title=state.playing?'설명 일시정지':'설명 재생';
    if(el.dataset.playing!==String(state.playing)){
      play.innerHTML=`<i data-lucide="${state.playing?'pause':'play'}"></i>`;root.lucide?.createIcons({root:play});
    }
    play.disabled=reduced();
    el.querySelector('[data-visual="previous"]').disabled=state.step===0;el.querySelector('[data-visual="next"]').disabled=state.step===2;
    Object.assign(el.dataset,{playing:state.playing,step:state.step,frame:state.frame});
    canvas.setAttribute('aria-label',`${scene.tag}. ${state.step+1}단계: ${scene.steps[state.step].title}. ${scene.steps[state.step].text}`);
    const pixels=c.getImageData(0,0,576,152).data,colors=new Set();for(let i=0;i<pixels.length;i+=16)colors.add(`${pixels[i]},${pixels[i+1]},${pixels[i+2]}`);
    Object.assign(canvas.dataset,{pixelColors:colors.size,animationFrame:state.frame,step:state.step});
  }
  const api={getScene,markup,mount};if(typeof module!=='undefined')module.exports=api;else root.EventVisual=api;
})(typeof window==='undefined'?{}:window);
