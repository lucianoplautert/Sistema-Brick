# Brick

![VPS 1 GB RAM](https://img.shields.io/badge/VPS-1%20GB%20RAM-2f855a)
![Usuários simultâneos](https://img.shields.io/badge/concorr%C3%AAncia-at%C3%A9%205%20usu%C3%A1rios-2b6cb0)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776ab)
![Django Monólito](https://img.shields.io/badge/Django-Mon%C3%B3lito-092e20)
![SQLite WAL](https://img.shields.io/badge/SQLite-Modo%20WAL-003b57)

Vitrine pública e gestão interna para uma loja de compra e revenda de itens usados (*brick*), projetada sob uma restrição real de custo: **operar com folga em uma VPS Linux de 1 GB de RAM** atendendo até 5 usuários simultâneos, sem infraestrutura supérflua.

> **Por que "Brick"?** No Sul do Brasil, *brick* (ou *brique*, do francês *bric-à-brac*) é o termo popular para lojas de compra, troca e revenda de itens usados — onde cada móvel, eletrônico ou eletrodoméstico é uma **peça única** (estoque = 1) com origem e condição próprias.

## Demonstração visual

### Vitrine pública (busca e filtro via HTMX)
![Vitrine pública do Brick](docs/images/vitrine.png)

### Vitrine pública no modo noturno
![Vitrine pública do Brick no modo noturno](docs/images/vitrine-noturno.png)

### Gestão interna no Django Admin (margens e ações em lote)
![Painel administrativo do Brick](docs/images/admin.png)

---

## Por que um sistema focado em 1 GB de RAM?

Em pequenas lojas de usados, a operação não precisa de clusters, filas distribuídas ou bancos gerenciados caros — precisa de **confiabilidade, resposta rápida no celular e custo mensal mínimo**.

Cada decisão técnica deste repositório parte de um orçamento explícito de memória para uma VPS de **1 GB de RAM** com **2 GB de swap** configurados como rede de segurança:

| Componente | Consumo estimado | Observação |
| --- | --- | --- |
| Sistema operacional Linux + `systemd` | ~120–140 MB | Instalação enxuta, sem serviços gráficos |
| Caddy (TLS + proxy reverso + `/media/`) | ~30–40 MB | Binário único com baixo footprint |
| Gunicorn (`--workers 1 --threads 4`) + Django | ~120–145 MB | Processo único compartilhando memória |
| SQLite (modo WAL + cache de ~20 MB) | Em processo | Sem daemon separado; `cache_size=-20000` |
| **Total estimado em uso** | **~300–325 MB** | **~700 MB livres + 2 GB de swap** |

> *Valores de referência para dimensionamento inicial — recomenda-se medir e atualizar esta tabela após o deploy real com `free -h`.*

### O que foi evitado de propósito para caber em 1 GB

- **Sem banco de dados em serviço separado** (PostgreSQL/MySQL adicionam centenas de MB e manutenção extra sem ganho para 5 usuários simultâneos).
- **Sem SPA / Node.js / build de frontend** (HTMX + PicoCSS via CDN eliminam pipeline de bundler e JS pesado no cliente).
- **Sem Redis ou Celery** (o processamento de imagem WebP é síncrono no upload do admin e leva milissegundos).
- **Sem Docker obrigatório** (deploy direto com `systemd` + `.venv` evita overhead de daemon e camadas).
- **Sem excesso de workers** (`--workers 1 --threads 4` evita multiplicar o RSS do Python em memória).

---

## Contexto do negócio e escopo

No mercado de *brick* (compra e revenda de usados), **cada item é uma peça única (estoque = 1)**. Não faz sentido gerenciar quantidade em estoque, grade de tamanhos ou carrinho de compras tradicional.

- **Gestão interna (`/admin`):** cadastro de vendedores (com CPF para rastreabilidade de origem), categorias, custo de aquisição, preço de venda, margem calculada automaticamente, otimização de fotos para WebP, ações em lote para transição de status (`em_estoque` → `reservado` → `vendido`) e **identidade visual editável** (`ConfiguracaoLoja` singleton com `logo` padrão, `logo_escuro` opcional e inversão automática no tema claro via `inverter_logo_no_claro`, otimizados em WebP preservando transparência `RGBA`).
- **Vitrine pública (`/` e `/item/<id>/`):** exibe apenas peças `em_estoque`, com busca instantânea por texto/código e filtro por categoria via HTMX, além de **modo noturno nativo** (alternância por ícone via `data-theme` do PicoCSS v2 + persistência em `localStorage` sem flash ao carregar). O *context processor* da loja pula a query em requisições HTMX (`HX-Request == 'true'`). A página de detalhe permanece acessível mesmo após reserva ou venda (exibindo aviso de indisponibilidade), evitando links quebrados compartilhados pelo WhatsApp.

### Fora do escopo do MVP

- Carrinho de compras e checkout online
- Gateway de pagamento
- Cálculo de frete
- Emissão fiscal (NF-e / NFC-e)
- API REST pública

---

## Stack e decisões técnicas

| Camada | Tecnologia | Motivo da escolha |
| --- | --- | --- |
| Backend | Python 3.11+ / Django | Monólito produtivo com admin pronto para uso interno |
| Banco | SQLite (WAL + `IMMEDIATE`) | Leituras concorrentes sem travar escritas e zero daemon extra |
| Interatividade | HTMX v2 (CDN) | Busca e filtros parciais sem framework SPA |
| Interface | PicoCSS v2 (CDN) | HTML semântico legível no celular com modo claro/noturno nativo (`data-theme`) |
| Imagens | Pillow (conversão WebP) | Corrige rotação EXIF, reduz fotos para ≤ 1200 px e preserva `RGBA` no logo (≤ 400 px) |
| Servidor | Gunicorn + WhiteNoise | Deploy enxuto servindo estáticos diretamente do app |
| Configuração | `python-dotenv` | Separação de segredos e parâmetros por ambiente |

---

## Estrutura do projeto

```text
sistema-brick/
├── config/                  # django-admin startproject config .
├── brick/                   # python manage.py startapp brick
│   ├── migrations/
│   ├── templates/brick/
│   │   ├── base.html
│   │   ├── catalogo.html
│   │   ├── detalhe.html
│   │   └── grid_itens.html
│   ├── admin.py
│   ├── apps.py
│   ├── models.py
│   ├── services.py
│   ├── tests.py
│   └── views.py
├── docs/
│   ├── images/
│   │   ├── admin.png
│   │   ├── vitrine-noturno.png
│   │   └── vitrine.png
│   └── schema.dbml
├── media/
├── .env
├── .env.example
├── .gitignore
├── manage.py
├── README.md
└── requirements.txt
```

- **`config/` vs `brick/`:** `config/` concentra apenas bootstrap, configurações e roteamento raiz (sem `brick/urls.py` desnecessário para apenas duas rotas públicas), enquanto `brick/` reúne todo o domínio.
- **`services.py`:** isola transições atômicas de status e conversão WebP fora das views e do admin, facilitando testes unitários e reaproveitamento.
- **`templates/brick/`:** mantém apenas 4 templates diretos (sem subpasta `partials/`), com `grid_itens.html` servindo tanto ao carregamento completo quanto às requisições HTMX.
- **`media/` fora do Git:** uploads de itens são dados de operação, não código; ficam fora do versionamento e são servidos diretamente pelo servidor web em produção.

Modelagem relacional documentada em [`docs/schema.dbml`](docs/schema.dbml).

---

## Como rodar localmente

```bash
git clone https://github.com/lucianoplautert/sistema-brick.git
cd sistema-brick

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

Gere uma `SECRET_KEY` segura e atualize o arquivo `.env`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Aplique as migrações, crie o superusuário e suba o servidor:

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Acesse:
- Vitrine: `http://127.0.0.1:8000/`
- Painel administrativo: `http://127.0.0.1:8000/admin/`

### Executar os testes e checagens

```bash
python manage.py check
python manage.py test -v 2
```

---

## Notas de deploy em VPS de 1 GB

1. **Ambiente e estáticos:** configure `.env` com `DEBUG=False`, `SECRET_KEY` forte, `ALLOWED_HOSTS` com seu domínio e execute `python manage.py collectstatic --noinput` e `python manage.py migrate`.
2. **Gunicorn via `systemd`:** use `--workers 1 --threads 4` para manter o uso de RAM previsível atendendo até 5 acessos simultâneos:
   ```ini
   ExecStart=/srv/sistema-brick/.venv/bin/gunicorn config.wsgi:application \
     --bind 127.0.0.1:8000 \
     --workers 1 \
     --threads 4 \
     --timeout 30
   ```
3. **Caddy (HTTPS + `/media/`):** faça proxy reverso para `127.0.0.1:8000` e sirva `/media/` diretamente do disco (evitando gastar threads do Gunicorn com arquivos binários):
   ```caddyfile
   seu-dominio.com.br {
       handle_path /media/* {
           root * /srv/sistema-brick/media
           file_server
       }
       handle {
           reverse_proxy 127.0.0.1:8000
       }
   }
   ```
4. **Backup seguro do SQLite (com WAL ativo):** nunca copie apenas o arquivo `db.sqlite3` com `cp` durante a execução; utilize o comando online do próprio SQLite:
   ```bash
   sqlite3 /srv/sistema-brick/db.sqlite3 ".backup /backups/brick-$(date +%F).sqlite3"
   ```

---

## Próximas evoluções

- Múltiplas fotos por item usando `TabularInline` no Django Admin.
- Geração de recibo simples de compra do item (PDF) vinculado ao vendedor.
- Rotina periódica para limpeza de imagens órfãs antigas em `media/itens/`.
