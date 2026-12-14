import argparse
import json
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

import discord_sync
from discord_sync import (
    Discord,
    Settings,
    ack,
    fetch,
    is_for_us,
    main,
    reply,
    setup,
    split_text,
)

ME, LOUIS, OTHER_BOT, STRANGER = "900", "1", "700", "5"
CHAN, THREAD = "100", "200"


def _msg(mid: str, author: str, *, bot: bool = False, mentions: tuple[str, ...] = ()) -> dict:
    return {
        "id": mid,
        "timestamp": "2026-12-14T20:00:00+00:00",
        "author": {"id": author, "username": f"u{author}", "bot": bot},
        "mentions": [{"id": m} for m in mentions],
        "content": f"msg {mid}",
    }


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        discord_bot_token="t",
        discord_guild_id="g",
        discord_channel_id=CHAN,
        discord_allowed_users=[LOUIS],
        discord_state_file=tmp_path / "state.json",
    )


class FakeDiscord:
    """Serves the channel, one thread, and records posts."""

    def __init__(self, messages: dict[str, list[dict]]) -> None:
        self.messages = messages
        self.posts: list[tuple[str, dict]] = []
        self.afters: list[str | None] = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        path = req.url.path.removeprefix("/api/v10")
        if path == "/users/@me":
            return httpx.Response(200, json={"id": ME, "username": "ldom-bot"})
        if path == "/guilds/g/threads/active":
            threads = [
                {"id": THREAD, "name": "PR 187", "parent_id": CHAN},
                {"id": "300", "name": "elsewhere", "parent_id": "999"},
            ]
            return httpx.Response(200, json={"threads": threads})
        chat = path.split("/")[2]
        if req.method == "POST":
            self.posts.append((chat, json.loads(req.content)))
            return httpx.Response(200, json={"id": str(len(self.posts))})
        after = req.url.params.get("after")
        self.afters.append(after)
        msgs = [m for m in self.messages.get(chat, []) if not after or int(m["id"]) > int(after)]
        return httpx.Response(200, json=list(reversed(msgs)))  # Discord: newest first


def test_only_team_humans_and_bots_that_mention_us_are_for_us():
    allowed = [LOUIS]
    assert is_for_us(_msg("1", LOUIS), ME, allowed)
    assert not is_for_us(_msg("1", STRANGER), ME, allowed)
    assert not is_for_us(_msg("1", ME, bot=True), ME, allowed)
    assert not is_for_us(_msg("1", OTHER_BOT, bot=True), ME, allowed)
    assert is_for_us(_msg("1", OTHER_BOT, bot=True, mentions=(ME,)), ME, allowed)


def test_long_text_is_split_under_the_discord_limit_on_paragraphs():
    text = "a" * 1500 + "\n\n" + "b" * 1500
    assert split_text(text) == ["a" * 1500, "b" * 1500]
    assert all(len(c) <= 2000 for c in split_text("x" * 4500))
    assert "".join(split_text("x" * 4500)) == "x" * 4500


def test_fetch_reads_channel_and_its_threads_and_ack_moves_the_cursor(tmp_path):
    fake = FakeDiscord(
        {
            CHAN: [_msg("10", LOUIS), _msg("11", STRANGER)],
            THREAD: [
                _msg("20", OTHER_BOT, bot=True, mentions=(ME,)),
                _msg("21", ME, bot=True),
            ],
        }
    )
    s = _settings(tmp_path)
    api = Discord("t", transport=httpx.MockTransport(fake))

    first = fetch(api, s)
    assert [(m["chat_id"], m["id"]) for m in first] == [(CHAN, "10"), (THREAD, "20")]
    assert fetch(api, s) == first  # not acknowledged: shown again

    ack(s)
    fake.messages[THREAD].append(_msg("22", LOUIS))
    assert [m["id"] for m in fetch(api, s)] == ["22"]
    assert fake.afters[-2:] == ["11", "21"]


def test_reply_threads_only_the_first_chunk_under_the_message(tmp_path):
    fake = FakeDiscord({})
    api = Discord("t", transport=httpx.MockTransport(fake))
    ids = reply(api, THREAD, "a" * 1500 + "\n\n" + "b" * 1500, reply_to="20")
    assert ids == ["1", "2"]
    assert fake.posts[0][1]["message_reference"]["message_id"] == "20"
    assert "message_reference" not in fake.posts[1][1]
    assert fake.posts[0][1]["allowed_mentions"] == {"parse": ["users"]}


def test_a_chat_seen_for_the_first_time_gives_only_its_last_20_messages(tmp_path):
    fake = FakeDiscord({CHAN: [_msg(str(i), LOUIS) for i in range(10, 35)]})
    got = fetch(Discord("t", transport=httpx.MockTransport(fake)), _settings(tmp_path))
    assert [m["id"] for m in got] == [str(i) for i in range(15, 35)]


def _setup_args(**kw: str | None) -> argparse.Namespace:
    base = dict.fromkeys(
        ("guild", "channel", "allow", "infisical_project", "infisical_secret"), None
    )
    return argparse.Namespace(**{**base, "infisical_env": "prod", "infisical_path": "/", **kw})


def test_setup_writes_a_private_file_keeps_the_token_and_lists_what_is_missing(tmp_path):
    env = tmp_path / "discord.env"
    env.write_text("DISCORD_BOT_TOKEN=keep-me\n")
    got = setup(_setup_args(guild="g", allow="1,2"), env)
    assert got["missing"] == ["DISCORD_CHANNEL_ID"]
    text = env.read_text()
    assert "DISCORD_BOT_TOKEN=keep-me" in text
    assert 'DISCORD_ALLOWED_USERS=["1", "2"]' in text
    assert env.stat().st_mode & 0o777 == 0o600


def test_setup_takes_the_token_from_infisical_when_asked(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(
        discord_sync, "infisical_secret", lambda *a: calls.append(a) or "from-infisical"
    )
    env = tmp_path / "discord.env"
    setup(_setup_args(infisical_project="p", infisical_secret="S"), env)
    assert calls == [("p", "S", "prod", "/")]
    assert "DISCORD_BOT_TOKEN=from-infisical" in env.read_text()


def test_an_unread_infisical_secret_still_saves_the_ids_and_says_so(tmp_path, monkeypatch):
    monkeypatch.setattr(discord_sync, "infisical_secret", lambda *a: "")
    env = tmp_path / "discord.env"
    got = setup(_setup_args(guild="g", infisical_project="p", infisical_secret="S"), env)
    assert got["infisical"].startswith("not read")
    assert "DISCORD_BOT_TOKEN" in got["missing"]
    assert "DISCORD_GUILD_ID=g" in env.read_text()


def test_a_missing_setup_names_the_keys_and_never_a_value(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(Settings, "model_config", {**Settings.model_config, "env_file": None})
    monkeypatch.setenv("DISCORD_BOT_TOKEN", "secret-value")
    for key in ("DISCORD_GUILD_ID", "DISCORD_CHANNEL_ID", "DISCORD_ALLOWED_USERS"):
        monkeypatch.delenv(key, raising=False)
    with pytest.raises(SystemExit) as exc:
        main(["me"])
    assert "DISCORD_CHANNEL_ID" in str(exc.value)
    assert "secret-value" not in str(exc.value)
