# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/); versões seguem [SemVer](https://semver.org/lang/pt-BR/).

## Ajustes pós-entrega para o Demo Day (versão mantida em 2.0.0) — 2026-12-06

### Adicionado
- **Modo de demonstração** (`ACESSASUS_MODO_DEMO`): portal fictício com barreiras propositais em `/demo/pagina-com-barreiras/`, analisado pela verificação automática sem acesso à rede; o `seed_demo` cria o projeto correspondente.
- Alertas da verificação automática **em português**, com a tradução oficial do axe-core 4.14.1 (MPL-2.0) e os níveis de impacto traduzidos.
- README com selo da CI e capturas de tela; guia de defesa por integrante (`docs/defesa/guia-de-defesa.md`).
- **Versão e ambiente na tela** (menu lateral e tela de entrada) e no `/saude/`, lidos do `pyproject.toml` e de `ACESSASUS_AMBIENTE`.
- Material do Demo Day no formato do guia da disciplina: roteiro de 15 min com falas por integrante, evidências e rastreabilidade (`docs/defesa/evidencias.md`) e slides no modelo da professora (`docs/apresentacao/`).
- `scripts/gravar_contingencia.py`: grava o vídeo de contingência identificado como tal.

### Corrigido
- Tela de entrada: o rodapé (termo de uso e versão) aparecia ao lado do formulário em telas largas; agora fica abaixo.
- **RN04**: URL com usuário e senha embutidos (`https://usuario:senha@...`) passa a ser recusada (PR #22, Pietro Oliveira Lima).

## [2.0.0] — 2026-12-02

### Adicionado
- **Checklist v2.0**: os 55 critérios de sucesso da WCAG 2.2 níveis A e AA, com orientação de verificação e correspondência eMAG 3.1 (vigente; a v1.0 continua para auditorias antigas).
- **Gestão de versões do checklist**: rascunho editável, publicação imutável, versão vigente; telas para o Gestor de TI.
- **Vários órgãos** (ADR-09): cada órgão vê só os próprios projetos, auditorias, usuários e cadastros; tela Órgãos para o administrador da plataforma; autocadastro com escolha do órgão.
- **Coautores** de auditoria (auditores do mesmo órgão).
- **Plano de correção** por não conformidade (situação, responsável, prazo, atraso no painel).
- **Reauditoria** que confirma ou reabre correções do plano anterior; **comparação** corrigidas × persistentes × novas (inclusive entre versões do checklist); **evolução** do projeto.
- **Verificação automática** com axe-core no Chromium, com alertas por critério e pré-preenchimento (ADR-12), protegida contra SSRF.
- **Planilhas** CSV (Excel pt-BR, sem injeção de fórmulas) e XLSX.
- **Trilha de atividades** por órgão, com filtros, CSV e retenção.
- **Verificação em duas etapas** (TOTP, RFC 6238) com QR code e códigos de recuperação; obrigatória para Gestor de TI e administrador em produção (ADR-11).
- **LGPD**: termo de uso com aceite versionado, Minha conta (nome, troca de e-mail confirmada, baixar dados em JSON, excluir conta por anonimização).
- **Fila de tarefas** no PostgreSQL com worker, novas tentativas e e-mail em segundo plano (ADR-10).
- **Operação**: serviço de backup diário com retenção, HTTPS com Let's Encrypt automático, Sentry e log JSON opcionais, `/saude/` com estado da fila.
- 183 testes de unidade/integração e 9 de navegador novos (375 e 19 no total).

### Alterado
- Content-Security-Policy com nonce, Permissions-Policy e Cross-Origin-Opener-Policy em todas as páginas.
- `/admin/login/` passa pela tela de entrada do sistema (bloqueio por tentativas, duas etapas, termo).
- CI valida o `docker-compose`, instala o Chromium e exige 90% de cobertura.

### Corrigido
- Texto oculto do contador de cadastros alargava a página do Gestor de TI no celular (reflow, WCAG 1.4.10).
- Ordem dos critérios com dois dígitos (1.4.10 aparecia antes de 1.4.2).

## [1.1.0] — 2026-12-02

### Corrigido
- **Recuperação de senha quebrada**: após enviar o e-mail a tela "enviado" não tinha template e o fluxo terminava em erro 500.
- As telas de recuperação personalizadas eram ignoradas (o Django usava as do painel admin, "Site de administração do Django"); os templates foram movidos para `templates/registration/`, que tem prioridade.
- Definir `DJANGO_EMAIL_HOST` não ativava o SMTP (o backend continuava sendo o console); agora ativa automaticamente.
- SMTP sem suporte a SSL implícito (porta 465), sem tempo limite e sem as variáveis de e-mail no `.env.example`.
- Botão "Mostrar senha" duplicado na tela de nova senha.
- O `.env` não era carregado (o `export $(grep ...)` não funciona no Windows); agora é lido pelo `settings.py`.

### Adicionado
- `apps/contas/email.py`: backend SMTP com cadeia de certificados do `certifi` (evita `CERTIFICATE_VERIFY_FAILED`), escolha de STARTTLS/SSL pela porta, e-mails em texto + HTML, falhas registradas com dica de correção.
- Comando `python manage.py testar_email destinatario` para validar a configuração.
- Limite de pedidos de recuperação (5 a cada 15 min por IP e por e-mail), link apontando para `ACESSASUS_URL_PUBLICA` quando definida, redefinição desbloqueia o login.
- Gestor de TI envia link de redefinição pela tela Alterar acesso.
- Avisos por e-mail: novo cadastro (aos Gestores de TI) e decisão do cadastro (ao solicitante).
- Página 500 própria, serviço Mailpit opcional no `docker-compose.yml` (`--profile email`) e `scripts/dev.ps1` para Windows.
- 57 testes novos (192 no total) — inclui envio real por um servidor SMTP local e a leitura das variáveis de e-mail — e 3 varreduras axe-core novas.
- Testes de PDF são pulados (com aviso) quando o WeasyPrint não tem as bibliotecas do sistema.

## [1.0.0] — 2026-11-28 (P4 — produto final)

### Adicionado
- **RF007 / ADR-08 — Criar conta**: autocadastro com conta inativa, aprovação/recusa pelo Gestor de TI com escolha do perfil, tela Usuários (busca, paginação, alteração de perfil, ativar/desativar) e Minha conta (troca de senha).
- **UC-01 completo**: edição de projeto, edição e remoção de páginas (páginas já auditadas não mudam de URL nem são removidas), remoção de projeto sem auditorias, busca e paginação (DT-08).
- **DT-03**: capturas de tela exibidas na avaliação e na consulta por view autenticada; embutidas no relatório exportado.
- Remoção de evidência individual, mantendo ao menos uma (RN02).
- **DT-04**: comando `recalcular_severidade` (com `--simular`), que também invalida relatórios gerados.
- **DT-07**: `scripts/backup.sh` e `scripts/restaurar.sh`.
- **DT-02**: `docker-compose.https.yml` com Caddy (TLS local), `DJANGO_HTTPS` com redirecionamento, HSTS e cookies Secure.
- Matriz de severidade (12 combinações) e prévia ao vivo na tela de avaliação; campos mostrados conforme o resultado escolhido.
- Comando `medir_objetivos` (indicadores OBJ01 a, OBJ02, OBJ03 a direto do banco).
- Eventos de domínio (`auditoria_concluida`, `severidade_recalculada`) mantêm `relatorios → auditorias` sem ciclo.
- Ensaio de carga versionado (`docs/medicoes/carga_rnf003.py`) com resultados P3 × P4.
- Testes: 125 de unidade/integração e 6 de navegador (antes: 64 + 2).

### Alterado
- **RA-01 / ADR-05**: relatório de auditoria concluída gerado uma vez (após a conclusão ou na primeira exportação) e reutilizado; trava por auditoria evita gerações paralelas. p95 com 50 PDFs simultâneos: 10,3 s → 0,38 s.
- **RA-02 / ADR-04**: contador de tentativas de login no banco (`TentativaLogin`), compartilhado entre workers.
- **RA-04 / RN04**: validação de URL também recusa valores com formato de CPF, CNS ou e-mail em qualquer parte da URL.
- Interface redesenhada: barra lateral, tipografia Atkinson Hyperlegible, cartões de indicadores, barras de progresso, layout responsivo (360 px) e tabelas que viram cartões no celular.
- Ordem dos princípios no checklist segue a WCAG (Perceptível, Operável, Compreensível, Robusto).
- Painel sem consultas N+1 e com filtro por situação.

### Corrigido
- Borda dos campos com contraste 2,5:1 (abaixo de WCAG 1.4.11); agora 4,0:1.
- **DT-06**: arquivo de evidência não fica órfão quando a transação falha; exclusão do arquivo só após o commit.

## [0.3.0] — 2026-11-21 (P3 — incremento)
Incremento com UC-01 a UC-06, CI, Docker e ADR-01 a ADR-07.
