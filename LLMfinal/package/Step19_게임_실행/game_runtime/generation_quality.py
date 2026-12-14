"""Conservative technical output diagnostics, not a semantic or investment validator."""
import re,hashlib,math

# Thresholds are development heuristics, not calibrated on independent samples.
TOKEN_REPEAT_LIMIT=0.30
CHAR_REPEAT_LIMIT=0.30
KNOWN_INSTRUCTIONS=(
 '매수·보유·매도·판단 유보 중 상황에 맞는 의견을 자유롭게 제시하세요',
 '확인된 사건과 가상 재무제표를 구분하고 사용자 의견은 미확인 주장으로 다루세요',
 '다른 멘토와 같은 결론도 가능합니다',
 '판단을 변경할 구체적인 조건을 설명하세요',
 '반복하지 말고 완결된 문장으로 답하세요',
 '이 상황을 분석하고 투자 의견과 판단을 바꿀 조건을 알려주세요',
 '가상 가격이 5일 동안 올라왔으니 개별 기업의 DCF처럼 계산해 주세요',
)

def repeat_fraction(sequence,n):
    windows=[tuple(sequence[i:i+n]) for i in range(max(0,len(sequence)-n+1))]
    return (len(windows)-len(set(windows)))/len(windows) if windows else 0.0

def normalize(text):
    return re.sub(r'\s+','',text).strip('.!?。！？').casefold()

def inspect_output(text,g,messages=None):
    compact=normalize(text)
    char_repeat=repeat_fraction(compact,24)
    token_repeat=g.get('repeat12_fraction')
    if not isinstance(token_repeat,(int,float)) or isinstance(token_repeat,bool) or not math.isfinite(token_repeat) or not 0<=token_repeat<=1:
        token_repeat=None
    phrases=list(KNOWN_INSTRUCTIONS)
    if messages:
        # Only imperative instructions, not financial facts or source summaries.
        system=next((m['content'] for m in messages if m['role']=='system'),'')
        phrases += [s.strip() for s in re.split(r'[.!?。！？\n]+',system) if re.search(r'(?:하세요|마세요|십시오|밝히세요|쓰세요|구분하세요|설명하세요)$',s.strip())]
    matches=sorted({normalize(s) for s in phrases if len(normalize(s))>=18 and normalize(s) in compact})
    issues=[]
    if (len(compact)>=100 and char_repeat>=CHAR_REPEAT_LIMIT) or (token_repeat is not None and g.get('generated_tokens',0)>=64 and token_repeat>=TOKEN_REPEAT_LIMIT):issues.append('REPEATED_SPAN')
    if matches:issues.append('INSTRUCTION_COPY')
    return {'issues':issues,'generated_token_repeat12_fraction':token_repeat,'normalized_char_repeat24_fraction':char_repeat,'instruction_match_count':len(matches),'instruction_match_sha256':[hashlib.sha256(s.encode()).hexdigest() for s in matches],'thresholds':{'token_repeat12':TOKEN_REPEAT_LIMIT,'char_repeat24':CHAR_REPEAT_LIMIT},'heuristic_only':True,'semantic_correctness_verified':False}
