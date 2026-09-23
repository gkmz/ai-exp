"""2.7 参考实现验收测试。"""

import unittest

import reference


FIELD = "probation_leave_days"


class ReferenceTests(unittest.TestCase):
    """验证参考实现的接受、拒答和高风险证据门槛。"""

    def test_accepts_supported_answer(self) -> None:
        """匹配证据的普通回答应该被接受。"""
        request = reference.ReviewRequest("年假？", (FIELD,))
        draft = reference.DraftAnswer(
            "3 天",
            (reference.Claim(FIELD, "3", ("a",)),),
            confidence=0.7,
        )
        evidence = (reference.Evidence("a", ((FIELD, "3"),)),)
        result = reference.review_draft(request, draft, evidence)
        self.assertEqual(result.status, "accepted")

    def test_rejects_unsupported_high_confidence_answer(self) -> None:
        """模型的高置信度不能替代证据。"""
        request = reference.ReviewRequest("年假？", (FIELD,))
        draft = reference.DraftAnswer(
            "10 天",
            (reference.Claim(FIELD, "10", ("a",)),),
            confidence=1.0,
        )
        evidence = (reference.Evidence("a", ((FIELD, "3"),)),)
        result = reference.review_draft(request, draft, evidence)
        self.assertEqual(result.status, "abstained")
        self.assertIsNone(result.answer)

    def test_rejects_conflicting_evidence(self) -> None:
        """冲突证据应该触发拒答。"""
        request = reference.ReviewRequest("年假？", (FIELD,))
        draft = reference.DraftAnswer(
            "3 天",
            (reference.Claim(FIELD, "3", ("a",)),),
            confidence=0.8,
        )
        evidence = (
            reference.Evidence("a", ((FIELD, "3"),)),
            reference.Evidence("b", ((FIELD, "5"),)),
        )
        result = reference.review_draft(request, draft, evidence)
        self.assertIn(f"字段 {FIELD} 存在冲突证据", result.reasons)

    def test_high_risk_requires_independent_sources(self) -> None:
        """高风险回答应该至少有两个独立来源。"""
        request = reference.ReviewRequest("年假？", (FIELD,), risk="high")
        draft = reference.DraftAnswer(
            "3 天",
            (reference.Claim(FIELD, "3", ("a", "a")),),
            confidence=0.8,
        )
        evidence = (reference.Evidence("a", ((FIELD, "3"),)),)
        result = reference.review_draft(request, draft, evidence)
        self.assertEqual(result.status, "abstained")

    def test_respects_explicit_uncertainty(self) -> None:
        """模型明确表达不确定时应该拒答。"""
        request = reference.ReviewRequest("年假？", (FIELD,))
        draft = reference.DraftAnswer(
            "可能是 3 天",
            (),
            confidence=0.4,
            uncertainty_reason="制度版本未知",
        )
        result = reference.review_draft(request, draft, ())
        self.assertEqual(result.status, "abstained")


if __name__ == "__main__":
    unittest.main()
