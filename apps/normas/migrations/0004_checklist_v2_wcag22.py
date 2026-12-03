"""Checklist v2.0: todos os critérios de sucesso da WCAG 2.2 níveis A e AA (55 critérios).

- O 4.1.1 (Análise) não entra: foi removido na WCAG 2.2.
- A correspondência com o eMAG 3.1 é aproximada (o eMAG organiza as recomendações por tema);
  a ABNT NBR 17225:2025 adota os critérios da WCAG 2.2, por isso o código WCAG serve de referência às duas.
- A v1.0 (8 critérios) continua publicada para as auditorias que já a usam, mas deixa de ser a vigente.
"""

import datetime

from django.db import migrations

P, O, C, R = "PERCEPTIVEL", "OPERAVEL", "COMPREENSIVEL", "ROBUSTO"

# (código, pergunta de verificação, como verificar, princípio, referências, nível)
CRITERIOS = [
    # 1. Perceptível
    ("1.1.1", "Todo conteúdo não textual tem alternativa em texto equivalente?",
     "Verifique imagens, ícones com função, gráficos e botões de imagem: o texto alternativo deve transmitir a mesma informação ou função; imagens decorativas devem ser ignoradas pelo leitor de tela (alt vazio).",
     P, "WCAG 2.2 1.1.1; eMAG 3.6 e 6.1", "A"),
    ("1.2.1", "Áudio e vídeo gravados (sem som ou sem imagem) têm alternativa?",
     "Para áudio gravado, confira se há transcrição; para vídeo sem som, se há transcrição ou faixa de áudio que descreva o conteúdo.",
     P, "WCAG 2.2 1.2.1; eMAG 5.1 e 5.2", "A"),
    ("1.2.2", "Vídeos gravados com áudio têm legendas?",
     "Reproduza os vídeos: as legendas devem estar sincronizadas e incluir falas e sons relevantes.",
     P, "WCAG 2.2 1.2.2; eMAG 5.1", "A"),
    ("1.2.3", "Vídeos gravados têm audiodescrição ou alternativa em texto?",
     "Verifique se a informação visual importante é descrita em áudio ou em uma alternativa textual completa.",
     P, "WCAG 2.2 1.2.3; eMAG 5.3", "A"),
    ("1.2.4", "Transmissões ao vivo com áudio têm legendas?",
     "Em lives e transmissões, confira se há legenda em tempo real.",
     P, "WCAG 2.2 1.2.4; eMAG 5.1", "AA"),
    ("1.2.5", "Vídeos gravados têm audiodescrição?",
     "Confira se a informação visual que não está no áudio original é narrada (faixa de audiodescrição).",
     P, "WCAG 2.2 1.2.5; eMAG 5.3", "AA"),
    ("1.3.1", "A estrutura e as relações visuais estão no código?",
     "Inspecione cabeçalhos h1–h6, listas, tabelas com cabeçalhos e rótulos de formulário: o que é visual deve estar marcado semanticamente.",
     P, "WCAG 2.2 1.3.1; eMAG 1.3, 3.9, 3.10 e 6.2", "A"),
    ("1.3.2", "A ordem de leitura faz sentido?",
     "Leia a página com leitor de tela ou sem CSS: a sequência do conteúdo deve manter o significado.",
     P, "WCAG 2.2 1.3.2; eMAG 1.4", "A"),
    ("1.3.3", "As instruções não dependem só de forma, posição, tamanho ou som?",
     "Procure instruções como “clique no botão redondo à direita”: devem ter também uma referência textual.",
     P, "WCAG 2.2 1.3.3", "A"),
    ("1.3.4", "O conteúdo funciona nas orientações retrato e paisagem?",
     "Gire o dispositivo (ou emule): o conteúdo não pode ficar preso a uma orientação sem necessidade essencial.",
     P, "WCAG 2.2 1.3.4", "AA"),
    ("1.3.5", "Os campos de dados pessoais indicam sua finalidade?",
     "Inspecione campos como nome, e-mail e telefone: devem ter o atributo autocomplete adequado.",
     P, "WCAG 2.2 1.3.5", "AA"),
    ("1.4.1", "A cor não é o único meio de transmitir informação?",
     "Verifique links, erros, gráficos e estados: além da cor, deve haver texto, ícone ou padrão.",
     P, "WCAG 2.2 1.4.1; eMAG 4.2", "A"),
    ("1.4.2", "Áudio que toca sozinho pode ser pausado ou silenciado?",
     "Se algum som toca automaticamente por mais de 3 segundos, deve haver controle para pausar, parar ou ajustar o volume.",
     P, "WCAG 2.2 1.4.2; eMAG 5.4", "A"),
    ("1.4.3", "O texto tem contraste mínimo com o fundo?",
     "Meça com um verificador de contraste: pelo menos 4,5:1 para texto normal e 3:1 para texto grande.",
     P, "WCAG 2.2 1.4.3; eMAG 4.1", "AA"),
    ("1.4.4", "O texto pode ser ampliado até 200% sem perda?",
     "Aplique zoom de 200% no navegador: nenhum conteúdo ou função pode sumir ou ficar sobreposto.",
     P, "WCAG 2.2 1.4.4; eMAG 4.3", "AA"),
    ("1.4.5", "Evita-se texto em forma de imagem?",
     "Procure imagens que contenham texto (banners, botões): use texto real, salvo logotipos ou quando essencial.",
     P, "WCAG 2.2 1.4.5", "AA"),
    ("1.4.10", "O conteúdo se adapta a 320 px de largura sem rolagem horizontal?",
     "Reduza a janela a 320 px (ou zoom de 400% em 1280 px): o conteúdo deve se reorganizar sem rolagem nas duas direções.",
     P, "WCAG 2.2 1.4.10", "AA"),
    ("1.4.11", "Componentes de interface e gráficos têm contraste de 3:1?",
     "Meça bordas de campos, ícones e indicadores de estado contra o fundo adjacente: mínimo de 3:1.",
     P, "WCAG 2.2 1.4.11", "AA"),
    ("1.4.12", "O conteúdo resiste a ajustes de espaçamento do texto?",
     "Aplique espaçamento de linha 1,5, entre parágrafos 2×, entre letras 0,12 e entre palavras 0,16 do tamanho da fonte: nada pode ser cortado.",
     P, "WCAG 2.2 1.4.12", "AA"),
    ("1.4.13", "Conteúdo que aparece ao passar o mouse ou ao focar pode ser dispensado e mantido?",
     "Em dicas e menus suspensos: deve ser possível fechá-los (Esc), mover o ponteiro sobre eles e eles não podem sumir sozinhos.",
     P, "WCAG 2.2 1.4.13", "AA"),
    # 2. Operável
    ("2.1.1", "Todas as funções estão disponíveis pelo teclado?",
     "Percorra a página com Tab, Shift+Tab, Enter, Espaço e setas: nenhuma ação pode exigir mouse.",
     O, "WCAG 2.2 2.1.1; eMAG 2.1", "A"),
    ("2.1.2", "Não há armadilha de teclado?",
     "Navegue por todos os componentes (inclusive modais e players): sempre deve ser possível sair do elemento com o teclado.",
     O, "WCAG 2.2 2.1.2; eMAG 2.1", "A"),
    ("2.1.4", "Atalhos de uma única tecla podem ser desativados ou alterados?",
     "Se houver atalhos com uma só letra ou número, deve ser possível desligá-los, remapeá-los ou ativá-los só com o foco no componente.",
     O, "WCAG 2.2 2.1.4", "A"),
    ("2.2.1", "Os limites de tempo podem ser ajustados?",
     "Em sessões e formulários com tempo, o usuário deve poder desativar, ajustar ou estender o prazo antes de expirar.",
     O, "WCAG 2.2 2.2.1; eMAG 2.5", "A"),
    ("2.2.2", "Conteúdo em movimento ou atualização automática pode ser pausado?",
     "Carrosséis, animações e letreiros com mais de 5 segundos devem ter controle para pausar, parar ou ocultar.",
     O, "WCAG 2.2 2.2.2; eMAG 2.7 e 5.5", "A"),
    ("2.3.1", "Nada pisca mais de três vezes por segundo?",
     "Verifique vídeos e animações: não pode haver clarões acima do limite que possam causar crises fotossensíveis.",
     O, "WCAG 2.2 2.3.1; eMAG 2.6", "A"),
    ("2.4.1", "Há como pular blocos que se repetem?",
     "Verifique link “pular para o conteúdo”, marcos (landmarks) ou cabeçalhos que permitam saltar o menu.",
     O, "WCAG 2.2 2.4.1; eMAG 1.5 e 1.8", "A"),
    ("2.4.2", "A página tem título descritivo?",
     "Confira o elemento title: deve identificar a página e o site, por exemplo “Agendar exame | Portal”.",
     O, "WCAG 2.2 2.4.2; eMAG 3.3", "A"),
    ("2.4.3", "A ordem do foco preserva o significado?",
     "Navegue com Tab: o foco deve seguir uma ordem lógica, coerente com a leitura e com o fluxo da tarefa.",
     O, "WCAG 2.2 2.4.3; eMAG 1.4 e 6.3", "A"),
    ("2.4.4", "A finalidade de cada link é clara pelo texto ou pelo contexto?",
     "Leia o texto de cada link com seu contexto imediato; evite “clique aqui” e “saiba mais” sem complemento.",
     O, "WCAG 2.2 2.4.4; eMAG 3.5", "A"),
    ("2.4.5", "Há mais de uma forma de encontrar as páginas?",
     "Verifique a existência de pelo menos duas formas: menu, busca, mapa do site ou índice.",
     O, "WCAG 2.2 2.4.5", "AA"),
    ("2.4.6", "Cabeçalhos e rótulos descrevem o assunto ou a finalidade?",
     "Leia os cabeçalhos e rótulos isoladamente: devem indicar o conteúdo da seção ou o dado esperado.",
     O, "WCAG 2.2 2.4.6; eMAG 1.3 e 6.2", "AA"),
    ("2.4.7", "O elemento com foco é visualmente evidente?",
     "Navegue com Tab e confirme um indicador de foco visível em todos os elementos interativos.",
     O, "WCAG 2.2 2.4.7; eMAG 4.4", "AA"),
    ("2.4.11", "O elemento com foco não fica totalmente escondido?",
     "Navegue com Tab: cabeçalhos fixos, banners de cookies e rodapés não podem cobrir por completo o elemento focado.",
     O, "WCAG 2.2 2.4.11", "AA"),
    ("2.5.1", "Gestos com vários dedos ou com trajeto têm alternativa simples?",
     "Pinça, deslizar e gestos com trajeto devem ter alternativa com um único toque (por exemplo, botões).",
     O, "WCAG 2.2 2.5.1", "A"),
    ("2.5.2", "É possível cancelar uma ação acionada por ponteiro?",
     "As ações devem disparar ao soltar o botão (ou toque), permitindo desistir arrastando para fora.",
     O, "WCAG 2.2 2.5.2", "A"),
    ("2.5.3", "O nome acessível contém o texto visível do rótulo?",
     "Compare o texto visível de botões e links com o nome anunciado pelo leitor de tela: o visível deve estar contido no nome.",
     O, "WCAG 2.2 2.5.3", "A"),
    ("2.5.4", "Funções acionadas por movimento do aparelho têm alternativa?",
     "Se agitar ou inclinar o dispositivo aciona algo, deve haver controle na interface e opção de desligar o movimento.",
     O, "WCAG 2.2 2.5.4", "A"),
    ("2.5.7", "Ações de arrastar têm alternativa com um único ponteiro?",
     "Listas reordenáveis, controles deslizantes e mapas devem permitir a mesma ação com cliques ou toques simples.",
     O, "WCAG 2.2 2.5.7", "AA"),
    ("2.5.8", "Os alvos de toque têm pelo menos 24 × 24 px?",
     "Meça botões e links pequenos: no mínimo 24 × 24 px CSS ou espaçamento suficiente entre alvos.",
     O, "WCAG 2.2 2.5.8", "AA"),
    # 3. Compreensível
    ("3.1.1", "O idioma principal da página está declarado?",
     "Inspecione o atributo lang do elemento html (pt-BR para conteúdo em português).",
     C, "WCAG 2.2 3.1.1; eMAG 3.1", "A"),
    ("3.1.2", "Trechos em outro idioma estão identificados?",
     "Verifique se palavras ou trechos em outra língua têm atributo lang próprio.",
     C, "WCAG 2.2 3.1.2; eMAG 3.2", "AA"),
    ("3.2.1", "Receber foco não muda o contexto?",
     "Navegue com Tab: focar um elemento não pode abrir janelas, enviar formulários ou mudar de página.",
     C, "WCAG 2.2 3.2.1; eMAG 6.4", "A"),
    ("3.2.2", "Alterar um campo não muda o contexto sem aviso?",
     "Selecione opções e preencha campos: mudanças de página ou envio automático exigem aviso prévio.",
     C, "WCAG 2.2 3.2.2; eMAG 6.4", "A"),
    ("3.2.3", "A navegação é consistente entre as páginas?",
     "Compare menus e áreas repetidas em várias páginas: devem aparecer na mesma ordem relativa.",
     C, "WCAG 2.2 3.2.3", "AA"),
    ("3.2.4", "Componentes com a mesma função são identificados da mesma forma?",
     "Ícones, botões e links com a mesma função devem ter os mesmos rótulos em todo o site.",
     C, "WCAG 2.2 3.2.4", "AA"),
    ("3.2.6", "A ajuda aparece sempre no mesmo lugar?",
     "Se houver contato, chat ou central de ajuda em várias páginas, eles devem estar na mesma ordem relativa.",
     C, "WCAG 2.2 3.2.6", "A"),
    ("3.3.1", "Erros de preenchimento são identificados e descritos em texto?",
     "Envie formulários com erros: o campo com problema deve ser indicado e a mensagem, anunciada pelo leitor de tela.",
     C, "WCAG 2.2 3.3.1; eMAG 6.6", "A"),
    ("3.3.2", "Os campos têm rótulos ou instruções?",
     "Verifique se todos os campos têm rótulo visível e associado, e instruções de formato quando necessário.",
     C, "WCAG 2.2 3.3.2; eMAG 6.2 e 6.5", "A"),
    ("3.3.3", "As mensagens de erro sugerem como corrigir?",
     "Provoque erros conhecidos (data inválida, campo vazio): a mensagem deve indicar a correção esperada.",
     C, "WCAG 2.2 3.3.3; eMAG 6.6", "AA"),
    ("3.3.4", "Envios com efeito jurídico, financeiro ou de dados podem ser revistos?",
     "Em agendamentos e cadastros importantes, deve ser possível revisar, confirmar ou desfazer o envio.",
     C, "WCAG 2.2 3.3.4", "AA"),
    ("3.3.7", "Dados já informados não precisam ser digitados de novo?",
     "Em fluxos com várias etapas, informações já fornecidas devem vir preenchidas ou disponíveis para seleção.",
     C, "WCAG 2.2 3.3.7", "A"),
    ("3.3.8", "A autenticação não exige teste cognitivo?",
     "Verifique login e CAPTCHA: deve ser possível colar a senha, usar gerenciador de senhas ou ter alternativa a quebra-cabeças.",
     C, "WCAG 2.2 3.3.8; eMAG 6.8", "AA"),
    # 4. Robusto
    ("4.1.2", "Componentes de interface têm nome, função e estado acessíveis?",
     "Inspecione controles personalizados (abas, menus, acordeões): o leitor de tela deve anunciar nome, papel e estado.",
     R, "WCAG 2.2 4.1.2", "A"),
    ("4.1.3", "Mensagens de status são anunciadas sem mover o foco?",
     "Dispare mensagens como “salvo”, “3 resultados” ou erros dinâmicos: devem ser anunciadas (role=status ou alert).",
     R, "WCAG 2.2 4.1.3", "AA"),
]

NOME = "Checklist AcessaSUS — WCAG 2.2 níveis A e AA completo (eMAG 3.1 e ABNT NBR 17225:2025)"


def ordem(codigo: str) -> int:
    a, b, c = (int(x) for x in codigo.split("."))
    return a * 10000 + b * 100 + c


def carregar(apps, schema_editor):
    Criterio = apps.get_model("normas", "CriterioNormativo")
    Base = apps.get_model("normas", "BaseNormativa")
    for i, criterio in enumerate(Criterio.objects.filter(codigo__regex=r"^C\d+$").order_by("codigo"), start=1):
        criterio.ordem = i  # v1.0: C01..C08
        criterio.save(update_fields=["ordem"])
    anterior = Base.objects.filter(versao="1.0").first()
    base, criada = Base.objects.get_or_create(
        versao="2.0",
        defaults={
            "nome": NOME,
            "data_publicacao": datetime.date(2026, 12, 2),
            "publicada": True,
            "origem": anterior,
            "descricao": "Inclui os 55 critérios de sucesso da WCAG 2.2 níveis A e AA (o 4.1.1 foi removido na WCAG 2.2).",
        },
    )
    if not criada:
        return
    for codigo, titulo, orientacao, principio, refs, nivel in CRITERIOS:
        criterio = Criterio.objects.create(
            codigo=codigo,
            titulo=titulo,
            orientacao_verificacao=orientacao,
            principio=principio,
            referencias_normativas=refs,
            nivel_exigido=nivel,
            ordem=ordem(codigo),
        )
        base.criterios.add(criterio)
    Base.objects.exclude(pk=base.pk).update(vigente=False)
    base.vigente = True
    base.save(update_fields=["vigente"])


def remover(apps, schema_editor):
    Base = apps.get_model("normas", "BaseNormativa")
    base = Base.objects.filter(versao="2.0", nome=NOME).first()
    if base:
        criterios = list(base.criterios.all())
        base.delete()
        for c in criterios:
            if not c.bases.exists():
                c.delete()
    Base.objects.filter(versao="1.0").update(vigente=True)


class Migration(migrations.Migration):
    dependencies = [("normas", "0003_alter_criterionormativo_options_and_more")]
    operations = [migrations.RunPython(carregar, remover)]
