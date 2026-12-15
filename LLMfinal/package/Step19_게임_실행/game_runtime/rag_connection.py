"""Audit private retrieval delivery, not retrieval accuracy or semantic correctness."""
import copy, hashlib, json, math, re
from datetime import date
from expanded_rag import ALL, BY_ID, ADDED, ROOT, PINS, context_topics, blocked_context
from rag_review_policy import policy_for_case


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


def verify_corpus():
    audit=json.loads((ROOT/'EXPANDED_SOURCE_AUDIT.json').read_text(encoding='utf-8'))
    sources={x['archive']:x['sha256'] for x in audit['sources']}
    if len(audit['sources'])!=2 or len(sources)!=2:raise ValueError('RAG source inventory mismatch')
    expected={}
    for lane,marker in [('principle','STEP18_3'),('historical','STEP18_4')]:
        matches=[v for k,v in sources.items() if marker in k]
        if len(matches)!=1 or not re.fullmatch(r'[0-9a-f]{64}',matches[0]):raise ValueError('RAG source inventory mismatch')
        expected[lane]=matches[0]
    excluded={x['id'] for x in audit['excluded']}
    if len(audit['excluded'])!=4 or len(excluded)!=4:raise ValueError('RAG exclusion inventory mismatch')
    if len(ALL)!=38 or len(BY_ID)!=38 or len(ADDED)!=32 or BY_ID!={d['id']:d for d in ALL}:raise ValueError('RAG corpus inventory mismatch')
    if len({d['training_row_id'] for d in ADDED})!=32:raise ValueError('RAG duplicate training row')
    if sum(d['lane']=='principle' for d in ADDED)!=21 or sum(d['lane']=='historical' for d in ADDED)!=11:raise ValueError('RAG lane counts mismatch')
    for d in ALL:
        if hashlib.sha256(d['body'].encode()).hexdigest()!=d['sha256'] or d['production_approved'] is not False:raise ValueError('Invalid RAG corpus body or approval')
    for d in ADDED:
        y=d['source_year'];o=d['origin'];lane=d['lane'];row=d['training_row_id']
        if not (type(y) is int and y<=2020 and d['eligible_from']==f'{y+2}-01-01' and d['source_group']==o['source_group']==f'BUFFETT_{y}' and o['independent_review'] is False and row not in excluded and d['training_archive_sha256']==expected[lane] and row.startswith('S18-3-' if lane=='principle' else 'S18-4-') and d['source_type']=='TRAIN_LINEAGE_KOREAN_SUMMARY'):
            raise ValueError('RAG lineage metadata mismatch: '+d['id'])
    return {'notes':38,'original_notes':6,'principle_summaries':21,'historical_summaries':11,'excluded_rows':len(excluded),'corpus_sha256':digest(ALL),'source_metadata_consistent':True,'original_publication_independently_verified':False}


def finite_score(value):
    return type(value) in (int,float) and math.isfinite(value)


def intent_passes(report):
    margin=report.get('margin');profile=report.get('profile_margin');g=PINS['gate']
    if not all(finite_score(x) for x in (margin,profile)):raise ValueError('RAG invalid intent scores')
    return margin>=g['base_e5_threshold'] or (margin>=g['rescue_e5_threshold'] and profile>=g['rescue_profile_threshold'])


def validate_ranked_report(report,eligible,threshold):
    rrf=report.get('rrf');scores=report.get('ce_scores')
    if report.get('eligible')!=eligible or not isinstance(rrf,list) or not all(isinstance(k,str) for k in rrf) or set(rrf)!=set(eligible) or len(rrf)!=len(eligible):raise ValueError('RAG anchor/eligible mismatch')
    shortlist=[k for lane in ('principle','historical') for k in [x for x in rrf if BY_ID[x]['lane']==lane][:4]]
    if not shortlist or not isinstance(scores,dict) or set(scores)!=set(shortlist) or not all(finite_score(x) for x in scores.values()):raise ValueError('RAG shortlist/score mismatch')
    if not intent_passes(report):raise ValueError('RAG intent gate mismatch')
    rank=sorted(shortlist,key=lambda k:(-scores[k],rrf.index(k),k))
    selected=[next((k for k in rank if BY_ID[k]['lane']==lane and scores[k]>threshold),None) for lane in ('principle','historical')]
    if rank!=report.get('rank'):raise ValueError('RAG rank/selection mismatch')
    return [k for k in selected if k is not None]


def validate_report(case,report):
    if not isinstance(report,dict):raise ValueError('RAG report must be an object')
    q=case['rag_query'];as_of=case['rag_as_of'];topics=case['rag_topics']
    if date.fromisoformat(as_of).isoformat()!=as_of or as_of!=case['market_analysis']['as_of'] or as_of!=case['financial_trends']['as_of'] or topics!=context_topics(case['financial_trends']):raise ValueError('RAG case date/topics mismatch')
    policy=policy_for_case(case)
    if report['selection_policy']!=policy or not finite_score(report['ce_threshold']) or report['ce_threshold']!=policy['ce_threshold']:raise ValueError('RAG reviewed policy mismatch')
    q=policy['effective']['query'];topics=policy['effective']['topics']
    if not (report['query']==q and report['as_of']==as_of and report['topics']==topics and report['production_approved'] is False and report['expanded_gate_calibrated'] is False and report['query_source']=='server_authored_situation_and_guarded_trend_topics' and report['scope']=='38_private_development_notes'):raise ValueError('RAG report scope mismatch')
    status=report['status'];notes=report['notes']
    if status not in ('matched','no_match','blocked') or not isinstance(notes,list) or bool(notes)!=(status=='matched') or len(notes)>2:raise ValueError('RAG status/notes mismatch')
    if not all(isinstance(n,dict) and isinstance(n.get('id'),str) for n in notes):raise ValueError('RAG invalid note shape')
    full=q+'\n'+'; '.join(topics) if topics else q
    blocked=not q.strip() or len(q)>800 or len(full)>1000 or blocked_context(full)
    ranking_keys={'rrf','rank','ce_scores'}
    if status=='blocked':
        if not blocked or ranking_keys.intersection(report):raise ValueError('RAG blocked status mismatch')
    else:
        if blocked:raise ValueError('RAG blocked context returned a search result')
        counts={k:len(set(m.group(0).lower() for m in re.finditer(d['anchor'],full,re.I))) for k,d in BY_ID.items() if d['eligible_from']<=as_of}
        eligible=sorted((k for k,n in counts.items() if n),key=lambda k:(-counts[k],k))
        reason=report.get('reason')
        if status=='matched' or reason in ('provisional_ce_review_gate_failed','provisional_ce_positive_gate_failed'):
            selected=validate_ranked_report(report,eligible,policy['ce_threshold'])
            expected_reason=None if selected else ('provisional_ce_review_gate_failed' if policy['name']=='reviewed_demo_v1' else 'provisional_ce_positive_gate_failed')
            if reason!=expected_reason or [n['id'] for n in notes]!=selected:raise ValueError('RAG rank/selection mismatch')
            if any(n!=BY_ID[n['id']] for n in notes):raise ValueError('RAG selected note differs from corpus')
        elif reason=='no_anchor':
            if eligible or report.get('eligible')!=[] or ranking_keys.intersection(report):raise ValueError('RAG no-anchor status mismatch')
        elif reason=='intent_gate_failed':
            if not eligible or report.get('eligible')!=eligible or intent_passes(report) or ranking_keys.intersection(report):raise ValueError('RAG intent failure mismatch')
        elif reason=='token_truncation':
            # The validator cannot reproduce tokenizer execution from a report alone.
            if not eligible or ranking_keys.intersection(report):raise ValueError('RAG truncation status mismatch')
        else:
            raise ValueError('RAG unknown no-match reason')
    return {'contract':'rag_delivery_audit_v1','as_of':as_of,'status':status,'query_sha256':digest({'query':q,'topics':topics,'as_of':as_of}),'selection_policy':policy,'selected_note_ids':[n['id'] for n in notes],'selected_notes_sha256':digest(notes),'report_sha256':digest(report),'canonical_delivery_verified':True,'expanded_gate_calibrated':False,'semantic_relevance_verified':False,'model_use_verified':False,'production_approved':False}


def retrieve_for_case(rag,case):
    """Search exactly once; fail closed on malformed reports, never fill missing notes."""
    case=copy.deepcopy(case)
    policy=policy_for_case(case);effective=policy['effective']
    if policy['name']=='reviewed_demo_v1':
        report=rag.search(effective['query'],effective['as_of'],effective['topics'],True)
    else:
        report=rag.search(effective['query'],effective['as_of'],effective['topics'])
    report=dict(report,selection_policy=policy)
    audit=validate_report(case,report)
    case['development_reference_notes']=copy.deepcopy(report['notes'])
    case['rag_delivery_audit']=audit
    return case,copy.deepcopy(report)
