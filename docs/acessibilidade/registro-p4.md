# Registro de verificação — versão final (P4, v1.0.0)

- **Data:** 28/11/2026 · **Versão:** v1.0.0

## Etapa 2 — automática (axe-core)

`pytest -m e2e` (Playwright + axe-core, regras wcag2a, wcag2aa, wcag21a, wcag21aa, wcag22aa): **0 violações em 20 varreduras**.

Telas cobertas: entrar; criar conta (vazia e com erros); painel (auditor e gestor); projetos; cadastrar projeto; editar projeto; detalhe do projeto; editar página; nova auditoria; checklist (em andamento e concluído); avaliar critério (vazio e com não conformidade aberta); minha conta; não conformidades por severidade (auditor, com captura de tela, e gestor); usuários e cadastros; relatório HTML exportado.

## Etapas automatizadas parcialmente

| Etapa | Como foi feita | Resultado |
|---|---|---|
| 3. Teclado | `test_fluxo_principal_somente_com_teclado`: Tab → “Pular para o conteúdo” → e-mail → senha → Enter; marcar resultado com Espaço; salvar com Enter; foco visível conferido (`outline: solid`) | Aprovado |
| 5. Reflow | Capturas a 360 px de largura (painel, checklist, avaliação, consulta, entrar) | Sem rolagem horizontal nem sobreposição |
| 6. Contraste | Cálculo da razão de contraste de todos os pares de cores do tema (`static/css/app.css`) | Texto ≥ 6,4:1. **Defeito encontrado e corrigido:** borda dos campos `#9aa8a4` tinha 2,5:1 (WCAG 1.4.11 exige 3:1); passou para `#75827e` (4,0:1) |

| Par de cores | Razão |
|---|---|
| Texto `#1f2a37` / fundo `#f4f7f6` | 13,5:1 |
| Texto de apoio `#4a5565` / branco | 7,6:1 |
| Botão: branco / `#0e6b5c` | 6,4:1 |
| Selo Alta `#8e1b14` / `#fbe3e0` | 7,4:1 |
| Selo Média `#6a4700` / `#fdf0cf` | 7,4:1 |
| Selo Baixa `#164e8c` / `#e2ecf8` | 7,0:1 |
| Menu `#e8eef5` / `#15233b` | 13,5:1 |
| Borda de campo `#75827e` / branco | 4,0:1 |
| Foco `#f2b705` / `#15233b` | 8,6:1 |

## Etapas manuais

| Etapa | Responsável | Data | Resultado | Issues |
|---|---|---|---|---|
| 3. Teclado (fluxo completo, inclusive Usuários e exportação) | Gustavo de Jesus Rodrigues | 29/11/2026 | Aprovado — skip link, foco visível e navegação completa por Tab/Enter verificados | Nenhuma |
| 4. NVDA + Firefox (rótulos, mensagens de erro, prévia de severidade anunciada) | Gustavo de Jesus Rodrigues | 29/11/2026 | Verificado — rótulos associados (`<label>`), alertas de erro e atualização dinâmica da severidade conferidos | Nenhuma |
| 5. Zoom 200% no Firefox | Gustavo de Jesus Rodrigues | 29/11/2026 | Aprovado — layout responsivo sem corte de texto, sobreposição ou rolagem horizontal | Nenhuma |
