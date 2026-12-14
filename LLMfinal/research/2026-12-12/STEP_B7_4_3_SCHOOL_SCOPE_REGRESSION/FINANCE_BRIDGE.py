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

class FinanceBridge:
    def __init__(self, corpus):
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
            if request.get('context',{}).get('scope') not in ('synthetic_company','synthetic_portfolio','synthetic_bond','synthetic_insurance','synthetic_credit','synthetic_investment','synthetic'):
                return dict(out,status='scope_not_supported')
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
            return dict(out,status='calculated_development_only',result=copy.deepcopy(value),selected_formula_id=k,calculation_executed=True)
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError,UnicodeError,RecursionError):return dict(out,status='invalid_request')
