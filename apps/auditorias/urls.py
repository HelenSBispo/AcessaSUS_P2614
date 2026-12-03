from django.urls import path

from . import views, views_acompanhamento

app_name = "auditorias"
urlpatterns = [
    path("nova/", views.NovaAuditoriaView.as_view(), name="nova"),
    path("severidade/", views.SeveridadePreviaView.as_view(), name="severidade"),
    path("<int:pk>/", views.ChecklistView.as_view(), name="checklist"),
    path("<int:pk>/avaliar/<int:criterio_id>/<int:pagina_id>/", views.AvaliarView.as_view(), name="avaliar"),
    path("<int:pk>/verificar/<int:pagina_id>/", views.VerificarPaginaView.as_view(), name="verificar"),
    path("<int:pk>/equipe/", views.EquipeView.as_view(), name="equipe"),
    path("<int:pk>/concluir/", views.ConcluirView.as_view(), name="concluir"),
    path("<int:pk>/correcoes/", views_acompanhamento.PlanoCorrecaoView.as_view(), name="correcoes"),
    path("correcoes/<int:pk>/", views_acompanhamento.CorrecaoView.as_view(), name="correcao"),
    path("<int:pk>/reauditar/", views_acompanhamento.ReauditarView.as_view(), name="reauditar"),
    path("<int:pk>/comparacao/", views_acompanhamento.ComparacaoView.as_view(), name="comparacao"),
    path("evidencias/<int:pk>/arquivo/", views.EvidenciaArquivoView.as_view(), name="evidencia_arquivo"),
    path("evidencias/<int:pk>/remover/", views.EvidenciaRemoverView.as_view(), name="remover_evidencia"),
]
