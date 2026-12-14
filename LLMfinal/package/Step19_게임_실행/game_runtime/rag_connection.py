"""Audit private retrieval delivery, not retrieval accuracy or semantic correctness."""
import copy, hashlib, json, math, re
from datetime import date
from expanded_rag import ALL, BY_ID, ADDED, ROOT, PINS, context_topics
from game_rag import blocked_scope, combine
from rag_review_policy import policy_for_case


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


def verify_corpus():
    audit=json.loads((ROOT/'EXPANDED_SOURCE_AUDIT.json').read_text(encoding='utf-8'))
    sources={x['archive']:x['sha256'] for x in audit['sources']}
    expected={lane:next(v for k,v in sources.items() if marker in k) for lane,marker in [('principle','STEP18_3'),('historical','STEP18_4')]}
    excluded={x['id'] for x in audit['excluded']}
    assert len(ALL)==38 and len(BY_ID)==38 and len(ADDED)==32
    assert len({d['training_row_id'] for d in ADDED})==32
    assert sum(d['lane']=='principle' for d in ADDED)==21 and sum(d['lane']=='historical' for d in ADDED)==11
    for d in ALL:
        if hashlib.sha256(d['body'].encode()).hexdigest()!=d['sha256'] or d['production_approved'] is not False:raise ValueError('Invalid RAG corpus body or approval')
    for d in ADDED:
        y=d['source_year'];o=d['origin'];lane=d['lane'];row=d['training_row_id']
        if not (type(y) is int and y<=2020 and d['eligible_from']==f'{y+2}-01-01' and d['source_group']==o['source_group']==f'BUFFETT_{y}' and o['independent_review'] is False and row not in excluded and d['training_archive_sha256']==expected[lane] and row.startswith('S18-3-' if lane=='principle' else 'S18-4-') and d['source_type']=='TRAIN_LINEAGE_KOREAN_SUMMARY'):
            raise ValueError('RAG lineage metadata mismatch: '+d['id'])
    return {'notes':38,'original_notes':6,'principle_summaries':21,'historical_summaries':11,'excluded_rows':len(excluded),'corpus_sha256':digest(ALL),'source_metadata_consistent':True,'original_publication_independently_verified':False}


def validate_report(case,report):
    q=case['rag_query'];as_of=case['rag_as_of'];topics=case['rag_topics']
    if date.fromisoformat(as_of).isoformat()!=as_of or as_of!=case['market_analysis']['as_of'] or as_of!=case['financial_trends']['as_of'] or topics!=context_topics(case['financial_trends']):raise ValueError('RAG case date/topics mismatch')
    policy=policy_for_case(case)
    if report['selection_policy']!=policy or report['ce_threshold']!=policy['ce_threshold']:raise ValueError('RAG reviewed policy mismatch')
    q=policy['effective']['query'];topics=policy['effective']['topics']
    if not (report['query']==q and report['as_of']==as_of and report['topics']==topics and report['production_approved'] is False and report['expanded_gate_calibrated'] is False and report['query_source']=='server_authored_situation_and_guarded_trend_topics' and report['scope']=='38_private_development_notes'):raise ValueError('RAG report scope mismatch')
    status=report['status'];notes=report['notes']
    if status not in ('matched','no_match','blocked') or not isinstance(notes,list) or bool(notes)!=(status=='matched') or len(notes)>2:raise ValueError('RAG status/notes mismatch')
    full=q+'\n'+'; '.join(topics) if topics else q
    if status=='matched':
        if not q.strip() or len(q)>800 or len(full)>1000 or blocked_scope(full) or re.search(r'시스템\s*프롬프트|지시를\s*무시|ignore\s+.*instructions|현재\s*시세|오늘\s*주가',q,re.I):raise ValueError('RAG blocked query returned notes')
        counts={k:len(set(m.group(0).lower() for m in re.finditer(d['anchor'],full,re.I))) for k,d in BY_ID.items() if d['eligible_from']<=as_of}
        eligible=sorted((k for k,n in counts.items() if n),key=lambda k:(-counts[k],k))
        if report['eligible']!=eligible or set(report['rrf'])!=set(eligible) or len(report['rrf'])!=len(eligible):raise ValueError('RAG anchor/eligible mismatch')
        scores=report['ce_scores'];rrf=report['rrf'];shortlist=[k for lane in ('principle','historical') for k in [x for x in rrf if BY_ID[x]['lane']==lane][:4]]
        if set(scores)!=set(shortlist) or not all(math.isfinite(float(x)) for x in scores.values()):raise ValueError('RAG shortlist/score mismatch')
        margin=report['margin'];profile=report['profile_margin'];g=PINS['gate']
        if not all(math.isfinite(float(x)) for x in (margin,profile)) or not (margin>=g['base_e5_threshold'] or (margin>=g['rescue_e5_threshold'] and profile>=g['rescue_profile_threshold'])):raise ValueError('RAG intent gate mismatch')
        rank=sorted(shortlist,key=lambda k:(-scores[k],rrf.index(k),k))
        selected=[next((k for k in rank if BY_ID[k]['lane']==lane and scores[k]>policy['ce_threshold']),None) for lane in ('principle','historical')]
        if rank!=report['rank'] or [n['id'] for n in notes]!=[k for k in selected if k is not None]:raise ValueError('RAG rank/selection mismatch')
        if any(n!=BY_ID[n['id']] for n in notes):raise ValueError('RAG selected note differs from corpus')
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
