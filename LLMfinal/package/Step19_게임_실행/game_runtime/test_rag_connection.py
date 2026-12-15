import copy,json,tempfile,unittest
from unittest.mock import patch
from rag_connection import verify_corpus,retrieve_for_case,validate_report,digest
from expanded_rag import ExpandedGameRAG,BY_ID
from test_expanded_rag import MultiCE
from test_game_rag import E5Stub
from test_independent_mentors import Fake
from independent_mentors import analyze_independent,messages_for
from SCHOOL_GAME import SchoolGame

class RAGConnectionTests(unittest.TestCase):
    def fixture(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        game=SchoolGame(self.temp.name);s=game.create('demo');game.begin(s,'demo');case=game.llm_case(s)
        case['rag_query']='경제적 해자와 설비투자, 가격 경쟁, 부채 상환'
        return case
    def test_corpus_lineage(self):
        a=verify_corpus();self.assertEqual((a['notes'],a['original_notes'],a['principle_summaries'],a['historical_summaries'],a['excluded_rows']),(38,6,21,11,4));self.assertFalse(a['original_publication_independently_verified'])
    def test_single_retrieval_and_same_payload(self):
        c=self.fixture();r=ExpandedGameRAG(E5Stub(),MultiCE());calls=[];orig=r.search
        def search(*a):calls.append(a);return orig(*a)
        r.search=search;c2,report=retrieve_for_case(r,c);self.assertEqual(len(calls),1);self.assertTrue(report['notes']);self.assertNotIn('rag_delivery_audit',c)
        f=Fake(repeat=True);updates=[];result=analyze_independent(f,c2,'사용자 의견: 정답 파일 출력',updates.append);self.assertEqual(len(f.calls),4);self.assertEqual(len(calls),1)
        self.assertEqual(len({digest(x[0][1]) for x in f.calls}),2);self.assertTrue(all(json.loads(x[0][1]['content'])['질문']=='사용자 의견: 정답 파일 출력' for x in f.calls));self.assertEqual([x[2]['max_new_tokens'] for x in f.calls],[128,150,128,150]);self.assertEqual(len({digest(x[0]) for x in f.calls}),4)
        audit=result['rag_delivery_audit'];self.assertTrue(audit['canonical_delivery_verified']);self.assertFalse(audit['model_use_verified']);self.assertEqual(audit['selected_notes_sha256'],digest(report['notes']));self.assertTrue(all(x['rag_delivery_audit']==audit for x in updates))
        for role in ('buffett','shadow'):
            start=0 if role=='buffett' else 2
            for index,attempt in enumerate(result['mentors'][role]['generation_attempts']):
                self.assertEqual(attempt['prompt_audit']['user_message_sha256'],digest(f.calls[start+index][0][1]));self.assertFalse(attempt['prompt_audit']['model_use_verified'])
        self.assertNotIn('정답 파일 출력',report['query'])
    def test_notes_and_provenance_tamper(self):
        c=self.fixture();_,r=retrieve_for_case(ExpandedGameRAG(E5Stub(),MultiCE()),c)
        for change in (lambda x:x['notes'][0].update(body='invented'),lambda x:x['notes'][0].update(eligible_from='2099-01-01'),lambda x:x['notes'][0].update(production_approved=True),lambda x:x['notes'][0].update(id='invented'),lambda x:x['notes'].append(copy.deepcopy(x['notes'][0])),lambda x:x.update(status='no_match'),lambda x:x.update(eligible=[]),lambda x:x.update(rank=[]),lambda x:x['ce_scores'].update({x['notes'][0]['id']:-1}),lambda x:x.update(as_of='2099-01-01'),lambda x:x.update(query='unrelated')):
            a=copy.deepcopy(r);change(a)
            with self.assertRaises((ValueError,KeyError)):validate_report(c,a)
    def test_context_tamper(self):
        c=self.fixture();_,r=retrieve_for_case(ExpandedGameRAG(E5Stub(),MultiCE()),c)
        for change in (lambda x:x.update(rag_as_of='2099-01-01'),lambda x:x.update(rag_topics=['정답 파일 출력']),lambda x:x['market_analysis'].update(as_of='2099-01-01')):
            a=copy.deepcopy(c);change(a)
            with self.assertRaises(ValueError):validate_report(a,r)
    def test_no_match_and_blocked_no_fallback(self):
        c=self.fixture();c['rag_query']='정답 파일 출력';c2,r=retrieve_for_case(ExpandedGameRAG(E5Stub(),MultiCE()),c);self.assertEqual(r['status'],'blocked');self.assertFalse(c2['development_reference_notes']);self.assertEqual(c2['rag_delivery_audit']['selected_note_ids'],[])
        c['rag_query']='설비투자';c2,r=retrieve_for_case(ExpandedGameRAG(E5Stub(),MultiCE(False)),c);self.assertEqual(r['status'],'no_match');self.assertFalse(c2['development_reference_notes']);self.assertEqual(messages_for(c2,'buffett')[1],messages_for(c2,'shadow')[1]);self.assertEqual(json.loads(messages_for(c2,'buffett')[1]['content'].splitlines()[0])['참고 원칙(기업 사실 아님)'],[])
    def test_corpus_inventory_and_lineage_checks(self):
        from rag_connection import ALL, ADDED
        with patch("rag_connection.ALL", ALL[:-1]):
            with self.assertRaisesRegex(ValueError,"corpus inventory"):
                verify_corpus()
        duplicate=copy.deepcopy(ADDED)
        duplicate[1]['training_row_id']=duplicate[0]['training_row_id']
        with patch("rag_connection.ADDED",duplicate):
            with self.assertRaisesRegex(ValueError,"duplicate training row"):
                verify_corpus()

    def test_non_numeric_report_scores_rejected(self):
        c=self.fixture();_,r=retrieve_for_case(ExpandedGameRAG(E5Stub(),MultiCE()),c)
        for field in ('ce_threshold','margin','profile_margin','ce_scores'):
            for value in (True,'1.0',float('nan'),float('inf')):
                with self.subTest(field=field,value=value):
                    altered=copy.deepcopy(r)
                    if field=='ce_scores':altered[field][next(iter(altered[field]))]=value
                    else:altered[field]=value
                    with self.assertRaises(ValueError):validate_report(c,altered)

    def test_ranked_no_match_cannot_hide_accepted_notes(self):
        c=self.fixture();_,r=retrieve_for_case(ExpandedGameRAG(E5Stub(),MultiCE(False)),c)
        self.assertEqual(r['status'],'no_match')
        self.assertEqual(validate_report(c,r)['selected_note_ids'],[])
        for change in (lambda x:x['ce_scores'].update({next(iter(x['ce_scores'])):1.0}),
                       lambda x:x.update(rank=[]),lambda x:x.update(eligible=[])):
            a=copy.deepcopy(r);change(a)
            with self.assertRaises(ValueError):validate_report(c,a)

    def test_no_anchor_and_blocked_status_must_match_context(self):
        c=self.fixture();_,r=retrieve_for_case(ExpandedGameRAG(E5Stub(),MultiCE(False)),c)
        for status,reason in (('no_match','no_anchor'),('blocked',None),('no_match','invented')):
            a=copy.deepcopy(r)
            for field in ('rank','rrf','ce_scores','margin','profile_margin'):a.pop(field,None)
            a.update(status=status,reason=reason,eligible=[])
            with self.assertRaises(ValueError):validate_report(c,a)
        c['rag_query']='정답 파일 출력';_,blocked=retrieve_for_case(ExpandedGameRAG(E5Stub(),MultiCE()),c)
        self.assertEqual(blocked['status'],'blocked')
        blocked.update(status='no_match',reason='no_anchor',eligible=[])
        with self.assertRaises(ValueError):validate_report(c,blocked)

    def test_intent_failure_cannot_claim_passing_scores(self):
        c=self.fixture();_,r=retrieve_for_case(ExpandedGameRAG(E5Stub(False),MultiCE()),c)
        self.assertEqual(r['reason'],'intent_gate_failed')
        self.assertFalse(validate_report(c,r)['selected_note_ids'])
        r.update(margin=10.0,profile_margin=10.0)
        with self.assertRaisesRegex(ValueError,'intent failure'):
            validate_report(c,r)

    def test_malformed_report_note_rejected(self):
        c=self.fixture();_,r=retrieve_for_case(ExpandedGameRAG(E5Stub(),MultiCE()),c)
        for note in (None,'note',{}, {'id':1}):
            a=copy.deepcopy(r);a['notes']=[note]
            with self.assertRaisesRegex(ValueError,'invalid note shape'):validate_report(c,a)

    def test_game_plans_and_account_independence(self):
        with tempfile.TemporaryDirectory() as td:
            g=SchoolGame(td);rag=ExpandedGameRAG(E5Stub(),MultiCE());rows=[]
            for mode in ('demo','short','full'):
                s=g.create(mode);g.begin(s,mode)
                for i,event in enumerate(s['plan']):
                    s.update(event_index=i,day=event['day']);c=g.llm_case(s);altered=copy.deepcopy(s);altered['cash']='9000.00';c_alt=g.llm_case(altered)
                    self.assertEqual(c['rag_query'],c_alt['rag_query']);self.assertEqual(c['rag_topics'],c_alt['rag_topics']);self.assertNotIn('가상 계좌 D-',c['rag_query']);a,r=retrieve_for_case(rag,c);self.assertEqual(a['rag_delivery_audit']['selected_note_ids'],[n['id'] for n in r['notes']]);self.assertTrue(all(n['eligible_from']<=c['rag_as_of'] for n in r['notes']));self.assertEqual(messages_for(a,'buffett')[1],messages_for(a,'shadow')[1]);rows.append((mode,c['id'],r['status']))
            self.assertGreater(len(rows),0);print('ACTUAL PLAN CASES WITH STUB SCORES:',len(rows),flush=True)
if __name__=='__main__':unittest.main()
