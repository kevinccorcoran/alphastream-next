"""One command per job: python -m engine <job>. In Docker: docker compose run --rm engine <job>"""

import sys

from engine import jobs


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in jobs.JOBS:
        print(f"usage: python -m engine <job>\njobs: {', '.join(jobs.JOBS)}", file=sys.stderr)
        return 2
    jobs.JOBS[argv[0]]()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
