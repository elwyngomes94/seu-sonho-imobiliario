#!/bin/sh
# Prepara o banco e os arquivos estáticos antes de iniciar o serviço.
set -e

echo "Aguardando o PostgreSQL em ${POSTGRES_HOST:-db}:${POSTGRES_PORT:-5432}..."
until pg_isready -h "${POSTGRES_HOST:-db}" -p "${POSTGRES_PORT:-5432}" -U "${POSTGRES_USER:-seusonho}" >/dev/null 2>&1; do
  sleep 1
done

if [ "${RUN_MIGRATIONS:-1}" = "1" ]; then
  # Gera as migrações caso ainda não existam (o recomendado é versioná-las: "make migrations").
  if [ "${AUTO_MAKEMIGRATIONS:-1}" = "1" ]; then
    python manage.py makemigrations --noinput
  fi
  python manage.py migrate --noinput
  python manage.py collectstatic --noinput >/dev/null
  if [ -n "$DJANGO_SUPERUSER_PASSWORD" ]; then
    python manage.py createsuperuser --noinput >/dev/null 2>&1 || true
  fi
  if [ "${LOAD_DEMO_DATA:-0}" = "1" ]; then
    python manage.py seed_demo || true
  fi
fi

exec "$@"
