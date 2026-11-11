# The engine's container. It runs the same on this Mac and on a server:
#   docker compose run --rm engine <job>
FROM python:3.11.15-slim-trixie

WORKDIR /app

# Dependencies first, read from pyproject.toml, so a code change does not reinstall them
COPY pyproject.toml .
RUN python -c "import tomllib; print('\n'.join(tomllib.load(open('pyproject.toml', 'rb'))['project']['dependencies']))" > requirements.txt \
 && pip install --no-cache-dir -r requirements.txt

# restic for the nightly off-site backup of the raw pulls, from its official image, pinned by digest
COPY --from=restic/restic:0.19.1@sha256:136600b6ff6843d61d355f7f71f460a166429f35de6fd11b568fece3c9a4d510 /usr/bin/restic /usr/local/bin/restic

COPY dagster_home ./dagster_home
COPY src ./src
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1 DAGSTER_HOME=/app/dagster_home

ENTRYPOINT ["python", "-m", "engine"]
