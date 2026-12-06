# Guia de defesa — AcessaSUS (equipe P2614)

Perguntas prováveis da banca, com uma resposta curta e onde mostrar no código. A primeira parte vale para **todos**;
depois, cada integrante tem as perguntas sobre o que fez. Respostas para dizer com as próprias palavras, não para ler.

## 1. Perguntas para todos

**O que é o AcessaSUS, em uma frase?**
Uma plataforma para equipes de órgãos de saúde auditarem a acessibilidade de portais e serviços do SUS pelos critérios
da WCAG 2.2 (com eMAG 3.1 e ABNT NBR 17225:2025), registrando falhas com evidência, priorizando por severidade e
acompanhando a correção até a reauditoria.

**Qual problema ele resolve?**
Auditorias feitas em planilha: evidências espalhadas, sem critério de prioridade e sem acompanhar se a falha foi corrigida.

**Qual é a arquitetura?**
Monólito modular em Django 5.2 com PostgreSQL 16 (ADR-01, ADR-02). Sete apps (contas, projetos, normas, auditorias,
relatorios, tarefas, atividades) e a regra de severidade num módulo puro, sem Django (ADR-06). Um worker separado
processa a fila (e-mails e verificação automática, ADR-10). Tudo sobe com Docker Compose.

**Por que monólito e não microsserviços?**
Equipe pequena, um único domínio e implantação simples. A separação está nos módulos (apps), não em serviços: dá para
evoluir sem o custo de rede, deploy e consistência distribuída. Decisão registrada no ADR-01.

**Como vocês garantem a qualidade?**
CI no GitHub Actions a cada PR: lint (ruff), mais de 400 testes com PostgreSQL e cobertura mínima de 90% (está em 95%),
testes de navegador com axe-core em 44 telas (0 violações WCAG A/AA) e build da imagem Docker.
Arquivo: `.github/workflows/ci.yml`.

**O próprio sistema é acessível?**
Sim, é requisito (RNF002/RST02): 0 violações no axe-core, reflow a 320 px, navegação só por teclado e verificação
manual com NVDA e zoom 200% (registro em `docs/acessibilidade/registro-p4.md`).

**Como a severidade é calculada?** (RN03)
Pontuação = peso do impacto (1 a 4) × peso do alcance (1 a 3). Faixas: 1–3 Baixa, 4–6 Média, 8–12 Alta. Há um piso:
impacto Alto é no mínimo Média, e Crítico é sempre Alta. Exemplo da demo: Alto (3) × Pontual (1) = 3, que seria Baixa,
mas o piso leva para Média. Arquivo: `apps/severidade/regra.py`.

**Quais são as limitações?** (seja honesto, a banca valoriza)
Não houve validação com auditores reais: usabilidade (RNF001) e os pesos da severidade (Q01) foram definidos pela
equipe. A verificação automática só abre páginas públicas. O ensaio de carga é da v1.0.

**Usaram IA?**
Sim, registrado no §13 do P4: desenvolvimento assistido por IA (Claude Code) a partir dos requisitos e das decisões da
equipe, com revisão, testes, CI e validação feitos pela equipe. Cada um deve conseguir explicar a parte que apresenta.

## 2. Cadmo Octávio José do Nascimento Neto — reflow a 320 px (PR #15)

**O que você corrigiu?**
A 320 px de largura, o painel, o checklist, a avaliação e a consulta tinham rolagem horizontal (o documento ficava com
502 px). Isso viola o critério WCAG 1.4.10 (Reflow) e o RNF002.

**Como corrigiu?**
Em `static/css/app.css`, as grades responsivas passaram de `1fr` para `minmax(0, 1fr)`, que deixa a coluna encolher
abaixo da largura do conteúdo, e o campo de upload ganhou `max-width: 100%`.

**Como provou que funciona?**
Quatro testes Playwright em `tests/test_acessibilidade_e2e.py` (`test_reflow_a_320_px`) abrem as telas a 320 px e
conferem que a largura da página não passa da janela. Eles rodam na CI a cada PR.

**Por que 320 px?**
É a largura que a WCAG 1.4.10 usa como referência: equivale a 1280 px com zoom de 400%.

## 3. Guilherme Ferreira Amâncio — Product Owner e acessibilidade da interface

**Qual era seu papel?**
Product Owner (registrado no P3): prioridades do backlog e representação do usuário; nos PRs, acessibilidade dos
formulários e da navegação e o fluxo inicial de recuperação de senha. Também fez o merge dos PRs #19 e #21.

**O que fez na acessibilidade?**
Aviso de Caps Lock nos campos de senha (PR #5), feedback acessível e botão de mostrar senha com rótulo coerente (PR #10),
`aria-current` na navegação (PR #11) e mensagem de status ao vivo no checklist (PR #12).

**Por que o aviso de Caps Lock usa `role="status"`?**
Para o leitor de tela anunciar a mudança sem tirar o foco do campo (WCAG 4.1.3, mensagens de status).

**E a recuperação de senha?**
O PR #17 criou o fluxo com as views do Django (pedido, e-mail, nova senha, conclusão). Depois o PR #19 corrigiu o envio
real por SMTP (TLS na porta 587, SSL na 465) e acrescentou o comando `python manage.py testar_email`.

**Por que a tela de "esqueci minha senha" sempre diz que enviou?**
Para não revelar se um e-mail tem conta (enumeração de usuários). Há limite de 5 pedidos a cada 15 minutos.

## 4. Gustavo de Jesus Rodrigues — qualidade e verificação manual (PRs #13 e #14)

**O que os seus testes cobrem?**
`tests/test_servicos_auditoria_validacoes.py` testa as validações de `apps/auditorias/servicos.py`: não iniciar auditoria
sem páginas, com página de outro projeto ou com checklist vazio; não registrar critério fora da base ou página fora da
auditoria; exigir descrição e parâmetros na não conformidade. Levou o módulo a 100% de cobertura.

**O que é a integridade transacional?**
Registrar uma não conformidade grava resultado, falha e evidências numa única transação. Se faltar evidência (RN02),
nada é gravado, nem o arquivo da captura (ele é apagado no rollback).

**Por que não dá para concluir com pendência?**
Toda combinação critério × página precisa de resultado. A conclusão devolve HTTP 409 com a lista do que falta (UC-02).

**Como foi a verificação manual?**
Registrada em `docs/acessibilidade/registro-p4.md`: navegação só por teclado (Tab, Enter, Espaço, link de salto, foco
visível), NVDA + Firefox (rótulos, erros, prévia de severidade anunciada) e zoom de 200% sem perda de conteúdo.

**Por que fazer manual se tem axe?**
Ferramenta automática encontra só parte das barreiras. Exemplo do projeto: a borda dos campos tinha contraste 2,5:1
(o mínimo é 3:1) e o axe não detectou.

## 5. Pietro Oliveira Lima — segurança (PRs #16 e #22)

**O que os seus testes de segurança verificam?** (RNF007, `tests/test_seguranca_login.py`)
Que a senha é guardada como hash, nunca em texto; que o cookie de sessão expira em 30 minutos e é HttpOnly (o
JavaScript da página não lê); que cada requisição renova a sessão; e que a sessão expirada exige novo login.

**E o PR #22?**
Faz o sistema recusar URLs com usuário e senha embutidos, como `https://usuario:senha@portal.gov.br` (RN04), porque
uma credencial não pode ficar gravada no cadastro do projeto. São 2 linhas em `apps/projetos/validacao.py` e testes em
`tests/test_p4_validacao_usuario_senha.py`, inclusive garantindo que a senha não aparece na tela de erro.

**Como funciona o bloqueio de login?**
5 tentativas erradas bloqueiam a conta por 15 minutos. O contador fica no banco (`TentativaLogin`), então vale para todos
os processos do servidor; no P3 ficava em memória e podia ser contornado (RA-02).

**E a verificação em duas etapas?**
Código de 6 dígitos de aplicativo autenticador (TOTP, RFC 6238), obrigatório em produção para Gestor de TI e
administrador, com códigos de recuperação de uso único (ADR-11, `apps/contas/dois_fatores.py`).

## 6. Helen da Silva Bispo — Scrum Master, arquitetura e integração

**Quais decisões de arquitetura mudaram depois do P3?**
Relatório gerado uma vez e reutilizado (ADR-05: p95 de 10,29 s para 0,38 s), bloqueio de login no banco (ADR-04),
autocadastro com aprovação (ADR-08), vários órgãos (ADR-09), fila de tarefas no PostgreSQL (ADR-10), duas etapas,
CSP e LGPD (ADR-11) e verificação automática (ADR-12).

**Por que a fila no PostgreSQL e não Celery com Redis?**
O volume é pequeno, e o banco já existe. `SELECT ... FOR UPDATE SKIP LOCKED` permite vários workers sem pegar a mesma
tarefa, com novas tentativas e espera crescente. Um serviço a menos para operar (ADR-10).

**Como um órgão não vê os dados de outro?**
Toda consulta passa por `filtrar_por_orgao` / `mesmo_orgao` (`apps/contas/perfis.py`), e `tests/test_orgaos.py` testa o
isolamento em telas e serviços (ADR-09).

**Como a verificação automática evita ser usada para atacar a rede interna (SSRF)?**
Só aceita http/https, resolve o endereço e recusa redes privadas, loopback e endereços de metadados de nuvem, inclusive
em cada recurso que a página tenta carregar (`apps/auditorias/verificacao.py`). Na demo, a página de demonstração é
servida pelo próprio sistema e analisada sem rede.

**Por que a verificação automática não registra o resultado sozinha?**
Ferramentas automáticas têm falsos positivos e não encontram tudo; a RN02 exige evidência conferida pelo auditor. Ela
só sugere, e o auditor decide.

**O que ficou como débito?**
Três dependências mútuas entre módulos (DT-11), o segredo do TOTP sem criptografia (DT-12) e o ensaio de carga não
repetido na v2.0 (L-04), todos registrados no §9 do P4.

## 7. Dicas para o dia

- Cada um apresenta a parte do roteiro ligada ao que fez (`docs/demo/roteiro-demo.md`, §7.3 do P4).
- Se não souber uma resposta, diga onde está registrada (ADR, P4, teste). A banca valoriza saber onde procurar.
- Tenha o repositório aberto em `docs/adr/` e na execução verde da CI.
