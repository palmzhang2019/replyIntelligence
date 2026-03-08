import pytest

from app.core.constants import ContentCategory
from app.services.classifier_service import ClassifierService, ClassificationOutput


@pytest.fixture
def classifier():
    return ClassifierService()


def test_empty_returns_unknown(classifier: ClassifierService):
    out = classifier.classify("")
    assert out.category == ContentCategory.UNKNOWN.value
    assert out.confidence <= 0.5


def test_url_detected_as_spam(classifier: ClassifierService):
    out = classifier.classify("加微信联系 https://example.com 有优惠")
    assert out.category == ContentCategory.SPAM.value
    assert out.should_reply is False


def test_spam_keyword_detected(classifier: ClassifierService):
    out = classifier.classify("私信我领取福利")
    assert out.category == ContentCategory.SPAM.value


def test_attack_keyword_detected(classifier: ClassifierService):
    out = classifier.classify("你太蠢了")
    assert out.category == ContentCategory.ATTACK.value
    assert out.should_reply is False


def test_question_heuristic(classifier: ClassifierService):
    out = classifier.classify("这个怎么做的？", use_llm=False)
    assert out.category == ContentCategory.QUESTION.value
    assert out.should_reply is True


def test_structured_output(classifier: ClassifierService):
    out = classifier.classify("你好呀", use_llm=False)
    assert isinstance(out, ClassificationOutput)
    assert hasattr(out, "category")
    assert hasattr(out, "confidence")
    assert hasattr(out, "should_reply")
    assert hasattr(out, "reason")
