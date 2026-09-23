"""2.7 学习者实现验收测试。完成 mine.py 后运行。"""

import unittest

import mine


FIELD = "probation_leave_days"


def request(risk: str = "normal") -> mine.ReviewRequest:
    """创建只要求年假天数字段的测试请求。"""
    return mine.ReviewRequest(
        question="试用期员工有多少天年假？",
        required_fields=(FIELD,),
        risk=risk,
    )


def draft(
    value: str = "3",
    evidence_ids: tuple[str, ...] = ("policy-a",),
    confidence: float = 0.8,
    uncertainty_reason: str | None = None,
) -> mine.DraftAnswer:
    """创建一份包含年假声明的测试草稿。"""
    return mine.DraftAnswer(
        answer=f"试用期员工有 {value} 天年假。",
        claims=(mine.Claim(FIELD, value, evidence_ids),),
        confidence=confidence,
        uncertainty_reason=uncertainty_reason,
    )


class GroundingTests(unittest.TestCase):
    """验证普通问题的证据约束。"""

    def test_accepts_grounded_answer(self) -> None:
        """一个匹配来源足以支持普通问题。"""
        evidence = (mine.Evidence("policy-a", ((FIELD, "3"),)),)
        result = mine.review_draft(request(), draft(), evidence)
        self.assertEqual(result.status, "accepted")
        self.assertEqual(result.answer, "试用期员工有 3 天年假。")
        self.assertEqual(result.used_evidence, ("policy-a",))
        self.assertEqual(result.reasons, ())

    def test_rejects_claim_without_citation(self) -> None:
        """没有引用的声明必须拒答。"""
        evidence = (mine.Evidence("policy-a", ((FIELD, "3"),)),)
        result = mine.review_draft(request(), draft(evidence_ids=()), evidence)
        self.assertEqual(result.status, "abstained")
        self.assertIsNone(result.answer)
        self.assertIn(f"声明 {FIELD} 未提供证据", result.reasons)

    def test_rejects_unknown_evidence(self) -> None:
        """引用不存在的证据必须拒答。"""
        evidence = (mine.Evidence("policy-a", ((FIELD, "3"),)),)
        result = mine.review_draft(
            request(),
            draft(evidence_ids=("missing",)),
            evidence,
        )
        self.assertIn(
            f"声明 {FIELD} 引用了未知证据：missing",
            result.reasons,
        )

    def test_rejects_unsupported_claim_even_with_full_confidence(self) -> None:
        """满置信度不能让错误事实绕过证据检查。"""
        evidence = (mine.Evidence("policy-a", ((FIELD, "3"),)),)
        result = mine.review_draft(
            request(),
            draft(value="10", confidence=1.0),
            evidence,
        )
        self.assertEqual(result.status, "abstained")
        self.assertIsNone(result.answer)
        self.assertIn(
            f"声明 {FIELD} 只有 0 个支持来源，至少需要 1 个",
            result.reasons,
        )

    def test_rejects_missing_required_fact(self) -> None:
        """缺少请求要求的事实字段时必须拒答。"""
        evidence = (mine.Evidence("policy-a", ((FIELD, "3"),)),)
        incomplete = mine.DraftAnswer(
            answer="请查看员工手册。",
            claims=(),
            confidence=0.9,
        )
        result = mine.review_draft(request(), incomplete, evidence)
        self.assertIn(f"缺少必需事实：{FIELD}", result.reasons)

    def test_rejects_conflicting_evidence(self) -> None:
        """同一字段存在不同事实值时必须拒答。"""
        evidence = (
            mine.Evidence("policy-a", ((FIELD, "3"),)),
            mine.Evidence("policy-b", ((FIELD, "5"),)),
        )
        result = mine.review_draft(request(), draft(), evidence)
        self.assertIn(f"字段 {FIELD} 存在冲突证据", result.reasons)

    def test_rejects_duplicate_claim_fields(self) -> None:
        """同一个字段出现多条声明时必须拒答。"""
        evidence = (mine.Evidence("policy-a", ((FIELD, "3"),)),)
        duplicated = mine.DraftAnswer(
            answer="试用期员工有 3 天年假。",
            claims=(
                mine.Claim(FIELD, "3", ("policy-a",)),
                mine.Claim(FIELD, "3", ("policy-a",)),
            ),
            confidence=0.8,
        )
        result = mine.review_draft(request(), duplicated, evidence)
        self.assertIn(f"存在重复声明字段：{FIELD}", result.reasons)


class UncertaintyTests(unittest.TestCase):
    """验证风险门槛和模型主动表达的不确定性。"""

    def test_high_risk_requires_two_independent_sources(self) -> None:
        """高风险请求不能用重复引用伪造双来源。"""
        evidence = (mine.Evidence("policy-a", ((FIELD, "3"),)),)
        repeated = draft(evidence_ids=("policy-a", "policy-a"))
        result = mine.review_draft(request("high"), repeated, evidence)
        self.assertIn(
            f"声明 {FIELD} 只有 1 个支持来源，至少需要 2 个",
            result.reasons,
        )

    def test_high_risk_accepts_two_independent_sources(self) -> None:
        """两个独立且一致的来源可以支持高风险请求。"""
        evidence = (
            mine.Evidence("policy-a", ((FIELD, "3"),)),
            mine.Evidence("policy-b", ((FIELD, "3"),)),
        )
        grounded = draft(evidence_ids=("policy-a", "policy-b"))
        result = mine.review_draft(request("high"), grounded, evidence)
        self.assertEqual(result.status, "accepted")
        self.assertEqual(result.used_evidence, ("policy-a", "policy-b"))

    def test_abstains_when_model_reports_uncertainty(self) -> None:
        """模型主动说明不确定时不应继续发布答案。"""
        evidence = (mine.Evidence("policy-a", ((FIELD, "3"),)),)
        unsure = draft(uncertainty_reason="制度版本可能已更新")
        result = mine.review_draft(request(), unsure, evidence)
        self.assertEqual(result.status, "abstained")
        self.assertIsNone(result.answer)
        self.assertEqual(
            result.reasons,
            ("模型表示不确定：制度版本可能已更新",),
        )


if __name__ == "__main__":
    unittest.main()
