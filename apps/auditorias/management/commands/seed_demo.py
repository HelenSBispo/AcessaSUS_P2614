"""Cria dados sintéticos de demonstração (RN04: nenhum dado real de paciente).

Uso: python manage.py seed_demo [--senha SENHA]
"""

import io
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.auditorias.models import Evidencia, ResultadoChecklist
from apps.auditorias.servicos import DadosAvaliacao, concluir_auditoria, iniciar_auditoria, registrar_avaliacao
from apps.contas.models import Cadastro, Orgao
from apps.contas.perfis import AUDITOR, GESTOR_TI, definir_orgao
from apps.contas.servicos import solicitar_cadastro
from apps.normas.models import BaseNormativa
from apps.projetos.models import Projeto

NC_EXEMPLO = {
    "2.1.1": ("Calendário de datas não recebe foco pelo teclado.", "CRITICO", "PARCIAL"),
    "1.4.3": ("Texto de instruções com contraste 2,6:1 (mínimo 4,5:1).", "MEDIO", "GLOBAL"),
    "2.4.4": ("Links “clique aqui” sem contexto.", "BAIXO", "PARCIAL"),
    "1.1.1": ("Botão “Confirmar agendamento” é imagem sem texto alternativo.", "CRITICO", "PONTUAL"),
}


def captura_sintetica() -> SimpleUploadedFile:
    """PNG gerado na hora (botão sem texto alternativo) — nenhuma imagem real de sistema ou paciente."""
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (640, 260), "#f4f7f6")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 640, 48], fill="#15233b")
    d.text((16, 16), "Agendar exame (portal ficticio)", fill="#ffffff")
    d.text((24, 80), "Data do exame: [ calendario ]", fill="#1f2a37")
    d.rounded_rectangle([24, 150, 300, 210], radius=10, fill="#0e6b5c")
    d.ellipse([140, 162, 184, 198], outline="#ffffff", width=4)
    d.rectangle([330, 140, 620, 220], outline="#8e1b14", width=3)
    d.text((340, 160), "<img src=confirmar.png>", fill="#8e1b14")
    d.text((340, 185), "sem atributo alt", fill="#8e1b14")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return SimpleUploadedFile("botao-confirmar-sem-alt.png", buf.getvalue(), content_type="image/png")


def dados_exemplo(criterio, pagina) -> DadosAvaliacao:
    """Resultado sintético de cada critério × página da auditoria concluída de exemplo."""
    nc = NC_EXEMPLO.get(criterio.codigo) if pagina.nome_rota == "Agendar exame" else None
    if nc:
        evidencias = [(Evidencia.OBSERVACAO, "Verificado com NVDA + Firefox no ambiente de exemplo.", None)]
        if criterio.codigo == "1.1.1":
            evidencias += [
                (Evidencia.CODIGO, '<button><img src="confirmar.png"></button>', None),
                (Evidencia.CAPTURA, "", captura_sintetica()),
            ]
        return DadosAvaliacao(status=ResultadoChecklist.NAO_CONFORME, descricao=nc[0], impacto=nc[1], alcance=nc[2], evidencias=evidencias)
    if criterio.codigo == "3.3.1" and pagina.nome_rota == "Página inicial":
        return DadosAvaliacao(status=ResultadoChecklist.NAO_APLICAVEL, justificativa="A página inicial não possui formulário.")
    return DadosAvaliacao(status=ResultadoChecklist.CONFORME)


class Command(BaseCommand):
    help = "Cria usuários de teste, auditorias de exemplo e um cadastro pendente com dados sintéticos."

    def add_arguments(self, parser):
        parser.add_argument("--senha", default=os.environ.get("DEMO_SENHA", "Demo@AcessaSUS2026"))
        parser.add_argument(
            "--reauditoria",
            action="store_true",
            help="Também cria uma reauditoria concluída (2 falhas corrigidas, 2 persistentes) para mostrar comparação e evolução.",
        )

    def _orgaos(self):
        principal, _ = Orgao.objects.get_or_create(nome="Secretaria Municipal de Saúde (fictícia)", defaults={"sigla": "SMS-EX"})
        Orgao.objects.get_or_create(nome="Secretaria Estadual de Saúde (fictícia)", defaults={"sigla": "SES-EX"})
        return principal

    def _usuarios(self, senha, orgao):
        User = get_user_model()
        usuarios = {}
        for email, nome, sobrenome, grupo in [
            ("auditora@exemplo.org", "Ana", "Souza", AUDITOR),
            ("gestor@exemplo.org", "Carlos", "Lima", GESTOR_TI),
        ]:
            u, criado = User.objects.get_or_create(username=email, defaults={"email": email, "first_name": nome, "last_name": sobrenome})
            if criado:
                u.set_password(senha)
                u.save()
            u.groups.add(Group.objects.get_or_create(name=grupo)[0])
            definir_orgao(u, orgao)
            usuarios[grupo] = u
        admin, criado = User.objects.get_or_create(
            username="admin@exemplo.org",
            defaults={"email": "admin@exemplo.org", "first_name": "Administração", "is_staff": True, "is_superuser": True},
        )
        if criado:
            admin.set_password(senha)
            admin.save()
        return usuarios

    def _auditorias(self, auditora, orgao):
        base = BaseNormativa.objects.get(vigente=True)
        projeto, _ = Projeto.objects.get_or_create(
            nome="Agendamento de Exames (exemplo)",
            defaults={
                "esfera_orgao": "Secretaria Municipal de Saúde (fictícia)",
                "url_base": "https://saude.exemplo.gov.br",
                "descricao": "Portal fictício para demonstração.",
                "criado_por": auditora,
                "orgao": orgao,
            },
        )
        if not projeto.paginas.exists():
            projeto.adicionar_pagina("Página inicial", "https://saude.exemplo.gov.br/")
            projeto.adicionar_pagina("Agendar exame", "https://saude.exemplo.gov.br/exames/agendar")
        if projeto.auditorias.exists():
            return
        aud = iniciar_auditoria(projeto, projeto.paginas.all(), base, auditora)
        for pagina in projeto.paginas.all():
            for criterio in base.criterios.all():
                registrar_avaliacao(aud, criterio, pagina, auditora, dados_exemplo(criterio, pagina))
        concluir_auditoria(aud)

        projeto2, _ = Projeto.objects.get_or_create(
            nome="Portal Saúde Municipal (exemplo)",
            defaults={
                "esfera_orgao": "Secretaria Municipal de Saúde (fictícia)",
                "url_base": "https://portal.exemplo.gov.br",
                "criado_por": auditora,
                "orgao": orgao,
            },
        )
        if not projeto2.paginas.exists():
            projeto2.adicionar_pagina("Página inicial", "https://portal.exemplo.gov.br/")
            projeto2.adicionar_pagina("Ouvidoria", "https://portal.exemplo.gov.br/ouvidoria")
        iniciar_auditoria(projeto2, projeto2.paginas.all(), base, auditora)

    @transaction.atomic
    def _projeto_demo(self, auditora, orgao):
        """Projeto cuja página é o portal fictício com barreiras servido pelo próprio sistema (modo de demonstração)."""
        from django.conf import settings
        from django.urls import reverse

        if not settings.ACESSASUS_MODO_DEMO:
            return
        base = (settings.ACESSASUS_URL_PUBLICA or "http://localhost:8000").rstrip("/")
        projeto, _ = Projeto.objects.get_or_create(
            nome="Portal de demonstração (página com barreiras)",
            defaults={
                "esfera_orgao": "Secretaria Municipal de Saúde (fictícia)",
                "url_base": base,
                "descricao": "Portal fictício com barreiras propositais para mostrar a verificação automática, sem depender de internet.",
                "criado_por": auditora,
                "orgao": orgao,
            },
        )
        if not projeto.paginas.exists():
            projeto.adicionar_pagina("Agendar consulta (demonstração)", base + reverse("pagina_demo"))

    def _reauditoria(self, auditora):
        """Reauditoria concluída da auditoria de exemplo: 1.1.1 e 2.4.4 corrigidas; 2.1.1 e 1.4.3 persistem."""
        from apps.auditorias.acompanhamento import aplicar_reauditoria, iniciar_reauditoria
        from apps.auditorias.models import Auditoria

        anterior = Auditoria.objects.filter(auditor=auditora, status=Auditoria.CONCLUIDA, origem__isnull=True).order_by("pk").first()
        if anterior is None or anterior.reauditorias.exists():
            return
        nova = iniciar_reauditoria(anterior, auditora)
        for pagina in nova.paginas.all():
            for criterio in nova.base.criterios.all():
                dados = dados_exemplo(criterio, pagina)
                if criterio.codigo in ("1.1.1", "2.4.4"):
                    dados = DadosAvaliacao(status=ResultadoChecklist.CONFORME)
                registrar_avaliacao(nova, criterio, pagina, auditora, dados)
        concluir_auditoria(nova)
        aplicar_reauditoria(nova, auditora)

    def handle(self, *args, senha, reauditoria=False, **options):
        from apps.contas.lgpd import registrar_aceite

        orgao = self._orgaos()
        usuarios = self._usuarios(senha, orgao)
        for u in get_user_model().objects.filter(username__in=["auditora@exemplo.org", "gestor@exemplo.org", "admin@exemplo.org"]):
            registrar_aceite(u)
        self._auditorias(usuarios[AUDITOR], orgao)
        self._projeto_demo(usuarios[AUDITOR], orgao)
        if reauditoria:
            self._reauditoria(usuarios[AUDITOR])
        if not Cadastro.objects.filter(usuario__username="beatriz.rocha@exemplo.org").exists():
            solicitar_cadastro(
                email="beatriz.rocha@exemplo.org",
                senha=senha,
                nome="Beatriz",
                sobrenome="Rocha",
                perfil=AUDITOR,
                orgao=orgao,
                instituicao="Equipe de UX (fictícia)",
            )
        self.stdout.write(
            self.style.SUCCESS(
                "Dados de demonstração criados: órgãos, auditora, gestor, administrador e um cadastro pendente (beatriz.rocha@exemplo.org)."
            )
        )
