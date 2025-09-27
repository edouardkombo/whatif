import os, requests
from ..adapter import LLMProvider, LLMRequest, LLMResponse, LLMError, register

class OpenAIProvider(LLMProvider):
    name = "openai"
    def __init__(self, base_url: str | None = None):
        self.base_url = base_url or "https://api.openai.com/v1"
        self.key = os.getenv("OPENAI_API_KEY","")
    def generate(self, req: LLMRequest) -> LLMResponse:
        if not self.key:
            raise LLMError("OPENAI_API_KEY not set")
        url = f"{self.base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {self.key}"}
        payload = {
            "model": req.params.model,
            "temperature": req.params.temperature,
            "top_p": req.params.top_p,
            "max_tokens": req.params.max_tokens,
            "messages": [{"role":"user","content":req.prompt}]
        }
        try:
            r = requests.post(url, json=payload, headers=headers, timeout=req.params.timeout_seconds)
            r.raise_for_status()
            data = r.json()
            content = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            return LLMResponse(
                text=content,
                tokens_in=usage.get("prompt_tokens",0),
                tokens_out=usage.get("completion_tokens",0),
                model=req.params.model,
                provider=self.name
            )
        except Exception as e:
            raise LLMError(f"OpenAI error: {e}") from e

register(OpenAIProvider())
