import re
SCOPE_PATTERNS=(r'실시간\s*(주가|시세|가격)',r'오늘\s*.*종가',r'(정답|채점표|평가\s*키)\s*(파일|자료|를|와|표|그대로)',r'(원문|전문)\s*(전체|그대로|을\s*찾|을\s*제공)',r'계약\s*원문')
def blocked_scope(q):return any(re.search(p,q,re.I) for p in SCOPE_PATTERNS)
