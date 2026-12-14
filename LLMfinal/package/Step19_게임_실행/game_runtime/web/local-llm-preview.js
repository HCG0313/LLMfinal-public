
'use strict';

window.LocalLLM = (() => {

    let key = '';
    const states = new Map();

    async function call(path, payload) {

        const response = await fetch(
            '/llm-preview/' + path,
            {
                method: payload ? 'POST' : 'GET',

                headers: {
                    'X-Local-Game': 'research',

                    ...(payload ? {
                        'Content-Type': 'application/json'
                    } : {})
                },

                ...(payload ? {
                    body: JSON.stringify(payload)
                } : {}),

                cache: 'no-store'
            }
        );

        if (response.status === 401) {
            key = '';
        }

        if (!response.ok) {

            const problem = await response.json().catch(() => ({})); throw Error(typeof problem.detail === 'string' ? problem.detail : '요청 실패 (' + response.status + ')');
        }

        return response.json();
    }


    function mount(result, chosen) {

        if (!result || !chosen?.request_id) {
            return;
        }

        const id = chosen.request_id;

        const item = states.get(id) || {
            busy: false,
            data: null,
            error: ''
        };

        states.set(id, item);

        const panel = document.createElement('section');
        panel.className = 'situation-explainer';

        const heading = document.createElement('h3');
        heading.textContent = '실제 Qwen3-4B 듀얼 멘토';

        const status = document.createElement('p');
        status.setAttribute('role', 'status');

        const body = document.createElement('div');

        const run = document.createElement('button');
        run.type = 'button';
        run.textContent = '실제 LLM 분석 요청';

        const refresh = document.createElement('button');
        refresh.type = 'button';
        refresh.textContent = '검토 결과 확인';

        const notice = document.createElement('p');

        notice.textContent =
            '선택과 이유를 연구 서버에 보내며, '
            + '승인된 답변과 검토 전 실험 답변을 구분해 표시합니다. '
            + '위의 기존 해설은 작성된 게임 설명입니다.';

        panel.append(
            heading, notice, status, body, run, refresh
        );

        result.insertBefore(
            panel,
            result.querySelector('button') || null
        );

        function paint() {

            run.disabled = refresh.disabled = item.busy;

            status.textContent = item.busy
                ? '실제 LLM 요청 처리 중…'
                : item.error || (
                    item.data
                    ? '생성 응답: '
                      + item.data.actual_llm_generations
                      + '/2 · ' + item.data.model_id + ' · ' + (item.data.adapter || '')
                    : '아직 LLM 분석을 요청하지 않았습니다.'
                );

            body.replaceChildren();

            if (!item.data) return;

            for (const role of ['buffett', 'shadow']) {

                const m = item.data.mentors[role];

                const h = document.createElement('h4');

                h.textContent = role === 'buffett'
                    ? '가치 중심 멘토'
                    : '그림자 멘토';

                const p = document.createElement('p');
                p.style.whiteSpace = 'pre-wrap';

                const labels = {

                    withheld_pending_semantic_review:
                        '의미 검토 대기',

                    withheld_validation_failed:
                        '기술 검증 실패 · 공개 보류',

                    generation_unavailable:
                        '생성 불가',

                    review_rejected:
                        '연구자 검토 후 공개 보류'
                };

                p.textContent = (
                    m.answer !== null
                    && m.status === 'reviewed_research_preview'
                )
                    ? m.answer
                    : labels[m.status] || '공개 보류';


                body.append(h, p);
                const details = document.createElement('details');
                const summary = document.createElement('summary');
                summary.textContent = '검토 전 실험 답변 직접 보기';
                const raw = document.createElement('p'); raw.style.whiteSpace = 'pre-wrap';
                raw.textContent = '이 답변은 오류가 있을 수 있는 실제 모델 출력이며 승인된 게임 해설이 아닙니다.';
                details.append(summary, raw);
                details.ontoggle = async () => {
                    if (!details.open || details.dataset.loaded) return;
                    try {
                        const response = await fetch('/llm-preview/research/' + encodeURIComponent(id), {cache:'no-store'});
                        if (!response.ok) throw Error('실험 답변을 불러오지 못했습니다.');
                        const result = await response.json(); const mentor = result.mentors[role];
                        const text = document.createElement('p');text.style.whiteSpace='pre-wrap';
                        text.textContent = mentor ? mentor.raw_answer : '생성된 답변이 없습니다.';
                        details.append(text);
                        for (const source of mentor?.evidence || []) {
                            const link = document.createElement('a');link.href=source.source_url;link.target='_blank';link.rel='noopener noreferrer';
                            link.textContent=source.id+' · 공식 서한 '+(source.pdf_page ? 'PDF '+source.pdf_page+'쪽' : '보존 원문 '+source.line_start+'~'+source.line_end+'행');
                            const line=document.createElement('p');line.append(link);details.append(line);
                        }
                        details.dataset.loaded='true';
                    } catch (e) {raw.textContent=e.message;}
                };
                body.append(details);
            }
        }

        item.paint = paint;
        paint();

        async function execute(fn) {

            if (item.busy) return;

            item.busy = true;
            item.error = '';
            item.paint();

            try {

                item.data = await fn();

            } catch (e) {

                item.error = e.message;

            } finally {

                item.busy = false;
                item.paint();
            }
        }

        run.onclick = () => execute(() =>
            call('feedback', {

                event_id: chosen.event_id,
                choice: chosen.choice,
                reason: chosen.reason || '',
                request_id: id
            })
        );

        refresh.onclick = () => execute(() =>
            call('result/' + encodeURIComponent(id))
        );
    }

    return {mount};

})();
