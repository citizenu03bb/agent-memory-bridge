"""Model configuration for the memory graph: ~/.config/agent-memory-bridge/graph.yaml.

Without that file, nothing is ever sent to a model: no build-time spark, an
empty live-reflection menu, and suggest_bridge says no model is configured.

    providers:                      # how to reach models
      ollama:   {type: ollama, url: http://127.0.0.1:11434}
      codex:    {type: cli, command: [codex, exec, --skip-git-repo-check, --ephemeral,
                                      -s, read-only, -o, "{output_file}", -]}
      deepseek: {type: openai, base_url: https://api.deepseek.com/v1,
                 api_key_cmd: [secret-tool, lookup, service, deepseek, account, api]}
    models:                         # names used everywhere else
      gemma: {provider: ollama, model: "gemma4:latest", think: true}
      codex: {provider: codex, label: "Codex (ChatGPT subscription)"}
      dsv4:  {provider: deepseek, model: deepseek-flash, label: "DeepSeek V4.1 Flash (paid API)"}
    spark:   [codex, gemma]         # build-time spark: tried in order; empty = off
    reflect: [gemma, codex, dsv4]   # the page's live-reflection menu
    cloud_exclude: 'bank[-_ ]?ledger'   # note ids never sent to a cloud model
    title: "Ada's Memory"
    quorum_command: ~/bin/quorum.sh

Provider types:
  ollama  POST {url}/api/generate. Local when the url is a loopback address.
  openai  POST {base_url}/chat/completions (any compatible API). The key comes
          from api_key_cmd (a command printing it, run at call time, e.g. a
          keyring lookup) or from the environment variable named by api_key_env;
          never from the file. Local when base_url is a loopback address.
  cli     Runs `command` with the prompt on stdin in an empty temporary directory
          and a minimal environment (plus the variables listed in env_keys); the
          answer is stdout, or the file given as "{output_file}". Treated as cloud
          unless `local: true`.
Anything not local is cloud: it receives note text, and notes matching
cloud_exclude are never sent to it.
"""
import os
import re
from urllib.parse import urlparse

LOOPBACK = {"localhost", "127.0.0.1", "::1"}
DEFAULT_CLOUD_EXCLUDE = r"bank[-_ ]?ledger|bank[-_]statement|releve"
TYPES = {"ollama", "openai", "cli"}

_CACHE = {"key": None, "cfg": None}


def config_path():
    custom = os.environ.get("AMB_GRAPH_CONFIG")
    if custom:
        return os.path.expanduser(custom)
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "agent-memory-bridge", "graph.yaml")


class ConfigError(ValueError):
    pass


def _is_local(provider):
    t = provider["type"]
    if t == "cli":
        return bool(provider.get("local", False))
    url = provider.get("url") if t == "ollama" else provider.get("base_url")
    return (urlparse(url or "").hostname or "") in LOOPBACK


def _validate(raw):
    if not isinstance(raw, dict):
        raise ConfigError("graph.yaml must be a mapping")
    providers = {}
    for name, p in (raw.get("providers") or {}).items():
        if not isinstance(p, dict) or p.get("type") not in TYPES:
            raise ConfigError(f"provider {name!r}: type must be one of {sorted(TYPES)}")
        p = dict(p)
        if p["type"] == "ollama":
            p.setdefault("url", "http://127.0.0.1:11434")
        elif p["type"] == "openai":
            if not p.get("base_url"):
                raise ConfigError(f"provider {name!r}: openai needs base_url")
            if p.get("api_key_env") and p.get("api_key_cmd"):
                raise ConfigError(f"provider {name!r}: give api_key_env or api_key_cmd, not both")
            cmd = p.get("api_key_cmd")
            if cmd is not None and not (isinstance(cmd, list) and cmd and all(isinstance(c, str) for c in cmd)):
                raise ConfigError(f"provider {name!r}: api_key_cmd must be a non-empty list of strings")
        elif not (isinstance(p.get("command"), list) and p["command"]):
            raise ConfigError(f"provider {name!r}: cli needs a command list")
        p["local"] = _is_local(p)
        providers[name] = p
    models = {}
    for name, m in (raw.get("models") or {}).items():
        if not isinstance(m, dict) or m.get("provider") not in providers:
            raise ConfigError(f"model {name!r}: provider must be one of {sorted(providers)}")
        prov = providers[m["provider"]]
        if prov["type"] != "cli" and not m.get("model"):
            raise ConfigError(f"model {name!r}: needs `model` (the provider's model name)")
        m = dict(m)
        m["name"] = name
        m["local"] = prov["local"]
        m.setdefault("label", m.get("model") or name)
        models[name] = m
    roles = {}
    for role in ("spark", "reflect"):
        lst = raw.get(role) or []
        if isinstance(lst, str):
            lst = [lst]
        for n in lst:
            if n not in models:
                raise ConfigError(f"{role}: unknown model {n!r}")
        roles[role] = list(lst)
    exclude = raw.get("cloud_exclude", DEFAULT_CLOUD_EXCLUDE)
    try:
        re.compile(exclude)
    except re.error as e:
        raise ConfigError(f"cloud_exclude is not a valid regex: {e}")
    return {"providers": providers, "models": models, "spark": roles["spark"], "reflect": roles["reflect"],
            "cloud_exclude": exclude, "title": raw.get("title"), "quorum_command": raw.get("quorum_command")}


def load():
    """The validated config ({} parts when there is no file). Cached on mtime."""
    path = config_path()
    try:
        key = (path, os.path.getmtime(path))
    except OSError:
        key = (path, None)
    if _CACHE["key"] == key:
        return _CACHE["cfg"]
    raw = {}
    if key[1] is not None:
        import yaml
        with open(path, encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
    cfg = _validate(raw)
    _CACHE["key"], _CACHE["cfg"] = key, cfg
    return cfg


def model(name):
    """Resolve a model name; `ollama:<tag>` works ad hoc against a local Ollama."""
    cfg = load()
    if name in cfg["models"]:
        m = cfg["models"][name]
        return m, cfg["providers"][m["provider"]]
    if name and name.startswith("ollama:"):
        prov = next((p for p in cfg["providers"].values() if p["type"] == "ollama"),
                    {"type": "ollama", "url": "http://127.0.0.1:11434", "local": True})
        tag = name[len("ollama:"):]
        return {"name": name, "model": tag, "think": True, "label": tag, "local": prov["local"]}, prov
    raise ConfigError(f"unknown model {name!r}; configured: {sorted(cfg['models'])}")
