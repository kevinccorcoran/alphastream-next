"""The status page on the Mac, without Docker: .venv/bin/python -m status_page, then open http://localhost:8060"""

from status_page.main import dash_app

if __name__ == "__main__":
    dash_app.run(host="127.0.0.1", port=8060)
