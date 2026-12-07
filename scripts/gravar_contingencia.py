"""Grava o vídeo de contingência do Demo Day (AcessaSUS v2.0.0, ambiente local, dados fictícios).

Uso: com o servidor em http://127.0.0.1:8765 (ACESSASUS_MODO_DEMO=1, ACESSASUS_URL_PUBLICA=http://127.0.0.1:8765)
e o banco recém-populado com `seed_demo --reauditoria`, rode `python scripts/gravar_contingencia.py PASTA_DE_SAIDA`.
O vídeo (.webm) traz uma faixa que o identifica como gravação de contingência, como pede o guia da disciplina.
"""

import sys

from playwright.sync_api import sync_playwright

B = "http://127.0.0.1:8765"
SAIDA = sys.argv[1]
SENHA = "Demo@AcessaSUS2026"
PAUSA = 2200

SOBREPOSICAO = """
(() => {
  const montar = () => {
    if (document.getElementById('gc-faixa')) return;
    const f = document.createElement('div');
    f.id = 'gc-faixa';
    f.textContent = 'GRAVAÇÃO DE CONTINGÊNCIA — AcessaSUS v2.0.0 · ambiente local · dados fictícios · não é a demonstração ao vivo';
    Object.assign(f.style, {position:'fixed', top:'0', left:'0', right:'0', zIndex:'99999', background:'#8a1c1c', color:'#fff',
      font:'700 15px Arial, sans-serif', padding:'6px 12px', textAlign:'center', pointerEvents:'none'});
    const l = document.createElement('div');
    l.id = 'gc-legenda';
    l.textContent = sessionStorage.getItem('gc-legenda') || '';
    Object.assign(l.style, {position:'fixed', bottom:'18px', left:'50%', transform:'translateX(-50%)', zIndex:'99999',
      background:'rgba(20,28,34,.92)', color:'#fff', font:'600 20px Arial, sans-serif', padding:'10px 18px',
      borderRadius:'8px', maxWidth:'88%', textAlign:'center', pointerEvents:'none'});
    if (!l.textContent) l.style.display = 'none';
    document.documentElement.appendChild(f);
    document.documentElement.appendChild(l);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', montar); else montar();
})();
"""


def legenda(page, texto, pausa=PAUSA):
    page.evaluate(
        """t => { sessionStorage.setItem('gc-legenda', t); const l = document.getElementById('gc-legenda');
                  if (l) { l.textContent = t; l.style.display = t ? 'block' : 'none'; } }""",
        texto,
    )
    page.wait_for_timeout(pausa)


def entrar(page, email, senha=SENHA):
    page.get_by_label("E-mail").fill(email)
    page.get_by_role("textbox", name="Senha").fill(senha)
    page.get_by_role("button", name="Entrar").click()


with sync_playwright() as p:
    nav = p.chromium.launch(slow_mo=350)
    ctx = nav.new_context(
        viewport={"width": 1280, "height": 720}, locale="pt-BR", record_video_dir=SAIDA, record_video_size={"width": 1280, "height": 720}
    )
    ctx.add_init_script(SOBREPOSICAO)
    page = ctx.new_page()

    page.goto(B + "/contas/entrar/")
    legenda(page, "Tela de entrada: versão v2.0.0, ambiente local, modo de demonstração", 1200)
    page.locator(".rodape-publico .versao").scroll_into_view_if_needed()
    page.wait_for_timeout(2500)
    legenda(page, "Entrada como auditora (conta de baixo privilégio)", 1000)
    entrar(page, "auditora@exemplo.org")
    page.wait_for_url(B + "/")
    legenda(page, "Painel da auditora — a versão também aparece no menu lateral")

    # Fluxo principal (RF001, RF002)
    page.goto(B + "/auditorias/nova/")
    legenda(page, "RF002 — Nova auditoria no portal fictício com barreiras", 1200)
    page.get_by_label("Projeto", exact=True).first.select_option(label="Portal de demonstração (página com barreiras)")
    page.get_by_role("button", name="Carregar páginas").click()
    caixas = page.locator("input[name=paginas]")
    for i in range(caixas.count()):
        caixas.nth(i).check()
    page.wait_for_timeout(1200)
    page.get_by_role("button", name="Iniciar auditoria").click()
    page.wait_for_load_state()
    legenda(page, "Checklist v2.0: 55 critérios da WCAG 2.2 A/AA, todos pendentes")

    # Verificação automática (ADR-12)
    legenda(page, "Verificação automática: axe-core analisa a página no Chromium", 800)
    page.get_by_role("button", name="Verificar esta página").click()
    page.wait_for_load_state()
    page.wait_for_timeout(1500)
    legenda(page, "Alertas em português nos critérios afetados (sugestões; o auditor decide)", 3000)
    page.mouse.wheel(0, 500)
    page.wait_for_timeout(1500)

    # Falha com severidade (RF003, RF004)
    page.get_by_role("link", name="Avaliar 1.1.1").first.click()
    page.wait_for_load_state()
    legenda(page, "Critério 1.1.1: elementos apontados pela verificação automática")
    page.get_by_role("link", name="Preencher com os alertas").click()
    page.wait_for_load_state()
    page.get_by_label("Não Conforme").check()
    page.get_by_label("Impacto no usuário").select_option("ALTO")
    page.get_by_label("Alcance da barreira").select_option("PONTUAL")
    page.locator("#previa-severidade").scroll_into_view_if_needed()
    legenda(page, "RN03 — Alto × Pontual = 3 pontos (Baixa), mas o piso do impacto Alto leva a Média", 4000)

    # Exceção 1 (RN02)
    for campo in ("#id_observacao", "#id_trecho_codigo", "#id_url_evidencia"):
        if page.locator(campo).count():
            page.locator(campo).fill("")
    legenda(page, "Cenário de exceção (RN02): apagar todas as evidências e tentar salvar", 1500)
    page.get_by_role("button", name="Salvar avaliação").click()
    page.wait_for_load_state()
    page.locator(".erros, .errorlist, [role=alert]").first.scroll_into_view_if_needed()
    page.mouse.wheel(0, 250)
    legenda(page, "Registro recusado: não conformidade sem evidência não é gravada", 3500)

    # Gravação correta
    page.get_by_label("Não Conforme").check()
    page.get_by_label("Impacto no usuário").select_option("ALTO")
    page.get_by_label("Alcance da barreira").select_option("PONTUAL")
    page.locator("#id_observacao").fill("Imagem do banner sem texto alternativo; leitor de tela anuncia apenas 'imagem'.")
    legenda(page, "Evidência restaurada: agora a não conformidade é salva (RF003)", 1200)
    page.get_by_role("button", name="Salvar avaliação").click()
    page.wait_for_load_state()
    legenda(page, "Resultado persistido: critério 1.1.1 Não Conforme, severidade Média", 3000)

    # Exceção 2 (RN06)
    legenda(page, "Cenário de exceção (RN06): concluir a auditoria com critérios pendentes", 1200)
    page.get_by_role("button", name="Concluir auditoria").click()
    page.wait_for_load_state()
    legenda(page, "Conclusão recusada, com a lista do que falta avaliar", 3500)

    # Resultado observável (RF005)
    page.goto(B + "/relatorios/1/")
    legenda(page, "RF005 — Relatório de uma auditoria concluída: falhas ordenadas por severidade", 2500)
    page.mouse.wheel(0, 600)
    page.wait_for_timeout(2500)

    # Validações e autorização (RN04, RN05)
    page.goto(B + "/projetos/2/")
    page.get_by_label("Nome da página").scroll_into_view_if_needed()
    legenda(page, "RN04 — Cadastro de página com usuário e senha na URL", 1000)
    page.get_by_label("Nome da página").fill("Área restrita")
    page.get_by_label("URL", exact=True).fill("https://usuario:senha@portal.exemplo.gov.br/restrito")
    page.get_by_role("button", name="Adicionar página").click()
    page.wait_for_load_state()
    page.get_by_text("URL recusada").first.scroll_into_view_if_needed()
    legenda(page, "URL recusada, e a senha não aparece na mensagem", 3000)
    page.get_by_label("Nome da página").fill("Resultado de exame")
    page.get_by_label("URL", exact=True).fill("https://portal.exemplo.gov.br/exames?cpf=123.456.789-01")
    page.get_by_role("button", name="Adicionar página").click()
    page.wait_for_load_state()
    page.get_by_text("URL recusada").first.scroll_into_view_if_needed()
    legenda(page, "URL com CPF também é recusada: nenhum dado de paciente no cadastro", 3000)

    page.goto(B + "/contas/usuarios/")
    legenda(page, "RN05 — Auditor tenta abrir Usuários: acesso negado (403)", 3000)

    # Bloqueio (RNF007)
    page.goto(B + "/")
    page.get_by_role("button", name="Sair").click()
    page.wait_for_load_state()
    legenda(page, "RNF007 — Cinco tentativas com senha errada e uma sexta", 800)
    for _ in range(6):
        entrar(page, "gestor@exemplo.org", "senha-errada")
        page.wait_for_load_state()
    legenda(page, "Conta bloqueada temporariamente (contador no banco, vale para todos os servidores)", 3500)
    legenda(page, "Fim da gravação de contingência — AcessaSUS v2.0.0", 2500)

    video = page.video
    ctx.close()
    nav.close()
    print(video.path())
