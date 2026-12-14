"""Research-only batch orchestration. No inferred inputs or automatic approval."""
from copy import deepcopy
from FINANCE_BRIDGE_V2 import digest, core

class CompositeFinance:
    def __init__(self, bridge): self.bridge=bridge
    def preview(self, question): return self.bridge.preview(question)
    def prepare(self, question, items):
        p=self.preview(question)
        if p['status']!='research_candidates_only': raise ValueError('parent_blocked')
        if type(items) is not list or not 2<=len(items)<=8: raise ValueError('batch_size')
        allowed={r['knowledge_id'] for r in p['candidates']}; ids=set(); formulas=set(); entries=[]
        for item in items:
            if type(item) is not dict or set(item)!= {'question','request','review'}: raise ValueError('item_schema')
            q=item['question']; r=item['request']; review=item['review']
            if type(r) is not dict or type(review) is not dict: raise ValueError('item_schema')
            k=r.get('formula_id'); rid=r.get('request_id')
            if type(k) is not str or k not in allowed or core.REQUIREMENTS[k]['kind']!='numerical': raise ValueError('formula_not_eligible')
            if type(rid) is not str or not rid or rid in ids or k in formulas: raise ValueError('duplicate_or_invalid_id')
            ids.add(rid); formulas.add(k)
            sub=self.preview(q)
            if sub['status']!='research_candidates_only' or k not in {x['knowledge_id'] for x in sub['candidates']}: raise ValueError('subquestion_not_eligible')
            required=dict(reviewed=True,formula_id=k,review_sha256=sub['review_sha256'],request_sha256=digest(r))
            if review.get('reviewed') is not True or review!=required: raise ValueError('item_review_mismatch')
            entries.append(dict(formula_id=k,request_id=rid,request_sha256=digest(r),subquestion_sha256=digest(q)))
        return dict(parent_review_sha256=p['review_sha256'],items=entries,execution_mode='independent_no_aggregation',batch_sha256=digest({'parent':p['review_sha256'],'items':items}))
    def execute(self, question, items, batch_review=None):
        out=dict(status='review_required',items=[],calculation_executed=False,dispatcher_invoked=False,automatic_execution_allowed=False,mentor_delivery_allowed=False,production_approved=False,development_only=True,review_authenticated=False,source_facts_independently_verified=False,aggregate_value=None)
        try:
            items=deepcopy(items); plan=self.prepare(question,items)
            if type(batch_review) is not dict or batch_review.get('reviewed') is not True or batch_review!={'reviewed':True,'batch_sha256':plan['batch_sha256']}: return out
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError,RecursionError,UnicodeError): return dict(out,status='batch_rejected')
        for item in items:
            r=self.bridge.calculate(item['question'],item['request'],item['review'])
            out['items'].append(dict(request_id=item['request']['request_id'],formula_id=item['request']['formula_id'],outcome=r))
        n=sum(x['outcome']['calculation_executed'] is True for x in out['items'])
        out.update(status='complete_development_only' if n==len(items) else 'partial_development_only' if n else 'no_success',calculation_executed=bool(n),dispatcher_invoked=any(x['outcome']['dispatcher_invoked'] for x in out['items']),success_count=n,requested_count=len(items),plan=plan)
        out['batch_evidence_sha256']=digest(out)
        return out
