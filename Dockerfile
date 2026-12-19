# Built from the staging folder made by scripts/build_deploy.sh:
#   app/ (code, static page, model/model.joblib), Dockerfile
# Python 3.9 matches the training environment so the pickled model loads.
FROM python:3.9-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /srv

COPY app/requirements.txt app/requirements.txt
RUN pip install -r app/requirements.txt

COPY app/ app/
RUN test -f app/model/model.joblib || (echo "app/model/model.joblib missing: run scripts/build_deploy.sh" && exit 1)

RUN useradd --create-home appuser
USER appuser

# Railway sets PORT
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
