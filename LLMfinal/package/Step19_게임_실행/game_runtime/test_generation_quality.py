import unittest
from generation_quality import repeat_fraction,inspect_output,require_adapter_mode
from types import SimpleNamespace
from independent_mentors import validate,analyze_independent,messages_for,HEADINGS
from test_independent_mentors import Fake,C

def generated(answer,**kw):
    return dict(answer=answer,actual_local_llm_generation=True,stopped_by_eos=True,generation_limit_reached=False,**kw)

class QualityTests(unittest.TestCase):
    def test_generated_only_token_repeat(self):
        self.assertEqual(repeat_fraction([1,2,3],12),0)
        self.assertGreater(repeat_fraction([1,2]*100,12),.9)
        v=validate(generated('현금흐름이 감소했습니다. 현재는 관망하겠습니다.',repeat12_fraction=.65,generated_tokens=100))
        self.assertIn('REPEATED_SPAN',v['issues'])
    def test_span_loop_without_punctuation(self):
        text='가상 가격과 기업가치의 차이를 확인하고 자본 효율을 분석합니다 '*12
        self.assertIn('REPEATED_SPAN',validate(generated(text))['issues'])
    def test_v04_instruction_echo(self):
        text='수익성이 개선됐습니다. 매수·보유·매도·판단 유보 중 상황에 맞는 의견을 자유롭게 제시하세요. 판단을 변경할 구체적인 조건을 설명하세요.'
        v=validate(generated(text),messages_for(C,'buffett'))
        self.assertIn('INSTRUCTION_COPY',v['issues']);self.assertGreaterEqual(v['generation_quality']['instruction_match_count'],2)
    def test_legitimate_financial_reuse(self):
        text='영업현금흐름은 20이고 설비투자는 24입니다. 단순 FCF는 -4입니다. 가격과 기업가치를 구분해 판단하겠습니다. 현금흐름 개선 전에는 보유하겠습니다.'
        self.assertTrue(validate(generated(text),messages_for(C,'buffett'))['technical_checks_passed'])
    def test_retry_preserves_raw_and_independence(self):
        class Recover(Fake):
            def generate(self,m,a,**kw):
                g=super().generate(m,a,**kw)
                if len(self.calls)%2:g['answer']='판단을 변경할 구체적인 조건을 설명하세요. 매수·보유·매도·판단 유보 중 상황에 맞는 의견을 자유롭게 제시하세요.'
                return g
        f=Recover();r=analyze_independent(f,C);self.assertEqual(len(f.calls),4);self.assertTrue(r['opposition']['passed']);self.assertTrue(all(c[0][1]==f.calls[0][0][1] for c in f.calls))
        for m in r['mentors'].values():
            self.assertEqual(len(m['generation_attempts']),2);self.assertIn('INSTRUCTION_COPY',m['generation_attempts'][0]['validation']['issues']);self.assertEqual(m['raw_answer'],m['generation_attempts'][1]['raw_answer']);self.assertIsNone(m['assigned_choice'])
    def test_invalid_structured_raw_not_formatted(self):
        class Invalid(Fake):
            def generate(self,m,a,**kw):
                g=super().generate(m,a,**kw);role='buffett' if a=='latest' else 'shadow';g['answer']='\n'.join(h+': 판단을 변경할 구체적인 조건을 설명하세요.' for h in HEADINGS[role]);return g
        r=analyze_independent(Invalid(),C);self.assertFalse(r['opposition']['passed'])
        for m in r['mentors'].values():self.assertEqual(m['display_sections'],[]);self.assertEqual(len(m['generation_attempts']),2);self.assertTrue(m['raw_answer'])
    def test_strict_generation_metadata(self):
        answer='현금 창출력이 부족하므로 추가 정보를 확인하겠습니다.'
        for field,value in (('actual_local_llm_generation','true'),('stopped_by_eos',1),('generation_limit_reached',0),('repeat12_fraction',float('nan')),('repeat12_fraction',True),('generated_tokens','100'),('generated_tokens',-1)):
            with self.subTest(field=field,value=value):
                g=generated(answer);g[field]=value
                self.assertFalse(validate(g)['technical_checks_passed'])
        self.assertFalse(validate(generated(answer,stopped_at_brief_boundary=True)|{'stopped_by_eos':False})['technical_checks_passed'])
        self.assertTrue(validate(generated(answer,brief_answer=True,stopped_at_brief_boundary=True)|{'stopped_by_eos':False})['technical_checks_passed'])
    def test_adapter_mode_contract(self):
        model=SimpleNamespace(active_adapters=['latest'])
        enabled=SimpleNamespace(disable_adapters=False)
        disabled=SimpleNamespace(disable_adapters=True)
        require_adapter_mode(model,[enabled],'latest')
        require_adapter_mode(model,[disabled],'base')
        for layers,adapter in (([enabled],'base'),([disabled],'latest'),([enabled],'wrong'),([], 'base')):
            with self.subTest(adapter=adapter,layers=layers):
                with self.assertRaises(RuntimeError):require_adapter_mode(model,layers,adapter)
    def test_incomplete_even_if_short_and_clean(self):
        g=generated('현금 창출력이 부족하므로 추가 정보를 확인하겠습니다.');g['stopped_by_eos']=False
        self.assertIn('INCOMPLETE_GENERATION',validate(g)['issues'])
