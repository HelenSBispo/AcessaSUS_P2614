from django.urls import path

from . import views

app_name = "atividades"
urlpatterns = [path("", views.AtividadesView.as_view(), name="lista")]
