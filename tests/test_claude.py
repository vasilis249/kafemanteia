import pytest
from pydantic import BaseModel

from kafemanteia.claude import FALLBACK_BETA, Claude, KafemanteiaError


class Answer(BaseModel):
    word: str


def ask(config):
    claude = Claude(config)
    return claude, claude.ask("test", system="s", content="hello", schema=Answer)


def test_request_and_answer(api_server, config):
    api_server.requests.clear()
    api_server.replies = [('{"word": "καφές"}', "end_turn")]
    claude, answer = ask(config)
    assert answer.word == "καφές"
    body, headers = api_server.requests[0]
    assert body["model"] == config["api"]["model"] and body["fallbacks"] == "default"
    assert body["output_config"]["effort"] == "high" and body["output_config"]["format"]["type"] == "json_schema"
    assert FALLBACK_BETA in headers["anthropic-beta"]
    assert not {"temperature", "top_p", "top_k", "thinking"} & set(body)
    assert claude.usd == pytest.approx((1000 * 4 + 500 * 0.2 + 100 * 20) / 1e6)


def test_bad_json_is_retried_once(api_server, config):
    api_server.replies = [('{"wor', "schema_enforcement_failed"), ('{"word": "ok"}', "end_turn")]
    assert ask(config)[1].word == "ok"
    api_server.replies = [('{"wor', "schema_enforcement_failed"), ("", "schema_enforcement_failed")]
    with pytest.raises(KafemanteiaError, match="usable answer"):
        ask(config)


@pytest.mark.parametrize("reply,words", [(401, "ANTHROPIC_API_KEY"), (400, "400"), (("", "refusal"), "declined"), (("", "max_tokens"), "max_tokens")])
def test_problems_become_clear_messages(api_server, config, reply, words):
    api_server.replies = [reply]
    with pytest.raises(KafemanteiaError, match=words):
        ask(config)


def test_no_key(monkeypatch, config, tmp_path):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    with pytest.raises(KafemanteiaError, match="ANTHROPIC_API_KEY"):
        ask(config)
