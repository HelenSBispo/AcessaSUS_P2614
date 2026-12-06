from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from apps.auditorias.views import PainelView
from apps.contas import views as contas_views
from apps.contas.views import saude

urlpatterns = [
    path("", PainelView.as_view(), name="painel"),
    path("saude/", saude, name="saude"),
    path("termos/", contas_views.termos, name="termos"),
    path("demo/pagina-com-barreiras/", contas_views.pagina_demo, name="pagina_demo"),
    path("contas/", include("apps.contas.urls")),
    path("projetos/", include("apps.projetos.urls")),
    path("auditorias/", include("apps.auditorias.urls")),
    path("relatorios/", include("apps.relatorios.urls")),
    path("checklist/", include("apps.normas.urls")),
    path("atividades/", include("apps.atividades.urls")),
    path("recuperar-senha/", contas_views.RecuperarSenhaView.as_view(), name="password_reset"),
    path("recuperar-senha/enviado/", contas_views.RecuperarSenhaEnviadoView.as_view(), name="password_reset_done"),
    path("recuperar-senha/<uidb64>/<token>/", contas_views.NovaSenhaView.as_view(), name="password_reset_confirm"),
    path("recuperar-senha/concluido/", contas_views.SenhaRedefinidaView.as_view(), name="password_reset_complete"),
    # O /admin/ usa a mesma tela de entrada (bloqueio por tentativas, duas etapas e termo de uso).
    path("admin/login/", RedirectView.as_view(pattern_name="contas:entrar", query_string=True), name="admin_login"),
    path("admin/", admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler403 = "apps.contas.views.acesso_negado"
handler500 = "apps.contas.views.erro_interno"
