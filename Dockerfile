FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PYTHONUNBUFFERED=1
CMD ["sh","-c","if [ \"$RUN_TELEGRAM_BOT\" = \"true\" ]; then python -m app.telegram_bot; else uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}; fi"]
