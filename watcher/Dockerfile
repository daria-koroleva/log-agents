# Dockerfile - one watcher in a container
# Samuel Israel. First draft written with Claude (Anthropic), checked and run by me.

FROM python:3.11-slim

WORKDIR /app
RUN pip install --no-cache-dir confluent-kafka==2.16.2 "google-adk[a2a]==2.15.1"
COPY *.py ./

# show prints right away in docker logs
ENV PYTHONUNBUFFERED=1
