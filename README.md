# SEU SONHO IMOBILIÁRIO

> *Encontre seu lugar. Realize seu sonho.*

Plataforma imobiliária completa em **Python 3.12 + Django 5.1**: site público, painel administrativo, área do corretor, área do cliente, captação de imóveis, CRM com funil de vendas, agendamento de visitas, propostas, relatórios e API REST — tudo sobre o **mesmo banco PostgreSQL**.

| Área | Endereço | Quem acessa |
|---|---|---|
| Site público | `/` | Todos |
| Área do cliente | `/minha-conta/` | Clientes cadastrados |
| Painel (admin + corretores) | `/painel/` | Administradores e corretores |
| API REST v1 | `/api/v1/` | Site, painel e futuro app móvel |
| Admin técnico do Django | `/django-admin/` | Superusuário (suporte) |

---

## Início rápido (Docker — recomendado)

```bash
cp .env.example .env
# edite .env: SECRET_KEY, POSTGRES_PASSWORD e DJANGO_SUPERUSER_PASSWORD
docker compose up -d --build
```

Acesse **http://localhost** (via Nginx) ou **http://localhost:8000** (direto no Django).

Na primeira subida o container:

1. aguarda o PostgreSQL;
2. gera as migrações (se ainda não estiverem versionadas) e aplica no banco;
3. coleta os arquivos estáticos;
4. cria o superusuário definido em `DJANGO_SUPERUSER_*`;
5. carrega os **dados de demonstração** (se `LOAD_DEMO_DATA=1`).

**Usuários de demonstração** (senha padrão `Sonho@2026`):

| Perfil | E-mail |
|---|---|
| Administrador | `admin@seusonhoimobiliario.com.br` |
| Corretora (publica sem aprovação) | `ana.ribeiro@seusonhoimobiliario.com.br` |
| Corretores | `carlos.mendes@…`, `juliana.lima@…`, `rafael.souza@…` |
| Cliente | `cliente@exemplo.com.br` |

> As fotos dos dados de demonstração são ilustrações geradas automaticamente. Substitua por fotografias reais no painel.

### Versionar as migrações (faça uma vez)

```bash
make migrations      # grava apps/*/migrations/0001_initial.py no seu projeto
git add apps/*/migrations && git commit -m "Migrações iniciais"
```

Depois disso, defina `AUTO_MAKEMIGRATIONS=0` no `.env` de produção.

---

## Instalação sem Docker

Requisitos: Python 3.12+, PostgreSQL 14+.

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # ajuste POSTGRES_HOST=localhost e demais variáveis
createdb seusonho               # ou crie o banco pelo pgAdmin
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_demo      # opcional: dados de demonstração
python manage.py runserver
```

Para um teste rápido sem PostgreSQL: `USE_SQLITE=1` no `.env`.

---

## Testes automatizados

```bash
make test                                   # Docker
python manage.py test apps -v 2             # local
```

Cobrem: autenticação e permissões por perfil, código automático e otimização de fotos, busca e ordenação, visibilidade de imóveis não publicados, disponibilidade do corretor e bloqueio de agendamento duplicado, reagendamento/cancelamento, lembretes, captação com protocolo e conversão em imóvel, compatibilidade automática, funil de vendas, propostas/contrapropostas/aceite, dashboard, API e LGPD (exportação e anonimização).

---

## Estrutura do projeto

```
config/            settings, URLs (site, painel, API), WSGI/ASGI
apps/
  core/            configurações do site, depoimentos, auditoria, validação de arquivos, permissões, seed_demo
  accounts/        usuário (login por e-mail), perfis, LGPD (exclusão/anonimização)
  properties/      imóveis, fotos, características, proprietários, busca, QR Code
  brokers/         corretores, indisponibilidades
  clients/         clientes, favoritos, área do cliente
  appointments/    visitas, disponibilidade, calendário, lembretes
  leads/           contato, "Quero vender", "Quero comprar", compatibilidade
  crm/             funil de vendas (Kanban) e histórico de atendimento
  proposals/       propostas, contrapropostas e documentos
  notifications/   notificações internas, e-mail e WhatsApp Business API
  reports/         dashboard em tempo real, relatórios e exportações CSV
  website/         páginas públicas, SEO, sitemap, comparador
templates/         HTML (site, painel, área do cliente, e-mails)
static/            CSS, JS e identidade visual (logo SVG)
docker/            entrypoint e Nginx
docs/              arquitetura, manual de uso e implantação
```

Documentação detalhada:

- [docs/ARQUITETURA.md](docs/ARQUITETURA.md) — módulos, modelo de dados e regras de negócio
- [docs/MANUAL.md](docs/MANUAL.md) — manual de utilização (administrador, corretor e cliente)
- [docs/IMPLANTACAO.md](docs/IMPLANTACAO.md) — implantação em servidor com HTTPS, backups e rotinas
- [docs/API.md](docs/API.md) — referência da API REST
