import logging
from pathlib import Path
from typing import List, Optional

from app.core.constants import ContentCategory
from app.services.rag_service import RAGService

logger = logging.getLogger(__name__)

PROMPTS_DIR = Path(__file__).resolve().parent.parent.parent / "prompts"


def _load_prompt(name: str) -> str:
    p = PROMPTS_DIR / name
    if p.exists():
        return p.read_text(encoding="utf-8").strip()
    return ""


class ReplyGenerator:
    """Generate reply draft by category: question uses RAG + LLM; greeting/joke use template or short LLM."""

    def __init__(self, rag_service: Optional[RAGService] = None):
        self.rag = rag_service or RAGService()

    def generate(
        self,
        category: str,
        message_content: str,
        context_chunks: Optional[List[dict]] = None,
        use_llm: bool = True,
    ) -> str:
        """Return draft reply text. If context_chunks not provided and category is question, run RAG."""
        cat = (category or "").lower()
        if cat == ContentCategory.QUESTION.value:
            if context_chunks is None:
                context_chunks = self.rag.retrieve(message_content, top_k=5)
            return self._generate_question_reply(message_content, context_chunks, use_llm)
        if cat == ContentCategory.GREETING.value:
            return self._generate_greeting_reply(use_llm)
        if cat == ContentCategory.JOKE.value:
            return self._generate_joke_reply(message_content, use_llm)
        return ""

    def _generate_question_reply(
        self,
        question: str,
        context_chunks: List[dict],
        use_llm: bool,
    ) -> str:
        if not context_chunks and use_llm:
            return self._fallback_no_context()
        context_text = "\n\n".join(
            (c.get("document") or c.get("content") or "") for c in context_chunks
        ).strip()
        if not context_text and use_llm:
            return self._fallback_no_context()
        if not use_llm:
            return context_text[:200] + "..." if len(context_text) > 200 else context_text
        prompt_tpl = _load_prompt("reply_question_rag.txt")
        prompt = (prompt_tpl or "").replace("{context}", context_text[:3000]).replace("{question}", question[:500])
        try:
            from openai import OpenAI
            from app.core.config import settings
            if not settings.openai_api_key:
                return context_text[:300] or self._fallback_no_context()
            client = OpenAI(api_key=settings.openai_api_key)
            r = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.5,
                max_tokens=150,
            )
            return (r.choices[0].message.content or "").strip() or self._fallback_no_context()
        except Exception as e:
            logger.warning("LLM question reply failed: %s", e)
            return context_text[:200] or self._fallback_no_context()

    def _fallback_no_context(self) -> str:
        return "这个我在视频里还没细讲，之后可以单独做一期聊聊～"

    def _generate_greeting_reply(self, use_llm: bool) -> str:
        if not use_llm:
            return "谢谢支持～"
        try:
            from openai import OpenAI
            from app.core.config import settings
            if not settings.openai_api_key:
                return "谢谢支持～"
            prompt = _load_prompt("reply_greeting.txt") or "Reply in 1-2 short friendly sentences."
            client = OpenAI(api_key=settings.openai_api_key)
            r = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.6,
                max_tokens=60,
            )
            return (r.choices[0].message.content or "谢谢支持～").strip()
        except Exception as e:
            logger.warning("LLM greeting reply failed: %s", e)
            return "谢谢支持～"

    def _generate_joke_reply(self, message_content: str, use_llm: bool) -> str:
        if not use_llm:
            return "哈哈，谢谢～"
        try:
            from openai import OpenAI
            from app.core.config import settings
            if not settings.openai_api_key:
                return "哈哈，谢谢～"
            prompt = _load_prompt("reply_joke.txt") or "Reply in 1-2 short sentences, light tone."
            client = OpenAI(api_key=settings.openai_api_key)
            r = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": f"{prompt}\n\nComment: {message_content[:300]}"}],
                temperature=0.6,
                max_tokens=60,
            )
            return (r.choices[0].message.content or "哈哈，谢谢～").strip()
        except Exception as e:
            logger.warning("LLM joke reply failed: %s", e)
            return "哈哈，谢谢～"
