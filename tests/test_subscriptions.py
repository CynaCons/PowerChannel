"""Memberships lapse 4 h after the agent last read or posted (then only direct messages are
delivered), and `kick` removes a channel's members."""

import json
import time

from powerchannel import cli, cursor_hook, deliver, server, store, wake
from powerchannel.store import Board

H = 3600


def age(board, reader, channel, seconds):
    """Pretend the agent last read or posted `seconds` ago."""
    board._write("UPDATE members SET renewed = ? WHERE reader = ? AND channel = ?",
                 (time.time() - seconds, reader, channel))


def relay(board, sent):
    return deliver.Relay(board.path, sender=lambda m, text: (sent.append(text) or (True, "")))


def test_default_is_four_hours_and_env_overrides(monkeypatch):
    monkeypatch.delenv("POWERCHANNEL_SUBSCRIPTION_HOURS", raising=False)
    assert store.subscription_seconds() == 4 * H
    monkeypatch.setenv("POWERCHANNEL_SUBSCRIPTION_HOURS", "1.5")
    assert store.subscription_seconds() == 1.5 * H
    monkeypatch.setenv("POWERCHANNEL_SUBSCRIPTION_HOURS", "0")
    assert store.subscription_seconds() == 0
    monkeypatch.setenv("POWERCHANNEL_SUBSCRIPTION_HOURS", "junk")
    assert store.subscription_seconds() == 4 * H


def test_after_four_quiet_hours_only_direct_messages_are_delivered(board):
    sent = []
    r = relay(board, sent)
    board.read_new("me", "c")
    board.join("me", "c", "claude", "s", r.owner)
    age(board, "me", "c", 4 * H + 60)
    board.post("b", "c", "news for everyone")
    r.tick(board)
    assert sent == []
    board.post("b", "c", "@me: a question for you")
    r.tick(board)
    assert len(sent) == 1 and "a question for you" in sent[0] and "news for everyone" not in sent[0]
    # the passed-over broadcast is not dumped on the agent when it comes back
    board.post("me", "c", "back")
    board.join("me", "c", "claude", "s", r.owner)
    r.tick(board)
    assert len(sent) == 1


def test_under_four_hours_everything_is_delivered(board):
    sent = []
    r = relay(board, sent)
    board.read_new("me", "c")
    board.join("me", "c", "claude", "s", r.owner)
    age(board, "me", "c", 4 * H - 60)
    board.post("b", "c", "news for everyone")
    r.tick(board)
    assert len(sent) == 1


def test_zero_hours_never_lapses(board, monkeypatch):
    monkeypatch.setenv("POWERCHANNEL_SUBSCRIPTION_HOURS", "0")
    m = board.join("me", "c", "claude", "s", 1)
    age(board, "me", "c", 100 * H)
    assert not board.is_lapsed(board.get_member("me", "c")) and m.expires() is None
    board.post("b", "c", "hi")
    assert [x.text for x in board.pending_for(m)[0]] == ["hi"]


def test_reading_or_posting_renews(db_path, monkeypatch):
    from test_deliver import CLAUDE_ENV, as_app, call
    as_app(monkeypatch, "claude-code", env=CLAUDE_ENV)
    call("post", me="me", channel="c", message="hello")
    b = server.board()
    age(b, "me", "c", 5 * H)
    assert b.is_lapsed(b.get_member("me", "c"))
    call("read", me="me", channel="c")
    assert not b.is_lapsed(b.get_member("me", "c"))
    age(b, "me", "c", 5 * H)
    call("post", me="me", channel="c", message="still here")
    assert not b.is_lapsed(b.get_member("me", "c"))


def test_channels_lists_only_unlapsed_members_as_live(board):
    board.post("b", "c", "x")
    board.join("fresh", "c", "claude", "s1", 1)
    board.join("quiet", "c", "claude", "s2", 1)
    age(board, "quiet", "c", 5 * H)
    assert board.channels()[0]["live"] == ["fresh"]


def test_cursor_hook_does_not_renew_and_does_not_rejoin(board, tmp_path):
    from test_deliver import transcript
    stdin = json.dumps({"conversation_id": "conv-1", "transcript_path": str(transcript(tmp_path))})
    board.read_new("cu", "c")
    board.join("cu", "c", "cursor", "", 0)
    age(board, "cu", "c", 5 * H)
    board.post("b", "c", "for all")
    assert cursor_hook.run_hook(stdin, board, hold=0) == {}
    assert board.is_lapsed(board.get_member("cu", "c"))  # the hook didn't restart the clock
    board.kick("c")
    board.post("b", "c", "@cu: after the kick")
    assert cursor_hook.run_hook(stdin, board, hold=0) == {} and board.get_member("cu", "c") is None


def test_kick_removes_every_member_and_standby_of_one_channel(board):
    sent = []
    r = relay(board, sent)
    for name in ("a", "b"):
        board.join(name, "shared", "claude", name, r.owner)
    board.join("a", "other", "claude", "a", r.owner)
    board.set_standby("w", "shared", wake.SHELL, "", 123)
    assert board.kick("shared") == ["a", "b", "w"]
    assert board.members(channel="shared") == [] and board.get_standby("w", "shared") is None
    assert [m.channel for m in board.members()] == ["other"]
    board.post("human", "shared", "@a: nobody hears this")
    r.tick(board)
    assert sent == []


def test_kick_one_name(board):
    board.join("a", "c", "claude", "a", 1)
    board.join("b", "c", "claude", "b", 1)
    assert board.kick("c", "a") == ["a"]
    assert [m.reader for m in board.members(channel="c")] == ["b"]


def test_cli_kick(db_path, capsys):
    b = Board(db_path)
    b.join("a", "c", "claude", "a", 1)
    b.close()
    cli.main(["kick", "c"])
    assert "removed a from #c" in capsys.readouterr().out
    cli.main(["kick", "c"])
    assert "nobody to remove" in capsys.readouterr().out


def test_a_kicked_wait_command_says_so(board, monkeypatch):
    monkeypatch.setattr(wake, "HEARTBEAT_SECONDS", 0.2)
    monkeypatch.setattr(wake, "WAIT_POLL_SECONDS", 0.05, raising=False)
    import threading
    threading.Timer(0.5, lambda: Board(board.path).kick("c")).start()
    out = wake.run_wait(board, "w", "c", 10)
    assert "was removed from #c" in out


def test_old_database_members_start_their_clock_on_upgrade(tmp_path):
    import sqlite3
    path = tmp_path / "old.db"
    Board(path).close()
    db = sqlite3.connect(path)
    db.execute("ALTER TABLE members DROP COLUMN renewed")
    db.execute("INSERT INTO members (reader, channel, route, address, owner, joined, updated, delivered) "
               "VALUES ('a', 'c', 'claude', 's', 1, 1, 1, 0)")
    db.commit()
    db.close()
    b = Board(path)
    assert not b.is_lapsed(b.get_member("a", "c"))
    b.close()
