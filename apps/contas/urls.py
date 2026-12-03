from django.urls import path

from . import views

app_name = "contas"
urlpatterns = [
    path("entrar/", views.EntrarView.as_view(), name="entrar"),
    path("sair/", views.SairView.as_view(), name="sair"),
    path("cadastro/", views.CadastroView.as_view(), name="cadastro"),
    path("cadastro/enviado/", views.CadastroEnviadoView.as_view(), name="cadastro_enviado"),
    path("minha-conta/", views.MinhaContaView.as_view(), name="minha_conta"),
    path("minha-conta/meus-dados/", views.MeusDadosView.as_view(), name="meus_dados"),
    path("minha-conta/excluir/", views.ExcluirContaView.as_view(), name="excluir_conta"),
    path("confirmar-email/<str:token>/", views.ConfirmarEmailView.as_view(), name="confirmar_email"),
    path("termo/", views.TermoView.as_view(), name="termo"),
    path("duas-etapas/", views.ConfigurarDoisFatoresView.as_view(), name="configurar_2fa"),
    path("duas-etapas/verificar/", views.VerificarDoisFatoresView.as_view(), name="verificar_2fa"),
    path("usuarios/<int:pk>/redefinir-duas-etapas/", views.RedefinirDoisFatoresView.as_view(), name="redefinir_2fa"),
    path("usuarios/", views.UsuariosView.as_view(), name="usuarios"),
    path("usuarios/<int:pk>/", views.AlterarUsuarioView.as_view(), name="alterar_usuario"),
    path("usuarios/<int:pk>/enviar-redefinicao/", views.EnviarRedefinicaoView.as_view(), name="enviar_redefinicao"),
    path("orgaos/", views.OrgaosView.as_view(), name="orgaos"),
    path("cadastros/<int:pk>/analisar/", views.AnalisarCadastroView.as_view(), name="analisar_cadastro"),
]
