"""Refresh tickets (src/engine/refresh.py): what one refresh reads from the conversations, what Claude may run, and how
its answer becomes the report the Issues tab shows. No Claude and no GitHub: their commands are stood in for."""

import json
import os
import subprocess
from datetime import UTC, datetime, timedelta

import pytest

from engine import refresh

T0 = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)


def line(kind, content, at, **extra):
    """One transcript entry, as Claude Code writes it."""
    return json.dumps(
        {
            "type": kind,
            "timestamp": f"{at:%Y-%m-%dT%H:%M:%S}.000Z",
            "message": {"role": kind, "content": content},
            **extra,
        }
    )


def transcript(folder, name, lines, mtime=None):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.jsonl"
    path.write_text("\n".join(lines) + "\n")
    if mtime:
        os.utime(path, (mtime.timestamp(), mtime.timestamp()))
    return path


def minutes(n):
    return T0 + timedelta(minutes=n)


def test_a_refresh_reads_kevin_and_claude_since_its_start_and_nothing_else(tmp_path):
    folder = tmp_path / "project"
    transcript(
        folder,
        "aaaa1111-session",
        [
            json.dumps({"type": "ai-title", "aiTitle": "Ranks start date", "sessionId": "aaaa1111"}),
            line("user", "an old question", T0 - timedelta(hours=1)),
            line("user", "merge deploy", minutes(1)),
            line("user", [{"type": "tool_result", "content": "a tool's output"}], minutes(2)),
            line(
                "assistant",
                [
                    {"type": "thinking", "thinking": "hidden"},
                    {"type": "tool_use", "name": "Bash", "input": {}},
                    {"type": "text", "text": "Ranks are live in production."},
                ],
                minutes(3),
            ),
            line("user", "<system-reminder>the tools' own words</system-reminder>", minutes(4)),
            line("user", [{"type": "text", "text": "Base directory for this skill: /somewhere"}], minutes(5)),
            line("assistant", [{"type": "text", "text": "a helper agent's words"}], minutes(6), isSidechain=True),
            line("user", "Another Claude session sent a message: pull request 92 is live", minutes(7)),
            line(
                "user",
                [{"type": "text", "text": "<ide_opened_file>a.py</ide_opened_file>why not severity"}],
                minutes(8),
            ),
            line("user", "a loaded skill", minutes(9), isMeta=True),
            "not json at all",
            # a request the app logged holds the same words inside: not a message
            json.dumps(
                {
                    "type": "api-request-blob",
                    "timestamp": "2026-11-30T12:10:00.000Z",
                    "message": {"content": [{"type": "text", "text": '"type":"user" merge deploy'}]},
                }
            ),
            line("user", "Kevin can mention aiTitle in a message", minutes(11)),
        ],
    )
    found = refresh.conversations([folder, tmp_path / "no such folder"], T0)
    assert [(m["who"], m["words"]) for m in found] == [
        ("Kevin", "merge deploy"),
        ("Claude", "Ranks are live in production."),
        ("Another session", "Another Claude session sent a message: pull request 92 is live"),
        ("Kevin", "why not severity"),
        ("Kevin", "Kevin can mention aiTitle in a message"),
    ]
    assert {(m["title"], m["session"]) for m in found} == {("Ranks start date", "aaaa1111")}


def test_a_session_untouched_since_the_start_is_not_read_and_a_long_message_is_cut(tmp_path):
    folder = tmp_path / "project"
    transcript(folder, "old", [line("user", "said long ago", minutes(1))], mtime=T0 - timedelta(days=1))
    transcript(
        folder,
        "new",
        [
            line("user", "x" * (refresh.MESSAGE_CHARS + 50), minutes(2)),
            line("user", "an image [Image: source: /tmp/a.png] here", minutes(3)),
        ],
    )
    found = refresh.conversations([folder], T0)
    assert len(found) == 2 and found[0]["words"].endswith(" [cut]")
    assert len(found[0]["words"]) == refresh.MESSAGE_CHARS + len(" [cut]")
    assert found[1]["words"] == "an image [picture] here"


def test_only_the_newest_messages_that_fit_are_kept():
    messages = [{"words": "a" * 60, "n": n} for n in range(5)]
    kept, left_out = refresh.newest(messages, limit=250)
    assert [m["n"] for m in kept] == [3, 4] and left_out == 3
    assert refresh.newest(messages, limit=10_000) == (messages, 0)


def test_a_refresh_starts_where_the_last_real_one_started(tmp_path):
    assert refresh.since(tmp_path, now=T0) == T0 - refresh.FIRST
    (tmp_path / "report.json").write_text(json.dumps({"started_at": "2026-11-30T15:00:00Z", "dry_run": False}))
    assert refresh.since(tmp_path, now=T0) == datetime(2026, 11, 30, 15, 0, tzinfo=UTC)
    (tmp_path / "report.json").write_text("half a file")
    assert refresh.since(tmp_path, now=T0) == T0 - refresh.FIRST


def test_claude_may_read_and_change_tickets_but_never_code_and_a_dry_run_only_reads(tmp_path):
    rules, notes = tmp_path / "tools" / "refresh_tickets.md", tmp_path / "work" / "digest.md"
    real = refresh.command(rules, notes, dry_run=False)
    assert real[:2] == ["claude", "-p"] and str(rules) in real[2] and str(notes) in real[2]
    for flag in ("--no-session-persistence", "--strict-mcp-config"):
        assert flag in real
    assert real[real.index("--permission-mode") + 1] == "dontAsk"
    assert real[real.index("--max-budget-usd") + 1] == "3"
    allowed = real[real.index("--allowedTools") + 1 :]
    assert "Bash(gh issue close:*)" in allowed and "Bash(gh issue comment:*)" in allowed
    assert not {"Bash", "Edit", "Write", "NotebookEdit"} & set(allowed)
    assert all(
        not t.startswith("Bash(") or t.startswith(("Bash(gh issue", "Bash(gh pr", "Bash(git log", "Bash(git show"))
        for t in allowed
    )
    assert real[real.index("--add-dir") + 1 : real.index("--allowedTools")] == sorted(
        [str(rules.parent), str(notes.parent)]
    )
    dry = refresh.command(rules, notes, dry_run=True)
    assert "dry run" in dry[2] and not set(refresh.WRITE_TOOLS) & set(dry)


def test_claudes_answer_becomes_the_list_of_changes():
    said = {"changes": [{"ticket": 71, "what": "closed", "why": "merged"}], "no_ticket": [], "checked": 20}
    fenced = json.dumps({"result": f"I checked them.\n\n```json\n{json.dumps(said)}\n```", "total_cost_usd": 0.42})
    assert refresh.outcome(fenced) == {**said, "cost_usd": 0.42}
    bare = json.dumps({"result": f"Done.\n{json.dumps(said)}", "total_cost_usd": 0.1})
    assert refresh.outcome(bare)["changes"] == said["changes"]
    capped = refresh.outcome(json.dumps({"subtype": "error_max_budget_usd", "result": "", "total_cost_usd": 3.01}))
    assert capped["changes"] == [] and capped["note"] == "Claude stopped at the spending cap."
    assert refresh.outcome("not json")["note"].startswith("Claude's answer could not be read")
    assert refresh.outcome(json.dumps({"result": "no list here"}))["note"].startswith("Claude's answer had no list")


@pytest.fixture
def stood_in(tmp_path, monkeypatch):
    """A checkout with its rules, gh and git that answer nothing, and Claude that answers with one change."""
    main = tmp_path / "next"
    (main / "tools").mkdir(parents=True)
    (main / "tools" / "refresh_tickets.md").write_text("the rules")
    monkeypatch.setattr(refresh, "_run", lambda args, cwd=None, timeout=120: "")
    asked = []

    def claude(args, cwd, capture_output, text, timeout):
        asked.append((args, cwd))
        said = {"changes": [{"ticket": 87, "what": "comment", "why": "rule"}], "no_ticket": [], "checked": 21}
        printed = json.dumps({"result": f"```json\n{json.dumps(said)}\n```", "total_cost_usd": 0.5})
        return subprocess.CompletedProcess(args, 0, printed, "")

    monkeypatch.setattr(refresh.subprocess, "run", claude)
    return main, asked


def test_a_refresh_writes_its_steps_and_its_report_where_the_tab_reads_them(stood_in, tmp_path):
    main, asked = stood_in
    report = refresh.refresh(main, main, tmp_path / "dash", [tmp_path / "talk"], T0, dry_run=False)
    out = main / "data" / "refresh"
    assert report["changes"] == [{"ticket": 87, "what": "comment", "why": "rule"}] and report["since"] == refresh._iso(
        T0
    )
    assert json.loads((out / "report.json").read_text())["changes"] == report["changes"]
    status = json.loads((out / "status.json").read_text())
    assert status["over"] and status["step"] == "done: 1 ticket change" and not status["dry_run"]
    args, cwd = asked[0]
    assert cwd == main and args[0] == "claude"
    digest = (main / ".trials" / "refresh" / "digest.md").read_text()
    assert digest.startswith("# What happened since 2026-11-30 12:00 UTC") and "## Conversations since then" in digest
    assert not (main / ".trials" / "refresh" / "lock").exists()


def test_a_dry_run_keeps_its_list_apart_so_the_next_refresh_still_starts_at_the_last_real_one(stood_in, tmp_path):
    main, _ = stood_in
    refresh.refresh(main, main, tmp_path / "dash", [], T0, dry_run=True)
    out = main / "data" / "refresh"
    assert not (out / "report.json").exists() and json.loads((out / "dry-run.json").read_text())["dry_run"]
    assert json.loads((out / "status.json").read_text())["step"] == "done: 1 ticket change proposed"


def test_one_refresh_at_a_time_and_a_stopped_one_says_so(stood_in, tmp_path, monkeypatch):
    main, _ = stood_in
    lock = main / ".trials" / "refresh" / "lock"
    lock.mkdir(parents=True)
    with pytest.raises(SystemExit, match="already running"):
        refresh.refresh(main, main, tmp_path / "dash", [], T0, dry_run=False)
    old = lock.stat().st_mtime - refresh.STALE - 1  # left by a Mac that stopped: cleared
    os.utime(lock, (old, old))

    def broken(*args, **kwargs):
        raise OSError("claude is not installed")

    monkeypatch.setattr(refresh.subprocess, "run", broken)
    with pytest.raises(OSError):
        refresh.refresh(main, main, tmp_path / "dash", [], T0, dry_run=False)
    status = json.loads((main / "data" / "refresh" / "status.json").read_text())
    assert status["over"] and status["step"].startswith("stopped while reading the conversations and the tickets")
    assert not lock.exists()
