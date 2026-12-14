"""Development-only bridge. Explicit review is a caller attestation, not authentication.
Never infer inputs, choose a formula, or deliver results to a mentor automatically.
"""
import copy, json, hashlib
import finance_core as core
import finance_engine_guarded as guarded
from FINANCIAL_DISPATCHER_V1 import FinancialDispatcher
from SEARCH_INTERFACE import FinancialSearch

def digest(obj):
    return core.sha(obj)

EXCEPTION_FIXTURES = {'dd88df07a5f5a7b73322eeb5068aebf07271b85979d4b6858f51d83239ab8d17': {'test_id': 'R16', 'formula_id': 'K53', 'scope': 'consolidated'}, '8d20e7f98492a7861932ee053e2911d50984f4c9a2e6fc0b5f509d9c7dea0e19': {'test_id': 'R17', 'formula_id': 'K53', 'scope': 'consolidated'}, '926efaf368bd7011b34ad185539e91c7f743329ced444c9d909c16a783ade94b': {'test_id': 'R18', 'formula_id': 'K53', 'scope': 'consolidated'}, 'db77a9f7972bd97ccfe3affe56e0d3c7eec3a67fee0c10979c8ce45137c57dc1': {'test_id': 'roa_zero_assets', 'formula_id': 'K53', 'scope': 'consolidated'}, '283838d31d694a0281903b4e954cc6e9bfe72022c425b8c57d195748b213cf3c': {'test_id': 'roa_negative_assets', 'formula_id': 'K53', 'scope': 'consolidated'}, '372c2ac6fa72fd797b87d7ed651950a47c41d3000cd68225d0342b8962d47fcc': {'test_id': 'roa_unconfirmed_scope', 'formula_id': 'K53', 'scope': 'consolidated'}, '0085a576791368c3e64142b1c86f8bca3deb9859b1cbc3ed7f23fe3b8cd26831': {'test_id': 'V12', 'formula_id': 'K23', 'scope': 'development_fixture'}, '02f24d473aef5fd5a99418e09dcbc9b68f99281614a9a55cdfa938fa68680f11': {'test_id': 'V13', 'formula_id': 'K23', 'scope': 'development_fixture'}, 'bca8d80e7156bc8d19124202b4a039e785dd58fe2c29ca98ad31fa22a6c1724f': {'test_id': 'V14', 'formula_id': 'K23', 'scope': 'development_fixture'}, 'cebd10aec24c275f5fb86515f965e84fa5cfc32a5c5ddc84ca5666f6de8b24a0': {'test_id': 'V24', 'formula_id': 'K23', 'scope': 'development_fixture'}, '7b3d141aefd2d002c930e5f751beb872e373a51555f00c7e1cde1d22542f87c9': {'test_id': 'zero_conservative_value', 'formula_id': 'K23', 'scope': 'development_fixture'}, '6de7ebf33df2508769be631971bce6898aa1bd8928decf36182f3a5c2c0f8912': {'test_id': 'negative_market_price', 'formula_id': 'K23', 'scope': 'development_fixture'}, '9b0c5ac1148d95c3649f35aacd926db7797266bc9aea3524d1f5d775e3788eb7': {'test_id': 'mixed_total_and_per_share_basis', 'formula_id': 'K23', 'scope': 'development_fixture'}}


def scope_policy(request):
    """Development contract only. Synthetic labels are attestations, not proof.
    Preserve legacy exact fixtures; admit new special scopes only for matching
    formula, synthetic entity and assumption-only, consistently scoped inputs.
    The existing engine still checks units, periods and formula conditions.
    """
    c = request.get('context', {})
    scope = c.get('scope')
    if scope in ('synthetic_company','synthetic_portfolio','synthetic_bond','synthetic_insurance','synthetic_credit','synthetic_investment','synthetic'):
        return 'existing_synthetic_scope'
    if digest(request) in EXCEPTION_FIXTURES:
        return 'legacy_exact_fixture'
    k = request.get('formula_id')
    if (k, scope) not in (('K23','development_fixture'),('K53','consolidated')):
        return None
    entity = c.get('entity')
    if type(entity) is not str or not entity.startswith('SYNTHETIC_') or len(entity) <= 10:
        return None
    inputs = request.get('inputs')
    if type(inputs) is not dict or not inputs:
        return None
    for a in inputs.values():
        if type(a) is not dict or a.get('evidence_kind') != 'assumption': return None
        if any(a.get(f) != c.get(f) for f in ('entity','scope','start','end')): return None
        if type(a.get('source_ref')) is not str or not a['source_ref'].strip(): return None
    return 'new_synthetic_assumption_scope'

class FinanceBridge:
    def __init__(self, corpus):
        self.documents = {r["knowledge_id"]:copy.deepcopy(r) for r in corpus}
        self.corpus_sha256 = digest(corpus)
        self.searcher = FinancialSearch(copy.deepcopy(corpus), self.corpus_sha256)
        self.dispatcher = FinancialDispatcher(lambda req: guarded.handle_json(json.dumps(req,ensure_ascii=False,allow_nan=False)))

    def preview(self, question):
        result = self.searcher.search(question,limit=20)
        return dict(result, corpus_sha256=self.corpus_sha256,
                    review_sha256=digest({'question':question,'result':result,'corpus':self.corpus_sha256}) if isinstance(question,str) and result['status']!='blocked' else None)

    def calculate(self, question, request, review=None):
        out=dict(status='review_required',result=None,selected_formula_id=None,calculation_executed=False,dispatcher_invoked=False,automatic_execution_allowed=False,mentor_delivery_allowed=False,production_approved=False,development_only=True,evidence_verified=False)
        try:
            p=self.preview(question)
            if p['status']=='blocked': return dict(out,status='blocked')
            if p['status']!='research_candidates_only': return out
            if type(request) is not dict or type(review) is not dict: return out
            k=request.get('formula_id')
            if type(k) is not str or k not in core.REQUIREMENTS: return dict(out,status='unknown_formula')
            if core.REQUIREMENTS[k]['kind']!='numerical': return dict(out,status='knowledge_only')
            if k not in {r['knowledge_id'] for r in p['candidates']}: return dict(out,status='formula_not_in_candidates')
            # A reviewed fixture cannot silently become a real-company calculation.
            scope_mode = scope_policy(request)
            if scope_mode is None: return dict(out,status='scope_not_supported')
            required={'reviewed':True,'formula_id':k,'review_sha256':p['review_sha256'],'request_sha256':digest(request)}
            if review.keys()!=required.keys() or review.get('reviewed') is not True or review!=required: return out
            encoded=json.dumps(request,ensure_ascii=False,allow_nan=False)
            if len(encoded.encode('utf-8'))>core.MAX_JSON_BYTES:return dict(out,status='invalid_request')
            r=self.dispatcher.execute(request)
            out['dispatcher_invoked']=True
            value=r.get('result')
            if r.get('dispatch_status')!='executed' or r.get('executor_input_mutated') is not False or not isinstance(value,dict):return dict(out,status='dispatch_error')
            if value.get('status')!='ok':return dict(out,status='contract_rejected',error_code=value.get('error_code'),error_field=value.get('field'))
            if value.get('formula_id')!=k or value.get('request_id')!=request.get('request_id') or value.get('request_sha256')!=required['request_sha256'] or value.get('result_sha256')!=digest({a:b for a,b in value.items() if a!='result_sha256'}):return dict(out,status='result_integrity_error')
            doc=self.documents[k]
            evidence=dict(schema='finance_evidence_v1',formula_id=k,knowledge_title=doc['title'],knowledge_document_sha256=digest(doc),requirements_source_sha256=doc['source_file_sha256'],corpus_sha256=self.corpus_sha256,review_sha256=p['review_sha256'],request_sha256=required['request_sha256'],result_sha256=value['result_sha256'],context=copy.deepcopy(request['context']),inputs=copy.deepcopy(request['inputs']),formula=copy.deepcopy(core.REQUIREMENTS[k]['formula']),conditions=copy.deepcopy(core.REQUIREMENTS[k]['conditions']),warnings=copy.deepcopy(value['warnings']),evidence_status=value['evidence_status'],source_facts_independently_verified=False,review_authenticated=False,mentor_delivery_allowed=False,production_approved=False,fixture_exception=copy.deepcopy(EXCEPTION_FIXTURES.get(digest(request))),scope_policy=scope_mode)
            evidence['evidence_sha256']=digest(evidence)
            return dict(out,status='calculated_development_only',result=copy.deepcopy(value),selected_formula_id=k,calculation_executed=True,evidence=evidence)
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError,UnicodeError,RecursionError):return dict(out,status='invalid_request')
