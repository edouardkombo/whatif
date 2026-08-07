from whatif_core.util.redact import redact_secrets


def test_inline_secrets_are_redacted_before_ai_context():
    text = '''OPENAI_API_KEY="sk-super-secret-value"\nAuthorization: Bearer abcdefghijklmnop\npassword = "hunter2-secret"\n'''
    redacted = redact_secrets(text)
    assert "sk-super-secret-value" not in redacted
    assert "abcdefghijklmnop" not in redacted
    assert "hunter2-secret" not in redacted
    assert "<REDACTED>" in redacted
