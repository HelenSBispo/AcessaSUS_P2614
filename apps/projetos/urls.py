from django.urls import path

from apps.auditorias.views_acompanhamento import EvolucaoView

from . import views

app_name = "projetos"
urlpatterns = [
    path("", views.ProjetoListaView.as_view(), name="lista"),
    path("novo/", views.ProjetoCriarView.as_view(), name="novo"),
    path("<int:pk>/", views.ProjetoDetalheView.as_view(), name="detalhe"),
    path("<int:pk>/evolucao/", EvolucaoView.as_view(), name="evolucao"),
    path("<int:pk>/editar/", views.ProjetoEditarView.as_view(), name="editar"),
    path("<int:pk>/remover/", views.ProjetoRemoverView.as_view(), name="remover"),
    path("<int:pk>/paginas/<int:pagina_id>/editar/", views.PaginaEditarView.as_view(), name="editar_pagina"),
    path("<int:pk>/paginas/<int:pagina_id>/remover/", views.PaginaRemoverView.as_view(), name="remover_pagina"),
]
