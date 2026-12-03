from django.urls import path

from . import views

app_name = "normas"
urlpatterns = [
    path("", views.VersoesView.as_view(), name="versoes"),
    path("<int:pk>/", views.VersaoView.as_view(), name="versao"),
    path("<int:pk>/nova-versao/", views.NovaVersaoView.as_view(), name="nova_versao"),
    path("<int:pk>/criterios/novo/", views.CriterioView.as_view(), name="incluir_criterio"),
    path("<int:pk>/criterios/<int:cid>/", views.CriterioView.as_view(), name="alterar_criterio"),
    path("<int:pk>/criterios/<int:cid>/remover/", views.RemoverCriterioView.as_view(), name="remover_criterio"),
    path("<int:pk>/<str:acao>/", views.AcaoVersaoView.as_view(), name="acao_versao"),
]
