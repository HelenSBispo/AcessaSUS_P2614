# AcessaSUS

Plataforma web de apoio à **auditoria de acessibilidade digital** (eMAG 3.1, WCAG 2.2 e ABNT NBR 17225:2025) em portais e serviços do SUS.
Projeto Integrador da disciplina **COMP0503 — Engenharia de Software** (DCOMP/UFS, 2026.2) — equipe **P2614**.

| Integrante | |
|---|---|
| Cadmo Octávio José do Nascimento Neto | Guilherme Ferreira Amâncio |
| Gustavo de Jesus Rodrigues | Helen da Silva Bispo |
| Pietro Oliveira Lima | |

**Versão final: v1.0.0 (P4).** Mudanças desde o P3 em [`CHANGELOG.md`](CHANGELOG.md).

## O que o produto faz

| Requisito | Funcionalidade | Onde no código |
|---|---|---|
| RF006 / UC-06 | Login por e-mail, perfis Auditor e Gestor de TI, bloqueio após 5 tentativas (contador no banco, vale para todos os workers), sessão de 30 min, troca de senha | `apps/contas` |
| RF007 / UC-07 | Criar conta pela interface; conta fica inativa até o Gestor de TI aprovar e escolher o perfil; gestão de perfis e contas (ADR-08) | `apps/contas` |
| RF001 / UC-01 | Cadastro, edição e remoção de projetos e páginas (páginas já auditadas são preservadas); recusa de URL com dado pessoal — nome de parâmetro ou valor com formato de CPF, CNS ou e-mail (RN04) | `apps/projetos` |
| RF002 / UC-02 | Auditoria guiada pelo checklist v1.0 (8 critérios eMAG/WCAG), N/A com justificativa, conclusão só sem pendências | `apps/auditorias`, `apps/normas` |
| RF003 / UC-03 | Não conformidade com evidências (captura PNG/JPG ≤ 5 MB, código, URL ou observação textual — RN02); capturas visíveis só para quem pode ver a auditoria | `apps/auditorias` |
| RF004 | Severidade por impacto × alcance com piso por impacto (RN03), prévia ao vivo e matriz das 12 combinações na tela | `apps/severidade/regra.py` |
| RF005 / UC-04 / UC-05 | Consulta ordenada por severidade e exportação HTML/PDF só de auditoria concluída (RN06); documento gerado uma vez e reutilizado (ADR-05) | `apps/relatorios` |

## Como executar (desenvolvimento, SQLite)

Pré-requisitos: Python 3.12+, Git. Para o PDF, as bibliotecas do WeasyPrint (Linux: `libpango-1.0-0 libpangoft2-1.0-0`; Windows/macOS: ver a documentação do WeasyPrint).

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env               # Windows: copy .env.example .env
export $(grep -v '^#' .env | xargs)   # ou defina DJANGO_DEBUG=1 e DJANGO_SECRET_KEY no terminal
python manage.py migrate
python manage.py seed_demo         # usuários e auditorias de exemplo (dados sintéticos)
python manage.py runserver
```

Acesse http://localhost:8000 com os usuários de teste (dados fictícios, sem valor fora do ambiente local):

| Perfil | E-mail | Senha |
|---|---|---|
| Auditor | `auditora@exemplo.org` | `Demo@AcessaSUS2026` |
| Gestor de TI | `gestor@exemplo.org` | `Demo@AcessaSUS2026` |
| Cadastro aguardando aprovação | `beatriz.rocha@exemplo.org` | `Demo@AcessaSUS2026` |

Administração (critérios, versões do checklist, usuários): `python manage.py createsuperuser` e http://localhost:8000/admin/.

## Como executar com Docker (homologação/demonstração, PostgreSQL)

```bash
cp .env.example .env    # defina DJANGO_SECRET_KEY, POSTGRES_PASSWORD e DJANGO_DEBUG=0
docker compose up --build -d
docker compose exec web python manage.py seed_demo
```

Health check: http://localhost:8000/saude/ → `{"status": "ok", "banco": "ok"}`.

Com HTTPS (DT-02, Caddy com certificado local; Docker Compose 2.24+):

```bash
docker compose -f docker-compose.yml -f docker-compose.https.yml up --build -d   # https://localhost
```

Backup e restauração do banco e do volume de evidências/relatórios: `./scripts/backup.sh` e `./scripts/restaurar.sh backups/<pasta>`.

Se a regra de severidade mudar (ex.: após validação com auditores), recalcule os valores gravados e invalide os relatórios gerados:

```bash
python manage.py recalcular_severidade --simular   # mostra o que mudaria
python manage.py recalcular_severidade
```

Indicadores dos objetivos OBJ01–OBJ03 (P1 §4.2.1): `python manage.py medir_objetivos`.

## Testes e qualidade

```bash
ruff check . && ruff format --check .     # lint e formatação
pytest -m "not e2e" --cov                 # unitários e integração (125 testes)
playwright install chromium && pytest -m e2e   # navegador: axe-core em 20 varreduras, teclado, cadastro→aprovação (6 testes)
```

A integração contínua (`.github/workflows/ci.yml`) executa lint, testes com PostgreSQL, verificação de acessibilidade e build da imagem Docker a cada push e pull request na `main`.

## Estrutura

```
config/            configurações (variáveis de ambiente), URLs, WSGI
apps/contas/       autenticação, autocadastro, aprovação, perfis e matriz de permissões (RN05)
apps/projetos/     Projeto, Página, validação de URL (RN04)
apps/normas/       BaseNormativa, CriterioNormativo, checklist v1.0 (migração de dados)
apps/auditorias/   Auditoria, ResultadoChecklist, NaoConformidade, Evidencia, serviços transacionais
apps/severidade/   regra de severidade pura, sem Django (ADR-06)
apps/relatorios/   consulta por severidade, exportação HTML/PDF e documento reutilizado (ADR-05)
templates/, static/  interface acessível renderizada no servidor
tests/             pytest (unitários, integração, permissões, e2e de acessibilidade)
docs/adr/          registros de decisão arquitetural
docs/acessibilidade/  procedimento e registros de verificação (RNF002)
docs/medicoes/     ensaio de carga (RNF003) — script e resultados P3 × P4
docs/demo/         roteiro da demonstração
scripts/           backup e restauração (DT-07)
deploy/            Caddyfile do proxy HTTPS (DT-02)
```

## Documentação do projeto

Documentos P1, P2, P3 e P4 entregues no SIGAA. Decisões arquiteturais em [`docs/adr`](docs/adr). Convenções de contribuição em [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Créditos de terceiros

Fonte Atkinson Hyperlegible (Braille Institute of America), licença SIL Open Font License 1.1 — `static/fonts/OFL-Atkinson-Hyperlegible.txt`.

## Uso de inteligência artificial

Conforme as orientações da disciplina, a equipe utilizou IA generativa (Claude, da Anthropic) como apoio aos estudos, ao entendimento técnico e à revisão ortográfica dos documentos P1, P2 e P3, além de apoio na construção dos diagramas e na estruturação inicial do código, testes automatizados e documentação. Os requisitos, a modelagem e a arquitetura baseiam-se nos documentos P1 e P2 da própria equipe. Todas as referências foram verificadas na fonte original (§16), e as métricas apresentadas resultam de execuções reais do código (testes, cobertura e carga). Nenhum dado sigiloso, credencial ou informação pessoal foi compartilhado com a ferramenta.

No P4, a IA (Claude) também apoiou a implementação das ações do ATAM (RA-01, RA-02), do autocadastro (RF007), do redesenho da interface, dos testes novos e do ensaio de carga. A equipe revisou o código, executou a suíte e a demonstração localmente e registrou o uso na seção 13 do P4.
