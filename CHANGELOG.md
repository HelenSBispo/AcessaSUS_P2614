# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/); versões seguem [SemVer](https://semver.org/lang/pt-BR/).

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
