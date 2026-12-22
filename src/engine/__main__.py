"""One command per job: python -m engine <job>. In Docker: docker compose run --rm engine <job>.
With no job, it lists every job and what it does."""

import sys

from engine import jobs


def main(argv: list[str]) -> int:
    if not argv:
        print(listing())
        return 0
    if len(argv) != 1 or argv[0] not in jobs.JOBS:
        print(f"No job called {' '.join(argv)}.\n\n{listing()}", file=sys.stderr)
        return 2
    jobs.JOBS[argv[0]]()
    return 0


def listing() -> str:
    """Every job and what it does, one a line, and how to run one."""
    said = jobs.what_each_does()
    width = max(map(len, said))
    rows = "\n".join(f"  {name:<{width}}  {does}" for name, does in said.items())
    return f"Run one with: make job JOB=<job>\n\n{rows}"


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
