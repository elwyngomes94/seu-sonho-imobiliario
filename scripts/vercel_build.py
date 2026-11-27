"""Etapa de build no Vercel: migrações, administrador, dados de demonstração e vídeos."""
import glob
import os
import subprocess
import sys


def manage(*args, check=True):
    print("$ manage.py", " ".join(args), flush=True)
    return subprocess.run([sys.executable, "manage.py", *args], check=check)


manage("makemigrations", "--noinput")
if os.environ.get("PRINT_MIGRATIONS") == "1":
    # Imprime as migrações geradas no log do build, para serem versionadas no repositório.
    for path in sorted(glob.glob("apps/*/migrations/0*.py")):
        print(f"=====BEGIN {path}=====", flush=True)
        with open(path, encoding="utf-8") as fh:
            print(fh.read(), flush=True)
        print(f"=====END {path}=====", flush=True)
manage("migrate", "--noinput")
if os.environ.get("DJANGO_SUPERUSER_PASSWORD"):
    manage("createsuperuser", "--noinput", check=False)
if os.environ.get("LOAD_DEMO_DATA") == "1":
    manage("seed_demo")
if os.environ.get("GENERATE_VIDEOS_ON_BUILD", "1") == "1":
    manage("generate_property_videos", check=False)
print("Build Django concluído.", flush=True)
