from django import forms

from apps.formularios import SemDoisPontos

from .models import Projeto
from .validacao import validar_url_sem_dado_pessoal


class ProjetoForm(SemDoisPontos, forms.ModelForm):
    class Meta:
        model = Projeto
        fields = ["nome", "esfera_orgao", "url_base", "descricao"]
        widgets = {"descricao": forms.Textarea(attrs={"rows": 3})}
        help_texts = {"url_base": "Endereço principal do portal ou serviço, por exemplo https://saude.exemplo.gov.br."}


class PaginaForm(SemDoisPontos, forms.Form):
    nome_rota = forms.CharField(
        label="Nome da página", max_length=120, help_text="Como a equipe chama esta tela, por exemplo “Agendar exame”."
    )
    url = forms.URLField(
        label="URL",
        validators=[validar_url_sem_dado_pessoal],
        help_text="Sem CPF, CNS, nome ou e-mail de pacientes na URL (RN04).",
    )
