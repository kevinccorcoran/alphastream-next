"""The dashboard on this Mac, without Docker, at http://localhost:8070. make viz runs it on dev's copy and
reloads it each time a page is saved."""

import sys

from app.main import dash_app

if __name__ == "__main__":
    dash_app.run(host="127.0.0.1", port=8070, debug="--debug" in sys.argv)
