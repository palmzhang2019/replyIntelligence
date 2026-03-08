from decimal import Decimal

import pytest

from app.core.constants import ContentCategory, MessageSource, PolicyAction
from app.services.policy_engine import PolicyEngine, PolicyInput


@pytest.fixture
def engine():
    return PolicyEngine()


def test_spam_log_only(engine: PolicyEngine):
    out = engine.evaluate(PolicyInput(
        source_type=MessageSource.COMMENT.value,
        category=ContentCategory.SPAM.value,
        fan_score=Decimal("10"),
        review_mode=True,
    ))
    assert out.action == PolicyAction.LOG_ONLY.value
    assert "spam" in out.reason.lower() or "log" in out.reason.lower()


def test_attack_skip(engine: PolicyEngine):
    out = engine.evaluate(PolicyInput(
        source_type=MessageSource.COMMENT.value,
        category=ContentCategory.ATTACK.value,
        fan_score=Decimal("0"),
        review_mode=True,
    ))
    assert out.action == PolicyAction.SKIP.value


def test_unknown_review(engine: PolicyEngine):
    out = engine.evaluate(PolicyInput(
        source_type=MessageSource.COMMENT.value,
        category=ContentCategory.UNKNOWN.value,
        fan_score=Decimal("0"),
        review_mode=True,
    ))
    assert out.action == PolicyAction.REVIEW.value


def test_question_comment_reply(engine: PolicyEngine):
    out = engine.evaluate(PolicyInput(
        source_type=MessageSource.COMMENT.value,
        category=ContentCategory.QUESTION.value,
        fan_score=Decimal("5"),
        review_mode=True,
    ))
    assert out.action == PolicyAction.REPLY.value
    assert out.priority_score >= 3.0


def test_greeting_one_third_stable(engine: PolicyEngine):
    # Same (comment_id, user_id) must yield same result
    out1 = engine.evaluate(PolicyInput(
        source_type=MessageSource.COMMENT.value,
        category=ContentCategory.GREETING.value,
        comment_id="cid_abc",
        user_id="uid_xyz",
        fan_score=Decimal("0"),
        review_mode=True,
    ))
    out2 = engine.evaluate(PolicyInput(
        source_type=MessageSource.COMMENT.value,
        category=ContentCategory.GREETING.value,
        comment_id="cid_abc",
        user_id="uid_xyz",
        fan_score=Decimal("0"),
        review_mode=True,
    ))
    assert out1.action == out2.action
    assert out1.reason == out2.reason
