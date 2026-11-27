# Manual de utilização — SEU SONHO IMOBILIÁRIO

Entre em **/conta/entrar/** com seu e-mail e senha. Administradores e corretores vão para o **Painel**; clientes, para **Minha conta**.

---

## 1. Administrador

### 1.1 Primeiros passos
1. **Sistema › Configurações**: nome, CRECI jurídico, CNPJ, telefone, WhatsApp (somente números com DDI, ex.: `5519999990000`), e-mail, endereço, redes sociais, textos do banner e da seção institucional, imagem do banner, Google Analytics, Search Console e encarregado de dados (DPO).
2. **Corretores › Novo corretor**: dados, foto, CRECI, especialidades e região. Preencha **Senha de acesso** para criar o login individual (o e-mail do corretor é o usuário). Defina se ele *pode cadastrar imóveis* e se *pode publicar sem aprovação*.
3. **Imóveis › Características**: ajuste a lista (piscina coletiva, academia, portaria 24h…). O ícone é o nome de um [Bootstrap Icon](https://icons.getbootstrap.com).
4. **Depoimentos**: publique apenas com autorização do cliente (o sistema exige a marcação).

### 1.2 Imóveis
* **Cadastrar imóvel**: preencha anúncio, localização (o CEP preenche o endereço automaticamente), medidas, características, fotos (selecione várias de uma vez) e vídeo (link do YouTube/Vimeo ou arquivo).
* **Status**: só *Publicado* e *Reservado* aparecem no site. Imóveis enviados por corretores chegam como *Aguardando aprovação* — aparecem em destaque no Dashboard (“Revisar”) e na ficha há o botão **Aprovar e publicar**.
* **Destaque**: clique na estrela na lista de imóveis ou marque “destaque na página inicial”.
* **Fotos**: na edição, use ← → para ordenar, ★ para definir a capa e 🗑 para excluir.
* **Ficha do imóvel**: QR Code (para placas), link curto, visitas, propostas e **interessados compatíveis**.

### 1.3 Captação — “Quero vender”
1. Cada envio do site gera um **protocolo** (ex.: `VEN-2026-000012`) e notifica os administradores.
2. Abra a solicitação, **encaminhe para um corretor**, registre o atendimento e atualize o status (Em análise → Aguardando contato → Visita de avaliação → Em negociação → Captado/Recusado). Tudo fica no histórico.
3. **Transformar em imóvel**: cria o imóvel em *Em cadastro* com os dados, o proprietário e as fotos enviadas. Complete e publique.

### 1.4 Interessados — “Quero comprar”
A ficha mostra os imóveis compatíveis ordenados pela pontuação, com motivos (“preço dentro da faixa • bairro Cambuí • 3 quartos”). Use **WhatsApp** para enviar o link ao cliente e **Marcar apresentado** para registrar no histórico. Quando um imóvel compatível for publicado, o corretor recebe notificação automaticamente.

### 1.5 Relatórios
**Relatórios** traz o financeiro do ano (VGV, ticket médio, locações, comissões estimadas com as taxas `COMMISSION_RATE_*`), ranking de corretores, imóveis mais vistos e leads por origem. Exporte CSV de corretores, imóveis e visitas.

### 1.6 Usuários, auditoria e LGPD
* **Usuários e acessos**: crie administradores, redefina senhas, desative contas.
* **Auditoria**: registro de quem fez o quê, quando e de qual IP.
* **LGPD**: pedidos de exclusão. Confirme a identidade do titular, marque **Anonimizar os dados do titular agora** e salve. Se houver propostas vinculadas, os registros são mantidos anonimizados por obrigação legal (status “Concluída parcialmente”).
* **E-mails e WhatsApp**: histórico de envios com status e erros.

---

## 2. Corretor

* **Dashboard**: seus indicadores, próximas visitas e notificações (o sino atualiza sozinho).
* **Meus imóveis**: cadastre (se permitido) e acompanhe. Sem permissão de publicação, salve como *Aguardando aprovação*.
* **Meus clientes**: cadastre clientes, registre atendimentos (ligação, WhatsApp, e-mail, reunião, visita, observação) e veja visitas, propostas, favoritos e imóveis visualizados pelo cliente.
* **Funil de vendas**: arraste os cartões entre as etapas. Ao mover para *Perdido* informe o motivo.
* **Agenda de visitas**: calendário mensal/semanal/diário (lista no celular). Na visita:
  * **Aprovar/confirmar** ou **Recusar** (com motivo) — o cliente é avisado por e-mail e WhatsApp;
  * **Reagendar** — o sistema verifica conflitos e avisa o cliente;
  * **Registrar visita realizada** — impressões do cliente e nível de interesse (avança o funil);
  * **Cancelar**.
* **Indisponibilidades**: bloqueie períodos (férias, compromissos); esses horários somem do agendamento online.
* **Propostas**: registre a proposta (com anexos), contrapropostas do comprador ou do proprietário e o resultado.
* **Meu perfil**: foto, telefone, WhatsApp, biografia e especialidades exibidos no site.

---

## 3. Cliente (site)

* **Buscar**: filtros por finalidade, tipo, cidade, bairro, preço, área, quartos, banheiros, vagas, piscina, mobiliado, suíte e características; ordenação por mais recentes, menor/maior preço e maior área.
* **Imóvel**: galeria em alta resolução (toque para ampliar e deslize), vídeo, mapa, QR Code, compartilhamento (WhatsApp, Facebook, X, LinkedIn, Telegram, e-mail, copiar link), **Agendar visita**, **WhatsApp** do corretor e **Solicitar informações**.
* **Favoritos (♥)** e **Comparador** (até 3 imóveis lado a lado).
* **Quero vender meu imóvel** e **Quero comprar meu imóvel** (encomenda): geram protocolo; a encomenda já mostra imóveis compatíveis.
* **Minha conta**: favoritos, visitas (com cancelamento), solicitações e propostas, imóveis vistos, dados pessoais, **baixar meus dados** e **solicitar exclusão** (LGPD).

---

## 4. Rotinas automáticas

| Rotina | Como roda |
|---|---|
| Lembrete de visita (e-mail + WhatsApp, `VISIT_REMINDER_HOURS` antes) | serviço `scheduler` do Docker, a cada hora (`python manage.py send_visit_reminders`) |
| Notificações de compatibilidade | automático ao publicar um imóvel |
| Atualização do dashboard e do sino | automático a cada 60 s no navegador |

## 5. WhatsApp Business (API oficial)

1. Crie um app em *Meta for Developers* e adicione o produto **WhatsApp**; registre o número da empresa.
2. Gere um **token permanente** (usuário do sistema) e copie o **Phone number ID**.
3. No **WhatsApp Manager**, crie e aprove os templates (categoria *Utilidade*), por exemplo:
   * `visita_confirmada`: “Olá, {{1}}! Sua visita ao imóvel {{2}} está confirmada para {{3}}. Corretor(a): {{4}}.”
   * `lembrete_visita`: “Olá, {{1}}! Lembrete: sua visita ao imóvel {{2}} é em {{3}}.”
4. Preencha no `.env`: `WHATSAPP_ENABLED=1`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN` e os nomes dos templates. Reinicie os serviços.

Os botões “WhatsApp” do site e do painel usam links `wa.me` e funcionam sem configuração.
