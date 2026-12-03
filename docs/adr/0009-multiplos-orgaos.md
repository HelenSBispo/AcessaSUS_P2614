# ADR-09 — Vários órgãos na mesma instalação, com isolamento de dados

- **Status:** Aceita — implementada na v2.0
- **Data:** 2026-12-02
- **Drivers/ASR:** RN05, RF006, RF007, LGPD (necessidade e segurança)

## Contexto

Até a v1.1 o Gestor de TI via todas as auditorias da plataforma, e a "instituição" era texto livre. Com mais de uma secretaria usando a mesma instalação, uma enxergaria os achados, usuários e cadastros da outra.

## Decisão

- Modelo `Orgao` e `PerfilUsuario` (usuário → órgão). `Projeto.orgao` é obrigatório; auditorias, não conformidades e relatórios herdam o órgão do projeto.
- Toda consulta passa por `filtrar_por_orgao` / `mesmo_orgao` (`apps/contas/perfis.py`). Gestor de TI vê e administra só o próprio órgão; Auditor vê as auditorias de que participa (responsável ou coautor).
- O **superusuário** é o administrador da plataforma: vê todos os órgãos e os cadastra na tela Órgãos.
- No autocadastro a pessoa escolhe o órgão; só os Gestores daquele órgão são avisados e podem aprovar.
- O **checklist é compartilhado** por todos os órgãos (é a norma, não dado do órgão) e só muda por versões (gestão de versões descrita no README).
- Migração de dados: instalações existentes ganham o órgão "Órgão principal" com todos os usuários, cadastros e projetos.
- **Coautores**: o responsável pode incluir auditores do mesmo órgão, que registram avaliações; só o responsável conclui.

## Alternativas consideradas

Um banco por órgão (isolamento forte, mas operação e atualização multiplicadas); esquemas PostgreSQL por órgão (`django-tenants`: complexidade alta para o porte do projeto); grupos do Django por órgão (mistura perfil com lotação e complica a matriz RN05).

## Consequências

(+) Uma instalação atende várias secretarias sem vazamento entre elas, com testes de isolamento cobrindo telas e serviços. (+) Usuário pertence a um único órgão, o que simplifica a matriz. (−) Quem atua em dois órgãos precisa de duas contas. (−) O isolamento depende de toda consulta nova usar os filtros — por isso os testes `tests/test_orgaos.py`.
