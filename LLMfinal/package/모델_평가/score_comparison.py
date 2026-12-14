import csv
import hashlib
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONDITIONS = ("base", "adapter", "value_live", "shadow_live")
LABELS = ("Qwen3-4B 기본", "Qwen3-4B + V04 LIGHT LoRA", "가치 중심 멘토", "그림자 멘토")

def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))

def candidates(row):
    for condition in CONDITIONS:
        if condition in ("base", "adapter"):
            result = row[condition]
            yield condition, result["generation"]["answer"], result["generation"], result["validation"]
        else:
            role = "buffett" if condition == "value_live" else "shadow"
            result = row["production"]["mentors"].get(role) or {}
            yield condition, result.get("raw_answer", ""), result.get("generation", {}), result.get("validation", {})

def key(qid, condition):
    return hashlib.sha256(f"mentor-evaluation-dec09:{qid}:{condition}".encode()).hexdigest()[:10]

def review(rows):
    for row in rows:
        print(row["id"], row["case"], row["question"])
        print("사실:", row["facts"], "미확인:", row["unknowns"], "채점기준:", row["reference"])
        for code, answer in sorted((key(row["id"], c), a) for c, a, _, _ in candidates(row)):
            print(code, answer)

def report(rows):
    grades = read("grades.json")
    items = []
    for row in rows:
        for c, answer, gen, validation in candidates(row):
            rubric = grades[key(row["id"], c)]
            assert len(rubric) == 5 and all(n in (0, 1) for n in rubric[:4])
            direct, facts, reasoning, severe, explanation = rubric
            items.append({
                "question_id": row["id"], "condition": c, "question": row["question"], "answer": answer,
                "direct": direct, "facts": facts, "reasoning": reasoning, "severe": severe,
                "semantic_points": direct + facts + reasoning, "technical_pass": validation.get("technical_checks_passed", False),
                "seconds": round(gen["elapsed_seconds"], 3) if "elapsed_seconds" in gen else None,
                "tokens": gen.get("generated_tokens"), "comment": explanation,
            })
    with (ROOT / "scores.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(items[0]))
        writer.writeheader()
        writer.writerows(items)
    summary = {}
    for c in CONDITIONS:
        group = [row for row in items if row["condition"] == c]
        summary[c] = {k: sum(r[k] for r in group) for k in ("direct", "facts", "reasoning", "severe", "semantic_points", "technical_pass")}
        summary[c]["median_generation_seconds"] = round(statistics.median(r["seconds"] for r in group if r["seconds"] is not None), 2)
    assert len(rows) == 6 and len(items) == 24
    for row in rows:
        assert row["base"]["generation"]["prompt_sha256"] == row["adapter"]["generation"]["prompt_sha256"]
    headline = "# Qwen3-4B 멘토 비교 평가"
    lines = [headline, "", "2026-12-09. 시연 사건 3개에서 질문 6개를 실제 생성하여 비교했다.",
             "", "## 1. 기본 모델과 V04 LIGHT LoRA", "",
             "동일한 가치 중심 프롬프트와 생성 옵션을 사용한 첫 답변을 비교했다. 질문별 입력 해시가 6건 모두 일치했다.",
             "", "| 조건 | 질문 대응 /6 | 사실 보존 /6 | 판단 근거 /6 | 합계 /18 | 중대 오류 /6 | 기술 검사 /6 | 생성시간 중앙값 |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    def table_line(c, label):
        k = summary[c]
        return f"| {label} | {k['direct']} | {k['facts']} | {k['reasoning']} | {k['semantic_points']} | {k['severe']} | {k['technical_pass']} | {k['median_generation_seconds']:.2f}초 |"
    lines.extend(table_line(c, label) for c, label in zip(CONDITIONS[:2], LABELS[:2]))
    by_prompt = {(r["question_id"], r["condition"]):r for r in items}
    paired = [by_prompt[row["id"], "adapter"]["semantic_points"] - by_prompt[row["id"], "base"]["semantic_points"] for row in rows]
    lines.extend(["", f"문항별 LoRA 우세 {sum(p>0 for p in paired)}건, 동점 {paired.count(0)}건, 기본 모델 우세 {sum(p<0 for p in paired)}건."])
    lines.extend(["", "## 2. 게임 내 두 역할", "",
                  "각 멘토의 최종 답변을 비교했다. 역할별 프롬프트와 가중치가 함께 달라진다. 생성시간은 최종 응답 1회의 모델 생성 시간이다.",
                  "", "| 조건 | 질문 대응 /6 | 사실 보존 /6 | 판단 근거 /6 | 합계 /18 | 중대 오류 /6 | 기술 검사 /6 | 생성시간 중앙값 |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|"])
    lines.extend(table_line(c, label) for c, label in zip(CONDITIONS[2:], LABELS[2:]))
    completed = sum(row["production"]["opposition"]["passed"] for row in rows)
    generations = sum(row["production"]["actual_llm_generations"] + 1 for row in rows)
    lines.extend(["", f"두 멘토 기술 검사 동시 통과 {completed}/6. 동일 프롬프트 대조군까지 합쳐 실제 생성 {generations}회. LoRA 첫 답변과 게임에서 채택된 가치 중심 답변이 같으면 같은 출력이 양쪽 표에 포함된다."])
    lines.extend(["", "## 3. 근거 전달과 사용 확인", ""])
    for role, label in (("buffett", "가치 중심"), ("shadow", "그림자")):
        responses = [r["production"]["mentors"].get(role) or {} for r in rows]
        grounds = [r.get("question_grounding") or {} for r in responses]
        lines.append(f"- {label} 멘토의 계산 근거 {sum(bool(g.get('calculator')) for g in grounds)}/6, RAG 본문 전달 {sum(bool(g.get('rag')) for g in grounds)}/6, 답변의 참고 표시 {sum(bool(g.get('rag_cited')) for g in grounds)}/6.")
        stray = sum(not g.get("rag") and bool(re.search(r"\[R\]", r.get("raw_answer", ""), re.I)) for r, g in zip(responses, grounds))
        if stray:
            lines.append(f"- {label} 멘토는 연결된 자료가 없는 답변 {stray}건에서 참고 기호를 생성했다. 이를 출처 활용 건수에 포함하지 않았다.")
    lines.extend(["", "자동 확인은 자료 전달과 참고 표시의 관찰이다. 근거 적용의 적절성은 질문별 채점에서 별도로 판단했다.",
                  "", "## 범위", "",
                  "내부 단일 평가자 채점이며 일부 질문은 기능 점검에 사용한 질문이다. 시연 사건과 질문 수가 적어 전체 투자 판단 품질이나 RAG·계산기의 개별 개선 효과를 추정할 수 없다.", "",
                  "질문별 근거와 답변 원문은 scores.csv와 actual_comparison.json에 있다."])
    (ROOT / "MODEL_EVALUATION.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    experiment = read("actual_comparison.json")
    rows = experiment["rows"]
    if len(sys.argv) > 1 and sys.argv[1] == "report":
        report(rows)
    else:
        review(rows)
