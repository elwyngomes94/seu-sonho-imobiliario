# API REST v1

Base: `/api/v1/` • JSON • paginação `?page=` (12 itens) • navegável no navegador.

Autenticação: sessão (site/painel) ou **token** para apps:

```bash
curl -X POST https://seu-dominio/api/v1/auth/token/ -d "username=email@exemplo.com&password=senha"
# {"token": "abc..."}  →  Authorization: Token abc...
```

| Método | Endpoint | Acesso | Descrição |
|---|---|---|---|
| GET | `/imoveis/` | público | Imóveis publicados. Filtros: `q, tipo, finalidade, cidade, bairro, preco_min, preco_max, quartos, banheiros, vagas, area_min, area_max, piscina, mobiliado, suite, caracteristicas, corretor, ordenar` (`recentes, menor_preco, maior_preco, maior_area`) |
| GET | `/imoveis/{codigo}/` | público | Detalhe com fotos, características e corretor |
| GET | `/caracteristicas/` | público | Lista de características |
| GET | `/corretores/` · `/corretores/{slug}/` | público | Equipe |
| GET | `/visitas/horarios/?imovel=SSI00001&data=2026-12-01` | público | Horários livres do corretor |
| POST | `/visitas/` | público (limite 20/h) | Solicitar visita: `property_code, name, phone, email, date, time, notes, consent` |
| GET | `/visitas/` | autenticado | Cliente: as suas • corretor: da sua agenda • admin: todas |
| GET/POST/DELETE | `/favoritos/` | autenticado | `POST {"property_code": "SSI00001"}` |
| POST | `/contato/` | público | `name, email, phone, message, property_code?, consent` |
| POST | `/quero-vender/` | público (multipart) | Campos do formulário + `photos[]`; retorna `protocol` |
| POST | `/quero-comprar/` | público | Preferências; retorna `protocol` e `imoveis_compativeis` |
| GET | `/notificacoes/` · POST `/notificacoes/marcar-lidas/` | autenticado | Notificações do usuário |
| GET/PATCH | `/me/` | autenticado | Dados do usuário logado |

Exemplo:

```bash
curl "https://seu-dominio/api/v1/imoveis/?finalidade=venda&cidade=Campinas&quartos=3&piscina=1&ordenar=menor_preco"
```
