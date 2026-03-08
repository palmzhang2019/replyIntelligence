import json
import logging
import re
from typing import Optional

from app.core.constants import ContentCategory
from app.services.classifier_service.schemas import ClassificationOutput

logger = logging.getLogger(__name__)

# Rule-based spam/attack patterns
URL_PATTERN = re.compile(
    r"https?://[^\s]+|www\.[^\s]+|[\w.-]+\.(com|cn|net|org|io|me|co)[^\s]*",
    re.IGNORECASE,
)
SPAM_KEYWORDS = [
    "加微信", "加我微信", "私信", "联系我", "扫码", "点击链接", "免费领取", "兼职", "刷单",
    "follow me", "check my", "subscribe to", "dm me", "link in bio", "promo", "discount code",
]
ATTACK_KEYWORDS = [
    "傻", "蠢", "垃圾", "去死", "脑残", "你妈", "nmsl", "fuck you", "stupid", "idiot", "hate you",
]


class ClassifierService:
    """Classify message into category; output structured ClassificationOutput. Rules first, then optional LLM."""

    def classify(self, text: str, use_llm: bool = False) -> ClassificationOutput:
        """Return category, confidence, should_reply, toxicity_score, reason."""
        text = (text or "").strip()
        if not text:
            return ClassificationOutput(
                category=ContentCategory.UNKNOWN.value,
                confidence=0.0,
                should_reply=False,
                reason="empty",
            )

        # Rule: spam (links, keywords)
        if URL_PATTERN.search(text):
            return ClassificationOutput(
                category=ContentCategory.SPAM.value,
                confidence=0.9,
                should_reply=False,
                toxicity_score=0.0,
                reason="contains_url",
            )
        lower = text.lower()
        for kw in SPAM_KEYWORDS:
            if kw in text or kw in lower:
                return ClassificationOutput(
                    category=ContentCategory.SPAM.value,
                    confidence=0.85,
                    should_reply=False,
                    reason=f"spam_keyword:{kw}",
                )

        # Rule: attack
        for kw in ATTACK_KEYWORDS:
            if kw in text or kw in lower:
                return ClassificationOutput(
                    category=ContentCategory.ATTACK.value,
                    confidence=0.85,
                    should_reply=False,
                    toxicity_score=0.8,
                    reason=f"attack_keyword",
                )

        if use_llm:
            return self._classify_llm(text)
        return self._classify_heuristic(text)

    def _classify_heuristic(self, text: str) -> ClassificationOutput:
        """Simple length + punctuation heuristic when LLM not used."""
        if len(text) <= 3 and any(c in text for c in "哈嘿哦嗯啊"):
            return ClassificationOutput(
                category=ContentCategory.GREETING.value,
                confidence=0.5,
                should_reply=True,
                reason="short_greeting_like",
            )
        if "?" in text or "？" in text or "吗" in text or "怎么" in text or "如何" in text:
            return ClassificationOutput(
                category=ContentCategory.QUESTION.value,
                confidence=0.6,
                should_reply=True,
                reason="question_like",
            )
        return ClassificationOutput(
            category=ContentCategory.UNKNOWN.value,
            confidence=0.3,
            should_reply=False,
            reason="heuristic_unknown",
        )

    def _classify_llm(self, text: str) -> ClassificationOutput:
        """Optional: call OpenAI to get structured JSON (category, confidence, reason)."""
        try:
            from openai import OpenAI
            from app.core.config import settings
            if not settings.openai_api_key:
                return self._classify_heuristic(text)
            client = OpenAI(api_key=settings.openai_api_key)
            prompt = (
                "Classify this YouTube comment into exactly one category: greeting, joke, question, attack, spam, unknown. "
                "Reply with JSON only: {\"category\": \"...\", \"confidence\": 0.0-1.0, \"should_reply\": true|false, \"toxicity_score\": 0.0-1.0 or null, \"reason\": \"...\"}"
            )
            r = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": f"{prompt}\n\nComment: {text[:500]}"}],
                temperature=0,
            )
            content = (r.choices[0].message.content or "").strip()
            # Extract JSON
            if "{" in content:
                content = content[content.index("{"):]
            if "}" in content:
                content = content[: content.rindex("}") + 1]
            data = json.loads(content)
            cat = (data.get("category") or "unknown").lower()
            if cat not in [c.value for c in ContentCategory]:
                cat = ContentCategory.UNKNOWN.value
            return ClassificationOutput(
                category=cat,
                confidence=float(data.get("confidence", 0.5)),
                should_reply=bool(data.get("should_reply", False)),
                toxicity_score=data.get("toxicity_score"),
                reason=data.get("reason"),
                raw_output=data,
            )
        except Exception as e:
            logger.warning("LLM classify failed: %s", e)
            return self._classify_heuristic(text)
