"""Rebuild the 22-slide dated update from the preserved public PPTX."""
import argparse
import io
import json
from pathlib import Path
from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

SPEC = json.loads(r'''{"9":{"title":"수집 자료의 검토와 실제 활용","kicker":"원천 자료 · 학습 문답 · 검색 근거를 구분","source":"https://github.com/HCG0313/LLMfinal-public/blob/main/LLMfinal/docs/data-inventory.md","foot":"자료 구성 | 공개 데이터 목록 · B12 학습 기록","table":[["구분","활용","수량"],["원천 자료","수집 700개 · 동일 파일 147개 제외","553개"],["게임 사건","가상 사건 카탈로그","64개"],["과거 V04 추가학습","게임 맥락 12 · 조건 변경 12 · 재사용 24","48문답"],["현재 V10 추가학습","V09 계승 · 금융 지식 · 판단 · 교정","252문답"],["현재 게임 RAG","기본 6개 + 확장 32개 참고 근거","38개"]],"widths":[2.45,6.55,2.83],"row_h":0.6,"size":18,"callout":"자료 파일의 개수와 실제 학습 문답 수는 다른 단위입니다."},"10":{"title":"전체 LLM 시스템 구조","kicker":"동일한 사건 근거에서 두 멘토가 독립적으로 생성","source":"https://github.com/HCG0313/LLMfinal-public/tree/main/LLMfinal/research/v10-game-preview","foot":"현재 실행: V07 엔진 + V10 Epoch 1 / Shadow Base","cards":[["투자 사건","01","시장 · 재무 공개 시점"],["근거 구성","02","Hybrid RAG · 금융 계산"],["역할별 생성","2개 역할","V10 LoRA / Base"]],"card_h":2.65,"callout":"생성 기술 검사 → 두 의견 각각 확인 → 사용자 A/B 선택 → 가상 계좌 정산","extra":"결론의 강제 대립 없음 · 계산 결과와 생성 문장 분리 · 미확인 근거는 명시"},"11":{"title":"두 AI 멘토의 역할과 모델","kicker":"같은 기반 모델, 서로 다른 관점과 어댑터","source":"https://github.com/HCG0313/LLMfinal-public/tree/main/LLMfinal/training/v10-epoch1","foot":"현재 모델 핀과 독립 생성 계약 | V10 E1 / Shadow Base","cards":[["가치 중심 멘토","V10 Epoch 1","Qwen3-4B + LoRA 활성\n장기 현금창출력 · 기업가치 · 가격\n사업의 질과 판단 변경 조건"],["위험 분석 멘토","Qwen3-4B Base","LoRA 비활성화\n하방 위험 · 유동성 · 불확실성\n확인할 정보와 판단 변경 조건"]],"callout":"두 멘토가 같은 결론을 내릴 수 있으며 최종 판단은 사용자가 합니다."},"12":{"title":"LLM 파인튜닝 방법","kicker":"기존 V09 어댑터를 계승한 V10 QLoRA·SFT","source":"https://github.com/HCG0313/LLMfinal-public/blob/main/LLMfinal/research/2026-12-14/B12/B12_FINAL_RESULTS_20261214.md","foot":"B12 실제 학습 기록 | 2 epoch 실험, 현재 적용은 Epoch 1","cards":[["모델 준비","NF4 · BF16","Qwen3-4B 기반 고정\nLoRA r=8 / alpha=16\nq_proj · v_proj"],["학습 입력","252문답","Assistant-only Loss\n21,853 토큰/epoch\n최대 3,991토큰"],["실제 학습","126회","AdamW · LR 2e-5\n2 epoch · 2,949,120 파라미터\n144/144 텐서 변경"]],"callout":"V10 E1·E2를 보존하고 평가를 통해 E1을 현재 기본 모델로 선택"},"13":{"title":"가치투자 멘토의 학습 데이터","kicker":"V04 48문답에서 V10 252문답으로 확장","source":"https://github.com/HCG0313/LLMfinal-public/tree/main/LLMfinal/training/v10-epoch1","foot":"V10 학습 문답 252개 | 원본 코드·데이터·가중치 해시 감사","bars":[["V09 재학습",111],["금융 전문지식",55],["역사적 가치투자 판단",50],["신규 오류 교정",36]],"callout":"알려진 평가 문항 184개와 직접·고유사도 중복 0건 (의미 누출 검수는 미완료)"},"14":{"title":"실제 모델 답변 평가","kicker":"초기 V04 추가학습이 항상 품질을 높인 것은 아니다","source":"https://github.com/HCG0313/LLMfinal-public/tree/main/LLMfinal/package/모델_평가","foot":"보존 V04 동일 조건 평가 | 질문 6개 · 내부 채점, V10 성적 아님","cards":[["기본 모델","16 / 18","동일한 역할 지시와 입력\n질문 대응 · 사실 보존 · 판단 근거"],["V04 LIGHT","10 / 18","동일한 평가 조건\n추가학습만으로 품질 개선 확인 실패"]],"callout":"초기 실패를 숨기지 않고 금융 지식·판단 데이터 및 검색·계산 구조를 보완했습니다."},"15":{"title":"RAG 검색 성능 평가","kicker":"B12 별도 검색 실험: 어휘 검색과 E5+BGE 비교","source":"https://github.com/HCG0313/LLMfinal-public/blob/main/LLMfinal/research/2026-12-14/B12/B12_FINAL_RESULTS_20261214.md","foot":"B12 검색 85건 중 양성 65건 | 게임 38개 검색 근거와 별도 실험","table":[["지표","기존 어휘 검색","E5 + BGE"],["Hit@1","49.23%","95.38%"],["Hit@5","78.46%","100.00%"],["All@5","73.85%","96.92%"],["MRR@10","0.620812","0.971795"]],"widths":[3.45,4.19,4.19],"row_h":0.66,"size":20,"callout":"검색 게이트: 양성 유지 62/65 · 음성 차단 12/12 · 실제 격리 API 검색 2/4"},"16":{"title":"추가학습 이후 판단 성능","kicker":"V10 E1 선택 근거와 V12 미채택 이유","source":"https://github.com/HCG0313/LLMfinal-public/blob/main/LLMfinal/research/2026-12-14/B12/B12_FINAL_RESULTS_20261214.md","extra_source":"https://github.com/HCG0313/LLMfinal-public/blob/main/B13-RESEARCH-20261215.md","foot":"B12: RAG·계산기 미사용, 76문항 평가 | B13 V12 후속 비교 별도","table":[["평가 항목","V04","V10 E1","V10 E2","V12 E1"],["판단 라벨","8/16","15/16","15/16","15/16"],["대조쌍 모두 정답","2/8","7/8","7/8","7/8"],["EOS 종료","74/76","76/76","76/76","76/76"],["신규 수치 문자열 검출","2/7","2/7","1/7","—"],["실제 수치 일치 확인","—","2/7","—","1/7"]],"widths":[4.23,1.9,1.9,1.9,1.9],"row_h":0.59,"size":17,"callout":"V10·V12 신규 합성 판단 모두 5/16. V12는 기본 모델로 적용하지 않음."},"17":{"title":"두 멘토의 실제 답변 비교","kicker":"보존된 V04 Q1 실제 응답 — 현재 V10 응답이 아님","source":"https://github.com/HCG0313/LLMfinal-public/tree/main/LLMfinal/research/v10-game-preview","foot":"2026.12.09 V04 SH17 | 두 답변 기술 검사 통과, 의미 검수 미완료","quotes":[["가치 중심 (V04 LIGHT)","두 분기 연중 영업이익이 증가했지만 가격도 함께 오른 것으로 보입니다.\n내재가치와 가격 차이를 확인하면 투자 결정을 바꿀 수 있습니다."],["그림자 (Base)","투자 가치가 있는지 여부는 아직 확정되지 않았습니다.  \n[R] 내재가치가 산출되지 않아 현재 가격이 낮거나 높은지 판단할 수 없습니다."]],"callout":"같은 결론도 허용 · 실제 내재가치 미산출 · 최신 V10 게임의 실제 응답은 별도 검증"},"18":{"title":"프로젝트 차별점","kicker":"모델의 판단과 사용자 선택, 실제 계산을 분리","source":"https://github.com/HCG0313/LLMfinal-public/tree/main/LLMfinal/research/v10-game-preview","foot":"시스템 설계 및 개발 검증 | 금융 의미 정확도 보증 아님","cards":[["독립 멘토","2개 관점","한 기반 모델 · 역할별 LoRA\n반대 결론을 강제하지 않음"],["근거 관리","검색 + 계산","공개 시점과 출처 확인\n수치 계산과 모델 문장 분리"],["사용자 학습","A/B 선택","두 의견 확인 뒤 거래\n가상 계좌와 미거래 비교"]],"callout":"AI는 판단 근거를 제시하고, 최종 선택과 결과의 해석은 사용자가 합니다."},"19":{"title":"한계 및 향후 개선 방향","kicker":"모델 성능과 시스템 검증을 분리해서 개선","source":"https://github.com/HCG0313/LLMfinal-public/blob/main/LLMfinal/research/2026-12-14/B12/B12_FINAL_RESULTS_20261214.md","foot":"B12/B13 연구 및 현재 실행 검증 | 남은 과제를 명시","table":[["현재 한계","다음 검증"],["모델 수치 정확성 2/7","새 수치 문항 · 독립 의미 채점"],["전체 의미 품질 미검수","근거·누락·오류 검토 및 블라인드 평가"],["현재 V10 GPU 게임 미실행","실제 생성 → 사용자 확인 → 거래 → 종료"],["원본 GPU 재학습 미실행","12개 모델 핀 · 원본 템플릿 · 학습 환경 확인"],["선택 경향은 매수·매도 횟수","위험·보유 비중을 반영한 설명 개선"]],"widths":[5.63,6.2],"row_h":0.6,"size":17,"callout":"CPU·Chromium 통합 성공은 실제 GPU 추론·금융 의미 정확성의 증명이 아닙니다."},"20":{"title":"게임 시연 및 통합 검증","kicker":"실제 Chromium + FastAPI + 가상 계좌","source":"https://github.com/HCG0313/LLMfinal-public/actions/runs/49540969850","foot":"PR #43 · 2026.12.15 실제 CI | 테스트 멘토·합성 인코더 사용","cards":[["Windows + Linux","406/406","Python 회귀 테스트"],["세 사건 시연","2/2","ABA · BAB 경로"],["가상 거래","6/6","계좌 독립 재계산"]],"card_h":2.52,"table":[["최종 계좌 (가상 USD)","ABA","BAB"],["최종 자산","$14,198.82","$14,287.91"],["미거래 대비 선택 효과","+$4.78","+$93.87"]],"widths":[4.45,3.69,3.69],"row_h":0.47,"size":17,"extra":"실제 모델 GPU 시연은 별도 · 투자 추천이 아닌 두 테스트 경로"}}''')
WHITE, GOLD, CYAN, NAVY, PANEL, LINE = 'F3F7FF','FFE391','8DE9F6','123669','16447E','A1C8EC'
I = Inches
rgb = RGBColor.from_string

def box(s,x,y,w,h,fill=PANEL,line=None,rounded=False):
    sh=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE,I(x),I(y),I(w),I(h))
    sh.fill.solid(); sh.fill.fore_color.rgb=rgb(fill)
    if line: sh.line.color.rgb=rgb(line); sh.line.width=Pt(1)
    else: sh.line.fill.background()
    if rounded: sh.adjustments[0]=.10
    return sh

def txt(s,x,y,w,h,value,size=21,color=WHITE,bold=False,align=PP_ALIGN.LEFT):
    sh=s.shapes.add_textbox(I(x),I(y),I(w),I(h)); tf=sh.text_frame
    tf.clear(); tf.word_wrap=True; tf.margin_left=tf.margin_right=I(.03); tf.margin_top=tf.margin_bottom=I(.02)
    tf.vertical_anchor=MSO_ANCHOR.MIDDLE
    for i,line in enumerate(value.split('\n')):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph();p.alignment=align;p.space_after=Pt(3);p.space_before=Pt(0)
        r=p.add_run();r.text=line;r.font.name='NanumGothic';r.font.size=Pt(size);r.font.bold=bold;r.font.color.rgb=rgb(color)

def composite(old,index):
    im=Image.new('RGB',(1672,941),'white')
    for sh in old.slides[index-1].shapes:
        if sh.shape_type==MSO_SHAPE_TYPE.PICTURE:
            a=Image.open(io.BytesIO(sh.image.blob)).convert('RGB')
            x,y,w,h=map(round,(sh.left/old.slide_width*1672,sh.top/old.slide_height*941,sh.width/old.slide_width*1672,sh.height/old.slide_height*941))
            im.paste(a.resize((w,h),Image.Resampling.LANCZOS),(x,y))
    return im

def pic(s,im):
    b=io.BytesIO();im.save(b,format='PNG');b.seek(0)
    s.shapes.add_picture(b,0,0,I(13.333333),I(7.5))

def card(s,x,y,w,h,tag,big,desc):
    box(s,x,y,w,h,NAVY,LINE,True)
    txt(s,x+.18,y+.16,w-.36,.41,tag,19,CYAN,True,PP_ALIGN.CENTER)
    txt(s,x+.16,y+.62,w-.32,.86,big,31,GOLD,True,PP_ALIGN.CENTER)
    txt(s,x+.24,y+1.55,w-.48,h-1.69,desc,17,WHITE,False,PP_ALIGN.CENTER)

def table(s,spec,y):
    h=spec['row_h']
    for i,row in enumerate(spec['table']):
        x=.73
        for j,(v,w) in enumerate(zip(row,spec['widths'])):
            box(s,x,y+i*h,w,h,NAVY if i==0 else PANEL,LINE)
            txt(s,x+.09,y+i*h+.025,w-.18,h-.05,str(v),spec['size'] if i else 17,CYAN if i==0 else (GOLD if j==len(row)-1 and j else WHITE),i==0 or j==0,PP_ALIGN.LEFT if j==0 else PP_ALIGN.CENTER)
            x+=w

def build(source,output):
    old=Presentation(source)
    if len(old.slides)!=22 or abs(old.slide_width/old.slide_height-16/9)>=.001:
        raise ValueError('expected original 22-slide 16:9 deck')
    if output.exists(): raise FileExistsError(output)
    new=Presentation();new.slide_width=old.slide_width;new.slide_height=old.slide_height
    bg=composite(old,20)
    for i in range(1,23):
        s=new.slides.add_slide(new.slide_layouts[6])
        if i==1:
            im=composite(old,1)
            ImageDraw.Draw(im).rectangle((790,367,1346,418),fill=(23,62,125))
            pic(s,im)
            txt(s,6.35,2.94,4.32,.40,'홍찬기 | 2026.12.15 업데이트',16,WHITE,True,PP_ALIGN.RIGHT)
            s.notes_slide.notes_text_frame.text='기존 삽화 유지, 이전 식별 문구 제거.'
            continue
        if str(i) not in SPEC:
            pic(s,composite(old,i))
            if i in (5,6,7):
                box(s,8.15,.64,3.35,.43,NAVY,rounded=True)
                txt(s,8.25,.65,3.15,.40,'12.09 기존 발표 화면',15,GOLD,True,PP_ALIGN.CENTER)
                s.notes_slide.notes_text_frame.text='2026-12-09 기존 화면. 최신 V10 GPU 시연이 아님.'
            continue
        spec=SPEC[str(i)]
        pic(s,bg);box(s,.64,.57,6.95,.74,NAVY,rounded=True)
        txt(s,.89,.60,6.45,.64,spec['title'],27,bold=True)
        txt(s,11.78,.62,.8,.57,f'{i-2:02d}',20,bold=True,align=PP_ALIGN.RIGHT)
        txt(s,.72,1.62,11.9,.50,spec['kicker'],24,GOLD,True,PP_ALIGN.CENTER)
        txt(s,.88,6.72,11.55,.27,spec['foot'],12,WHITE,False,PP_ALIGN.CENTER)
        s.notes_slide.notes_text_frame.text='2026-12-15 후속 업데이트. 출처: '+spec['source']+'\n'+spec.get('extra_source','')
        if 'cards' in spec:
            count=len(spec['cards']); gap=.15; width=(11.68-(count-1)*gap)/count
            for j,values in enumerate(spec['cards']):
                card(s,.83+j*(width+gap),2.24 if i==20 else 2.33,width,spec.get('card_h',3.25),*values)
        if 'table' in spec:
            table(s,spec,4.99 if i==20 else 2.28)
        if 'bars' in spec:
            for j,(label,value) in enumerate(spec['bars']):
                y=2.40+j*.77
                txt(s,.86,y,3.78,.56,label,21,WHITE,True);box(s,4.76,y+.13,6.3*value/111,.29,CYAN if j%2==0 else GOLD)
                txt(s,11.13,y,1.14,.58,str(value)+'개',22,GOLD,True,PP_ALIGN.RIGHT)
        if 'quotes' in spec:
            for j,(label,value) in enumerate(spec['quotes']):
                x=.83+j*5.94
                box(s,x,2.47,5.73,3.10,NAVY,LINE,True)
                txt(s,x+.21,2.64,5.31,.47,label,22,GOLD,True,PP_ALIGN.CENTER)
                txt(s,x+.29,3.23,5.15,1.96,value,20)
        if 'callout' in spec:
            y=5.52 if i==10 else 6.08
            box(s,.75,y,11.83,.45,NAVY,rounded=True)
            txt(s,.95,y+.01,11.43,.43,spec['callout'],15,WHITE,True,PP_ALIGN.CENTER)
        if 'extra' in spec:
            txt(s,.88,6.03 if i==10 else 6.45,11.55,.36 if i==10 else .24,spec['extra'],16 if i==10 else 12,CYAN,False,PP_ALIGN.CENTER)
    new.core_properties.title='투자 판단 비교를 위한 LLM 기반 멘토링 시스템 — V10 업데이트'
    new.core_properties.subject='2026-12-15 후속 검증 반영'
    new.core_properties.author='LLMfinal';new.core_properties.last_modified_by='LLMfinal'
    new.save(output)
    print('PRESENTATION_UPDATE_OK: 22 slides, 12 rebuilt content slides, original preserved')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();build(a.source,a.output)
