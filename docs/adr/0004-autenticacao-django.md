# ADR-04 — Autenticação e autorização com django.contrib.auth

- **Status:** Aceita — implementada; **revisada no P4** (contador de bloqueio persistido no banco)
- **Data:** 2026-11-21 (revisão: 2026-11-28)
- **Drivers/ASR:** RF006, RN05, RNF007, ASR-04, QS-04, QS-09

## Contexto

Casos de uso exigem usuário autenticado e permissões diferentes por perfil. A avaliação ATAM do P3 (RA-02, QS-09) mostrou que o contador de tentativas em cache local (LocMem) não era compartilhado entre os 3 workers do Gunicorn: no ensaio de 28/11/2026 com a versão do P3, 6 de 6 tentativas erradas passaram sem bloqueio.

## Decisão

Sessões do Django, grupos Auditor e Gestor de TI, matriz `MATRIZ_PERMISSOES` em `apps/contas/perfis.py`, mixin `PermissaoMixin`, filtro “próprias auditorias” e sessão de 30 min.

**Revisão P4:** o contador passou para o modelo `TentativaLogin` (`apps/contas/models.py`), no mesmo banco PostgreSQL da aplicação, com incremento atômico (`select_for_update`). Bloqueio de 15 min a partir da 5ª falha; login correto zera o contador.

## Alternativas consideradas

JWT; login gov.br; implementação própria de senhas. Para o contador: Redis (mais rápido, mas um serviço a mais na demonstração) e `DatabaseCache` do Django (exige `createcachetable` fora das migrações).

## Consequências

(+) Mecanismo maduro; bloqueio vale para qualquer worker (ensaio P4: 6ª tentativa bloqueada com 3 workers). (+) Sem novo serviço de infraestrutura. (−) Uma escrita no banco por falha de login — aceitável no volume esperado. (−) Bloqueio por identificador permite que um atacante bloqueie temporariamente a conta de outra pessoa (negação de serviço dirigida), risco aceito no MVP.
