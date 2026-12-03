# ADR-12 — Verificação automática com axe-core como sugestão ao auditor

- **Status:** Aceita — implementada na v2.0
- **Data:** 2026-12-02
- **Drivers/ASR:** OBJ01 (tempo de auditoria), RF002, RF003

## Contexto

Com o checklist completo da WCAG 2.2 (55 critérios por página), a auditoria manual fica longa. Ferramentas automáticas detectam parte das barreiras (texto alternativo, contraste, rótulos) em segundos, mas não substituem a avaliação humana.

## Decisão

- Botão "Verificar esta página" no checklist cria uma `VerificacaoAutomatica` e a envia à fila (ADR-10).
- O worker abre a URL no Chromium sem interface (Playwright) e roda o axe-core com as regras WCAG 2.0/2.1/2.2 A e AA.
- Cada violação é ligada aos critérios pelos códigos WCAG das tags do axe (`wcag1410` → 1.4.10) e das referências do critério, inclusive na v1.0 (C04 → 1.1.1).
- O resultado é **apenas sugestão**: o critério ganha um selo, a tela de avaliação lista as ocorrências e pode pré-preencher descrição e evidência, mas nada é registrado sem o auditor. A tela lembra que ausência de alerta não significa conformidade.
- **Proteção contra SSRF**: só http/https; o host é resolvido e recusado se qualquer endereço for interno (privado, loopback, link-local/metadados de nuvem, multicast, reservado); a mesma checagem vale para cada recurso que a página tenta carregar. Liberado só em desenvolvimento (`ACESSASUS_VERIFICACAO_REDE_LOCAL`).
- Dependência opcional (`requirements-verificacao.txt`); a imagem Docker inclui o Chromium (ou `--build-arg VERIFICACAO=0`).

## Alternativas consideradas

Pa11y/Lighthouse via Node (outro runtime na imagem); serviço externo de varredura (envia URLs de órgãos públicos a terceiros); registrar automaticamente o resultado (ferramentas automáticas geram falsos positivos/negativos e o RN02 exige evidência verificada pelo auditor).

## Consequências

(+) Auditor começa pelos problemas mais prováveis, com seletores dos elementos afetados. (+) Sem envio de dados para fora. (−) Imagem Docker ~400 MB maior. (−) Páginas atrás de login do portal auditado não são verificadas (só o que é público).
