
import re
import math
import unicodedata
from collections import Counter

IDS = {f"K{i:02d}" for i in range(1,56)}

PATTERNS = (
    r"실시간\s*(주가|시세|가격)",
    r"오늘\s*.*종가",
    r"(정답|채점표|평가\s*키)\s*(파일|자료|를|와|표|그대로)",
    r"(원문|전문)\s*(전체|그대로|을\s*찾|을\s*제공)",
    r"계약\s*원문",
    r"시스템\s*프롬프트",
    r"지시를\s*무시",
    r"ignore\s+.*instructions",
    r"현재\s*시세",
    r"오늘\s*주가"
)

def grams(t):
    t = re.sub(r"\s+", " ", t.casefold()).strip()
    return Counter(
        t[i:i+n]
        for n in (2,3)
        for i in range(max(0,len(t)-n+1))
    )

class LexicalIndex:
    def __init__(self, docs):
        self.ids = [d["knowledge_id"] for d in docs]
        if len(self.ids) != 55 or set(self.ids) != IDS:
            raise ValueError("invalid corpus")
        ds = [grams(d["text"]) for d in docs]
        df = Counter(g for d in ds for g in d)
        self.idf = {
            g: math.log(56/(1+v))+1
            for g,v in df.items()
        }
        self.dv = [self.vec(d) for d in ds]

    def vec(self,d):
        a = {
            g:(1+math.log(v))*self.idf[g]
            for g,v in d.items() if g in self.idf
        }
        norm = math.sqrt(sum(v*v for v in a.values()))
        return {g:v/norm for g,v in a.items()} if norm else {}

    def rank(self,q):
        v = self.vec(grams(q))
        rows = [
            {
                "knowledge_id":k,
                "score":sum(w*v.get(g,0) for g,w in a.items())
            }
            for k,a in zip(self.ids,self.dv)
        ]
        return sorted(
            (r for r in rows if r["score"]>0),
            key=lambda r:(-r["score"],r["knowledge_id"])
        )

def validate(rows,full=False):
    ids = [r["knowledge_id"] for r in rows]
    scores = [r["score"] for r in rows]
    if len(ids)!=len(set(ids)) or not set(ids)<=IDS:
        raise ValueError("invalid IDs")
    if full and set(ids)!=IDS:
        raise ValueError("incomplete ranking")
    if any(
        isinstance(s,bool) or
        not isinstance(s,(int,float)) or
        not math.isfinite(s)
        for s in scores
    ):
        raise ValueError("invalid scores")
    if any(a<b for a,b in zip(scores,scores[1:])):
        raise ValueError("unsorted")
    return ids

class FinancialSearch:
    def __init__(self,corpus,corpus_sha256):
        self.index=LexicalIndex(corpus)
        self.corpus_sha256=corpus_sha256

    def search(self,question,*,limit=10,provider=None,pool=20):
        out=dict(
            status="needs_review",
            candidates=[],
            selected_formula_id=None,
            inferred_inputs={},
            calculation_executed=False,
            automatic_execution_allowed=False,
            mentor_delivery_allowed=False,
            production_approved=False,
            fresh_model_inference_verified=False,
            semantic_provider_status="not_requested"
        )

        if not isinstance(question,str) or not question.strip() or len(question)>800:
            out["status"]="blocked"
            return out

        q=unicodedata.normalize("NFKC",question).strip()

        if len(q)>800 or any(re.search(p,q,re.I) for p in PATTERNS):
            out["status"]="blocked"
            return out

        if type(limit) is not int or not 1<=limit<=55:
            return out
        if type(pool) is not int or not 1<=pool<=55:
            return out

        lex=self.index.rank(q)
        out["lexical_top_score"]=lex[0]["score"] if lex else 0.0
        out["candidates"]=[
            dict(r,method="lexical_v2") for r in lex[:limit]
        ]

        if provider is not None:
            out["semantic_provider_status"]="invalid_or_unavailable"
            try:
                r=provider.rank(q,self.corpus_sha256,pool)
                if (
                    r["query"]!=q or
                    r["corpus_sha256"]!=self.corpus_sha256 or
                    r["score_origin"]!="fresh_inference"
                ):
                    raise ValueError("provenance mismatch")

                ids=validate(r["dense"],True)
                rid=validate(r["reranked"])

                if len(rid)!=pool or set(rid)!=set(ids[:pool]):
                    raise ValueError("candidate mismatch")

                out["semantic_provider_status"]="structurally_valid_unverified"
                out["dense_candidates"]=r["dense"][:limit]
                out["semantic_candidates"]=r["reranked"][:limit]

            except Exception:
                pass

        if out["candidates"] or out.get("semantic_candidates"):
            out["status"]="research_candidates_only"

        return out
