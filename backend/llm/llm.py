from typing import Any, Optional

from google import genai

from .init_promt import InitPrompt


class GeminiClient:
    def __init__(self, api_key=None):
        if api_key is None:
            raise ValueError("API key is required for GeminiClient.")
        self.client = genai.Client(api_key=api_key)
        self.init_promt = InitPrompt()

    def _call_llm(self, prompt_text: str) -> Optional[str]:
        """Send a formatted prompt to Gemini and return the output text, or None on failure."""
        try:
            interaction = self.client.interactions.create(
                model="gemini-3.8-flash",
                input=prompt_text,
            )
            return interaction.output_text
        except Exception as e:
            print(f"Error during interaction: {e}")
            return None

    def generate_response(
        self,
        promt: str,
        context: Optional[list[Any]] = None,
        history: Optional[list[dict[str, Any]]] = None,
        summary: Optional[str] = None,
    ) -> Optional[str]:
        if context is None and not history and not summary:
            new_promt = self.init_promt.create_promts_without_context(promt)
        elif history or summary:
            new_promt = self.init_promt.create_prompts_with_history(
                question=promt,
                context=context or [],
                history=history,
                summary=summary,
            )
        else:
            new_promt = self.init_promt.create_promts(promt, context or [])
        return self._call_llm(new_promt)

    def rewrite_query(
        self,
        query: str,
        history: Optional[list[dict[str, Any]]],
        summary: Optional[str] = None,
    ) -> str:
        """Rewrite a follow-up question into a standalone query using conversation history."""
        if not history and not summary:
            return query
        prompt_text = self.init_promt.create_rewrite_prompt(
            question=query,
            history=history,
            summary=summary,
        )
        rewritten = self._call_llm(prompt_text)
        if rewritten and rewritten.strip():
            return rewritten.strip()
        return query

    def summarize_history(
        self,
        existing_summary: Optional[str],
        messages: list[dict[str, Any]],
    ) -> Optional[str]:
        """Summarize older conversation messages into a compact context string."""
        if not messages:
            return existing_summary
        prompt_text = self.init_promt.create_summarize_prompt(
            existing_summary=existing_summary,
            messages=messages,
        )
        result = self._call_llm(prompt_text)
        return result.strip() if result and result.strip() else existing_summary
