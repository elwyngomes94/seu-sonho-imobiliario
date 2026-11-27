# Arquitetura — SEU SONHO IMOBILIÁRIO

## Visão geral

```
           ┌──────────── Navegador / celular ────────────┐
           │  Site público   Área do cliente   Painel     │
           └──────┬───────────────┬───────────────┬──────┘
                  │  HTML (Django templates + Bootstrap 5) │  JSON (API REST /api/v1)
           ┌──────▼────────────────────────────────────────▼──────┐
           │ Nginx  →  Gunicorn  →  Django 5.1 + DRF               │
           │   website · accounts · properties · brokers · clients │
           │   appointments · leads · crm · proposals              │
           │   notifications · reports · core                      │
           └──────┬──────────────────────┬─────────────────────────┘
                  │                      │
            PostgreSQL 16          Mídia (fotos, vídeos, documentos)
                                   + SMTP + WhatsApp Business Cloud API
```

* **Um único banco** atende site, painel e API — não há sincronização entre sistemas.
* **Modular**: cada app Django é um módulo de negócio com `models`, `services` (regras), `forms`, `views`/`panel_views`, `api` e `tests`.
* **Regras de negócio nos `services.py`**, reutilizadas pelo site, pelo painel e pela API (ex.: `appointments.services.create_appointment`).
* **API-first para o futuro app móvel**: autenticação por sessão ou token (`POST /api/v1/auth/token/`), filtros idênticos aos do site.

## Módulos

| Módulo | Responsabilidade | Principais modelos |
|---|---|---|
| `core` | Configurações institucionais, depoimentos, auditoria, validação de uploads, permissões, dados de demonstração | `SiteSettings`, `Testimonial`, `ActivityLog` |
| `accounts` | Usuário com login por e-mail e perfis (admin, corretor, cliente); LGPD | `User`, `DataDeletionRequest` |
| `properties` | Imóveis, fotos (otimização automática), características, proprietários, busca, QR Code e link curto | `Property`, `PropertyPhoto`, `Feature`, `Owner`, `PropertyView` |
| `brokers` | Equipe, página pública, permissões de cadastro/publicação, indisponibilidades | `Broker`, `BrokerTimeOff` |
| `clients` | Cadastro de clientes (CRM), favoritos, área do cliente | `Client`, `Favorite` |
| `appointments` | Agendamento, disponibilidade, calendário, status, lembretes | `Appointment`, `AppointmentEvent` |
| `leads` | Pedido de informações, Quero vender, Quero comprar, compatibilidade | `ContactRequest`, `SellRequest`(+fotos/histórico), `BuyIntent`, `PropertyMatch` |
| `crm` | Funil de vendas (9 etapas) e histórico de atendimento | `Opportunity`, `Interaction` |
| `proposals` | Propostas, contrapropostas, documentos | `Proposal`, `ProposalEvent`, `ProposalDocument` |
| `notifications` | Notificações internas, e-mail, WhatsApp (API oficial) e registro de envios | `Notification`, `OutboundMessage` |
| `reports` | KPIs, gráficos, desempenho, financeiro, exportação CSV | — (consultas) |
| `website` | Páginas públicas, SEO (sitemap, robots, JSON-LD), comparador | — |

## Modelo de dados (resumo)

```mermaid
erDiagram
    User ||--o| Broker : "acesso do corretor"
    User ||--o| Client : "conta do cliente"
    Broker ||--o{ Property : "responsável"
    Owner ||--o{ Property : "proprietário"
    Property ||--o{ PropertyPhoto : fotos
    Property }o--o{ Feature : características
    Property ||--o{ PropertyView : visualizações
    Broker ||--o{ Client : carteira
    Client ||--o{ Opportunity : funil
    Opportunity ||--o{ Interaction : atendimentos
    Property ||--o{ Appointment : visitas
    Client ||--o{ Appointment : visitas
    Broker ||--o{ Appointment : agenda
    Appointment ||--o{ AppointmentEvent : histórico
    Property ||--o{ Proposal : propostas
    Client ||--o{ Proposal : propostas
    Proposal ||--o{ ProposalEvent : negociação
    Proposal ||--o{ ProposalDocument : anexos
    SellRequest ||--o{ SellRequestPhoto : fotos
    SellRequest |o--o| Property : "convertida em"
    BuyIntent ||--o{ PropertyMatch : compatibilidades
    Property ||--o{ PropertyMatch : compatibilidades
    User ||--o{ Notification : recebe
```

### Status

* **Imóvel**: Em cadastro → Aguardando aprovação → Publicado → Reservado → Vendido / Alugado; ou Inativo. Só *Publicado* e *Reservado* aparecem no site.
* **Visita**: Aguardando confirmação → Confirmado / Reagendado → Realizado; ou Cancelado (inclui recusa, com motivo).
* **Quero vender**: Nova solicitação → Em análise → Aguardando contato → Visita de avaliação agendada → Em negociação → Captado / Recusado.
* **Proposta**: Em análise → Enviada ao proprietário → Contraproposta → Aceita / Recusada / Cancelada.
* **Funil (CRM)**: Novo lead → Primeiro contato → Cliente interessado → Visita agendada → Visita realizada → Proposta enviada → Em negociação → Venda concluída / Perdido.

## Regras de negócio importantes

**Código e link do imóvel** — gerados automaticamente (`SSI00001`). URL amigável com tipo, finalidade, quartos, bairro, cidade e código (`/imovel/apartamento-venda-3-quartos-cambui-campinas-ssi00001/`). Link curto `/i/SSI00001/` e QR Code `/i/SSI00001/qrcode.png`.

**Fotos** — quantidade ilimitada; ao enviar, cada foto é girada conforme o EXIF (que é removido), redimensionada para no máximo 2400 px (alta resolução) e ganha miniatura WEBP de 800 px para listagens. Validação de extensão, tamanho e *magic bytes*.

**Publicação por corretores** — o corretor cadastra se `pode cadastrar imóveis`; publica direto apenas se `pode publicar sem aprovação`. Caso contrário envia para *Aguardando aprovação* e os administradores são notificados.

**Agendamento** — horários de início gerados a partir do expediente (`VISIT_START_HOUR`, `VISIT_END_HOUR`, `VISIT_WEEKDAYS`) e duração (`VISIT_DURATION_MINUTES`). Um horário só aparece se: respeita a antecedência mínima, o corretor não tem indisponibilidade cadastrada e não há outra visita ativa sobreposta. Proteção dupla contra duplicidade: validação no serviço **e** `UniqueConstraint` condicional no banco (corretor + data + hora para status ativos). A mesma pessoa não pode pedir duas visitas ao mesmo imóvel no mesmo dia.

**Entrada de leads** — todo formulário (informações, visita, quero vender, quero comprar, cadastro) passa por `clients.services.get_or_create_client`: localiza o cliente por e-mail/telefone (sem duplicar), registra o consentimento LGPD, cria a interação no histórico e abre/atualiza a oportunidade no funil. O funil só **avança** automaticamente (visita agendada → realizada → proposta → negociação → venda), nunca retrocede.

**Compatibilidade automática** (`leads/matching.py`) — critérios eliminatórios: finalidade, cidade, tipo e faixa de preço (tolerância de 10%). Pontuação (0–100): preço 30, tipo/cidade 15, bairro 20, quartos 15, vagas 10, características 10, penalidade se quer piscina e o imóvel não tem. Ao publicar um imóvel, as compatibilidades ≥ `MATCH_MIN_SCORE` são registradas e o corretor responsável é notificado.

**Propostas** — ao aceitar, o imóvel vai para *Reservado*, a oportunidade para *Venda concluída* e as demais propostas abertas do imóvel são recusadas automaticamente.

## Segurança e LGPD

| Requisito | Implementação |
|---|---|
| Senhas com hash | Argon2 (padrão) e PBKDF2; validadores de força |
| Acesso não autorizado | Mixins `PanelAccessMixin`, `AdminRequiredMixin`, `BrokerScopedMixin` (corretor só vê os próprios dados; tentativas retornam 404/403) |
| CSRF / XSS / SQL Injection | Middleware CSRF, autoescape dos templates, JSON-LD com escape, ORM parametrizado (sem SQL cru) |
| Uploads | extensão + tamanho + assinatura binária; documentos de propostas só via download autenticado (Nginx bloqueia `/media/proposals/`) |
| Anti-spam | campo *honeypot* nos formulários públicos e limite de requisições na API |
| Auditoria | `ActivityLog`: login da equipe, criação, edição, exclusão, mudanças de status, exportações e ações LGPD, com IP |
| Produção | HTTPS obrigatório, HSTS, cookies `Secure`/`HttpOnly`, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy` |
| LGPD | consentimento obrigatório em todos os formulários, política de privacidade e termos, exportação dos dados (JSON), solicitação de exclusão (logado ou público) e anonimização que preserva registros com obrigação legal |
