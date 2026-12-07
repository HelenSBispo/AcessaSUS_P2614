# Roteiro do Demo Day — AcessaSUS v2.0.1

Segue o *Guia de Apresentação do Projeto Integrador* (COMP0503, 2026.2): **15 minutos**, cinco etapas, todos os integrantes
falando. A divisão de falas abaixo é uma sugestão: ajustem entre vocês e cronometrem no ensaio. Slides em
[`docs/apresentacao/`](../apresentacao/), com a fala de cada slide nas anotações do apresentador.

| Tempo | Etapa do guia | Quem fala | Slides (modelo da disciplina) |
|---|---|---|---|
| 0:00–2:00 | Problema, solução e escopo | Guilherme (PO) | Capa, 1 e 2 |
| 2:00–5:00 | Tecnologias, arquitetura e design | Helen | 3, 4 e 5 |
| 5:00–8:00 | Evidências de Engenharia | Cadmo | 6, 7 e 8 |
| 8:00–11:00 | Demonstração — fluxo principal | Gustavo | 9, depois o sistema |
| 11:00–13:00 | Demonstração — validações, autorização e segurança | Pietro | sistema |
| 13:00–15:00 | Resultados, limites e pergunta final | Guilherme + todos | 10, 11 e 12 |

Os slides seguem o modelo enviado pela professora (*Template_Demonstrao_Projeto_ES_2026-2*), que põe a demonstração no
slide 9, depois das evidências; por isso o Cadmo fala antes da demo. Os tempos de cada etapa são os do guia.

Versão demonstrada: **tag `v2.0.1`** (aparece no menu lateral e na tela de entrada: “AcessaSUS v2.0.1 · Ambiente: local ·
Modo de demonstração (dados fictícios)”). Todos os dados são fictícios (RN04).

## Preparação (na véspera e 30 min antes)

1. Baixar a versão exata: `git fetch --tags && git checkout v2.0.1`.
2. No `.env`: `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, `ACESSASUS_MODO_DEMO=1`,
   `ACESSASUS_AMBIENTE=local`, `ACESSASUS_2FA_GESTOR=opcional` e, para ver e-mails sem SMTP real,
   `DJANGO_EMAIL_HOST=mailpit` e `DJANGO_EMAIL_PORT=1025`.
3. Subir e popular:
   ```bash
   docker compose --profile email up --build -d
   docker compose exec web python manage.py seed_demo --reauditoria
   ```
   Sem Docker: `scripts\dev.ps1` (SQLite) faz o mesmo.
4. Conferir `http://localhost:8000/saude/` → `"status": "ok"`, `"versao": "2.0.1"`.
5. Abrir as abas na ordem da fala (evita procurar arquivos, como pede o guia):
   1. Sistema logado como **auditora** (`http://localhost:8000`).
   2. Janela anônima na tela de entrada (para o Pietro).
   3. [Evidências](../defesa/evidencias.md) no GitHub (todos os links do Cadmo estão lá).
6. Deixar o **vídeo de contingência** (`gravacao-contingencia-v2.0.1.webm`, 2 min, anexado à Release v2.0.1) aberto no
   navegador, pausado. Para gravar de novo: `scripts/gravar_contingencia.py`.
7. Fechar o `.env`, gerenciadores de senha e notificações. Nada de credencial real na tela.

Contas de demonstração (senha `Demo@AcessaSUS2026`, só existem no banco local): `auditora@exemplo.org` (Auditor, baixo
privilégio — é a conta usada na demo), `gestor@exemplo.org` (Gestor de TI), `admin@exemplo.org` (administrador).

## Etapa 1 — Problema, solução e escopo (Guilherme, 2 min)

- **Quem usa:** auditores de acessibilidade e Gestores de TI de órgãos de saúde (secretarias, hospitais).
- **Problema:** auditorias em planilha, evidências espalhadas, sem critério de prioridade e sem saber se a falha foi
  corrigida.
- **Solução entregue:** checklist WCAG 2.2 A/AA (55 critérios, com eMAG 3.1), não conformidades com evidência,
  severidade calculada, relatório PDF/planilha, plano de correção e reauditoria.
- **Escopo:** RF001–RF007 implementados (slide 2). Fora do escopo: auditoria de aplicativos móveis, validação com
  usuários reais.

## Etapa 2 — Tecnologias, arquitetura e design (Helen, 3 min)

- **Stack com justificativa (slide 5):** Django 5.2 (equipe conhece Python, admin e autenticação prontos), PostgreSQL 16
  (integridade transacional e fila com `SKIP LOCKED`), templates no servidor (acessibilidade sem depender de JavaScript),
  WeasyPrint (PDF), axe-core + Playwright (verificação automática), pytest, GitHub Actions, Docker Compose.
- **Arquitetura (slide 3):** monólito modular, 7 apps + módulo puro de severidade, worker separado, Caddy com HTTPS.
- **Decisão de design:** a regra de severidade é uma função pura, sem Django (ADR-06): alta coesão, zero acoplamento com
  banco, testável isoladamente (`apps/severidade/regra.py`).
- **Trade-off:** fila no PostgreSQL em vez de Celery + Redis (ADR-10). Ganhamos um serviço a menos para operar; perdemos
  vazão alta, que o volume do projeto não exige. Microsserviços foram rejeitados pelo mesmo motivo (ADR-01).

## Etapa 3 — Evidências de Engenharia (Cadmo, 3 min)

Tudo em [evidencias.md](../defesa/evidencias.md), na ordem:

1. **Git e colaboração:** lista de PRs com autores; commits de cada integrante.
2. **Testes com resultado:** última execução verde da CI (lint, testes com PostgreSQL, cobertura ≥ 90%, axe-core em 44
   telas, build Docker). Citar números reais, nunca “testamos tudo”.
3. **Revisão / code smell resolvido:** PR #15 — a 320 px as telas tinham rolagem horizontal (502 px); grade `1fr` →
   `minmax(0, 1fr)`; teste `test_reflow_a_320_px` impede a volta do defeito.
4. **Rastreabilidade:** tabela requisito → PR → código → teste.
5. **Documentação e entrega:** README, ADRs, CHANGELOG, Release v2.0.0 e tag v2.0.1.

## Etapa 4 — Demonstração do fluxo principal (Gustavo, 3 min)

Jornada de ponta a ponta: **entrada → processamento → persistência → resultado observável**.

| # | Ação | Requisito | O que a banca vê |
|---|---|---|---|
| 1 | Mostrar o rodapé do menu: versão e ambiente. | — | “AcessaSUS v2.0.1 · Ambiente: local · Modo de demonstração”. |
| 2 | *Nova auditoria* → projeto **Portal de demonstração (página com barreiras)** → criar. | RF001, RF002 | Checklist v2.0 com 55 critérios, todos pendentes. |
| 3 | *Verificar esta página*. | ADR-12 | axe-core roda no Chromium: alertas em português nos critérios afetados (imagem sem texto alternativo, contraste…). |
| 4 | Abrir **1.1.1** → *Preencher com os alertas* → Não Conforme → impacto **Alto**, alcance **Pontual**. | RF003, RF004, RN03 | Prévia **Média** ao vivo (3 pontos seria Baixa; o piso por impacto Alto leva a Média). |
| 5 | **Cenário de exceção 1:** apagar a evidência e salvar. | RN02 | Registro bloqueado com mensagem; nada é gravado. |
| 6 | Restaurar a evidência e salvar. | RF003 | Critério marcado como Não Conforme; contador e matriz atualizados (persistido). |
| 7 | **Cenário de exceção 2:** *Concluir auditoria*. | RN06 | Conclusão recusada com a lista de critérios pendentes. |
| 8 | Painel → auditoria concluída **Agendamento de Exames** → *Baixar PDF*. | RF005 | Relatório com falhas ordenadas por severidade e evidências. |

Frase de fechamento: “Os mesmos passos estão cobertos pelos testes que o Cadmo mostrou.”

## Etapa 4 — Validações, autorização e segurança (Pietro, 2 min)

| # | Ação | Requisito | O que a banca vê |
|---|---|---|---|
| 9 | Auditora → *Projetos* → novo projeto → página com URL `https://usuario:senha@portal.gov.br`. | RN04 (PR #22) | “URL recusada”; a senha não aparece na mensagem. |
| 10 | Mesma tela, URL com `?cpf=123.456.789-01`. | RN04 | Recusada: dado pessoal na URL. |
| 11 | Auditora abre `/contas/usuarios/`. | RN05 | Página 403: Auditor não gerencia usuários (autorização por perfil). |
| 12 | Janela anônima, conta `gestor@exemplo.org` → errar a senha 5 vezes e tentar a 6ª. | RNF007, RA-02 | “Acesso bloqueado temporariamente” (contador no banco). Use o gestor para não travar a conta da auditora. |

Se sobrar tempo: *Plano de correção* e *Comparar com a anterior* na reauditoria (2 corrigidas, 2 persistentes).

## Etapa 5 — Resultados e conclusão (Guilherme + todos, 2 min)

- **Entregue:** RF001–RF007, acompanhamento de correções, vários órgãos, verificação automática, LGPD e 2FA.
- **Limites (dizer com transparência):** sem validação com auditores reais (RNF001 e pesos da severidade); verificação
  automática só para páginas públicas; ensaio de carga ainda o da v1.0; poucas revisões formais (aprovação) nos PRs.
- **Dívida técnica, na ordem de prioridade que sugerimos (registrada no §9 do P4):** 1) DT-12 segredo TOTP sem
  criptografia; 2) L-04 repetir o ensaio de carga na v2.0; 3) DT-11 dependências mútuas entre módulos.
- **Próximos passos:** teste de usabilidade com auditores, cifrar o segredo TOTP, ensaio de carga da v2.0.
- **Pergunta final** — resposta pronta em [evidencias.md](../defesa/evidencias.md#pergunta-final-de-defesa).

## Plano de contingência

- **Sem internet:** a demo não depende de rede (página de demonstração interna e banco local).
- **Docker falhou:** `scripts\dev.ps1` com SQLite e `seed_demo --reauditoria`.
- **Sistema não sobe:** reproduzir o **vídeo de contingência** e anunciar: “Esta é a gravação de contingência da v2.0.1,
  feita em ambiente local com dados fictícios; não é a demonstração ao vivo.” (o guia exige essa identificação).

## Checklist do guia (§9)

- [ ] Slides com nomes, responsabilidades, versão, problema e produto entregue.
- [ ] Todos com fala definida e ensaiada (tabela no topo).
- [ ] Roteiro validado no ambiente, com dados fictícios.
- [ ] Diagrama e stack legíveis e iguais ao sistema.
- [ ] Repositório, README, testes, issues, commits e PRs acessíveis (links em `evidencias.md`).
- [ ] Qualidade, limitações e dívida técnica explícitas (slides 7 e 10).
- [ ] Nenhuma credencial ou dado pessoal real na tela.
- [ ] Ensaio completo cronometrado em até 15 minutos.
