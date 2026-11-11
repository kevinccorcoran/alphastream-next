"""The dashboard on the Mac, without Docker: .venv/bin/python -m app, then open http://localhost:8060"""

from app.main import dash_app

if __name__ == "__main__":
    dash_app.run(host="127.0.0.1", port=8060)
