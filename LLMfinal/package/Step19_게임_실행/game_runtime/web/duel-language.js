'use strict';
(function(root){
  const terms={
    '주택저당증권':'주택담보대출에서 나오는 돈을 묶어 만든 금융상품',
    '기준금리':'중앙은행이 정하는 금리로, 대출·예금 이자에 영향을 주는 기준',
    '목표금리':'중앙은행이 유지하려는 금리 수준',
    '금리':'돈을 빌릴 때 내는 이자의 비율',
    '금리 충격':'이자 수준이 예상과 달라져 시장이 흔들리는 상황',
    '자산 매입 축소':'중앙은행이 채권을 사서 시중에 돈을 공급하던 규모를 줄이는 것',
    '소비자물가지수':'사람들이 주로 사는 물건과 서비스 가격이 얼마나 변했는지 나타내는 수치',
    '소비자물가':'생활에 필요한 물건과 서비스의 가격',
    '전년 대비':'1년 전과 비교했을 때',
    '긴축':'대출을 비싸게 하거나 시중에 풀리는 돈을 줄이는 정책',
    '현금흐름':'사업을 하며 실제로 들어오고 나가는 돈',
    '운전자본':'재고·외상값처럼 일상적인 사업 운영에 묶이는 돈',
    '비현금 비용':'회계상 비용이지만 그 시점에 현금이 나가는 것은 아닌 항목',
    '설비투자':'공장·기계·장비 등에 쓰는 돈',
    '유지 투자':'지금의 사업을 계속 운영하기 위해 꼭 써야 하는 돈',
    '소유주 이익':'사업 유지에 필요한 지출 등을 빼고 주주에게 남을 수 있는 돈의 추정치',
    '영업이익률':'매출에서 본업의 이익이 차지하는 비율',
    '자본 비용':'돈을 빌려주거나 투자한 사람이 요구하는 수익 수준',
    '자본 수익성':'사업에 넣은 돈으로 얼마나 이익을 내는지',
    '전환비용':'고객이 다른 회사 제품으로 옮길 때 드는 돈·시간·불편',
    '가동률':'공장이나 설비를 사용할 수 있는 능력 중 실제로 쓰는 비율',
    '규모의 경제':'생산량이 늘면서 제품 하나를 만드는 비용이 낮아지는 효과',
    '재진입':'팔았던 주식을 다시 사는 것',
    '노출':'가격이 움직일 때 내 돈이 영향을 받는 정도',
    '분산':'한 종목에만 돈을 몰지 않고 여러 자산에 나누는 것',
    '보수적 가치':'낙관적인 기대를 줄이고 조심스럽게 계산한 가치',
    '수익력':'사업이 앞으로도 이익을 벌 수 있는 힘',
    '금융 여건':'금리나 대출 조건처럼 돈을 구하기 쉬운지 어려운지',
    '연준':'미국의 중앙은행',
    '국채':'정부가 돈을 빌리고 나중에 갚겠다고 발행한 채권'
  };
  const pattern=new RegExp(Object.keys(terms).sort((a,b)=>b.length-a.length).join('|'),'g');
  function explain(value){
    const seen=new Set();
    return String(value??'').replace(pattern,(term,offset,full)=>{
      if(term==='분산'&&full.slice(offset+term.length).startsWith('펀드'))return term;
      if(seen.has(term))return term;
      seen.add(term);return `${term}(${terms[term]})`;
    });
  }
  const day=value=>Number(value)<0?'D-0 이전':`D-${Number(value)}`;
  function news(item){
    const out={...item,display_day:day(item.day)};
    if(item.kind!=='historical_official_release')return {...out,title:explain(item.title),body:explain(item.body)};
    if(item.id?.startsWith('cpi-')){
      const rate=String(item.title).match(/(\d+\.\d+)%/)?.[1];
      if(rate){
        out.title=`미국 생활 물가, 1년 전보다 ${rate}% 상승`;
        out.body=`소비자물가지수는 사람들이 자주 사는 물건과 서비스의 가격 변화를 모은 수치예요. 이번 발표는 그 가격이 1년 전보다 ${rate}% 높다는 뜻이에요. 주가가 ${rate}% 올랐다는 뜻은 아니에요.`;
      }
      out.market_meaning='물가가 빠르게 오르면 중앙은행이 금리(돈을 빌릴 때 내는 이자의 비율)를 올릴 수 있어요. 그러면 기업이 돈을 빌리는 부담이 커지고 소비가 줄어 주가에 부담이 될 수 있어요. 다만 예상보다 높은 수치였는지 등도 중요해서, 물가 상승만으로 주가 하락을 단정할 수는 없어요.';
    }else if(item.id?.startsWith('fed-minutes-')){
      out.title='미국 중앙은행의 회의 기록 공개';
      out.body='연준은 미국의 중앙은행이에요. 회의록은 정책 담당자들이 어떤 경제 상황과 정책을 논의했는지 적은 기록이에요. 회의가 열렸을 때가 아니라 기록이 공개된 지금부터 읽을 수 있어요.';
      out.market_meaning='투자자들은 기록을 읽고 앞으로 금리(돈을 빌릴 때 내는 이자의 비율)와 시중의 돈이 어떻게 달라질지 예상해요. 예상이 바뀌면 주가도 움직일 수 있지만, 이 자료 하나로 오늘의 등락 원인을 확정할 수는 없어요.';
    }else{
      out.title=explain(item.title);out.body=explain(item.body);
      out.market_meaning=item.id==='fed-20211215'?'중앙은행이 채권을 덜 사면 시장에 새로 공급되는 돈이 줄어들 수 있어요. 그 영향으로 투자 심리가 약해질 수 있지만, 기업 실적과 이미 예상한 내용인지에 따라서 주가는 다르게 움직일 수 있어요.':'금리가 오르면 기업과 소비자의 이자 부담이 커질 수 있어요. 그래서 투자자들이 기업의 미래 이익을 더 조심스럽게 평가할 수 있어요. 금리를 유지한 발표와 실제로 올린 발표는 서로 다른 사건이에요.';
    }
    return out;
  }
  function newsFeed(state){
    const available=(state.world?.news||[]).filter(n=>n.kind==='historical_official_release'&&Number.isInteger(n.day)&&n.day<=state.day)
      .slice().sort((a,b)=>b.day-a.day||String(b.published_at||'').localeCompare(String(a.published_at||'')));
    const fresh=available.filter(n=>n.day===state.day),archive=available.filter(n=>n.day<state.day),last=available[0]||null;
    return {fresh,archive,last,total:available.length,age:last?state.day-last.day:null,status:fresh.length?'new':last?'no_update':'empty'};
  }
  function officialNewsHTML(state){
    const feed=newsFeed(state),escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    const article=n=>`<article class="official-news-item" data-news-id="${escape(n.id)}"><small>${escape(day(n.day))} · ${escape(n.source)}</small>${n.url?`<a href="${escape(n.url)}" target="_blank" rel="noopener noreferrer">${escape(n.title)}</a>`:`<strong>${escape(n.title)}</strong>`}<p>${escape(n.body)}</p>${n.market_meaning?`<div class="news-meaning"><strong>주가와 어떤 관계가 있을까요?</strong><p>${escape(n.market_meaning)}</p></div>`:''}</article>`;
    const status=feed.fresh.length?`새 수집 발표 ${feed.fresh.length}건`:'추가 수집 발표 없음';
    const empty=feed.status==='new'?'':`<div class="news-empty" role="status"><strong>${escape(day(state.day))}에 추가된 수집 발표가 없습니다.</strong><p>${feed.last?`마지막 수집 발표: ${escape(day(feed.last.day))} · ${feed.age}거래일 전`:'현재 시점까지 공개된 수집 발표가 없습니다.'}</p></div>`;
    return `<section class="scenario-history-news official-news" data-news-status="${feed.status}"><div class="official-news-heading"><h3>미국 당시 뉴스</h3><span>${escape(day(state.day))} · ${status}</span></div><p class="news-data-limit">선별해 수집한 공식 발표만 표시합니다. 실제 그날의 모든 뉴스 목록은 아닙니다.</p>${empty}<div class="news-current">${feed.fresh.map(article).join('')}</div>${feed.archive.length?`<details class="news-archive"><summary>이전 수집 발표 ${feed.archive.length}건</summary>${feed.archive.map(article).join('')}</details>`:''}</section>`;
  }
  function present(raw){
    const out=JSON.parse(JSON.stringify(raw));
    out.date=day(out.day);
    if(out.market_context?.mode==='us_2022_v1')out.market_context.label='미국 과거 시장 재현';
    out.world.news=out.world.news.map(news);
    out.world.exercise_news=out.world.exercise_news?.map(news);
    const e=out.event;
    if(e){
      if(out.market_context?.mode==='us_2022_v1'){
        if(e.id==='overnight'){
          e.story.happened=e.story.happened.replace(/미국 시장의 \d{4}-\d{2}-\d{2} 거래가 끝났어요\./,`${day(e.day)}의 거래가 끝났어요.`);
          e.body=e.body.replace(/\d{4}-\d{2}-\d{2}/g,day(e.day));
        }
        if(e.id==='tightening'){
          e.story.happened=e.story.happened.replace('2022년 미국 시장에서는','미국 시장에서는');
          e.story.unknown=e.story.unknown.replace('아래의 미국 당시 뉴스에서 날짜와 함께','위의 미국 당시 뉴스에서 진행 일수와 함께');
          e.body=e.body.replace('2022년 미국 시장에서','미국 시장에서');
        }
      }
      for(const key of ['body','scenario_notice'])if(e[key])e[key]=explain(e[key]);
      for(const key of Object.keys(e.story||{}))e.story[key]=explain(e.story[key]);
      for(const role of ['buffett','shadow'])for(const key of ['thesis','evidence','risk','revision'])e[role][key]=explain(e[role][key]);
    }
    return out;
  }
  const api={day,explain,news,present,terms,newsFeed,officialNewsHTML};
  if(typeof module!=='undefined')module.exports=api;
  else root.DuelLanguage=api;
})(typeof window==='undefined'?{}:window);
