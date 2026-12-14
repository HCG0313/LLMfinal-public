'use strict';
(function(root){
  const valid=x=>x!==null&&x!==undefined&&x!==''&&Number.isFinite(Number(x));
  const day=n=>n<0?'시작 전':`D-${n}`;
  const number=x=>valid(x)?Number(x).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2}):'미확인';
  const volume=x=>!valid(x)?'미확인':Number(x)>=1e6?(Number(x)/1e6).toFixed(1)+'M':Number(x)>=1e3?(Number(x)/1e3).toFixed(1)+'K':String(x);
  function average(rows,index,size){
    if(index+1<size)return null;
    const values=rows.slice(index-size+1,index+1).map(r=>r.close);
    return values.every(valid)?values.reduce((sum,x)=>sum+Number(x),0)/size:null;
  }
  function prepare(history,currentDay,symbol,count=60){
    const past=history.filter(r=>r.day<=currentDay&&r.bars?.[symbol]).map(r=>({...r.bars[symbol],day:r.day}));
    const all=past.map((r,i)=>({...r,ma5:average(past,i,5),ma20:average(past,i,20),previous:i?past[i-1].close:null}));
    return count==='all'?all:all.slice(-Number(count));
  }
  function markup(main=false){
    if(main)return `<div class="chart-readout" aria-live="off"></div><div class="market-chart-tools"><div class="chart-range" role="group" aria-label="차트 표시 범위">${[5,20,60,'all'].map(n=>`<button type="button" data-range="${n}" aria-pressed="${n===60}">${n==='all'?'전체':n+'일'}</button>`).join('')}</div><div class="chart-display" role="group" aria-label="차트 모양"><button data-plot="line" aria-pressed="true" title="종가를 연결한 선 차트" aria-label="선 차트"><i data-lucide="chart-line"></i></button><button data-plot="candles" aria-pressed="false" title="하루의 시가·고가·저가·종가" aria-label="캔들 차트"><i data-lucide="chart-candlestick"></i></button></div><details class="chart-settings"><summary>보조지표</summary><label><input type="checkbox" data-ma="5">5일 평균</label><label><input type="checkbox" data-ma="20">20일 평균</label></details></div><div class="chart-volume-origin"></div><details class="chart-terms"><summary>차트 정보</summary><p>선은 하루의 마지막 가격인 종가를 연결합니다. 빨강은 상승, 파랑은 하락입니다. 캔들 색은 시가와 종가를 비교하고, 선 색은 전 거래일 종가와 비교합니다. 막대는 실제 기준 종목의 거래량이며 미래 시세는 포함하지 않습니다.</p></details>`;
    return `<div class="market-chart-tools"><div class="chart-range" role="group" aria-label="차트 표시 범위">${[20,60,'all'].map(n=>`<button type="button" data-range="${n}" aria-pressed="${n===60}">${n==='all'?'전체':n+'일'}</button>`).join('')}</div><div class="chart-averages"><label title="최근 5거래일 종가의 평균"><input type="checkbox" data-ma="5" checked><span class="ma-swatch ma-five"></span>5일 평균</label><label title="최근 20거래일 종가의 평균"><input type="checkbox" data-ma="20" checked><span class="ma-swatch ma-twenty"></span>20일 평균</label></div></div><div class="chart-readout" aria-live="off"></div><div class="chart-volume-origin"></div><details class="chart-terms"><summary>차트 용어</summary><p>시가: 하루의 첫 가격. 고가·저가: 그날 가장 높고 낮았던 가격. 종가: 하루의 마지막 가격. 초록 캔들은 종가가 시가 이상, 빨강 캔들은 시가보다 낮아요. 전일 대비 등락과는 기준이 달라요. 평균선은 지난 종가의 평균이며 앞으로의 가격을 예측하는 선은 아니에요. 거래량은 거래된 주식 수로, K는 천 주, M은 백만 주예요.</p></details>`;
  }
  const mounted=new WeakMap(),settings=new Map();
  function mount(canvas,config){
    if(!canvas||typeof canvas.getContext!=='function')return;
    const host=canvas.closest('[data-market-chart]');if(!host)return;
    let s=mounted.get(canvas);
    if(!s){
      const id=host.dataset.marketChart;
      if(!settings.has(id))settings.set(id,{range:60,ma5:id!=='main',ma20:id!=='main',plot:'candles'});
      s={canvas,host,prefs:settings.get(id),config,selected:null,hover:false};mounted.set(canvas,s);
      canvas.tabIndex=0;canvas.setAttribute('role','img');
      const select=event=>{
        if(!s.rows?.length||!s.step)return;
        const bounds=canvas.getBoundingClientRect(),x=(event.clientX-bounds.left)*(canvas.clientWidth/bounds.width);
        s.selected=Math.max(0,Math.min(s.rows.length-1,Math.floor((x-8)/s.step)));s.hover=true;draw(s);
      };
      canvas.addEventListener('pointermove',select);canvas.addEventListener('pointerdown',select);
      canvas.addEventListener('pointerleave',()=>{s.hover=false;s.selected=null;draw(s);});
      canvas.addEventListener('keydown',event=>{
        if(!['ArrowLeft','ArrowRight','Home','End','Escape'].includes(event.key))return;
        event.preventDefault();let i=s.selected??s.rows.length-1;
        if(event.key==='ArrowLeft')i--;if(event.key==='ArrowRight')i++;
        if(event.key==='Home')i=0;if(event.key==='End')i=s.rows.length-1;
        s.selected=event.key==='Escape'?null:Math.max(0,Math.min(s.rows.length-1,i));s.hover=s.selected!==null;draw(s);
      });
      host.querySelectorAll('[data-range]').forEach(button=>button.addEventListener('click',()=>{
        s.prefs.range=button.dataset.range==='all'?'all':Number(button.dataset.range);s.selected=null;draw(s);
      }));
      host.querySelectorAll('[data-ma]').forEach(input=>input.addEventListener('change',()=>{s.prefs['ma'+input.dataset.ma]=input.checked;draw(s);}));
      host.querySelectorAll('[data-plot]').forEach(button=>button.addEventListener('click',()=>{s.prefs.plot=button.dataset.plot;draw(s);}));
    }
    const terms=host.querySelector('.chart-terms p');
    if(terms)terms.textContent='캔들 하나는 하루의 시가·고가·저가·종가입니다. 빨강은 종가가 시가 이상, 파랑은 시가보다 낮다는 뜻입니다. 전일 대비 등락과는 기준이 다릅니다. 선 그래프는 종가를 연결합니다. 거래량은 거래된 주식 수이며 K는 천 주, M은 백만 주입니다.';
    // A viewport resize must not jump the chart ahead of the synchronized market.
    if(s.fullConfig){s.fullConfig=config;s.config={...config,day:Math.min(s.config.day,config.day)};}
    else s.config=config;
    draw(s);
  }
  function draw(s){
    const {canvas,host,config,prefs}=s,rows=prepare(config.history,config.day,config.symbol,prefs.range);s.rows=rows;
    const width=Math.floor(canvas.clientWidth),height=Math.floor(canvas.clientHeight);
    if(!width||!height)return;
    const status=host.querySelector('.chart-data-status'),readout=host.querySelector('.chart-readout');
    const origin=host.querySelector('.chart-volume-origin');
    if(origin)origin.textContent=config.replay?'거래량: 기준 미국 종목의 실제 거래 수량 · 가격은 가상 시작가로 환산':'거래량: 가상 게임 자료';
    const available=rows.length&&rows.every(r=>['open','high','low','close'].every(k=>valid(r[k])));
    const dpr=Math.min(root.devicePixelRatio||1,2);canvas.width=width*dpr;canvas.height=height*dpr;
    const light=false;
    const ink='#a8b0be',grid='#23272f';
    const c=canvas.getContext('2d');c.scale(dpr,dpr);c.fillStyle='#101216';c.fillRect(0,0,width,height);
    if(!available){canvas.dataset.status='unavailable';if(status)status.textContent='가격 자료 미확인';if(readout)readout.textContent='시세 미확인';return;}
    if(status)status.textContent='';
    host.querySelectorAll('[data-range]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.range===String(prefs.range))));
    host.querySelectorAll('[data-ma]').forEach(input=>input.checked=prefs['ma'+input.dataset.ma]);
    host.querySelectorAll('[data-plot]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.plot===prefs.plot)));
    host.classList.toggle('chart-inspecting',s.hover);
    const left=8,right=width-67,top=20,bottom=height-101,volTop=height-76,volBottom=height-26;
    const maValues=rows.flatMap(r=>[prefs.ma5?r.ma5:null,prefs.ma20?r.ma20:null]).filter(valid).map(Number);
    const last=rows.at(-1),extent=[...rows.flatMap(r=>prefs.plot==='line'?[+r.close]:[+r.low,+r.high]),...maValues];
    if(valid(last.previous))extent.push(+last.previous);
    let low=Math.min(...extent),high=Math.max(...extent),span=Math.max(high-low,high*.018,.01);low-=span*.1;high+=span*.1;
    const y=value=>bottom-(Number(value)-low)/(high-low)*(bottom-top),step=(right-left)/Math.max(rows.length,6);s.step=step;
    const x=i=>left+step*(i+.5);c.font='10px Consolas';c.lineWidth=1;
    for(let i=0;i<4;i++){
      const value=low+(high-low)*i/3,py=y(value);c.strokeStyle=grid;c.beginPath();c.moveTo(left,py);c.lineTo(right,py);c.stroke();
      c.fillStyle=ink;c.fillText(value.toFixed(2),right+7,py+3);
    }
    const labelIndices=[0,Math.floor((rows.length-1)/2),rows.length-1];
    labelIndices.forEach((i,k)=>{
      const px=x(i);c.strokeStyle=grid;c.beginPath();c.moveTo(px,top);c.lineTo(px,volBottom);c.stroke();
      if(rows[i].day<0&&k>0)return;
      c.fillStyle=ink;c.textAlign=k===2?'right':'left';c.fillText(day(rows[i].day),k===2?right:Math.max(left,px-16),height-7);c.textAlign='left';
    });
    if(valid(last.previous)){
      c.setLineDash([3,4]);c.strokeStyle='#7a8b81';c.beginPath();c.moveTo(left,y(last.previous));c.lineTo(right,y(last.previous));c.stroke();c.setLineDash([]);
      c.fillStyle=ink;c.fillText('전일 '+number(last.previous),left+3,Math.max(top+10,y(last.previous)-5));
    }
    const trend=+last.close>=+(last.previous??last.open),lineColor=trend?'#f56b76':'#70a8ff';
    if(prefs.plot==='line'){
      c.beginPath();rows.forEach((r,i)=>i?c.lineTo(x(i),y(r.close)):c.moveTo(x(i),y(r.close)));
      c.lineTo(x(rows.length-1),bottom);c.lineTo(x(0),bottom);c.closePath();
      const fill=c.createLinearGradient(0,top,0,bottom);fill.addColorStop(0,light?(trend?'#f044521c':'#3182f61c'):'#46cf9d20');fill.addColorStop(1,'#ffffff00');c.fillStyle=fill;c.fill();
      c.beginPath();rows.forEach((r,i)=>i?c.lineTo(x(i),y(r.close)):c.moveTo(x(i),y(r.close)));c.strokeStyle=lineColor;c.lineWidth=2.5;c.lineJoin='round';c.stroke();c.lineWidth=1;
      c.beginPath();c.arc(x(rows.length-1),y(last.close),3.5,0,Math.PI*2);c.fillStyle=lineColor;c.fill();
    }else rows.forEach((r,i)=>{
      const up=+r.close>=+r.open,px=x(i);c.fillStyle=c.strokeStyle=up?'#f56b76':'#70a8ff';
      c.beginPath();c.moveTo(px,y(r.high));c.lineTo(px,y(r.low));c.stroke();
      const body=Math.max(1,Math.min(step*.64,18));c.fillRect(px-body/2,Math.min(y(r.open),y(r.close)),body,Math.max(1.5,Math.abs(y(r.open)-y(r.close))));
    });
    for(const [size,color] of [[5,light?'#b88a24':'#e8c76e'],[20,light?'#587cc0':'#8fb9ee']]){
      if(!prefs['ma'+size])continue;
      c.strokeStyle=color;c.lineWidth=1.4;c.beginPath();let drawing=false;
      rows.forEach((r,i)=>{const v=r['ma'+size];if(!valid(v)){drawing=false;return;}drawing?c.lineTo(x(i),y(v)):c.moveTo(x(i),y(v));drawing=true;});c.stroke();
    }
    c.lineWidth=1;c.strokeStyle=grid;c.beginPath();c.moveTo(left,volTop-10);c.lineTo(right,volTop-10);c.stroke();
    const vols=rows.filter(r=>valid(r.volume)&&Number(r.volume)>=0),maxActual=Math.max(0,...vols.map(r=>+r.volume)),maxVolume=Math.max(1,maxActual);
    rows.forEach((r,i)=>{if(!valid(r.volume)||+r.volume<0)return;const h=Number(r.volume)/maxVolume*(volBottom-volTop);c.fillStyle=+r.close>=+r.open?'#7b3e49':'#385b88';c.fillRect(x(i)-step*.3,volBottom-h,Math.max(1,step*.6),h);});
    c.fillStyle=ink;c.fillText('거래량',left+2,volTop-15);c.fillText(vols.length?volume(maxActual):'미확인',right+7,volTop+8);
    const color=lineColor;
    c.setLineDash([2,3]);c.strokeStyle=color;c.beginPath();c.moveTo(left,y(last.close));c.lineTo(right,y(last.close));c.stroke();c.setLineDash([]);
    c.fillStyle=color;c.fillRect(right+2,y(last.close)-9,63,18);c.fillStyle=light?'#ffffff':'#101713';c.fillText(number(last.close),right+6,y(last.close)+4);
    const index=Math.min(s.selected??rows.length-1,rows.length-1),r=rows[index];
    if(s.hover){
      c.strokeStyle=light?'#69788c':'#d1e0d5';c.setLineDash([3,3]);c.beginPath();c.moveTo(x(index),top);c.lineTo(x(index),volBottom);c.moveTo(left,y(r.close));c.lineTo(right,y(r.close));c.stroke();c.setLineDash([]);
      c.fillStyle='#d1e0d5';c.fillRect(x(index)-3,y(r.close)-3,6,6);
    }
    if(readout){
      readout.replaceChildren();
      const values=[['거래일',day(r.day)],['시가',number(r.open)],['고가',number(r.high)],['저가',number(r.low)],['종가',number(r.close)],['거래량',volume(r.volume)],['5일 평균',number(r.ma5)],['20일 평균',number(r.ma20)]];
      values.forEach(([name,value])=>{const span=document.createElement('span'),label=document.createElement('small'),strong=document.createElement('strong');label.textContent=name;strong.textContent=value;span.append(label,strong);readout.append(span);});
    }
    canvas.setAttribute('aria-label',`${config.name||config.symbol} 일봉, ${day(r.day)}. 시가 ${number(r.open)}, 고가 ${number(r.high)}, 저가 ${number(r.low)}, 종가 ${number(r.close)}, 거래량 ${valid(r.volume)?r.volume:'미확인'}`);
    const pixels=c.getImageData(0,0,canvas.width,canvas.height).data,colors=new Set();for(let i=0;i<pixels.length;i+=16)colors.add(`${pixels[i]},${pixels[i+1]},${pixels[i+2]}`);
    Object.assign(canvas.dataset,{status:'rendered',rendered:'true',plot:prefs.plot,bars:rows.length,lastDay:config.day,selectedDay:r.day,pixelColors:colors.size,volumeBars:vols.length,ma5:prefs.ma5,ma20:prefs.ma20,range:prefs.range});
  }
  function stopReplay(canvas){
    const s=mounted.get(canvas);if(!s)return;
    clearTimeout(s.replayTimer);s.replayTimer=null;
    if(s.fullConfig)s.config=s.fullConfig;
    s.fullConfig=null;canvas.dataset.replaying='false';
    if(canvas.isConnected){draw(s);s.onReplayFrame?.(s.config.day,true);}
  }
  function replay(canvas,options={}){
    const s=mounted.get(canvas);if(!s)return;
    clearTimeout(s.replayTimer);
    const full=s.fullConfig||s.config;s.fullConfig=full;
    s.onReplayFrame=options.onFrame;
    const days=prepare(full.history,full.day,full.symbol,'all').slice(-7).map(r=>r.day);
    let index=0,cycle=0;
    const tick=()=>{
      if(!canvas.isConnected||root.document?.hidden){stopReplay(canvas);return;}
      s.config={...full,day:days[index]};s.selected=null;draw(s);
      canvas.dataset.replaying=String(options.loop!==false||index<days.length-1);
      canvas.dataset.replayCycle=cycle;
      s.onReplayFrame?.(days[index],index===days.length-1);
      if(index<days.length-1){index++;s.replayTimer=setTimeout(tick,650);}
      else if(options.loop!==false){index=0;cycle++;s.replayTimer=setTimeout(tick,1000);}
      else{s.config=full;s.fullConfig=null;}
    };
    if(days.length)tick();
  }
  const api={average,prepare,markup,mount,volume,replay,stopReplay};
  if(typeof module!=='undefined')module.exports=api;else root.MarketChart=api;
})(typeof window==='undefined'?{}:window);
