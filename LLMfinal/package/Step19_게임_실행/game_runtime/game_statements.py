"""Point-in-time statements identical to the original game display; no valuation inference."""
import hashlib,json
from pathlib import Path
from game_finance import FIN, require_financial_date
ROOT=Path(__file__).resolve().parent
LAYOUT=json.loads((ROOT/'statement_layout.json').read_text())

def statement_snapshot(symbol,as_of):
    require_financial_date(as_of)
    visible=sorted((r for r in FIN.get(symbol,[]) if r['published']<=as_of),key=lambda r:r['year'])
    report={'schema':'game_statements_v1','symbol':symbol,'as_of':as_of,'synthetic':True,'money_unit':'million fictional USD','ratio_unit':'percent','status':'ok' if visible else 'not_applicable' if symbol=='WIDE' else 'not_disclosed','periods':[{'year':r['year'],'published':r['published']} for r in visible],'groups':{},'limitations':['가상 연간 자료이며 실제 기준 종목 공시가 아님','공개된 연도만 사용','유지보수 설비투자·발행주식수·미래 현금흐름 및 할인율 미제공','ROE와 기타 핵심 지표는 화면 원본 제공값이며 별도 검증값 아님']}
    for group,(label,items) in LAYOUT.items():
        report['groups'][group]={'label':label,'unit':'percent' if group=='metrics' else 'million fictional USD','rows':[{'label':name,'key':key,'values':[r[key] for r in visible]} for name,key in items] if visible else []}
    report['visible_statement_sha256']=hashlib.sha256(json.dumps(report,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return report

def statement_fact(report):
    if report['status']!='ok':return '분산펀드: 개별 기업 재무제표 적용 불가.' if report['status']=='not_applicable' else '현재 시점 공개 기업 재무제표 없음.'
    periods=' / '.join(str(p['year'])+'년(공시 '+p['published']+')' for p in report['periods'])
    parts=[f"{report['symbol']} {report['as_of']} 기준 가상 연간 재무제표. 값은 다음 연도 순서: {periods}. 금액 백만 가상 달러, 지표 %. 유형자산 취득·배당 등 현금 유출은 음수. FCF=CFO+음수 CAPEX."]
    for g in report['groups'].values():
        parts.append(g['label']+': '+'; '.join(row['label']+' '+ '/'.join(str(x) for x in row['values']) for row in g['rows']))
    parts.append('핵심 지표는 화면 제공값. 발행주식수·유지보수 CAPEX·미래 현금흐름·할인율 미제공. 실제 기업 공시 아님.')
    return '\n'.join(parts)
