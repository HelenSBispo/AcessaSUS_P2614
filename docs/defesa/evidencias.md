# Evidências para o Demo Day — AcessaSUS

Links diretos para cada evidência pedida no §6 do guia, na ordem da fala, para não perder tempo procurando arquivos.
Repositório: <https://github.com/HelenSBispo/AcessaSUS_P2614>.

## Entrega e versão

| Evidência | Link |
|---|---|
| Versão demonstrada | **v2.0.0** (a versão entregue no P4), exibida no menu e em `/saude/`. A demo roda a `main`, que acrescenta à tag [`v2.0.0`](https://github.com/HelenSBispo/AcessaSUS_P2614/tree/v2.0.0) só o material do Demo Day e a correção RN04 do PR #22 (ver CHANGELOG) |
| Release anterior com notas | [Release v2.0.0](https://github.com/HelenSBispo/AcessaSUS_P2614/releases/tag/v2.0.0) |
| Notas de versão | [CHANGELOG.md](../../CHANGELOG.md) |
| Tags do histórico | [v0.3.0, v1.0.0, v2.0.0](https://github.com/HelenSBispo/AcessaSUS_P2614/tags) |

## Testes e pipeline

| Evidência | Link |
|---|---|
| Execuções da CI (lint, testes com PostgreSQL, cobertura ≥ 90%, acessibilidade, build Docker) | [GitHub Actions](https://github.com/HelenSBispo/AcessaSUS_P2614/actions) |
| Workflow | [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) |
| Código dos testes | [`tests/`](../../tests) |
| Acessibilidade do próprio sistema (axe-core em 44 telas, reflow a 320 px, teclado) | [`tests/test_acessibilidade_e2e.py`](../../tests/test_acessibilidade_e2e.py) |
| Verificação manual (teclado, NVDA, zoom 200%) | [`docs/acessibilidade/registro-p4.md`](../acessibilidade/registro-p4.md) |
| Ensaio de carga (RNF003): p95 do relatório de 10,29 s para 0,38 s | [`docs/medicoes/README.md`](../medicoes/README.md) |

Na apresentação, mostrar a execução verde mais recente da `main` e dizer os números dela (testes aprovados, pulados e
cobertura), sem arredondar para “testamos tudo”.

## Git, revisão e colaboração

| Evidência | Link |
|---|---|
| Pull requests (todos integrados) | [PRs fechados](https://github.com/HelenSBispo/AcessaSUS_P2614/pulls?q=is%3Apr+is%3Aclosed) |
| Commits por autor | [Contribuidores](https://github.com/HelenSBispo/AcessaSUS_P2614/graphs/contributors) |
| Convenções (branches, commits, PR) | [CONTRIBUTING.md](../../CONTRIBUTING.md) |

| Integrante | PRs | Branch de exemplo |
|---|---|---|
| Cadmo Octávio José do Nascimento Neto | [#15](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/15) | `fix/p4-reflow-320px` |
| Guilherme Ferreira Amâncio | [#1](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/1), [#2](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/2), [#5](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/5), [#10](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/10), [#11](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/11), [#12](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/12), [#17](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/17); merge de #19 e #21 | `feat/recuperacao-senha` |
| Gustavo de Jesus Rodrigues | [#13](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/13), [#14](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/14) | `test/cobertura-servicos-auditoria` |
| Pietro Oliveira Lima | [#16](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/16), [#22](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/22) | `fix/usuario-senha-url` |
| Helen da Silva Bispo | [#4](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/4), [#19](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/19), [#21](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/21), [#23](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/23); merge da maioria dos PRs | `feat/sistema-completo` |

**Exemplo de defeito resolvido com teste de regressão** (§5 do guia): [PR #15](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/15).
A 320 px, painel, checklist, avaliação e consulta tinham rolagem horizontal (documento com 502 px, viola WCAG 1.4.10).
Causa: colunas `1fr` não encolhem abaixo do conteúdo. Correção: `minmax(0, 1fr)` em `static/css/app.css`. Impacto:
reflow correto em celulares e com zoom de 400%; `test_reflow_a_320_px` impede que volte.

**Sendo transparentes:** quase todos os PRs foram integrados por outra pessoa (Helen ou Guilherme), mas sem aprovação
formal registrada no GitHub; os PRs #13, #14 e #15 foram integrados pelos próprios autores. Isso está no §11.2 do P4.

## Rastreabilidade: issue → branch/PR → código → teste

| Requisito | Issue | PR(s) | Código | Testes |
|---|---|---|---|---|
| RF001 / RN04 — projetos e URL sem dados pessoais nem credenciais | — | [#4](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/4), [#22](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/22) | `apps/projetos/validacao.py` | `test_projetos.py`, `test_p4_projetos.py`, `test_p4_validacao_usuario_senha.py` |
| RF002 / RN06 — auditoria guiada, conclusão sem pendências | — | [#4](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/4), [#14](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/14), [#21](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/21) | `apps/auditorias/servicos.py` | `test_auditorias.py`, `test_servicos_auditoria_validacoes.py`, `test_checklist.py` |
| RF003 / RN02 — não conformidade com evidência | — | [#4](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/4), [#14](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/14) | `apps/auditorias/servicos.py` | `test_p4_evidencias.py`, `test_servicos_auditoria_validacoes.py` |
| RF004 / RN03 — severidade | — | [#4](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/4) | `apps/severidade/regra.py` | `test_severidade.py`, `test_p4_recalculo.py` |
| RF005 / RA-01 — relatório PDF reutilizado | [#3](https://github.com/HelenSBispo/AcessaSUS_P2614/issues/3) | [#1](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/1), [#2](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/2), [#4](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/4) | `apps/relatorios/` | `test_relatorios.py`, `test_p4_relatorio_reuso.py` |
| RF006 — login e recuperação de senha por e-mail | [#18](https://github.com/HelenSBispo/AcessaSUS_P2614/issues/18) | [#5](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/5), [#17](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/17), [#19](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/19) | `apps/contas/email.py`, `templates/registration/` | `test_recuperacao_senha.py`, `test_email.py`, `test_configuracao_email.py` |
| RF007 — autocadastro com aprovação | — | [#4](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/4) | `apps/contas/views.py` | `test_cadastro.py`, `test_permissoes.py` |
| RNF002 — o sistema é acessível | — | [#10](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/10), [#11](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/11), [#12](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/12), [#13](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/13), [#15](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/15) | `templates/`, `static/css/app.css` | `test_acessibilidade_e2e.py`, `test_acessibilidade_novas_telas_e2e.py` |
| RNF007 / RA-02 — senha, sessão, bloqueio, 2FA | — | [#16](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/16), [#4](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/4), [#21](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/21) | `apps/contas/`, `config/seguranca.py` | `test_seguranca_login.py`, `test_bloqueio_compartilhado.py`, `test_dois_fatores.py` |
| Verificação automática (ADR-12) | — | [#21](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/21), [#23](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/23) | `apps/auditorias/verificacao.py` | `test_verificacao.py`, `test_verificacao_e2e.py`, `test_demo.py` |
| Acompanhamento, órgãos, LGPD (ADR-09, ADR-11) | — | [#21](https://github.com/HelenSBispo/AcessaSUS_P2614/pull/21) | `apps/auditorias/acompanhamento.py`, `apps/contas/lgpd.py` | `test_acompanhamento.py`, `test_orgaos.py`, `test_lgpd.py` |

A maior parte do trabalho foi rastreada pelo requisito no título do PR (ex.: “fix: corrige rolagem horizontal a 320 px
(RNF002)”), não por issues: só #3 e #18 foram abertas como issue. É um limite a admitir se perguntarem.

## Documentação

| Evidência | Link |
|---|---|
| README (descrição, stack, instalação, execução, configuração, requisitos) | [README.md](../../README.md) |
| Decisões de arquitetura (12 ADRs, com alternativas e consequências) | [docs/adr](../adr/README.md) |
| Roteiro da demonstração | [docs/demo/roteiro-demo.md](../demo/roteiro-demo.md) |
| Perguntas prováveis por integrante | [guia-de-defesa.md](guia-de-defesa.md) |
| Documentos P1–P4 | entregues no SIGAA |

## Pergunta final de defesa

> “Quais evidências demonstram que a versão apresentada atende aos requisitos, possui qualidade técnica suficiente e pode
> ser entregue aos usuários?”

Resposta em cadeia (requisito → implementação → teste → revisão → versão → operação), usando um requisito como exemplo:

1. **Requisito:** RF003/RN02, toda não conformidade precisa de evidência.
2. **Implementação:** `apps/auditorias/servicos.py` grava resultado, falha e evidências numa única transação.
3. **Teste/aceite:** `test_servicos_auditoria_validacoes.py` e `test_p4_evidencias.py` (sem evidência, nada é gravado);
   na demo, o passo 5 mostra o bloqueio ao vivo.
4. **Revisão:** PR #14 integrado na `main` só com a CI verde (lint, testes com PostgreSQL, cobertura ≥ 90%).
5. **Versão:** v2.0.0 (tag e Release), notas no CHANGELOG; a tela mostra a versão em execução.
6. **Operação:** Docker Compose com PostgreSQL, worker, backup diário, HTTPS (Caddy) e `/saude/` para monitorar.

**O que impede chamar de “pronto para todos os usuários” (dizer sem esconder):** não houve teste de usabilidade com
auditores reais (RNF001), os pesos da severidade foram definidos pela equipe, o ensaio de carga não foi repetido na v2.0
e o segredo da 2FA ainda não é cifrado (DT-12). Tratamento proposto: piloto com um órgão antes da implantação ampla,
cifrar o segredo TOTP e repetir o ensaio de carga.
