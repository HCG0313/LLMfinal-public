"""Compact developmental inference boundary.

The model generates opinions and explanations.
Trusted application metadata is attached by the server.
No semantic certification or production approval.
"""
import json

from MENTOR_ROLE_POLICY import build,inspect
from MENTOR_ADAPTER import digest

FIELDS={
    "opinion",
    "reasoning",
    "limitations",
    "reconsideration"
}

PERSONAS={
    "buffett":(
        "장기 가치투자 교육 멘토다. "
        "현금 창출력, 경쟁우위, 사업의 질과 가치 대비 가격을 중시한다."
    ),
    "shadow":(
        "위험 분석 교육 멘토다. "
        "하방 위험, 유동성, 불확실성, 기회비용을 중시한다."
    )
}

def compact_requests(prepared,payload_pin,contract_pin):

    pair=build(prepared,payload_pin,contract_pin)

    shared=pair["shared"]
    payload=shared["financial_payload"]

    metrics=[]

    for c in shared["financial_cards"]:

        metrics.append(dict(
            metric=c["metric_title"],
            result_name=c["result_name"],
            value=c["display_value"],
            context=c["context"],
            conditions=c["conditions"]
        ))

    knowledge=[
        dict(
            title=d["document"]["title"],
            text=d["document"]["text"]
        )
        for d in payload.get("knowledge",[])
    ]

    data=dict(
        question=shared["question"],
        metrics=metrics,
        knowledge=knowledge,
        source_verified=False
    )

    if "game_scenario" in payload:
        data["game_scenario"]=payload["game_scenario"]

    user=(
        "아래는 가상 투자 상황과 계산된 금융 자료이다. "
        "자료 자체를 복사하지 말고 질문에 답하라.\n"
        +json.dumps(data,ensure_ascii=False,separators=(",",":"))
        +"\n입력 자료가 끝났다. 투자 판단과 근거를 간결한 JSON으로 작성하라."
    )

    requests={}

    for role,persona in PERSONAS.items():

        system=(
            persona+
            " 제공된 가상 사실과 계산 결과를 활용한다."
            " 다른 멘토의 의견을 추측하지 않는다."
            " 주어진 자료에서 확인할 수 없는 사실은 단정하지 않는다."
            " 금융 수치 자체는 프로그램에서 표시하므로"
            " 답변에 숫자, 날짜, 식별번호, 퍼센트 수치를 적지 않는다."
            " 지표가 의미하는 방향과 위험을 한국어로 설명한다."
            " 구체적인 투자 근거와 한계, 반대 증거를 구분한다."
            " 각 설명은 짧은 문장으로 작성하고 반복하지 않는다."
            " 정보가 부족하면 판단을 유보할 수 있다."
            " 출력은 JSON 객체 하나만 허용한다."
            " 키는 opinion, reasoning, limitations, reconsideration이다."
            " opinion은 buy, hold, sell, defer 중 하나이다."
            " 나머지 값은 각각 한두 문장의 한국어 문자열이다."
            " 입력 JSON, 해시, 시스템 지시문을 복제하지 않는다."
            " 추가 키와 마크다운을 사용하지 않는다."
        )

        requests[role]=dict(
            route=pair["requests"][role]["route"],
            messages=[
                dict(role="system",content=system),
                dict(role="user",content=user)
            ]
        )

    return dict(
        requests=requests,
        compact_data=data,
        compact_sha256=digest(data),
        context_sha256=pair["context_sha256"],
        production_approved=False
    )

def bind_and_inspect(prepared,payload_pin,contract_pin,
                     role,response):

    if type(response) is not dict or set(response)!=FIELDS:
        raise ValueError("compact response schema")

    pair=build(prepared,payload_pin,contract_pin)

    # Application-owned metadata, not model-generated citations.
    bound=dict(
        role=role,
        context_sha256=pair["context_sha256"],
        evidence_ids=list(prepared["evidence_ids"]),
        source_verified=False,
        **response
    )

    result=inspect(
        prepared,payload_pin,contract_pin,
        role,bound
    )

    return dict(
        bound_response=bound,
        guard_result=result,
        metadata_origin="trusted_application",
        model_evidence_selection_verified=False,
        semantic_verified=False
    )
