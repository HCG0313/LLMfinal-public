"""Development-only diagnostic of explicit current-period metric mentions.
Not a factuality classifier; never turns an opinion into an approved answer.
"""
import re,unicodedata
from decimal import Decimal,InvalidOperation

# Exact adjacent name/value/unit patterns only; no inferred conversions.
ALIASES={'K03':r'매출총이익률','K04':r'영업이익률','K07':r'유동비율','K08':r'(?:연간\s*)?재고회전율','K10':r'(?:단순\s*)?(?:FCF|잉여현금흐름)','K34':r'이자보상배율'}
UNITS={'K03':'%','K04':'%','K07':'%','K08':'배','K10':'백만 가상 달러','K34':'배'}
NUMBER=r'[+\-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?'

def normalize(text):return unicodedata.normalize('NFKC',text).replace('−','-')

def explicit_metrics(text,report):
    text=normalize(text or '')
    if report.get('status')!='ok':return {'status':'not_applicable','mentions':[],'matched':0,'review_flags':0}
    mentions=[]
    for calc in report['calculations']:
        key=calc['formula_id']
        if key not in ALIASES:continue
        unit=UNITS[key]; unit_pattern=r'\s*'.join(map(re.escape,unit.split()))
        expected=Decimal(normalize(calc['display']).split(unit)[0].strip().replace(',',''))
        pattern=rf'{ALIASES[key]}\s*(?:은|는|이|가|[:：=])?\s*({NUMBER})\s*({unit_pattern})'
        for m in re.finditer(pattern,text,re.I):
            try:observed=Decimal(m[1].replace(',',''))
            except InvalidOperation:continue
            mentions.append({'formula_id':key,'span':m[0],'display_expected':calc['display'],'observed':str(observed),'status':'literal_match' if observed==expected else 'review_difference'})
    matched=sum(m['status']=='literal_match' for m in mentions);flags=len(mentions)-matched
    return {'status':'review_difference' if flags else 'literal_match' if matched else 'no_explicit_metric_detected','mentions':mentions,'matched':matched,'review_flags':flags,'scope':'exact adjacent named metric, printed unit and value only; different rounding, historical/conditional statements require human review'}

def assess_pair(result,case,rag):
    report=case.get('financial_calculations') or {}
    mentors={}
    for role in ('buffett','shadow'):
        m=result.get('mentors',{}).get(role)
        if not m:
            mentors[role]={'status':'missing_output','mentions':[],'matched':0,'review_flags':0};continue
        mentors[role]=explicit_metrics(m.get('raw_answer',''),report)
    return {'contract':'game_judgment_dev_v1','financial_status':report.get('status','unknown'),'financial_year':report.get('year'),'rag_status':rag.get('status'),'rag_note_ids':[d['id'] for d in rag.get('notes',[])], 'roles':mentors,'common_context_constructed':True,'opposing_choice_assigned_by_game':result.get('opposition_contract_version')!=3,'semantic_correctness_verified':False,'production_approved':False,'diagnostic_only':True}
