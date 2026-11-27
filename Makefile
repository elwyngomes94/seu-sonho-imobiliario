.PHONY: up down logs migrations migrate test seed shell superuser

up:            ## Sobe o ambiente completo
	docker compose up -d --build
down:
	docker compose down
logs:
	docker compose logs -f web
migrations:    ## Gera as migrações e grava no seu projeto (versione a pasta migrations/)
	docker compose run --rm -e RUN_MIGRATIONS=0 -v "$(CURDIR)/apps:/app/apps" web python manage.py makemigrations
migrate:
	docker compose run --rm web python manage.py migrate
test:          ## Roda os testes automatizados
	docker compose run --rm -e RUN_MIGRATIONS=0 web sh -c "python manage.py makemigrations --noinput && python manage.py test apps -v 2"
seed:          ## Dados de demonstração
	docker compose run --rm web python manage.py seed_demo
shell:
	docker compose run --rm web python manage.py shell
superuser:
	docker compose run --rm web python manage.py createsuperuser
