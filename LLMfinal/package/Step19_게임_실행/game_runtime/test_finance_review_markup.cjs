// Isolated render helper checks; not a live browser test.
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync(require('path').join(__dirname,'web/duel.js'),'utf8');
const block=source.slice(source.indexOf('function financeReviewMarkup('),source.indexOf('function mentorPanel('));
const ctx={esc:x=>String(x??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;')};vm.createContext(ctx);vm.runInContext(block,ctx);
const ref={year:2021,symbol:'LUMI',as_of:'2022-03-01',metrics:{fcf:{label:'단순 FCF',value:'68.00',unit:'백만 가상 달러'}}};
assert.strictEqual(ctx.financeReviewMarkup(null,ref),'');
const flagged={finance_diagnostic:{review_flags:1,matched:0,mentions:[{status:'review_value',span:'<img src=x onerror=alert(1)>',expected:ref.metrics.fcf}]}};
const html=ctx.financeReviewMarkup(flagged,ref);assert(html.includes('검토')&&html.includes('68.00')&&html.includes(' open>'));assert(!html.includes('<img')&&html.includes('&lt;img'));assert(!html.includes('data-ack'));
const ok=ctx.financeReviewMarkup({finance_diagnostic:{review_flags:0,matched:1,mentions:[]}},ref);assert(ok.includes('의미 정확성 미검증')&&!ok.includes(' open>'));
console.log('FINANCE REVIEW MARKUP CHECKS: 3/3');
