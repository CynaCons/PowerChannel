"""One pending delivery per agent and channel: hold, batch, take up by reading, urgent bypass."""

import time

from powerchannel import deliver
from powerchannel.store import HOLD_CAP_SECONDS, hold_seconds


def relay(board, sent, activity=lambda: 0.0):
    return deliver.Relay(board.path, sender=lambda m, text: (sent.append(text) or (True, "")),
                         activity=activity)


def expire_hold(board, reader="me", channel="c"):
    """Pretend the pending delivery was sent long ago, past its hold."""
    board._write("UPDATE members SET notified = ? WHERE reader = ? AND channel = ?",
                 (time.time() - HOLD_CAP_SECONDS - 1, reader, channel))


def test_one_pending_delivery_per_agent_and_channel(board):
    sent = []
    r = relay(board, sent)
    board.join("me", "c", "codex", "t", r.owner)
    board.post("b", "c", "first")
    assert r.tick(board) == 1
    board.post("b", "c", "second")
    board.post("b", "c", "third")
    assert r.tick(board) == 0 and r.tick(board) == 0  # held while the first is pending
    assert len(sent) == 1
    expire_hold(board)
    assert r.tick(board) == 1  # the held ones arrive together, in one delivery
    assert sent[1].startswith("[PowerChannel] 2 new on #c for me") and "second" in sent[1] and "third" in sent[1]


def test_other_channels_and_agents_are_not_held(board):
    sent = []
    r = relay(board, sent)
    board.join("me", "c", "codex", "t", r.owner)
    board.join("me", "d", "codex", "t", r.owner)
    board.join("you", "c", "codex", "t2", r.owner)
    board.post("b", "c", "one")
    assert r.tick(board) == 2  # me and you on #c
    board.post("b", "d", "other channel")
    assert r.tick(board) == 1


def test_an_explicit_read_takes_up_the_delivery_and_suppresses_held_messages(board):
    sent = []
    r = relay(board, sent)
    board.read_new("me", "c")
    board.join("me", "c", "codex", "t", r.owner)
    board.post("b", "c", "first")
    r.tick(board)
    board.post("b", "c", "second")
    r.tick(board)
    assert len(sent) == 1
    assert [m.text for m in board.read_new("me", "c")[0]] == ["first", "second"]
    assert board.get_member("me", "c").notified == 0
    expire_hold(board)  # even past the hold, nothing already read is delivered
    board._write("UPDATE members SET notified = 0")
    assert r.tick(board) == 0 and len(sent) == 1
    board.post("b", "c", "third")  # nothing pending any more: delivered at once
    assert r.tick(board) == 1 and "third" in sent[-1] and "second" not in sent[-1]


def test_posting_takes_up_the_delivery(board):
    sent = []
    r = relay(board, sent)
    board.join("me", "c", "codex", "t", r.owner)
    board.post("b", "c", "question?")
    r.tick(board)
    board.post("me", "c", "@b: answer")
    board.post("b", "c", "follow-up")
    assert r.tick(board) == 1 and "follow-up" in sent[-1]


def test_claude_session_activity_takes_up_the_delivery(board):
    sent, last_call = [], {"t": 0.0}
    r = relay(board, sent, activity=lambda: last_call["t"])
    board.join("me", "c", "claude", "s", r.owner)
    board.post("b", "c", "first")
    r.tick(board)
    board.post("b", "c", "second")
    assert r.tick(board) == 0
    last_call["t"] = time.time() + 5  # the session called a PowerChannel tool after the delivery
    assert r.tick(board) == 1 and "second" in sent[-1]


def test_urgent_and_human_messages_are_never_held(board):
    sent = []
    r = relay(board, sent)
    board.join("me", "c", "codex", "t", r.owner)
    board.post("b", "c", "routine")
    r.tick(board)
    board.post("b", "c", "more routine")
    assert r.tick(board) == 0
    board.post("b", "c", "stop: the migration deletes prod data", urgent=True)
    assert r.tick(board) == 1
    assert "[urgent]" in sent[-1] and "more routine" in sent[-1]  # held ones come along
    board.post("human", "c", "go with option B")
    assert r.tick(board) == 1 and "go with option B" in sent[-1]


def test_hold_doubles_while_the_agent_stays_busy(monkeypatch):
    monkeypatch.delenv("POWERCHANNEL_BATCH_SECONDS", raising=False)
    assert [hold_seconds(n) for n in (0, 1, 2, 3, 4, 9)] == [0, 120, 240, 480, 960, HOLD_CAP_SECONDS]
    monkeypatch.setenv("POWERCHANNEL_BATCH_SECONDS", "0")
    assert hold_seconds(3) == 0  # batching off


def test_batching_off_delivers_every_message(board, monkeypatch):
    monkeypatch.setenv("POWERCHANNEL_BATCH_SECONDS", "0")
    sent = []
    r = relay(board, sent)
    board.join("me", "c", "codex", "t", r.owner)
    board.post("b", "c", "one")
    r.tick(board)
    board.post("b", "c", "two")
    assert r.tick(board) == 1


def test_a_long_backlog_continues_without_waiting(board, monkeypatch):
    monkeypatch.setattr(deliver, "BATCH", 2)
    sent = []
    r = relay(board, sent)
    board.join("me", "c", "codex", "t", r.owner)
    for i in range(5):
        board.post("b", "c", f"m{i}")
    assert r.tick(board) == 1 and "more messages follow" in sent[-1]
    assert r.tick(board) == 1 and r.tick(board) == 1  # the rest, as promised
    assert "m4" in sent[-1]
    board.post("b", "c", "later")
    assert r.tick(board) == 0  # now the last delivery is pending


def test_post_tool_marks_urgent(db_path):
    from test_server import call

    out = call("post", me="a", channel="c", message="fire alarm", urgent=True)
    assert "urgent" in out
    assert "[urgent]" in call("read", me="b", channel="c")
