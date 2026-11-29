# Roteiro da demonstração (Demo Day — 01/12 e 03/12/2026)

Duração alvo: 10 minutos. Preparação: `docker compose up --build -d` e `docker compose exec web python manage.py seed_demo` (ou `runserver` + `seed_demo`). Abrir duas janelas anônimas.

| # | O que mostrar | Requisito/ASR | Evidência na tela |
|---|---|---|---|
| 1 | Criar conta como “Davi” (perfil Auditor). Tentar entrar: mensagem “aguarda aprovação”. | RF007, RN05 | Conta inativa; mensagem só após senha correta |
| 2 | Entrar como gestor → Usuários → aprovar Davi como Auditor (ou aprovar a Beatriz do seed). | RF007, ADR-08 | Mensagem “aprovado como Auditor”; contador do menu zera |
| 3 | Entrar como auditora → Projetos → cadastrar página com `?id=12345678901`. | RN04, RA-04 | “URL recusada: contém um número com formato de CPF” |
| 4 | Nova auditoria → checklist → avaliar C02 como Não Conforme sem evidência. | RF003, RN02, ASR-02 | Bloqueio; nada gravado |
| 5 | Escolher impacto Alto + alcance Pontual. | RF004, RN03, ASR-01 | Prévia “Média” (piso por impacto) e célula destacada na matriz |
| 6 | Concluir com pendências. | RF002, RN06 | Lista de pendências (HTTP 409) |
| 7 | Como gestor, abrir a auditoria concluída → filtros → Baixar PDF duas vezes. | RF005, RA-01 | Captura visível; 2º download instantâneo (`reutilizado` no admin) |
| 8 | Gestor tenta `/projetos/novo/`. | RN05, ASR-04 | Página 403 |
| 9 | Errar a senha 5 vezes. | RNF007, RA-02 | “Acesso bloqueado temporariamente” |
| 10 | Mostrar CI verde, `docs/medicoes/README.md` (P3 × P4) e o registro de acessibilidade. | ADR-07, QS-03, QS-05 | Pipeline, tabela de medições, 0 violações |

Plano B: se o Docker falhar, `python manage.py runserver` com SQLite e `seed_demo`; capturas de tela do P4 como apoio.
