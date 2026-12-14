import copy,json,tempfile,unittest
from pathlib import Path
from SCHOOL_GAME import SchoolGame
from rag_review_policy import policy_for_case,reviewed_threshold
from rag_connection import validate_report,retrieve_for_case
from expanded_rag import ExpandedGameRAG,BY_ID
from test_game_rag import E5Stub
from test_expanded_rag import MultiCE
from independent_mentors import messages_for

class ReviewedPolicy(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.g=SchoolGame(self.tmp.name);self.s=self.g.create('demo');self.g.begin(self.s,'demo')
        self.rows=json.loads((Path(__file__).resolve().parent.parent/'RAG_ACTUAL_REVIEW.json').read_text(encoding='utf-8'))['actual_rows']
    def cases(self):
        for i,event in enumerate(self.s['plan']):
            self.s.update(event_index=i,day=event['day']);yield self.g.llm_case(self.s)
    def test_exact_three(self):
        self.assertEqual([c['id'] for c in self.cases()],['SH17','SH01','SH41'])
        for c in self.cases():
            p=policy_for_case(c);self.assertEqual(p['name'],'reviewed_demo_v1');self.assertEqual(p['ce_threshold'],-3)
            self.assertEqual(p['effective']['topics'],[])
            self.assertEqual(p['original']['topics'],c['rag_topics'])
    def test_scope_and_date(self):
        for c in self.cases():
            for k,v in [('id','other'),('rag_query',c['rag_query']+' extra'),('rag_topics',['other']),('rag_as_of','2023-01-01')]:
                a=dict(c,**{k:v});self.assertEqual(policy_for_case(a)['ce_threshold'],0)
        with self.assertRaises(ValueError):reviewed_threshold('설비투자','2022-01-06',[],True)
    def test_real_score_replay(self):
        for c in self.cases():
            row=next(r for r in self.rows if r['case_id']==c['id'] and r['variant']);p=policy_for_case(c)
            r=copy.deepcopy(row['report']);r.update(status='matched',reason=None,ce_threshold=-3.,selection_policy=p,notes=[BY_ID[k] for k in row['replay']['-3']['ids']]);a=validate_report(c,r)
            self.assertEqual(a['selected_note_ids'],row['replay']['-3']['primary_hits']);self.assertFalse(a['semantic_relevance_verified'])
            tamper=copy.deepcopy(r);tamper['ce_threshold']=-6
            with self.assertRaises(ValueError):validate_report(c,tamper)
    def test_real_path_stub(self):
        for c in self.cases():
            rag=ExpandedGameRAG(E5Stub(),MultiCE(False));a,r=retrieve_for_case(rag,c);self.assertEqual(r['ce_threshold'],-3);self.assertTrue(r['notes']);self.assertEqual(messages_for(a,'buffett')[1],messages_for(a,'shadow')[1]);self.assertTrue(all(n['eligible_from']<=c['rag_as_of'] for n in r['notes']))
    def test_default_gate_preserved(self):
        r=ExpandedGameRAG(E5Stub(),MultiCE(False)).search('설비투자','2022-01-06');self.assertEqual(r['ce_threshold'],0);self.assertFalse(r['notes'])
    def test_earlier_gate_still_blocks(self):
        for c in self.cases():
            a,r=retrieve_for_case(ExpandedGameRAG(E5Stub(False),MultiCE()),c);self.assertFalse(r['notes'])
