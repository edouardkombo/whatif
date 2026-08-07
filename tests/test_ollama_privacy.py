from whatif_core.llm.providers.ollama import OllamaProvider


def test_only_exact_loopback_hosts_are_local():
    assert OllamaProvider("qwen3", "http://localhost:11434").privacy == "local"
    assert OllamaProvider("qwen3", "http://127.0.0.1:11434").privacy == "local"
    assert OllamaProvider("qwen3", "http://[::1]:11434").privacy == "local"
    assert OllamaProvider("qwen3", "http://localhost.example.com:11434").privacy == "hosted"
    assert OllamaProvider("qwen3", "https://ollama.example.com").privacy == "hosted"
