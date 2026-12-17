"""graph.yaml: providers, models, roles; nothing reaches a model without it."""

import os
import sys
from pathlib import Path

import pytest

from agent_memory_bridge.graph import config, core


def write_cfg(text):
    p = config.config_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    config._CACHE["key"] = None


def test_no_config_means_no_models():
    cfg = config.load()
    assert cfg["models"] == {} and cfg["spark"] == [] and cfg["reflect"] == []
    assert core.spark_models() == [] and core.list_models() == []
    assert core.graph_title() == "Agent memory"


def test_roles_and_locality():
    write_cfg("""
providers:
  ollama: {type: ollama, url: http://127.0.0.1:11434}
  remote: {type: openai, base_url: https://api.example.com/v1, api_key_env: EXAMPLE_KEY}
  echo:   {type: cli, command: [cat]}
models:
  small: {provider: ollama, model: "tiny:latest"}
  big:   {provider: remote, model: big-1}
  cat:   {provider: echo}
spark: [big, small]
reflect: [small, cat]
title: "Ada's Memory"
""")
    assert core.spark_models() == ["big", "small"]
    assert core.reflect_models() == ["small", "cat"]
    assert not core.is_cloud("small") and core.is_cloud("big") and core.is_cloud("cat")
    assert core.graph_title() == "Ada's Memory"
    st = core.model_status("big")
    assert st["reachable"] is False and "EXAMPLE_KEY" in st["note"] and "api.example.com" in st["note"]


@pytest.mark.parametrize("bad, msg", [
    ("providers: {x: {type: nope}}", "type must be"),
    ("providers: {o: {type: ollama}}\nmodels: {m: {provider: zz, model: a}}", "provider must be"),
    ("providers: {o: {type: ollama}}\nmodels: {m: {provider: o}}", "needs `model`"),
    ("providers: {o: {type: ollama}}\nmodels: {m: {provider: o, model: a}}\nspark: [other]", "unknown model"),
    ("cloud_exclude: '['", "not a valid regex"),
])
def test_invalid_config_is_rejected(bad, msg):
    write_cfg(bad)
    with pytest.raises(config.ConfigError, match=msg):
        config.load()


def test_cli_provider_gets_prompt_on_stdin_and_minimal_env(monkeypatch):
    monkeypatch.setenv("SECRET_TOKEN", "do-not-leak")
    monkeypatch.setenv("PASSED_KEY", "ok")
    write_cfg(f"""
providers:
  py: {{type: cli, env_keys: [PASSED_KEY], command: [{sys.executable}, -c, "import os,sys; print(sys.stdin.read().upper(), os.environ.get('SECRET_TOKEN'), os.environ.get('PASSED_KEY'))"]}}
models:
  up: {{provider: py}}
""")
    out, _ = core.generate("up", "hello")
    assert out == "HELLO None ok"


def test_cloud_exclude_keeps_notes_from_cloud_models():
    write_cfg("""
providers: {echo: {type: cli, command: [cat]}}
models: {cat: {provider: echo}}
reflect: [cat]
cloud_exclude: 'webapp'
""")
    g = core.Graph()
    res = core.reflect_pair(g.nodes, "claude:global/webapp_project", "claude:global/npm_global_prefix", "cat")
    assert "never sent to a cloud model" in res["error"]
    res = core.reflect_pair(g.nodes, "claude:global/webapp_project", "claude:global/npm_global_prefix", "other")
    assert "not in the reflect list" in res["error"]


def test_spark_falls_back_to_next_model():
    write_cfg(f"""
providers:
  broken: {{type: cli, command: [false]}}
  judge:  {{type: cli, local: true, command: [{sys.executable}, -c, "print('VERDICT: NONE'); print('REASON: unrelated')"]}}
models:
  first: {{provider: broken}}
  second: {{provider: judge}}
spark: [first, second]
""")
    from agent_memory_bridge.graph import build
    g = core.Graph()
    keys = list(g.nodes)
    sel = {"a": keys[0], "b": keys[1], "am": keys[:2], "bm": keys[1:3], "dist": 0.9}
    spark = build._spark(g.nodes, sel, no_spark=False)
    assert spark["none"] is True and spark["model"] == "second" and spark["reason"] == "unrelated"


def test_shipped_example_config_is_valid(monkeypatch):
    example = Path(__file__).resolve().parent.parent / "examples" / "graph.yaml"
    monkeypatch.setenv("AMB_GRAPH_CONFIG", str(example))
    cfg = config.load()
    assert set(cfg["models"]) == {"gemma", "codex", "dsv4"}
    assert cfg["spark"] == ["gemma"] and cfg["reflect"][0] == "gemma"
