'use strict';
(function(root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.DuelCoaching = api;
})(typeof window === 'undefined' ? globalThis : window, () => {
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const labels = {missing_evidence_reference:'출처 표시 누락', unknown_evidence_reference:'검색되지 않은 출처',
    invalid_four_field_structure:'답변 항목 오류', not_exactly_four_nonempty_lines:'네 항목 형식 오류',
    incomplete_generation:'생성 미완료', no_evidence_retrieved:'근거 부족', introduced_unprovided_number:'제공되지 않은 수치',
    previously_observed_unsupported_expression:'확인되지 않은 표현', empty_field:'빈 답변 항목',
    missing_role_reference:'가상 역할 근거 표시 누락',unsupported_guarantee_or_attribution:'근거 없는 보장 또는 인물 귀속',
    unverified_number_asserted:'서버에서 확인하지 않은 수치',number_unit_mismatch:'수치의 단위 불일치',
    unsupported_future_numeric_claim:'현재 값을 미래 값으로 사용',unknown_metric_asserted:'모르는 기업 정보를 수치로 단정',
    invented_learner_reason:'입력하지 않은 선택 이유를 만들어 냄',unknown_fact_reference:'없는 사실 출처 표시'};
  function ledgerHtml(book) {
    if (!book) return '';
    const metrics={close:'현재 종가',open:'시가',high:'고가',low:'저가',holding_quantity:'선택 전 보유 수량',
      cash:'선택 전 현금',equity:'선택 전 자산',choice_A_price:'A 기준 가격',choice_B_price:'B 기준 가격',
      choice_A_quantity:'A 거래 수량',choice_B_quantity:'B 거래 수량'};
    return `<details class="coaching-ledger"><summary>선택 시점의 확인 정보</summary><ul>${(book.facts||[]).map(f=>
      `<li>[${esc(f.id)}] ${esc(f.entity)} · ${esc(metrics[f.metric]||f.metric)}: ${esc(f.value)} ${esc(f.unit)}<small>선택 시점 D-${esc(book.decision_day??'?')} · ${esc(f.source_path)}</small></li>`).join('')}</ul>
      <p>사용자 원문 · 미검증 주장: ${esc(book.learner_input?.reason || '미입력')}</p>
      <p>아직 모르는 정보: 기업의 내재가치, 지속 가능한 이익, 고객 계약 훼손 여부. 미확인은 0이나 이상 없음을 뜻하지 않아요.</p></details>`;
  }
  function panel(job, role, busy) {
    if (!job) return '';
    const output = job.output, shadow = role === 'shadow';
    let body;
    if (['queued','running'].includes(job.status)) body = '<p role="status">선택 이유와 철학 근거를 읽고 실제 로컬 LLM이 답변을 생성하고 있어요…</p>';
    else if (job.status === 'error' || job.status === 'not_requested') body = `<p class="down">${esc(job.error || '아직 피드백을 요청하지 않았어요.')}</p><button id="${shadow?'coach-retry-shadow':'coach-retry'}" data-coach-role="${role}" ${busy?'disabled':''}><i data-lucide="refresh-cw"></i>피드백 ${job.status==='not_requested'?'요청':'다시 요청'}</button>`;
    else if (output) {
      const reasons = output.validation?.reasons || [];
      body = `<p class="coaching-status">${job.status==='withheld'?'자동검사에서 문제 발견 · 조언 공개 보류':'자동검사에서 문제 미검출 · 의미 검토 대기'}</p>
      ${reasons.length?`<ul>${reasons.map(r=>`<li>${esc(labels[r] || r)}</li>`).join('')}</ul>`:''}
      <details class="coaching-review" ${String(output.model_id||'').includes('Qwen3-4B')?'open':''}><summary>실제 생성 원문 검토 · 승인된 조언 아님</summary><pre>${esc(output.raw_answer)}</pre><p>${shadow?'가상 반대 역할의 생성이며 독립적으로 학습·검증한 투자 전략이 아니에요.':'버핏의 실제 발언이나 검증된 투자 조언이 아니에요.'} 자동검사는 의미의 정확성을 보장하지 않아요.</p></details>
      ${ledgerHtml(output.provenance_ledger)}
      <details><summary>입력과 검색 근거</summary><p>나의 선택 이유: ${esc(job.context?.learner?.reason || '미입력')}</p>
      ${shadow?`<p>토론 역할 B는 게임 설정이에요. 아래 BF 자료는 버핏 관점과의 비교 근거이지 그림자 전략의 증명이 아니에요.</p>${(output.authored_role_notes||[]).map(n=>`<div class="coaching-source"><strong>[${esc(n.id)}] 가상 역할 규칙</strong><p>${esc(n.statement)}</p></div>`).join('')}`:''}
      ${(output.retrieved_notes || []).map(n=>`<div class="coaching-source"><strong>[${esc(n.id)}]</strong><p>${esc(n.statement)}</p>${/^https:\/\//.test(n.source_url || '')?`<a href="${esc(n.source_url)}" target="_blank" rel="noopener noreferrer">원문 · ${esc(n.source_id)}</a>`:''}<small>보존 텍스트 ${esc(n.line_start)}~${esc(n.line_end)}행 · 시스템의 원칙 해석</small></div>`).join('')}
      <p>현재 검토한 철학 자료로 과거 상황을 복기해요. 당시 지식의 엄밀한 재현은 아니며, 미래 가격과 이후 뉴스는 입력하지 않았어요.</p></details>
      <small>실제 생성 ${esc(output.elapsed_seconds)}초 · ${shadow?'공유 베이스 · 그림자 역할 프롬프트':esc(output.active_run)} · ${esc(output.generated_tokens)}토큰</small>`;
    } else body = '<p>피드백 상태를 확인하지 못했어요.</p>';
    const heading=shadow?'shadow-coaching-heading':'coaching-heading';
    return `<section class="llm-coaching ${shadow?'shadow-coaching':''}" aria-labelledby="${heading}" data-role="${role}" data-status="${esc(job.status)}"><h3 id="${heading}"><i data-lucide="${shadow?'contrast':'brain-circuit'}"></i>${shadow?'그림자':'가치 중심'} LLM · 선택 이유 피드백</h3><p class="muted">첫 사건 실험 · 검토 전 답변</p>${body}</section>`;
  }
  function html(state,busy=false) {
    const shadow=state.shadow_coaching || (state.coaching?{status:'not_requested'}:null);
    return panel(state.coaching,'buffett',busy)+panel(shadow,'shadow',busy);
  }
  return {html};
});
