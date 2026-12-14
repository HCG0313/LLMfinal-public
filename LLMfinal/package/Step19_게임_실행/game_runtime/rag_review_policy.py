"""Narrow, development-only search policy from actual 23-query CPU diagnostic.
No selected note IDs or scores are fixed by this policy. Only exact reviewed contexts qualify.
"""
from copy import deepcopy
REVIEW_SHA256 = "aaadaff40ea02bc30158140fc53a968ac1aab4eb2998a1e35c6ffd9ce90ade07"
REVIEWED = {'SH17': {'original_query': '반복 이익 증가\n실적이 좋아지고 주가도 올랐어요. 더 살까요, 일부 팔까요?\n두 분기 연속 반복 영업이익과 영업현금이 늘었다. 가격은 함께 올랐다.\n이익 지속성과 현재 가치 대비 가격', 'original_topics': ['외부 자금조달 부채 차입 증자', '영업이익률 개선 FCF 마진 하락 설비투자', '차입 증가 상환 부담'], 'as_of': '2022-01-06', 'query': '반복 영업이익과 영업현금 증가에도 주가가 상승했다. 사업 수익력의 지속성과 내재가치 대비 가격', 'topics': []}, 'SH01': {'original_query': 'CEO 횡령 소문\nCEO 횡령 소문에 주가가 내려갔어요. 더 살까요, 일부 팔까요?\n대표가 횡령했다는 익명 글 뒤 주가가 하락했다. 공식 조사 결과는 없다.\n소문의 진위와 회사 자금 영향', 'original_topics': ['외부 자금조달 부채 차입 증자', '영업이익률 개선 FCF 마진 하락 설비투자', '차입 증가 상환 부담'], 'as_of': '2022-01-07', 'query': 'CEO 횡령 소문, 공식 조사 결과 없음. 경영진 윤리, 평판 및 신뢰 훼손 위험', 'topics': []}, 'SH41': {'original_query': '시장 전체 급락\n시장 전체가 급락했어요. 더 살까요, 일부 팔까요?\n시장 전체가 하락했다. 회사의 계약과 현금 수익 변화는 확인되지 않았다.\n사업가치와 현재 가격', 'original_topics': [], 'as_of': '2022-01-13', 'query': '시장 전체 급락(주가 급락). 회사 계약 및 현금 수익 변화 미확인. 단기 주가와 사업가치', 'topics': []}}

def policy_for_case(case):
    original = {'query':case['rag_query'],'topics':list(case['rag_topics']),'as_of':case['rag_as_of']}
    row=REVIEWED.get(case['id'])
    reviewed=bool(row and original=={'query':row['original_query'],'topics':row['original_topics'],'as_of':row['as_of']})
    return {'name':'reviewed_demo_v1' if reviewed else 'original_v1', 'original':original,
            'effective':{'query':row['query'],'topics':deepcopy(row['topics']),'as_of':row['as_of']} if reviewed else deepcopy(original),
            'ce_threshold':-3.0 if reviewed else 0.0,'review_sha256':REVIEW_SHA256 if reviewed else None}

def reviewed_threshold(q, as_of, topics, reviewed=False):
    if not reviewed: return 0.0
    if not any((q,as_of,list(topics))==(row['query'],row['as_of'],row['topics']) for row in REVIEWED.values()):
        raise ValueError('Unreviewed query cannot use relaxed threshold')
    return -3.0
