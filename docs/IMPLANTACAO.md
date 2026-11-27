# Implantação em servidor

Roteiro para um servidor Linux (Ubuntu 22.04/24.04) com Docker. Recomendação mínima: 2 vCPU, 4 GB RAM, 40 GB SSD.

## 1. Preparar o servidor

```bash
sudo apt update && sudo apt -y upgrade
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER   # saia e entre novamente
sudo ufw allow OpenSSH && sudo ufw allow 80 && sudo ufw allow 443 && sudo ufw enable
```

Aponte o DNS do domínio (registro **A**) para o IP do servidor: `seusonhoimobiliario.com.br` e `www`.

## 2. Publicar o código

```bash
git clone <seu-repositorio> /opt/seusonho && cd /opt/seusonho
cp .env.example .env
```

Edite o `.env` de produção:

```ini
DEBUG=0
SECRET_KEY=<python -c "import secrets; print(secrets.token_urlsafe(50))">
ALLOWED_HOSTS=seusonhoimobiliario.com.br,www.seusonhoimobiliario.com.br
CSRF_TRUSTED_ORIGINS=https://seusonhoimobiliario.com.br,https://www.seusonhoimobiliario.com.br
SITE_URL=https://seusonhoimobiliario.com.br
POSTGRES_PASSWORD=<senha forte>
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=...  EMAIL_HOST_USER=...  EMAIL_HOST_PASSWORD=...
DJANGO_SUPERUSER_PASSWORD=<senha forte do primeiro administrador>
LOAD_DEMO_DATA=0
AUTO_MAKEMIGRATIONS=0     # com as migrações versionadas no repositório
```

## 3. HTTPS com Let's Encrypt

Opção simples: um proxy com certificado automático na frente do Nginx do projeto. Exemplo com **Caddy** (instalado no host):

```bash
sudo apt install -y caddy
sudo tee /etc/caddy/Caddyfile >/dev/null <<'EOF'
seusonhoimobiliario.com.br, www.seusonhoimobiliario.com.br {
    encode gzip zstd
    reverse_proxy 127.0.0.1:8080
}
EOF
sudo systemctl reload caddy
```

No `docker-compose.yml`, publique o Nginx do projeto apenas localmente: `ports: ["127.0.0.1:8080:80"]` e remova a porta `8000` do serviço `web`.

## 4. Subir

```bash
docker compose up -d --build
docker compose logs -f web        # acompanhe a inicialização
docker compose ps
```

Teste: `https://seusonhoimobiliario.com.br`, `/painel/`, `/sitemap.xml`, `/robots.txt`.

## 5. Atualizações

```bash
git pull
docker compose up -d --build      # o entrypoint aplica migrações e coleta estáticos
```

## 6. Backups

Banco (diário, 14 dias de retenção):

```bash
sudo tee /etc/cron.d/seusonho-backup >/dev/null <<'EOF'
0 3 * * * root cd /opt/seusonho && docker compose exec -T db pg_dump -U seusonho seusonho | gzip > /var/backups/seusonho-$(date +\%F).sql.gz && find /var/backups -name 'seusonho-*.sql.gz' -mtime +14 -delete
EOF
```

Mídia (fotos e documentos) — copie o volume `media` para um armazenamento externo (S3, Backblaze, outro servidor):

```bash
docker run --rm -v seusonho_media:/data -v /var/backups:/backup alpine tar czf /backup/media-$(date +%F).tgz -C /data .
```

Restauração do banco: `gunzip -c arquivo.sql.gz | docker compose exec -T db psql -U seusonho seusonho`.

## 7. SEO e Google

1. **Search Console**: adicione a propriedade, copie o código da meta tag em *Configurações do site › Search Console* e envie `https://seu-dominio/sitemap.xml`.
2. **Google Analytics 4**: informe o ID `G-XXXXXXX` em *Configurações do site*.
3. Cada imóvel publica dados estruturados `RealEstateListing` (schema.org), meta título/descrição, Open Graph e URL canônica.

## 8. Checklist de produção

- [ ] `DEBUG=0`, `SECRET_KEY` única, `ALLOWED_HOSTS` e `CSRF_TRUSTED_ORIGINS` corretos
- [ ] HTTPS ativo (HSTS é enviado automaticamente)
- [ ] SMTP testado (recuperação de senha e confirmação de visitas)
- [ ] WhatsApp Business configurado e templates aprovados (opcional)
- [ ] Migrações versionadas e `AUTO_MAKEMIGRATIONS=0`
- [ ] Backups do banco e da mídia agendados e testados
- [ ] Política de privacidade e termos revisados pelo jurídico
- [ ] Banco de produção iniciado **sem** dados de demonstração (`LOAD_DEMO_DATA=0`). Atenção: `seed_demo --reset` apaga todos os imóveis, clientes, visitas, propostas e leads — nunca use em produção.

## 9. Escalando

* Aumente `--workers` do Gunicorn (2 × núcleos + 1).
* Mova a mídia para S3/compatível com `django-storages` (o código usa o storage padrão do Django, sem caminhos fixos).
* PostgreSQL gerenciado (RDS, Cloud SQL, Neon) — basta ajustar `POSTGRES_*`.
* Cache Redis para sessões e throttling da API quando houver mais de um servidor.

## 10. Ambiente de teste no Vercel + Neon

O projeto já traz `vercel.json` (preset Django) e `scripts/vercel_build.py`, que no build gera/aplica as migrações e carrega os dados de demonstração (`LOAD_DEMO_DATA=1`).

Variáveis no projeto Vercel: `DATABASE_URL` (Neon), `SECRET_KEY`, `DEBUG=0`, `MEDIA_STORAGE=database`, `LOAD_DEMO_DATA=1`.

Limitações do Vercel para este sistema: fotos e documentos ficam no PostgreSQL (o disco é temporário), uploads acima de ~4,5 MB por envio são recusados pela plataforma, e o lembrete de visitas não roda sozinho (use Vercel Cron chamando o comando ou um servidor com Docker). Para produção, prefira a implantação Docker descrita acima.
