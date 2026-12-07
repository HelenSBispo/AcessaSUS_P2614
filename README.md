# AcessaSUS

[![CI](https://github.com/HelenSBispo/AcessaSUS_P2614/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/HelenSBispo/AcessaSUS_P2614/actions/workflows/ci.yml)

Plataforma web de apoio à **auditoria de acessibilidade digital** (eMAG 3.1, WCAG 2.2 e ABNT NBR 17225:2025) em portais e serviços do SUS.
Projeto Integrador da disciplina **COMP0503 — Engenharia de Software** (DCOMP/UFS, 2026.2) — equipe **P2614**.

| Integrante | |
|---|---|
| Cadmo Octávio José do Nascimento Neto | Guilherme Ferreira Amâncio |
| Gustavo de Jesus Rodrigues | Helen da Silva Bispo |
| Pietro Oliveira Lima | |

**Versão atual: v2.0.0** — checklist WCAG 2.2 A/AA completo, vários órgãos, plano de correção, reauditoria, verificação automática, verificação em duas etapas e LGPD. Mudanças em [`CHANGELOG.md`](CHANGELOG.md).

## Em imagens

| Painel da auditora | Verificação automática (axe-core, alertas em português) |
|---|---|
| ![Painel com indicadores, aviso de correção com prazo vencido e progresso das auditorias](docs/imagens/painel.png) | ![Alertas da verificação automática no critério 1.1.1, com os elementos afetados e a opção de pré-preencher a avaliação](docs/imagens/verificacao-automatica.png) |
| **Plano de correção** | **Evolução do projeto** |
| ![Plano de correção com situação, responsável, prazo e correções confirmadas pela reauditoria](docs/imagens/plano-de-correcao.png) | ![Evolução com taxa de correção e não conformidades por auditoria](docs/imagens/evolucao.png) |

Telas com dados sintéticos. Roteiro da demonstração em [`docs/demo/roteiro-demo.md`](docs/demo/roteiro-demo.md); guia de defesa da equipe em [`docs/defesa/guia-de-defesa.md`](docs/defesa/guia-de-defesa.md).

## O que o produto faz

| Requisito | Funcionalidade | Onde no código |
|---|---|---|
| RF006 / UC-06 | Login por e-mail, perfis Auditor e Gestor de TI, bloqueio após 5 tentativas (contador no banco, vale para todos os workers), sessão de 30 min, troca de senha | `apps/contas` |
| RF006 | Recuperação de senha por e-mail (link de uso único, válido por 24 h), limite de pedidos por IP e por e-mail, envio do link pelo Gestor de TI; SMTP com STARTTLS (587) ou SSL (465) e diagnóstico `testar_email` | `apps/contas/email.py`, `templates/registration` |
| RF007 / UC-07 | Criar conta pela interface; conta fica inativa até o Gestor de TI aprovar e escolher o perfil; gestão de perfis e contas (ADR-08); avisos por e-mail ao Gestor (novo cadastro) e ao solicitante (aprovado/recusado) | `apps/contas` |
| RF001 / UC-01 | Cadastro, edição e remoção de projetos e páginas (páginas já auditadas são preservadas); recusa de URL com dado pessoal — nome de parâmetro ou valor com formato de CPF, CNS ou e-mail (RN04) | `apps/projetos` |
| RF002 / UC-02 | Auditoria guiada pelo checklist v2.0 (os 55 critérios WCAG 2.2 A/AA com correspondência eMAG 3.1), N/A com justificativa, conclusão só sem pendências; coautores do mesmo órgão | `apps/auditorias`, `apps/normas` |
| Checklist | Versões do checklist: consulta para todos; rascunho editável e publicação (imutável) pelo Gestor de TI; uma versão vigente | `apps/normas` |
| Verificação automática | axe-core no Chromium sem interface aponta alertas por critério e pode pré-preencher a avaliação; proteção contra SSRF (ADR-12) | `apps/auditorias/verificacao.py` |
| RF003 / UC-03 | Não conformidade com evidências (captura PNG/JPG ≤ 5 MB, código, URL ou observação textual — RN02); capturas visíveis só para quem pode ver a auditoria | `apps/auditorias` |
| RF004 | Severidade por impacto × alcance com piso por impacto (RN03), prévia ao vivo e matriz das 12 combinações na tela | `apps/severidade/regra.py` |
| RF005 / UC-04 / UC-05 | Consulta ordenada por severidade e exportação HTML/PDF só de auditoria concluída (RN06); documento gerado uma vez e reutilizado (ADR-05); planilha CSV/Excel | `apps/relatorios` |
| Acompanhamento | Plano de correção (situação, responsável, prazo, atrasos), reauditoria que confirma ou reabre correções, comparação corrigidas × persistentes × novas e evolução do projeto | `apps/auditorias/acompanhamento.py` |
| Órgãos | Vários órgãos na mesma instalação, cada um vê só os próprios dados; administrador da plataforma gerencia os órgãos (ADR-09) | `apps/contas` |
| Governança | Trilha de atividades por órgão (filtros, CSV, retenção), termo de uso com aceite versionado, Minha conta com correção de dados, exportação JSON e exclusão por anonimização (LGPD) | `apps/atividades`, `apps/contas/lgpd.py` |
| Segurança | Verificação em duas etapas (TOTP) obrigatória para Gestor de TI e administrador em produção, CSP com nonce, bloqueio por tentativas (ADR-11) | `apps/contas/dois_fatores.py`, `config/seguranca.py` |
| Operação | Fila de tarefas no PostgreSQL com worker e novas tentativas (ADR-10), e-mail em segundo plano, backup diário, HTTPS com Let's Encrypt, Sentry e log JSON opcionais | `apps/tarefas`, `docker-compose*.yml` |

## Como executar (desenvolvimento, SQLite)

Pré-requisitos: Python 3.12+, Git. Para o PDF, as bibliotecas do WeasyPrint (Linux: `libpango-1.0-0 libpangoft2-1.0-0`; Windows/macOS: ver a [documentação do WeasyPrint](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html)). Sem elas o sistema funciona normalmente e só a exportação em PDF fica indisponível (a exportação HTML continua).

O arquivo `.env` é lido automaticamente pelo `config/settings.py` — não é preciso exportar variáveis no terminal.

**Windows (PowerShell)** — um comando prepara tudo e sobe o servidor:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\dev.ps1
```

**Linux/macOS (ou passo a passo no Windows):**

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env               # Windows: copy .env.example .env
python manage.py migrate
python manage.py seed_demo         # usuários e auditorias de exemplo (dados sintéticos); --reauditoria inclui uma reauditoria
python manage.py runserver
```

Acesse http://localhost:8000 com os usuários de teste (dados fictícios, sem valor fora do ambiente local):

| Perfil | E-mail | Senha |
|---|---|---|
| Auditor | `auditora@exemplo.org` | `Demo@AcessaSUS2026` |
| Gestor de TI | `gestor@exemplo.org` | `Demo@AcessaSUS2026` |
| Administrador da plataforma (órgãos, `/admin/`) | `admin@exemplo.org` | `Demo@AcessaSUS2026` |
| Cadastro aguardando aprovação | `beatriz.rocha@exemplo.org` | `Demo@AcessaSUS2026` |

Com `DJANGO_DEBUG=0` (Docker), o Gestor de TI e o administrador configuram a **verificação em duas etapas** no primeiro acesso (aplicativo autenticador no celular). Para uma demonstração sem celular, defina `ACESSASUS_2FA_GESTOR=opcional` no `.env`.

**Modo de demonstração** (`ACESSASUS_MODO_DEMO=1`, ligado por padrão com `DJANGO_DEBUG=1`): o sistema serve um portal fictício com barreiras propositais em `/demo/pagina-com-barreiras/`, e o `seed_demo` cria o projeto “Portal de demonstração”. A verificação automática analisa essa página sem acesso à internet. Desligue em produção.

Outro administrador: `python manage.py createsuperuser`. O `/admin/` do Django usa a mesma tela de entrada.

## Configurar o e-mail (recuperação de senha e avisos de cadastro)

Sem configuração, os e-mails aparecem **no terminal do `runserver`** (útil para desenvolver: copie o link de lá). Para enviar de verdade, preencha no `.env` e reinicie o servidor:

| Provedor | `DJANGO_EMAIL_HOST` | `DJANGO_EMAIL_PORT` | Observação |
|---|---|---|---|
| Gmail | `smtp.gmail.com` | `587` (ou `465`) | Ative a verificação em 2 etapas e crie uma **senha de app** em <https://myaccount.google.com/apppasswords>; a senha normal da conta é recusada. |
| Outlook / Office 365 | `smtp.office365.com` | `587` | A organização precisa permitir "SMTP AUTH" para a caixa. |
| Mailpit (teste local) | `localhost` (ou `mailpit` no Docker) | `1025` | `docker compose --profile email up -d mailpit` e veja as mensagens em <http://localhost:8025>. Sem usuário/senha. |

```ini
DJANGO_EMAIL_HOST=smtp.gmail.com
DJANGO_EMAIL_PORT=587
DJANGO_EMAIL_HOST_USER=sua.conta@gmail.com
DJANGO_EMAIL_HOST_PASSWORD=abcd efgh ijkl mnop   # senha de app
```

- A segurança é escolhida pela porta: **587 → STARTTLS**, **465 → SSL**. Só defina `DJANGO_EMAIL_USE_TLS`/`DJANGO_EMAIL_USE_SSL` para forçar algo diferente (nunca os dois).
- O remetente padrão é `AcessaSUS <DJANGO_EMAIL_HOST_USER>`; o Gmail exige que seja o próprio endereço da conta.
- Os certificados são verificados com a cadeia do `certifi` somada à do sistema (resolve o `CERTIFICATE_VERIFY_FAILED` comum no Windows). Servidor interno com certificado próprio: aponte `DJANGO_EMAIL_SSL_CAFILE` para o `.pem` da autoridade.
- Atrás de proxy ou com domínio próprio, defina `ACESSASUS_URL_PUBLICA=https://seu.dominio` para que os links dos e-mails apontem para o endereço certo.

**Teste antes de usar:**

```bash
python manage.py testar_email voce@exemplo.org
```

O comando mostra a configuração em uso (sem exibir a senha), envia uma mensagem e, se falhar, explica a causa provável:

| Sintoma | Causa provável |
|---|---|
| `SMTPAuthenticationError` / "Username and Password not accepted" | Senha normal no lugar da senha de app (Gmail/Outlook). |
| `SMTPServerDisconnected`, `wrong version number` | TLS/SSL trocado: 587 usa STARTTLS, 465 usa SSL. |
| `CERTIFICATE_VERIFY_FAILED` | Host errado ou certificado interno — use `DJANGO_EMAIL_SSL_CAFILE`. |
| Tempo esgotado | Rede/firewall bloqueando a porta SMTP (comum em redes institucionais; tente a outra porta). |

Por segurança, a tela "Esqueci minha senha" sempre mostra a mesma confirmação (não revela se o e-mail tem conta); falhas de envio vão para o log `acessasus.email` com a dica de correção. Contas aguardando aprovação não recebem o link. São aceitos até 5 pedidos a cada 15 minutos por IP e por e-mail. O Gestor de TI também pode enviar o link pela tela **Usuários → Alterar acesso**.

## Como executar com Docker (homologação/demonstração, PostgreSQL)

```bash
cp .env.example .env    # defina DJANGO_SECRET_KEY, POSTGRES_PASSWORD, DJANGO_DEBUG=0 e o e-mail
docker compose up --build -d
docker compose exec web python manage.py seed_demo
```

Serviços: `web` (Gunicorn), `worker` (fila: e-mails e verificações automáticas), `db` (PostgreSQL) e `backup` (cópia diária em `./backups`, com retenção de `BACKUP_RETENCAO_DIAS`). Health check: http://localhost:8000/saude/ → banco e situação da fila.

**HTTPS** (Docker Compose 2.24+). Com um domínio apontando para o servidor e as portas 80/443 abertas, o Caddy obtém e renova o certificado Let's Encrypt sozinho:

```bash
# no .env: ACESSASUS_DOMINIO=acessasus.seu-orgao.gov.br   (vazio = https://localhost com certificado local)
docker compose -f docker-compose.yml -f docker-compose.https.yml up --build -d
```

Depois de confirmar que o HTTPS funciona, aumente `DJANGO_HSTS_SECONDS` para `31536000`.

Backup manual e restauração: `./scripts/backup.sh` e `./scripts/restaurar.sh backups/<pasta>`. Monitoramento: defina `SENTRY_DSN` (erros, sem dados pessoais) e `ACESSASUS_LOG_JSON=1` (logs estruturados). A imagem inclui o Chromium da verificação automática; para uma imagem menor sem ele, `docker compose build --build-arg VERIFICACAO=0`.

## Como usar (fluxo completo)

1. **Administrador** cadastra os órgãos (menu Órgãos). Pessoas pedem acesso em *Criar conta* escolhendo o órgão; o **Gestor de TI** do órgão aprova em *Usuários*.
2. **Auditor** cadastra o projeto e as páginas, inicia a auditoria (checklist vigente) e, se quiser, adiciona coautores.
3. Em cada página, *Verificar esta página* roda o axe-core e marca os critérios com alertas; o auditor avalia cada critério (Conforme, Não Conforme com evidência e severidade, ou Não Aplicável).
4. Ao concluir, o relatório fica disponível em HTML/PDF e planilha, e começa o **plano de correção** (situação, responsável, prazo).
5. Depois das correções, *Reauditar* cria uma nova auditoria; ao concluí-la, as correções confirmadas e as reabertas entram no plano anterior, e a *Comparação* e a *Evolução* do projeto mostram o progresso.
6. O Gestor de TI acompanha tudo pelo painel (prazos vencidos), pela *Evolução* e pela *Trilha de atividades*; novas versões do checklist são criadas e publicadas em *Checklist*.

Se a regra de severidade mudar (ex.: após validação com auditores), recalcule os valores gravados e invalide os relatórios gerados:

```bash
python manage.py recalcular_severidade --simular   # mostra o que mudaria
python manage.py recalcular_severidade
```

Indicadores dos objetivos OBJ01–OBJ03 (P1 §4.2.1): `python manage.py medir_objetivos`. Trilha de atividades antiga: `python manage.py limpar_atividades` (o worker já faz isso sozinho).

## Testes e qualidade

```bash
ruff check . && ruff format --check .     # lint e formatação
pytest -m "not e2e" --cov                 # unitários e integração (399 testes, cobertura ≥ 90%; os de PDF são pulados se faltar o Pango)
playwright install chromium && pytest -m e2e   # navegador (20 testes): axe-core em 44 telas, reflow a 320 px, teclado, cadastro→aprovação, verificação automática real
```

A integração contínua (`.github/workflows/ci.yml`) executa lint, testes com PostgreSQL e cobertura mínima de 90%, verificação de acessibilidade, validação do `docker-compose` e build da imagem Docker a cada push e pull request na `main`.

## Estrutura

```
config/            configurações (variáveis de ambiente), URLs, WSGI
apps/contas/       autenticação, duas etapas (TOTP), e-mail, autocadastro, órgãos, perfis (RN05), LGPD e termo de uso
apps/projetos/     Projeto, Página, validação de URL (RN04)
apps/normas/       BaseNormativa, CriterioNormativo, checklists v1.0 e v2.0 (WCAG 2.2 A/AA) e gestão de versões
apps/auditorias/   Auditoria, ResultadoChecklist, NaoConformidade, Evidencia, verificação automática (axe),
                   plano de correção, reauditoria, comparação e evolução
apps/atividades/   trilha de atividades por órgão, com retenção
apps/tarefas/      fila de tarefas no banco e worker processar_tarefas (ADR-10)
apps/severidade/   regra de severidade pura, sem Django (ADR-06)
apps/relatorios/   consulta por severidade, exportação HTML/PDF e documento reutilizado (ADR-05)
templates/, static/  interface acessível renderizada no servidor (templates/registration: telas e e-mail de recuperação)
tests/             pytest (unitários, integração, permissões, e2e de acessibilidade)
docs/adr/          registros de decisão arquitetural
docs/acessibilidade/  procedimento e registros de verificação (RNF002)
docs/medicoes/     ensaio de carga (RNF003) — script e resultados P3 × P4
docs/demo/         roteiro da demonstração
scripts/           backup manual e agendado, restauração (DT-07) e dev.ps1 (execução no Windows)
deploy/            Caddyfile do proxy HTTPS com Let's Encrypt (DT-02)
```

## Documentação do projeto

Documentos P1, P2, P3 e P4 entregues no SIGAA. Para o Demo Day: [roteiro](docs/demo/roteiro-demo.md), [evidências e rastreabilidade](docs/defesa/evidencias.md) e [slides](docs/apresentacao/). Decisões arquiteturais em [`docs/adr`](docs/adr). Convenções de contribuição em [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Créditos de terceiros

Fonte Atkinson Hyperlegible (Braille Institute of America), licença SIL Open Font License 1.1 — `static/fonts/OFL-Atkinson-Hyperlegible.txt`.

## Uso de inteligência artificial

Conforme as orientações da disciplina, a equipe utilizou IA generativa (Claude, da Anthropic) como apoio aos estudos, ao entendimento técnico e à revisão ortográfica dos documentos P1, P2 e P3, além de apoio na construção dos diagramas e na estruturação inicial do código, testes automatizados e documentação. Os requisitos, a modelagem e a arquitetura baseiam-se nos documentos P1 e P2 da própria equipe. Todas as referências foram verificadas na fonte original (§16), e as métricas apresentadas resultam de execuções reais do código (testes, cobertura e carga). Nenhum dado sigiloso, credencial ou informação pessoal foi compartilhado com a ferramenta.

No P4, a IA (Claude) também apoiou a implementação das ações do ATAM (RA-01, RA-02), do autocadastro (RF007), do redesenho da interface, dos testes novos e do ensaio de carga. A equipe revisou o código, executou a suíte e a demonstração localmente e registrou o uso na seção 13 do P4.
