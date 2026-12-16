FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home api
COPY apps apps
COPY database database
COPY app.py alembic.ini ./
USER api
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
