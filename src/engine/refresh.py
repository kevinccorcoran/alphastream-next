"""Refresh tickets: bring Kevin's GitHub tickets up to date with what happened since the last refresh.

The dashboard's Issues tab has a Refresh tickets button. It writes tickets.refresh into .trials/requests, and launchd
runs tools/trial_runner.sh, which runs this on the Mac. Its steps go to data/refresh/status.json, where the tab reads
them:
  gathering  what happened since the last refresh, into one digest: Kevin's conversations with Claude in this repo
             and the dash repo (his words and Claude's answers; never tool calls, their output, loaded skills or a
             helper agent's work), the commits and pull requests of both repos, and the tickets with their bodies.
  reading    Claude reads the digest and changes tickets by the rules in tools/refresh_tickets.md, with gh's issue
             commands only. It saves no session of its own, so no refresh reads another, and it stops at a spending cap.
  done       what changed, ticket by ticket, and why, in data/refresh/report.json. The next refresh starts where this
             one started, so nothing said while it ran is missed.
The first refresh reads the last three days. --dry-run changes nothing and lists what it would change.

Run: python -m engine.refresh [--dry-run] [--since 2026-11-30T12:00:00Z]"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

REPO = "kevinccorcoran/alphastream-next"  # where the tickets live
DASH_REPO = "kevinccorcoran/dash"
FIRST = timedelta(days=3)  # how far back the first refresh reads
MAX_CHARS = 160_000  # the conversations' share of the digest, about 40,000 tokens: the newest are kept
MESSAGE_CHARS = 1_500  # one message is cut beyond this
MODEL = "sonnet"
BUDGET_USD = 3.0  # a refresh stops once it has spent this
TIMEOUT = 20 * 60  # seconds Claude may take
STALE = 60 * 60  # seconds after which a refresh's lock counts as left by a Mac that stopped
# what Claude may run: reading anything here, and gh's issue commands. Editing code or pull requests is not among them.
READ_TOOLS = [
    "Read",
    "Grep",
    "Glob",
    "Bash(gh issue view:*)",
    "Bash(gh issue list:*)",
    "Bash(gh pr view:*)",
    "Bash(gh pr list:*)",
    "Bash(git log:*)",
    "Bash(git show:*)",
]
WRITE_TOOLS = ["Bash(gh issue edit:*)", "Bash(gh issue comment:*)", "Bash(gh issue close:*)", "Bash(gh issue reopen:*)"]
# words in a transcript that are the tools' own, not Kevin's or Claude's
NOISE = re.compile(
    r"<(system-reminder|local-command-caveat|local-command-stdout|local-command-stderr|command-name|"
    r"command-message|command-args|ide_opened_file|ide_selection)>.*?</\1>",
    re.S,
)
SKIP_STARTS = ("Base directory for this skill", "(Re-invocation of", "Caveat: The messages below")
IMAGE = re.compile(r"\[Image: source: [^\]]*\]")
PEER = "Another Claude session sent a message"
KIND = re.compile(r'"type":\s*"(?:user|assistant)"')  # a line worth parsing: what Kevin or Claude said


def _now() -> datetime:
    return datetime.now(UTC)


def _iso(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(text: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00")).astimezone(UTC)
    except ValueError:
        return None


def since(out: Path, now: datetime | None = None) -> datetime:
    """Where this refresh starts: where the last one that could change tickets started, else three days back."""
    now = now or _now()
    try:
        report = json.loads((out / "report.json").read_text())
    except (OSError, ValueError):
        report = {}
    last = None if report.get("dry_run") else _parse(report.get("started_at"))
    return last or now - FIRST


def _text(entry: dict) -> str:
    """The words of one transcript entry that a person wrote or read: Kevin's message, or Claude's answer."""
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, str):
        parts = [content]
    else:
        parts = [b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text"]
    words = IMAGE.sub("[picture]", NOISE.sub("", "\n".join(parts))).strip()
    if not words or words.startswith(SKIP_STARTS):
        return ""
    return words if len(words) <= MESSAGE_CHARS else words[:MESSAGE_CHARS].rstrip() + " [cut]"


def conversations(folders: list[Path], start: datetime) -> list[dict]:
    """Every message since start in the transcripts of those folders, oldest first: when, who, the words and the
    session's title. Only a session's own top level counts: no helper agent's work, no tool call or its output."""
    found = []
    for folder in folders:
        for path in sorted(folder.glob("*.jsonl")) if folder.is_dir() else []:
            if datetime.fromtimestamp(path.stat().st_mtime, UTC) < start:
                continue
            title, messages = path.stem[:8], []
            with path.open(errors="replace") as lines:
                for line in lines:
                    if not KIND.search(line) and '"ai-title"' not in line:
                        continue
                    try:
                        entry = json.loads(line)
                    except ValueError:
                        continue
                    if entry.get("type") == "ai-title":
                        title = entry.get("aiTitle") or title
                        continue
                    if entry.get("type") not in ("user", "assistant"):  # other entries can hold those words inside
                        continue
                    when = _parse(entry.get("timestamp"))
                    if entry.get("isSidechain") or entry.get("isMeta") or when is None or when < start:
                        continue
                    words = _text(entry)
                    if not words:
                        continue
                    who = (
                        "Claude"
                        if entry.get("type") == "assistant"
                        else ("Another session" if words.startswith(PEER) else "Kevin")
                    )
                    messages.append({"at": when, "who": who, "words": words, "session": path.stem[:8]})
            found += [{**m, "title": title} for m in messages]
    return sorted(found, key=lambda m: m["at"])


def newest(messages: list[dict], limit: int = MAX_CHARS) -> tuple[list[dict], int]:
    """The newest messages that fit in limit characters, oldest first, and how many older ones were left out."""
    kept, size = [], 0
    for message in reversed(messages):
        size += len(message["words"]) + 40
        if size > limit:
            break
        kept.append(message)
    return kept[::-1], len(messages) - len(kept)


def _run(args: list[str], cwd: Path | None = None, timeout: int = 120) -> str:
    """What a command prints, or a line saying why it could not answer: a digest with a gap beats no refresh."""
    try:
        done = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"({' '.join(args[:3])} could not run: {e})"
    if done.returncode != 0:
        return f"({' '.join(args[:3])} failed: {(done.stderr or done.stdout).strip()[:300]})"
    return done.stdout


def commits(folder: Path, start: datetime) -> str:
    """The commits on main since start, newest first, one line each."""
    _run(["git", "-C", str(folder), "fetch", "-q", "origin"], timeout=60)
    printed = _run(
        [
            "git",
            "-C",
            str(folder),
            "log",
            "origin/main",
            f"--since={_iso(start)}",
            "--date=format:%Y-%m-%d %H:%M",
            "--format=%h %ad %s",
        ]
    )
    return "\n".join(line[:300] for line in printed.strip().splitlines())


def pull_requests(repo: str, start: datetime) -> str:
    answer = _run(
        [
            "gh",
            "pr",
            "list",
            "-R",
            repo,
            "--state",
            "all",
            "--search",
            f"updated:>={start:%Y-%m-%d}",
            "--json",
            "number,title,state,mergedAt,updatedAt",
            "--limit",
            "100",
        ]
    )
    try:
        found = json.loads(answer)
    except ValueError:
        return answer.strip()
    return "\n".join(
        f"#{p['number']} {p['state']}{' ' + p['mergedAt'][:16] if p.get('mergedAt') else ''}: {p['title']}"
        for p in found
    )


def _quoted(body: str | None) -> str:
    """A ticket's body as a quote, so its own headings never read as the digest's."""
    return "\n".join(f"> {line}".rstrip() for line in (body or "").strip().splitlines())


def tickets(start: datetime) -> str:
    """Every open ticket with its labels and body, and the ones closed since start."""
    shown = []
    for state, search in (("open", []), ("closed", ["--search", f"updated:>={start:%Y-%m-%d}"])):
        answer = _run(
            [
                "gh",
                "issue",
                "list",
                "-R",
                REPO,
                "--state",
                state,
                "--limit",
                "200",
                *search,
                "--json",
                "number,title,state,labels,body,updatedAt",
            ]
        )
        try:
            found = json.loads(answer)
        except ValueError:
            shown.append(answer.strip())
            continue
        for t in sorted(found, key=lambda t: t["number"]):
            labels = ", ".join(label["name"] for label in t["labels"])
            shown.append(
                f"### #{t['number']} {t['title']}\n{t['state']} · {labels} · updated {t['updatedAt'][:10]}"
                + (f"\n\n{_quoted(t['body'])}" if state == "open" else "")
            )
    return "\n\n".join(shown)


def digest(start: datetime, main: Path, dash: Path, folders: list[Path]) -> str:
    """Everything one refresh reads, in one file."""
    talk, left_out = newest(conversations(folders, start))
    lines = [f"- {m['at']:%Y-%m-%d %H:%M} {m['who']} ({m['title']}, {m['session']}): {m['words']}" for m in talk]
    return (
        "\n\n".join(
            [
                f"# What happened since {start:%Y-%m-%d %H:%M} UTC",
                "## Tickets: every open one with its body, and those closed since then",
                tickets(start) or "(none)",
                "## Pull requests updated since then",
                f"alphastream-next:\n{pull_requests(REPO, start) or '(none)'}\n\ndash:\n{pull_requests(DASH_REPO, start) or '(none)'}",
                "## Commits on main since then",
                f"alphastream-next:\n{commits(main, start) or '(none)'}\n\ndash:\n{commits(dash, start) or '(none)'}",
                "## Conversations since then, oldest first"
                + (f" ({left_out} older messages left out for size)" if left_out else ""),
                "\n".join(lines) or "(none)",
            ]
        )
        + "\n"
    )


def command(rules: Path, notes: Path, dry_run: bool, model: str = MODEL, budget: float = BUDGET_USD) -> list[str]:
    """Claude, told to follow the rules on the digest, allowed only to read and to run gh's issue commands. A dry run
    may only read."""
    task = f"Follow the rules in {rules}. The digest of what happened since the last refresh is {notes}."
    if dry_run:
        task += " This is a dry run: change nothing. List what you would change, in the same JSON."
    folders = sorted({str(rules.parent), str(notes.parent)})
    return [
        "claude",
        "-p",
        task,
        "--model",
        model,
        "--output-format",
        "json",
        "--no-session-persistence",
        "--permission-mode",
        "dontAsk",
        "--max-budget-usd",
        f"{budget:g}",
        "--strict-mcp-config",
        "--add-dir",
        *folders,
        "--allowedTools",
        *READ_TOOLS,
        *([] if dry_run else WRITE_TOOLS),
    ]


def outcome(printed: str) -> dict:
    """What Claude says it changed: the JSON object its answer ends with, and what the run cost."""
    try:
        run = json.loads(printed)
    except ValueError:
        return {"changes": [], "no_ticket": [], "note": f"Claude's answer could not be read: {printed.strip()[:300]}"}
    answer, cost = str(run.get("result") or ""), run.get("total_cost_usd")
    fenced = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", answer, re.S)
    candidates = fenced[::-1] + [answer[i:] for i in [answer.find('{"changes"'), answer.find("{\n")] if i >= 0]
    for text in candidates:
        try:
            said = json.loads(text[: text.rfind("}") + 1])
        except ValueError:
            continue
        if isinstance(said, dict) and "changes" in said:
            return {
                "changes": said.get("changes") or [],
                "no_ticket": said.get("no_ticket") or [],
                "checked": said.get("checked"),
                "cost_usd": cost,
            }
    note = (
        "Claude stopped at the spending cap."
        if run.get("subtype") == "error_max_budget_usd"
        else (f"Claude's answer had no list of changes: {answer.strip()[:300]}")
    )
    return {"changes": [], "no_ticket": [], "cost_usd": cost, "note": note}


def _write(path: Path, data: dict) -> None:
    """Written whole, so the dashboard never reads half of it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, default=str) + "\n")
    os.replace(tmp, path)


def say(out: Path, step: str, started: datetime, dry_run: bool, over: bool = False) -> None:
    """The line the dashboard reads: the step, when, and whether it is over."""
    _write(
        out / "status.json",
        {"step": step, "at": _iso(_now()), "started_at": _iso(started), "over": over, "dry_run": dry_run},
    )
    print(f"{_now():%H:%M:%S} {step}", flush=True)


def refresh(main: Path, code: Path, dash: Path, folders: list[Path], start: datetime | None, dry_run: bool) -> dict:
    """One refresh. main is the real checkout, where data/ and .trials/ live and Claude starts, so it reads the
    project's notes. code is the checkout this runs from, whose rules Claude follows."""
    out, work = main / "data" / "refresh", main / ".trials" / "refresh"
    work.mkdir(parents=True, exist_ok=True)
    lock = work / "lock"
    if lock.exists() and time.time() - lock.stat().st_mtime > STALE:
        shutil.rmtree(lock, ignore_errors=True)
    try:
        lock.mkdir()
    except FileExistsError:
        raise SystemExit("A refresh is already running.") from None
    started, step = _now(), "gathering"
    try:
        start = start or since(out, started)
        say(out, f"gathering what happened since {start:%Y-%m-%d %H:%M} UTC", started, dry_run)
        notes = work / "digest.md"
        notes.write_text(digest(start, main, dash, folders))
        step = "reading the conversations and the tickets"
        say(out, step, started, dry_run)
        try:
            done = subprocess.run(
                command(code / "tools" / "refresh_tickets.md", notes, dry_run),
                cwd=main,
                capture_output=True,
                text=True,
                timeout=TIMEOUT,
            )
            printed = done.stdout
        except subprocess.TimeoutExpired as e:
            printed = json.dumps(
                {
                    "result": f"Claude took longer than {TIMEOUT // 60} minutes",
                    "is_error": True,
                    "stdout": str(e.stdout or "")[:300],
                }
            )
        report = {
            "started_at": _iso(started),
            "finished_at": _iso(_now()),
            "since": _iso(start),
            "dry_run": dry_run,
            "model": MODEL,
            **outcome(printed),
        }
        _write(out / "report.json" if not dry_run else out / "dry-run.json", report)
        n = len(report["changes"])
        say(
            out,
            f"done: {n} ticket change{'' if n == 1 else 's'}" + (" proposed" if dry_run else ""),
            started,
            dry_run,
            over=True,
        )
        return report
    except BaseException as e:
        say(out, f"stopped while {step}: {str(e)[:200] or type(e).__name__}", started, dry_run, over=True)
        raise
    finally:
        shutil.rmtree(lock, ignore_errors=True)


def main() -> None:
    here = Path(__file__).resolve().parents[2]
    common = subprocess.run(
        ["git", "-C", str(here), "rev-parse", "--path-format=absolute", "--git-common-dir"],
        capture_output=True,
        text=True,
    ).stdout.strip()
    checkout = Path(common).parent if common else here  # the real folder, where data/ and .trials/ live
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="change nothing; list what would change")
    parser.add_argument("--since", help="read from this moment, such as 2026-11-30T12:00:00Z")
    parser.add_argument("--dash", default=str(checkout.parent / "dash"), help="the dash repo's folder")
    args = parser.parse_args()
    projects = Path.home() / ".claude" / "projects"
    folders = [projects / str(p).replace("/", "-") for p in (checkout, Path(args.dash))]
    report = refresh(checkout, here, Path(args.dash), folders, _parse(args.since) if args.since else None, args.dry_run)
    print(json.dumps(report, indent=1, default=str))


if __name__ == "__main__":
    main()
