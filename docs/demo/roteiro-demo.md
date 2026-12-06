# Roteiro da demonstração — AcessaSUS v2.0

Duração alvo: **15 minutos** (versão curta de 10 minutos no fim). Organizado por pessoa, para trocar de login o mínimo possível. Todos os dados são fictícios (RN04).

## Preparação (no dia anterior)

1. No `.env`: `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD` e, para ver os e-mails sem SMTP real, `DJANGO_EMAIL_HOST=mailpit` e `DJANGO_EMAIL_PORT=1025`.
2. Verificação em duas etapas do Gestor:
   - **Vai mostrar a 2FA?** Deixe `ACESSASUS_2FA_GESTOR` vazio (obrigatória) e tenha um celular com aplicativo autenticador. Entre uma vez como **gestor** e como **admin** antes da apresentação (a 2FA vale para os dois), configure e guarde os códigos de recuperação.
   - **Não vai mostrar?** Use `ACESSASUS_2FA_GESTOR=opcional`.
3. Subir e popular:
   ```bash
   docker compose --profile email up --build -d
   docker compose exec web python manage.py seed_demo --reauditoria
   ```
   O `--reauditoria` deixa pronta uma reauditoria concluída (2 falhas corrigidas, 2 persistentes) para a comparação e a evolução.
4. No `.env`, ligue `ACESSASUS_MODO_DEMO=1`. O `seed_demo` cria o projeto **“Portal de demonstração (página com barreiras)”**, um portal fictício servido pelo próprio sistema. A verificação do passo 9 roda **sem internet**, e os alertas aparecem em português.
5. Abra quatro abas: aplicação (http://localhost:8000), uma janela anônima para outro usuário, Mailpit (http://localhost:8025) e o GitHub Actions do repositório.

Contas (senha `Demo@AcessaSUS2026`): `admin@exemplo.org` (administrador), `gestor@exemplo.org` (Gestor de TI), `auditora@exemplo.org` (Auditora). `beatriz.rocha@exemplo.org` aguarda aprovação.

## Roteiro (15 min)

### Bloco 1 — Contas, órgãos e e-mail (3 min)

| # | O que fazer | Requisito/ADR | O que aparece |
|---|---|---|---|
| 1 | **Administrador** → menu *Órgãos*. | ADR-09 | Dois órgãos fictícios; cada um só vê os próprios dados. |
| 2 | Janela anônima → *Criar conta* como “Davi”, órgão **SMS-EX**, perfil Auditor. Tentar entrar. | RF007, RN05 | “Seu cadastro ainda aguarda aprovação” (só depois da senha correta). Mailpit: aviso ao Gestor da SMS-EX. |
| 3 | **Gestor** → *Usuários* → aprovar Davi como Auditor. | RF007, ADR-08 | “Aprovado como Auditor”; contador do menu diminui. Mailpit: “Seu acesso foi liberado” para Davi. |
| 4 | Janela anônima → *Esqueci minha senha* com o e-mail do Davi → abrir o link no Mailpit → nova senha → entrar. | RF006 | E-mail em HTML com botão; link de uso único; “Senha alterada”. |

### Bloco 2 — Auditoria com o checklist completo (5 min)

| # | O que fazer | Requisito/ADR | O que aparece |
|---|---|---|---|
| 5 | **Auditora** → menu *Checklist* → v2.0. | RF002, RNF005 | 55 critérios da WCAG 2.2 A/AA por princípio, com eMAG e “como verificar”; v1.0 ainda publicada. |
| 6 | *Projetos* → novo projeto “Demo ao vivo” → adicionar uma página com `?cpf=123.456.789-01` na URL. | RN04, RA-04 | “URL recusada: …” — a página não é cadastrada. |
| 7 | *Nova auditoria* no projeto “Portal de demonstração (página com barreiras)”. Opcional: abrir `/demo/pagina-com-barreiras/` para mostrar a página. | RF001, RF002 | Auditoria criada com o checklist vigente (v2.0). |
| 8 | Checklist → *Equipe da auditoria* → adicionar Davi como coautor. | ADR-09 | Davi passa a ver e avaliar; só a auditora conclui. |
| 9 | *Verificar esta página*. | ADR-12 | Resumo do axe-core e selos “Verificação automática” nos critérios afetados, com alertas em português (imagem sem texto alternativo, contraste, botão e link sem nome, idioma da página). Lembrar: sem alerta ≠ conforme. |
| 10 | Abrir um critério com selo (ex.: 1.1.1) → *Preencher com os alertas* → escolher Não Conforme e apagar a evidência → Salvar. | RF003, RN02 | Lista de elementos afetados; sem evidência o registro é bloqueado e nada é gravado. |
| 11 | Restaurar a observação, escolher impacto **Alto** e alcance **Pontual**. | RF004, RN03 | Prévia “Média” (piso por impacto) e célula destacada na matriz. |
| 12 | *Concluir auditoria* com pendências. | RF002, RN06 | Lista de pendências (HTTP 409). |

### Bloco 3 — Depois da auditoria (4 min)

| # | O que fazer | Requisito/ADR | O que aparece |
|---|---|---|---|
| 13 | Painel → auditoria concluída “Agendamento de Exames” → *Baixar PDF* duas vezes → *Planilha (Excel)*. | RF005, RA-01 | Captura de tela no relatório; 2º PDF instantâneo; planilha com abas “Não conformidades” e “Resumo”. |
| 14 | *Plano de correção* → atualizar 2.1.1: Em correção, responsável “Fornecedor do portal”, prazo **ontem**. | Acompanhamento | Indicador “com prazo vencido”; aviso no painel. |
| 15 | Abrir a reauditoria (#3) → *Comparar com a anterior*. | Acompanhamento | 2 corrigidas, 2 persistentes, 0 novas. No plano da auditoria anterior, 1.1.1 e 2.4.4 aparecem como Corrigidas “na reauditoria”. |
| 16 | *Projetos* → Agendamento de Exames → *Evolução*. | Acompanhamento | Conformidade subindo, não conformidades por severidade e por princípio e a taxa de correção do projeto. |

### Bloco 4 — Gestão, segurança e LGPD (2 min)

| # | O que fazer | Requisito/ADR | O que aparece |
|---|---|---|---|
| 17 | **Gestor** entra: se a 2FA estiver obrigatória, digita o código do celular. | ADR-11, RNF007 | Segunda etapa do login; códigos de recuperação como alternativa. |
| 18 | Menu *Atividades* → filtrar pela auditora. | Governança | Trilha com login, projeto, avaliações, verificação, exportações; botão CSV. |
| 19 | *Minha conta* → *Baixar meus dados*; mostrar *Excluir minha conta* sem confirmar. | LGPD | JSON com conta, aceites, auditorias e atividades; explicação da anonimização. |
| 20 | Gestor abre `/projetos/novo/`; depois, em janela anônima, errar a senha 5 vezes. | RN05, RA-02 | Página 403; “Acesso bloqueado temporariamente”. |
| 21 | GitHub Actions + `docs/adr` + `docs/acessibilidade`. | ADR-07 | Lint, 378 testes com PostgreSQL e cobertura ≥ 90%, 19 testes de navegador (axe-core em 44 telas, 0 violações), build Docker. |

## Versão curta (10 min)

Passos 2, 3, 5, 7, 9, 10, 11, 13, 15, 16, 18 e 21.

## Plano B

- **Sem internet:** a verificação do passo 9 já não depende de rede (página de demonstração interna). Só confira que `ACESSASUS_MODO_DEMO=1` está no `.env`.
- **Docker falhou:** `scripts\dev.ps1` (Windows) ou `python manage.py runserver` com SQLite e `seed_demo --reauditoria`. Sem SMTP, os e-mails aparecem no terminal do `runserver`.
- **Celular indisponível para a 2FA:** use um dos códigos de recuperação guardados na preparação.
- **Qualquer outro problema:** capturas de tela do P4 e a gravação do ensaio.
