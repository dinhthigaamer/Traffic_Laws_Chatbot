from typing import Any, Optional

from .promts import (
    PROMPT_TEMPLATE,
    PROMPT_TEMPLATE_WITH_HISTORY,
    PROMT_TEMPLATE_WITHOUT_CONTEXT,
    REWRITE_QUERY_PROMPT,
    SUMMARIZE_HISTORY_PROMPT,
)


def _extract_context_text(item: Any) -> str:
    """Extract text from a Doc, RetrieveResult, dict, or string context item."""
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        return str(item.get("text", ""))
    doc = getattr(item, "doc", None)
    if doc is not None and hasattr(doc, "text"):
        return str(doc.text)
    if hasattr(item, "text"):
        return str(item.text)
    return str(item)


class InitPrompt:
    def get_prompt(self) -> str:
        return self.prompt

    def format_history(self, history: Optional[list[dict[str, Any]]]) -> str:
        """Format conversation history turns into readable dialogue lines."""
        if not history:
            return "(Không có)"
        lines = []
        for msg in history:
            role_label = "Người dùng" if msg.get("role") == "user" else "Trợ lý"
            content = str(msg.get("content", "")).strip()
            if content:
                lines.append(f"{role_label}: {content}")
        return "\n".join(lines) if lines else "(Không có)"

    def create_promts(self, promts: str, context: list[Any]) -> str:
        merged_context = "\n".join(_extract_context_text(c) for c in (context or []))
        return PROMPT_TEMPLATE.format(context=merged_context, question=promts)

    def create_promts_without_context(self, promts: str) -> str:
        return PROMT_TEMPLATE_WITHOUT_CONTEXT.format(question=promts)

    def create_rewrite_prompt(
        self,
        question: str,
        history: Optional[list[dict[str, Any]]],
        summary: Optional[str] = None,
    ) -> str:
        return REWRITE_QUERY_PROMPT.format(
            summary=(summary or "").strip() or "(Không có)",
            history=self.format_history(history),
            question=question,
        )

    def create_prompts_with_history(
        self,
        question: str,
        context: list[Any],
        history: Optional[list[dict[str, Any]]] = None,
        summary: Optional[str] = None,
    ) -> str:
        merged_context = "\n".join(_extract_context_text(c) for c in (context or []))
        return PROMPT_TEMPLATE_WITH_HISTORY.format(
            summary=(summary or "").strip() or "(Không có)",
            history=self.format_history(history),
            context=merged_context,
            question=question,
        )

    def create_summarize_prompt(
        self,
        existing_summary: Optional[str],
        messages: list[dict[str, Any]],
    ) -> str:
        return SUMMARIZE_HISTORY_PROMPT.format(
            existing_summary=(existing_summary or "").strip() or "(Không có)",
            messages=self.format_history(messages),
        )
