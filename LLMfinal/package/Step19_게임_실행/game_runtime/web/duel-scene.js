'use strict';
(function(root){
  const asset='/event-scenes-v1.png';
  const scenes={
    overnight:{col:0,row:0,title:'보유 종목의 가격 변화를 확인했어요',alt:'밤에 집 책상에서 투자자가 휴대전화와 주가 화면을 보며 걱정하는 가상 장면',description:'가격은 움직였지만, 회사의 사업까지 나빠졌는지는 별도로 확인해야 하는 상황이에요.'},
    tightening:{col:1,row:0,title:'물가·금리 뉴스를 보며 고민하고 있어요',alt:'투자자 두 명이 생활 물가 뉴스를 전하는 TV와 각자의 투자 화면을 보고 있는 가상 장면',description:'공개된 경제 뉴스를 살펴보고 있어요. 내 펀드를 더 살지, 현금을 남길지 고민하는 상황이에요.'},
    cashflow:{col:2,row:0,title:'실적은 좋아 보이는데, 빠진 비용이 있어요',alt:'공장 사무실에서 회계 담당자가 실적 자료를 설명하고 기술자가 기계 부품과 지출 서류를 가져온 가상 장면',description:'이익 보고서만 보고 투자하기 전에, 사업을 유지하는 데 꼭 써야 할 돈을 확인해야 하는 상황이에요.'},
    damage:{col:0,row:1,title:'큰 고객이 떠났다는 사실이 확인됐어요',alt:'회사의 큰 고객이 서류 상자를 들고 사무실을 떠나고 관리자가 그 모습을 지켜보는 가상 장면',description:'이번에는 단순한 가격 하락이 아니라, 이 회사를 보유하던 근거가 달라진 상황이에요.'},
    capital:{col:1,row:1,title:'공장은 커졌는데, 돈을 버는 효율은 낮아졌어요',alt:'확장한 공장에서 회사 책임자와 회계 담당자가 장부를 보며 걱정하고 작업자들이 기계를 살피는 가상 장면',description:'사업의 규모가 커진 것과, 투자한 돈에 비해 이익을 잘 내는 것은 다른 문제인 상황이에요.'},
    allocation:{col:2,row:1,title:'남은 돈을 나눌지, 한 회사에 더 넣을지 고민해요',alt:'투자자가 여러 회사가 담긴 상품 안내서와 한 회사의 안내서를 나란히 펼치고 비교하는 가상 장면',description:'어느 쪽의 수익이 더 좋을지는 아직 몰라요. 서로 다른 위험을 가진 두 배분 방법을 비교하는 상황이에요.'}
  };
  const valid=n=>n!==null&&n!==undefined&&n!==''&&Number.isFinite(Number(n));
  const money=n=>valid(n)?'$'+Number(n).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2}):'미확인';
  const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  function present(state){
    const e=state.event,scene=scenes[e?.id];if(!scene)return null;
    const price=state.market?.[e.symbol]?.close;
    const past=(state.history||[]).filter(r=>r.day<=state.day&&r.bars?.[e.symbol]);
    const previous=past.at(-2)?.bars[e.symbol].close;
    const change=valid(price)&&valid(previous)&&Number(previous)>0?(Number(price)/Number(previous)-1)*100:null;
    const changeText=change===null?'전일 변화 미확인':`전일보다 ${Math.abs(change).toFixed(2)}% ${change<0?'하락':change>0?'상승':'변화 없음'}`;
    const held=state.account?.positions?.find(p=>p.symbol===e.symbol)?.qty;
    let facts;
    if(e.id==='overnight')facts=[['지금 확인한 것',`${money(price)} · ${changeText}`,'chart-no-axes-combined'],['내가 가진 수량',valid(held)?`${held}주를 보유하고 있어요`:'보유 수량 미확인','briefcase-business'],['아직 모르는 것','장기 이익이나 계약이 실제로 나빠졌는지 확인되지 않았어요','circle-help']];
    if(e.id==='tightening'){
      const cpi=(state.world?.news||[]).filter(n=>n.kind==='historical_official_release'&&n.id?.startsWith('cpi-')&&n.day<=state.day).sort((a,b)=>b.published_at.localeCompare(a.published_at))[0];
      const rate=cpi?.title.match(/(\d+(?:\.\d+)?)%/)?.[1];
      facts=[['최근 수집 소식',rate?`생활 물가가 1년 전보다 ${rate}% 높다는 발표가 나왔어요`:'금리 정책과 생활 물가가 시장의 관심사예요','newspaper'],['내 펀드의 가격',`${money(price)} · ${changeText}`,'chart-no-axes-combined'],['아직 모르는 것','이 뉴스가 오늘 등락의 유일한 원인인지, 다음에도 하락할지는 알 수 없어요','circle-help']];
    }
    if(e.id==='cashflow')facts=[['공개된 숫자','회계 이익 120 · 비현금 비용 30 · 추가 운영자금 20 (백만 가상 달러)','file-text'],['빠진 숫자','사업을 유지할 설비 지출이 아직 미공개예요','wrench'],['판단의 어려움','이익이 좋아 보여도, 실제 남을 돈은 아직 계산을 마칠 수 없어요','circle-help']];
    if(e.id==='damage')facts=[['확인된 사실','주요 고객이 떠났어요 · 가상 기업 문제','users-round'],['바뀐 수익성 가정','매출에서 본업 이익이 차지하는 비율: 19% → 12%','chart-no-axes-combined'],['아직 모르는 것','새 고객을 확보하고 다시 회복할 수 있을지는 미확인이에요','circle-help']];
    if(e.id==='capital')facts=[['겉으로 보이는 성장','매출이 늘고 공장·설비에 더 많은 돈이 들어가요','factory'],['달라진 효율 가정','새로 넣은 돈의 수익성: 18% → 4%','chart-no-axes-combined'],['아직 모르는 것','설비를 더 잘 활용해 수익성이 회복될지는 확인되지 않았어요','circle-help']];
    if(e.id==='allocation')facts=[['한쪽 선택','여러 회사에 나눠 투자하는 펀드','blocks'],['다른 선택','이미 보유한 한 회사의 회복에 더 투자하기','building-2'],['공통으로 남는 위험','어느 쪽도 수익을 보장하지 않아요','circle-help']];
    const titles={overnight:`${state.universe?.[e.symbol]?.name||'관심 종목'} 가격이 ${change===null?'움직였어요':change<0?'내렸어요':change>0?'올랐어요':'제자리예요'}. 사업이 나빠졌는지는 아직 몰라요.`,tightening:'물가·금리 소식 속에서, 더 살지 현금을 남길지 고민해요.',cashflow:'이익은 나왔지만, 꼭 써야 할 비용이 빠져 있어요.',damage:'큰 고객이 떠났어요. 투자 근거를 다시 살펴볼 때예요.',capital:'매출은 늘었지만, 새로 넣은 돈이 벌어오는 이익은 줄었어요.',allocation:'남은 돈을 분산할지, 한 회사에 더 투자할지 비교해요.'};
    if(e.id==='overnight')facts[1]=['내 계좌 상태',valid(held)?held===0?'현재 보유 0주 · 이 종목에서 발생한 평가 손익은 없어요':`${held}주 보유 중 · 가격 변동이 계좌에 반영돼요`:'보유 수량 미확인','briefcase-business'];
    return {...scene,title:titles[e.id]||scene.title,description:e.story?.decision||scene.description,asset,facts,price,change,illustrative:true};
  }
  function markup(state){
    const scene=present(state);if(!scene)return '';
    return `<figure class="situation-scene" data-event-scene="${esc(state.event.id)}"><div class="situation-heading"><h3>지금 어떤 상황인가요?</h3><small>가상 상황 삽화</small></div><div class="situation-body"><div class="situation-picture" style="--scene-col:${scene.col};--scene-row:${scene.row}"><img class="situation-atlas" src="${scene.asset}" alt="${esc(scene.alt)}" decoding="async"></div><figcaption><strong>${esc(scene.title)}</strong><p>${esc(scene.description)}</p><dl>${scene.facts.map(([label,text,icon])=>`<div><dt><i data-lucide="${icon}" aria-hidden="true"></i>${esc(label)}</dt><dd>${esc(text)}</dd></div>`).join('')}</dl></figcaption></div></figure>`;
  }
  const api={asset,scenes,present,markup};if(typeof module!=='undefined')module.exports=api;else root.EventScene=api;
})(typeof window==='undefined'?{}:window);
