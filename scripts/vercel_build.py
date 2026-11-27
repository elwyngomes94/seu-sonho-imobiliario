"""Etapa de build no Vercel: migrações, administrador e dados de demonstração."""
import os
import subprocess
import sys


def manage(*args, check=True):
    print("$ manage.py", " ".join(args), flush=True)
    return subprocess.run([sys.executable, "manage.py", *args], check=check)


manage("makemigrations", "--noinput")
manage("migrate", "--noinput")
if os.environ.get("DJANGO_SUPERUSER_PASSWORD"):
    manage("createsuperuser", "--noinput", check=False)
if os.environ.get("LOAD_DEMO_DATA") == "1":
    manage("seed_demo")
print("Build Django concluído.", flush=True)
