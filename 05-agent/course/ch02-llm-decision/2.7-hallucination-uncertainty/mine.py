"""2.7 模型幻觉与不确定性处理：学习者实现文件。"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, Counter


@dataclass(frozen=True)
class Evidence:
    """表示来自可信知识库的一组结构化事实。"""

    evidence_id: str
    facts: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Claim:
    """表示模型答案中的一条事实声明及其引用。"""

    field: str
    value: str
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True)
class ReviewRequest:
    """描述回答审查所需的字段和风险等级。"""

    question: str
    required_fields: tuple[str, ...]
    risk: Literal["normal", "high"] = "normal"


@dataclass(frozen=True)
class DraftAnswer:
    """表示模型生成但尚未经过运行时验证的回答。"""

    answer: str
    claims: tuple[Claim, ...]  #
    confidence: float  # 置信度
    uncertainty_reason: str | None = None


@dataclass(frozen=True)
class ReviewResult:
    """保存运行时接受或拒答的结果。"""

    status: Literal["accepted", "abstained"]
    answer: str | None
    reasons: tuple[str, ...]
    used_evidence: tuple[str, ...]


def verify_claim(
        claim: Claim,
        evidence_by_id: Mapping[str, Evidence],
        all_evidence: Sequence[Evidence],
        minimum_sources: int,
) -> str | None:
    """校验单条声明，成功返回 None，失败返回原因。"""

    # 检查缺失引用、未知引用、字段冲突和独立支持来源数量。
    if not claim.evidence_ids:
        return f"声明 {claim.field} 未提供证据"

    unknown_ids = sorted(
        evidence_id for evidence_id in set(claim.evidence_ids) if evidence_id not in evidence_by_id
    )
    if unknown_ids:
        return f"声明 {claim.field} 引用了未知证据：{', '.join(unknown_ids)}"

    # 同一字段出现不同事实值时，运行时不能自行选择其中一个版本。
    known_values = {value for item in all_evidence for field, value in item.facts if field == claim.field}
    if len(known_values) > 1:
        return f"字段 {claim.field} 存在冲突证据"

    # fromkeys：去重，tuple：保留顺序，所以这里是保留引用的顺序且去重
    unique_ids = tuple(dict.fromkeys(claim.evidence_ids))
    supporting_ids = [
        evidence_id for evidence_id in unique_ids if
        (claim.field, claim.value) in evidence_by_id[evidence_id].facts
    ]
    if len(supporting_ids) < minimum_sources:
        return (
            f"声明 {claim.field} 只有 {len(supporting_ids)} 个支持来源，"
            f"至少需要 {minimum_sources} 个"
        )

    return None


def review_draft(
        request: ReviewRequest,
        draft: DraftAnswer,
        evidence: Sequence[Evidence],
) -> ReviewResult:
    """根据可信证据审查模型草稿，并决定接受或拒答。"""
    # 检查不确定性、必需字段、重复字段，并逐条校验声明。

    # 表示模型的回答不确定
    if draft.uncertainty_reason:
        return ReviewResult(
            status="abstained",
            answer=None,
            reasons=(f"模型表示不确定：{draft.uncertainty_reason}",),
            used_evidence=(),
        )
    reasons: list[str] = []
    claim_fields = [claim.field for claim in draft.claims]
    # 判断是否存在重复，转set这样结果也是set，避免重复元素
    # duplicate_fields = [claim_field for claim_field in set(claim_fields) if claim_fields.count(claim_field) > 1]
    # 高效的写法
    field_counts = Counter(claim_fields)
    duplicate_fields = sorted(f for f, count in field_counts.items() if count > 1)
    if duplicate_fields:
        reasons.append(f"存在重复声明字段：{', '.join(duplicate_fields)}")
    # 判断是否缺失必须的字段
    missing_fields = sorted(set(request.required_fields) - set(claim_fields))
    if missing_fields:
        reasons.append(f"缺少必需事实：{', '.join(missing_fields)}")

    # 证据id的dict
    evidence_by_id = {item.evidence_id: item for item in evidence}
    minimum_sources = 2 if request.risk == "high" else 1
    for claim in draft.claims:
        reason = verify_claim(claim, evidence_by_id, evidence, minimum_sources)
        if reason:
            reasons.append(reason)

    if reasons:
        return ReviewResult(
            status="abstained",
            answer=None,
            reasons=tuple(reasons),
            used_evidence=(),
        )

    used_evidence = tuple(
        dict.fromkeys(
            evidence_id
            for claim in draft.claims
            for evidence_id in claim.evidence_ids
        )
    )
    return ReviewResult(
        status="accepted",
        answer=draft.answer,
        reasons=(),
        used_evidence=used_evidence,
    )


def main() -> None:
    """演示一个有依据的回答和一个证据不足的拒答。"""
    # 构造本地证据和两个 DraftAnswer，打印对应的 ReviewResult。

    # 证据
    evidence = (
        Evidence("policy-2026", (("probation_leave_days", "3"),)),
    )
    # 请求
    request = ReviewRequest(
        question="试用期员工有多少天年假？",
        required_fields=("probation_leave_days",),
        risk="normal"
    )
    # 正确的回答
    grounded = DraftAnswer(
        answer="试用期员工有 3 天年假。",
        claims=(Claim("probation_leave_days", "3", ("policy-2026",)),),
        confidence=0.82,
    )
    # 幻觉回答
    hallucinated = DraftAnswer(
        answer="试用期员工有 10 天年假。",
        claims=(Claim("probation_leave_days", "10", ("policy-2026",)),),
        confidence=1.0,
    )

    print(review_draft(request, grounded, evidence))
    print(review_draft(request, hallucinated, evidence))


if __name__ == "__main__":
    main()
