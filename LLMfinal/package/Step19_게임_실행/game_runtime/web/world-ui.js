'use strict';
window.MarketWorldUI=(()=>{
 const get=id=>document.getElementById(id);let view='market',last='',latest=null;
 const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e};
 const change=v=>(v>=0?'+':'')+v.toFixed(2)+'%';
 const colors=v=>v>=0?'#40bfad':'#e17086';
 function plot(canvas,series,bars=false){
  const box=canvas.getBoundingClientRect();if(!box.width)return;const dpr=devicePixelRatio||1;canvas.width=Math.round(box.width*dpr);canvas.height=Math.round(box.height*dpr);
  const c=canvas.getContext('2d');c.scale(dpr,dpr);const w=box.width,h=box.height;const points=series.slice(-32),values=points.flatMap(p=>bars?[Number(p.high),Number(p.low)]:[p.value]);
  const low=Math.min(...values),high=Math.max(...values),pad=(high-low)*.12||1,y=v=>8+(high+pad-v)/(high-low+pad*2)*(h-16),step=w/points.length;
  c.fillStyle='#0d1114';c.fillRect(0,0,w,h);c.strokeStyle='#263038';c.lineWidth=1;
  for(let i=1;i<4;i++){c.beginPath();c.moveTo(0,h*i/4);c.lineTo(w,h*i/4);c.stroke()}
  if(bars){points.forEach((p,i)=>{const x=step*(i+.5),up=Number(p.close)>=Number(p.open);c.strokeStyle=c.fillStyle=colors(up?1:-1);c.beginPath();c.moveTo(x,y(Number(p.high)));c.lineTo(x,y(Number(p.low)));c.stroke();c.fillRect(x-Math.max(1,step*.3),Math.min(y(Number(p.open)),y(Number(p.close))),Math.max(2,step*.6),Math.max(1,Math.abs(y(Number(p.open))-y(Number(p.close)))))})}
  else{c.strokeStyle=colors(points.at(-1).value-points[0].value);c.lineWidth=1.5;c.beginPath();points.forEach((p,i)=>i?c.lineTo(step*(i+.5),y(p.value)):c.moveTo(step*.5,y(p.value)));c.stroke()}
  const pixels=c.getImageData(0,0,canvas.width,canvas.height).data,unique=new Set();for(let i=0;i<pixels.length;i+=32)unique.add(pixels[i]+','+pixels[i+1]+','+pixels[i+2]);canvas.dataset.pixelColors=unique.size;canvas.dataset.lastDay=points.at(-1).day??points.at(-1).t;canvas.dataset.points=points.length;
 }
 function setView(which){view=which;get('marketBoard').hidden=which!=='market';get('lifeBoard').hidden=which!=='life';get('marketViewBtn').setAttribute('aria-pressed',String(which==='market'));get('lifeViewBtn').setAttribute('aria-pressed',String(which==='life'));redraw()}
 get('marketViewBtn').onclick=()=>setView('market');get('lifeViewBtn').onclick=()=>setView('life');
 function redraw(){if(!latest)return;document.querySelectorAll('#indexGrid canvas').forEach((c,i)=>plot(c,latest.world.indices[i].series));document.querySelectorAll('#companyGrid canvas').forEach((c,i)=>plot(c,latest.history.map(r=>r.bars[latest.world.companies[i].symbol]),true))}
 window.addEventListener('resize',redraw);
 function render(s,selected,select,activity,busy){
  latest=s;const world=s.world;if(!world)return;const key=JSON.stringify([s.id,s.day,s.phase,world,selected]);if(key===last)return;last=key;
  get('indexGrid').replaceChildren();world.indices.forEach(index=>{const d=node('div',undefined,'index-tile'),row=node('div');row.append(node('span',index.name),node('small',index.symbol));d.append(row,node('strong',index.value.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})),node('span',change(index.change),index.change>=0?'positive':'negative'));const canvas=node('canvas');canvas.setAttribute('aria-label',index.name+' 가상 지수');d.append(canvas);get('indexGrid').append(d)});
  get('companyGrid').replaceChildren();world.companies.forEach(company=>{const b=node('button',undefined,'company-tile'+(selected===company.symbol?' selected':''));b.setAttribute('aria-label',company.name+' 차트 선택');const row=node('div',undefined,'company-label');row.append(node('strong',company.name),node('small',company.symbol));const quote=node('div',undefined,'company-quote');quote.append(node('strong',company.price.toFixed(2)),node('span',change(company.change),company.change>=0?'positive':'negative'));const canvas=node('canvas');canvas.setAttribute('aria-label',company.name+' 가상 일봉');b.append(row,quote,canvas,node('small',company.sector+' · D+'+s.day));b.onclick=()=>select(company.symbol);get('companyGrid').append(b)});
  get('heatmap').replaceChildren();const total=world.companies.reduce((sum,c)=>sum+c.market_cap,0);world.companies.forEach(company=>{const b=node('button',undefined,'heat-tile');b.style.flexGrow=String(company.market_cap/total);b.style.background=company.change>=0?`rgba(25,128,104,${Math.min(.9,.35+Math.abs(company.change)/12)})`:`rgba(157,54,77,${Math.min(.9,.35+Math.abs(company.change)/12)})`;b.title=company.name+' · '+company.sector;b.setAttribute('aria-label',company.name+' 상세 보기');b.append(node('strong',company.symbol),node('span',company.name),node('small',change(company.change)));b.onclick=()=>select(company.symbol);get('heatmap').append(b)});
  get('feedTime').textContent='D+'+s.day;get('newsFeed').replaceChildren();world.news.slice(0,6).forEach(n=>{const article=node('article');article.append(node('small',`D+${n.day} / ${n.tag}`),node('p',n.title));get('newsFeed').append(article)});
  const facts=world.companies.find(c=>c.symbol===selected),panel=get('companyFacts');panel.hidden=!facts;if(facts){panel.replaceChildren();const h=node('div',undefined,'board-heading');h.append(node('h2',facts.name),node('span',facts.sector+' · 가상 공시'));panel.append(h);const stats=node('div',undefined,'fundamentals');[['매출',facts.revenue+'백만'],['영업이익률',facts.margin+'%'],['부채 / 자산',facts.debt+'%']].forEach(([label,value])=>{const d=node('div');d.append(node('span',label),node('strong',value));stats.append(d)});panel.append(stats,node('p','사업의 특징 · '+facts.moat),node('p','반대 증거 / 위험 · '+facts.risk),node('small','모든 기업·재무 수치는 창작입니다. 실제 기업의 실적이나 가치 평가가 아닙니다.'))}
  const life=world.life;get('lifeSummary').replaceChildren();get('lifeStats').replaceChildren();get('activityChoices').replaceChildren();get('lifeTimeline').replaceChildren();get('milestones').replaceChildren();
  if(life){get('profileJob').textContent=life.city+' · '+life.job;get('chapterName').textContent=life.chapter;
   for(const [k,label] of [['energy','여유'],['knowledge','학습'],['relationships','관계']]){const d=node('div',undefined,'life-stat');const row=node('div');row.append(node('span',label),node('strong',String(life[k])));const bar=node('progress');bar.max=100;bar.value=life[k];bar.setAttribute('aria-label',label+' 게임 상태');d.append(row,bar);get('lifeStats').append(d);get('lifeSummary').append(d.cloneNode(true))}
   world.activities.forEach(a=>{const b=node('button',undefined,'activity-choice');b.dataset.activity=a.id;b.dataset.available=String(a.available);b.disabled=busy||!a.available;const i=node('i');i.setAttribute('data-lucide',a.icon);b.append(i,node('strong',a.name));const labels={energy:'여유',knowledge:'학습',relationships:'관계'};b.append(node('small',Object.entries(a.delta).filter(([,v])=>v).map(([k,v])=>labels[k]+' '+(v>0?'+':'')+v).join(' · ')));b.onclick=()=>activity(a.id);get('activityChoices').append(b)});
   life.story.slice().reverse().forEach(r=>{const li=node('li');li.append(node('small','D+'+r.day),node('p',r.text));get('lifeTimeline').append(li)});
   life.milestones.forEach(m=>{const d=node('div');d.append(node('span',m.name),node('strong',`${m.value} / ${m.target}`));get('milestones').append(d)});
  }else get('lifeTimeline').append(node('li','이전 시즌의 기록입니다. 생활 활동은 새 시즌에서 시작합니다.'));
  redraw();
 }
 return {render};
})();
