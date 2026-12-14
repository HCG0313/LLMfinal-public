'use strict';
window.SeasonSummary=(()=>{
  const dialog=document.getElementById('season-summary'),body=document.getElementById('summary-body');
  let shown=null;
  const close=()=>{if(dialog.open)dialog.close();};
  const open=()=>{if(!dialog.open){dialog.showModal();document.getElementById('summary-title').focus({preventScroll:true});}};
  document.getElementById('summary-close').addEventListener('click',close);
  return {close,open,update(s,{esc,cash,signed,tone}){
    if(s.phase!=='complete'||!s.summary){close();shown=null;return;}
    const r=s.summary,key=s.id+':'+s.decisions.length;
    body.innerHTML=`<p class="summary-subtitle">${s.season_mode==='demo'?'3가지 상황 시연':'투자 시즌'}에서 내린 ${s.decisions.length}번의 선택을 돌아봅니다.</p>
    <section class="summary-metrics" aria-label="전체 계좌 변화">
      <div><span>시작 자산</span><strong>${cash(r.initial_equity)}</strong></div>
      <div><span>최종 자산</span><strong>${cash(r.final_equity)}</strong></div>
      <div><span>전체 손익</span><strong class="${tone(r.total_pnl)}">${signed(r.total_pnl)}</strong><small>${r.total_return_pct===null?'':Number(r.total_return_pct).toFixed(2)+'%'} · 시장 변동 포함</small></div>
    </section>
    <section class="summary-choice-effect"><h3>내 선택으로 생긴 차이</h3><strong class="summary-effect ${tone(r.choice_effect)}">${signed(r.choice_effect)}</strong>
      <p>처음 보유한 주식을 그대로 유지했다면 최종 자산은 ${cash(r.no_trade_equity)}입니다. 같은 가격 흐름에서 모든 매수·매도를 반영한 실제 계좌와 비교한 차이입니다.</p>
    </section>
    <section class="summary-profile"><h3>${esc(r.label)}</h3><p class="summary-feedback">${esc(r.feedback)}</p><div>매수 ${r.buy_count}회 · 매도 ${r.sell_count}회</div><small>${esc(r.interpretation)}</small></section>
    <section><h3>현금과 보유 수량의 변화</h3><p>보유 현금 ${cash(r.initial_cash)} → ${cash(r.final_cash)}</p>
      <div class="summary-table-wrap"><table><thead><tr><th>보유 자산</th><th>시작</th><th>종료</th><th>수량 변화</th></tr></thead><tbody>${r.positions_changes.map(p=>`<tr><td>${esc(p.name)}</td><td>${p.initial_qty}주</td><td>${p.final_qty}주</td><td>${p.quantity_change>0?'+':''}${p.quantity_change}주</td></tr>`).join('')}</tbody></table></div>
      <p class="summary-account-detail">실현 손익 ${signed(r.realized_pnl)} · 평가 손익 ${signed(r.unrealized_pnl)}<br>거래 수수료 ${cash(r.fees)}는 손익에 포함되어 있습니다.</p>
    </section>`;
    if(shown!==key){shown=key;open();}
  }};
})();

