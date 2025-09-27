import os, requests, json, time
from typing import Iterator
from ..adapter import LLMProvider, LLMRequest, LLMResponse, LLMError, register

def _retry(times: int, backoff_s: float):
    def _wrap(fn):
        def _inner(*a, **kw):
            last = None
            for i in range(times):
                try:
                    return fn(*a, **kw)
                except Exception as e:
                    last = e
                    if i < times - 1:
                        time.sleep(backoff_s * (2 ** i))
            raise last
        return _inner
    return _wrap

class OllamaProvider(LLMProvider):
    name = "ollama"
    def __init__(self, base_url: str | None = None):
        self.base_url = base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        # allow switching endpoint form if your daemon only supports chat
        self.use_chat = os.getenv("OLLAMA_USE_CHAT", "0") in ("1", "true", "yes")

    @_retry(times=int(os.getenv("WHATIF_LLM_RETRIES", "3")), backoff_s=float(os.getenv("WHATIF_LLM_BACKOFF","1.0")))
    def generate(self, req: LLMRequest) -> LLMResponse:
        timeout = float(req.params.timeout_seconds or 30)
        if self.use_chat:
            url = f"{self.base_url}/api/chat"
            payload = {
                "model": req.params.model,
                "messages": [{"role": "user", "content": req.prompt}],
                "stream": False,
                "options": {
                    "temperature": req.params.temperature,
                    "top_p": req.params.top_p,
                    "seed": req.params.seed,
                    "num_predict": req.params.max_tokens
                }
            }
            try:
                r = requests.post(url, json=payload, timeout=timeout)
                r.raise_for_status()
                data = r.json()
                content = data.get("message", {}).get("content", "")
                usage_in = data.get("prompt_eval_count", 0)
                usage_out = data.get("eval_count", 0)
            except Exception as e:
                raise LLMError(f"Ollama chat error: {e}") from e
        else:
            url = f"{self.base_url}/api/generate"
            payload = {
                "model": req.params.model,
                "prompt": req.prompt,
                "temperature": req.params.temperature,
                "top_p": req.params.top_p,
                "seed": req.params.seed,
                "stream": False,
                "options": {"num_predict": req.params.max_tokens}
            }
            try:
                r = requests.post(url, json=payload, timeout=timeout)
                r.raise_for_status()
                data = r.json()
                content = data.get("response", "")
                usage_in = data.get("prompt_eval_count", 0)
                usage_out = data.get("eval_count", 0)
            except Exception as e:
                raise LLMError(f"Ollama error: {e}") from e

        return LLMResponse(
            text=content,
            tokens_in=usage_in,
            tokens_out=usage_out,
            model=req.params.model,
            provider=self.name
        )

    def stream(self, req: LLMRequest) -> Iterator[str]:
        raise LLMError("Streaming not implemented for Ollama in whatif")
        
register(OllamaProvider())

