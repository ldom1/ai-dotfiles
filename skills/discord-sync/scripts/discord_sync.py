# /// script
# requires-python = ">=3.10"
# dependencies = ["httpx>=0.27", "pydantic-settings>=2.3", "tenacity>=8"]
# ///
"""Read and answer one Discord channel with your own bot, over Discord's REST API.

Commands (JSON on stdout):
  setup [--guild ID --channel ID --allow ID,ID]
        [--infisical-project ID --infisical-secret NAME [--infisical-env prod --infisical-path /]]
                                       create ~/.config/discord.env (mode 600), fill the ids,
                                       and the token from Infisical when asked; never prints it
  me                                   the bot identity (token check)
  fetch                                new messages for us, since the last `ack`
  ack                                  mark everything the last `fetch` saw as read
  reply  --chat ID [--reply-to MSG]    post stdin as a message (split at 2 000 chars)
  thread --chat ID --message MSG --name NAME   open a thread on a message
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import httpx
from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

API = "https://discord.com/api/v10"
MAX_CHARS = 2000
ENV_FILE = Path.home() / ".config/discord.env"
STATE_FILE = Path.home() / ".config/discord-state.json"
INFISICAL_API_URL = "https://infisical.dombot.tech/api"
KEYS = ("DISCORD_BOT_TOKEN", "DISCORD_GUILD_ID", "DISCORD_CHANNEL_ID", "DISCORD_ALLOWED_USERS")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")
    discord_bot_token: str
    discord_guild_id: str
    discord_channel_id: str
    # Humans whose messages always count (user ids, JSON list).
    discord_allowed_users: list[str]
    discord_state_file: Path = STATE_FILE


def _retryable(exc: BaseException) -> bool:
    return isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code in (
        429,
        502,
        503,
    )


class Discord:
    def __init__(self, token: str, transport: httpx.BaseTransport | None = None) -> None:
        self._http = httpx.Client(
            base_url=API,
            headers={
                "Authorization": f"Bot {token}",
                "User-Agent": "DiscordBot (https://github.com/ldom1/ai-dotfiles, 1.0)",
            },
            timeout=20,
            transport=transport,
        )

    @retry(
        retry=retry_if_exception(_retryable),
        stop=stop_after_attempt(4),
        wait=wait_exponential(min=1, max=10),
        reraise=True,
    )
    def call(self, method: str, path: str, **kw: Any) -> Any:
        resp = self._http.request(method, path, **kw)
        resp.raise_for_status()
        return resp.json() if resp.content else None


def is_for_us(msg: dict[str, Any], me: str, allowed: list[str]) -> bool:
    """A human of the team, or another bot (agent) that @mentions us; never our own posts."""
    author = msg["author"]
    if author["id"] == me:
        return False
    if author["id"] in allowed:
        return True
    return bool(author.get("bot")) and any(m["id"] == me for m in msg.get("mentions", []))


def split_text(text: str, limit: int = MAX_CHARS) -> list[str]:
    """Discord refuses > 2 000 chars: cut on paragraph, then line, then hard."""
    chunks: list[str] = []
    rest = text.strip()
    while len(rest) > limit:
        cut = rest.rfind("\n\n", 0, limit)
        if cut <= 0:
            cut = rest.rfind("\n", 0, limit)
        if cut <= 0:
            cut = limit
        chunks.append(rest[:cut].rstrip())
        rest = rest[cut:].lstrip()
    return [*chunks, rest] if rest else chunks


def _read_env(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    pairs = (line.split("=", 1) for line in path.read_text().splitlines() if "=" in line)
    return {k.strip(): v.strip() for k, v in pairs}


def _write_env(path: Path, values: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.writelines(f"{k}={values.get(k, '')}\n" for k in KEYS)
    path.chmod(0o600)


def infisical_secret(project: str, name: str, env: str, folder: str = "/") -> str:
    """Read one secret with the logged-in Infisical CLI; "" when not read. Never printed."""
    with tempfile.TemporaryDirectory() as tmp:
        # The CLI needs a project file in the working directory: keep it out of git trees.
        Path(tmp, ".infisical.json").write_text(
            json.dumps({"workspaceId": project, "defaultEnvironment": env})
        )
        out = subprocess.run(
            [
                "infisical",
                "secrets",
                "get",
                name,
                "--env",
                env,
                "--path",
                folder,
                "--plain",
                "--silent",
            ],
            cwd=tmp,
            capture_output=True,
            text=True,
            env={**os.environ, "INFISICAL_API_URL": INFISICAL_API_URL},
            check=False,
        )
    return "" if out.returncode else out.stdout.strip()


def setup(a: argparse.Namespace, path: Path = ENV_FILE) -> dict[str, Any]:
    values = _read_env(path)
    if a.guild:
        values["DISCORD_GUILD_ID"] = a.guild
    if a.channel:
        values["DISCORD_CHANNEL_ID"] = a.channel
    if a.allow:
        values["DISCORD_ALLOWED_USERS"] = json.dumps(a.allow.split(","))
    report: dict[str, Any] = {"file": str(path)}
    if a.infisical_project and a.infisical_secret:
        token = infisical_secret(
            a.infisical_project, a.infisical_secret, a.infisical_env, a.infisical_path
        )
        report["infisical"] = "read" if token else "not read (wrong env, path or login?)"
        if token:
            values["DISCORD_BOT_TOKEN"] = token
    _write_env(path, values)
    return {**report, "missing": [k for k in KEYS if not values.get(k)]}


def _load_state(path: Path) -> dict[str, Any]:
    if path.exists():
        state: dict[str, Any] = json.loads(path.read_text())
        return state
    return {"cursors": {}, "pending": {}}


def _save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=1))


def _chats(api: Discord, s: Settings) -> list[tuple[str, str]]:
    """The channel plus its active threads, as (chat id, name)."""
    threads = api.call("GET", f"/guilds/{s.discord_guild_id}/threads/active")["threads"]
    return [(s.discord_channel_id, "channel")] + [
        (t["id"], t["name"]) for t in threads if t.get("parent_id") == s.discord_channel_id
    ]


def _row(chat_id: str, name: str, m: dict[str, Any]) -> dict[str, Any]:
    return {
        "chat_id": chat_id,
        "chat": name,
        "id": m["id"],
        "at": m["timestamp"],
        "author": m["author"].get("global_name") or m["author"]["username"],
        "author_is_bot": bool(m["author"].get("bot")),
        "reply_to": (m.get("message_reference") or {}).get("message_id"),
        "content": m["content"],
        "attachments": [a["url"] for a in m.get("attachments", [])],
    }


def fetch(api: Discord, s: Settings) -> list[dict[str, Any]]:
    me = api.call("GET", "/users/@me")["id"]
    state = _load_state(s.discord_state_file)
    out: list[dict[str, Any]] = []
    pending: dict[str, str] = {}
    for chat_id, name in _chats(api, s):
        after = state["cursors"].get(chat_id)
        params = {"limit": 100, **({"after": after} if after else {})}
        msgs = sorted(
            api.call("GET", f"/channels/{chat_id}/messages", params=params),
            key=lambda m: int(m["id"]),
        )
        if not after:  # first sight of a chat: keep only its last 20 messages
            msgs = msgs[-20:]
        if msgs:
            pending[chat_id] = msgs[-1]["id"]
        out += [_row(chat_id, name, m) for m in msgs if is_for_us(m, me, s.discord_allowed_users)]
    state["pending"] = pending
    _save_state(s.discord_state_file, state)
    return out


def ack(s: Settings) -> dict[str, str]:
    state = _load_state(s.discord_state_file)
    state["cursors"].update(state.get("pending", {}))
    state["pending"] = {}
    _save_state(s.discord_state_file, state)
    cursors: dict[str, str] = state["cursors"]
    return cursors


def reply(api: Discord, chat: str, text: str, reply_to: str | None) -> list[str]:
    ids = []
    for i, chunk in enumerate(split_text(text)):
        body: dict[str, Any] = {"content": chunk, "allowed_mentions": {"parse": ["users"]}}
        if reply_to and i == 0:
            body["message_reference"] = {"message_id": reply_to, "fail_if_not_exists": False}
        ids.append(api.call("POST", f"/channels/{chat}/messages", json=body)["id"])
    return ids


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("setup")
    for flag in ("--guild", "--channel", "--allow", "--infisical-project", "--infisical-secret"):
        st.add_argument(flag)
    st.add_argument("--infisical-env", default="prod")
    st.add_argument("--infisical-path", default="/")
    sub.add_parser("me")
    sub.add_parser("fetch")
    sub.add_parser("ack")
    r = sub.add_parser("reply")
    r.add_argument("--chat", required=True)
    r.add_argument("--reply-to")
    t = sub.add_parser("thread")
    t.add_argument("--chat", required=True)
    t.add_argument("--message", required=True)
    t.add_argument("--name", required=True)
    return p


def _run(a: argparse.Namespace, s: Settings) -> Any:
    if a.cmd == "ack":
        return ack(s)
    api = Discord(s.discord_bot_token)
    if a.cmd == "me":
        me = api.call("GET", "/users/@me")
        return {"id": me["id"], "username": me["username"]}
    if a.cmd == "fetch":
        return fetch(api, s)
    if a.cmd == "reply":
        return reply(api, a.chat, sys.stdin.read(), a.reply_to)
    path = f"/channels/{a.chat}/messages/{a.message}/threads"
    return {"thread_id": api.call("POST", path, json={"name": a.name[:100]})["id"]}


def main(argv: list[str] | None = None) -> None:
    a = _parser().parse_args(argv)
    if a.cmd == "setup":
        result: Any = setup(a)
    else:
        try:
            s = Settings()  # type: ignore[call-arg]
        except ValidationError as exc:
            # Names only: the error text could hold a value.
            missing = sorted({str(e["loc"][0]).upper() for e in exc.errors()})
            raise SystemExit(
                f"not set up: {', '.join(missing)} missing in {ENV_FILE}; run setup"
            ) from None
        result = _run(a, s)
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
