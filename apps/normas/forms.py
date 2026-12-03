from django import forms

from apps.formularios import SemDoisPontos

from .models import CriterioNormativo


class NovaVersaoForm(SemDoisPontos, forms.Form):
    nome = forms.CharField(label="Nome", max_length=150)
    versao = forms.CharField(label="Número da versão", max_length=20, help_text="Por exemplo 2.1.")
    descricao = forms.CharField(label="O que muda nesta versão", required=False, widget=forms.Textarea(attrs={"rows": 3}))


class CriterioForm(SemDoisPontos, forms.Form):
    codigo = forms.CharField(label="Código", max_length=10, help_text="Por exemplo 1.4.3 (critério WCAG) ou C09.")
    titulo = forms.CharField(label="Pergunta de verificação", max_length=200)
    orientacao_verificacao = forms.CharField(label="Como verificar", widget=forms.Textarea(attrs={"rows": 3}))
    principio = forms.ChoiceField(label="Princípio", choices=CriterioNormativo.PRINCIPIOS)
    referencias_normativas = forms.CharField(
        label="Referências normativas", max_length=200, help_text="Por exemplo: WCAG 2.2 1.4.3; eMAG 4.1."
    )
    nivel_exigido = forms.ChoiceField(label="Nível", choices=[("A", "A"), ("AA", "AA"), ("AAA", "AAA")])
