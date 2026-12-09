FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY agents ./agents
COPY memory ./memory
COPY data/idf_weights.json ./data/idf_weights.json
WORKDIR /app/agents

EXPOSE 8001 8002
