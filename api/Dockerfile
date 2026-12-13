FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt
COPY app ./app
EXPOSE 8000
# WORKERS vem do docker-compose; sem access log, igual nos dois bancos
CMD exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers ${WORKERS:-1} --no-access-log
