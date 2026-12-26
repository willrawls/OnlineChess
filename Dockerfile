FROM python:3.14-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends stockfish && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY static static
COPY main.py opponent.py .
ENV DB=/data/chess.db
RUN mkdir -p /data
CMD ["sh","-c","exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080} --no-access-log"]
