# ADR-08 — Autocadastro com aprovação pelo Gestor de TI

- **Status:** Aceita — implementada no P4
- **Data:** 2026-11-28
- **Drivers/ASR:** RF007 (novo), RF006, RN05, RNF004, RNF007, ASR-04

## Contexto

Até o P3 as contas eram criadas apenas pelo administrador no `/admin/` (P1 v1.1, RF006: “não há autocadastro no MVP”). Na preparação da demonstração a equipe decidiu que o produto precisa de cadastro de usuários pela própria interface, sem abrir mão do controle de acesso por perfil (RN05).

## Decisão

- Tela pública **Criar conta** (`contas:cadastro`): nome, sobrenome, e-mail (login), instituição opcional, perfil desejado, senha com os validadores do Django e aceite do compromisso de não registrar dados de pacientes (RN04).
- A conta nasce **inativa** e sem perfil; um `Cadastro` guarda o perfil pedido e a situação (Aguardando, Aprovado, Recusado).
- O **Gestor de TI** (nova ação `usuario.gerenciar` na matriz) aprova escolhendo o perfil concedido (que pode diferir do pedido), recusa, altera perfis e ativa/desativa contas na tela **Usuários**. Não pode desativar a si mesmo nem retirar o próprio perfil.
- A situação “aguardando/recusado” só é mostrada no login **depois de conferir a senha**, para não revelar quais e-mails existem.
- Todos podem trocar a própria senha em **Minha conta**.

## Alternativas consideradas

Manter só o `/admin/` (simples, mas fora da interface acessível e sem trilha); autocadastro com ativação imediata (viola RN05: qualquer pessoa viraria Gestor de TI); convite por e-mail (exige serviço de e-mail, fora do escopo).

## Consequências

(+) Cadastro acessível na própria interface, com aprovação rastreável (`analisado_por`, `analisado_em`). (+) Dado pessoal mínimo (nome e e-mail institucional). (−) Sem recuperação de senha por e-mail (limitação registrada no P4). (−) O Gestor de TI acumula a função de administrar acessos — aceitável para equipes pequenas.
