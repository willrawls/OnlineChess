FROM python:3.14-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY static static
COPY main.py .
ENV DB=/data/chess.db
RUN mkdir -p /data
CMD ["sh","-c","exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080} --no-access-log"]
