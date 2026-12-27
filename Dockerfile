FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 APP_ENV=production
WORKDIR /srv/backend
COPY backend/requirements.txt ./
RUN python -m pip install --no-cache-dir --upgrade pip==26.2 && python -m pip install --no-cache-dir -r requirements.txt && pip check && useradd --create-home --uid 10001 genie
COPY backend/app ./app
COPY backend/alembic ./alembic
COPY backend/alembic.ini ./
COPY backend/scripts/seed.py backend/scripts/serve.py ./scripts/
COPY data/raw/dishes.json data/raw/restaurants.json /srv/data/raw/
USER genie
CMD ["python", "scripts/serve.py"]

