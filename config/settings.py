"""Configuração do AcessaSUS.

Todos os valores sensíveis ou dependentes de ambiente vêm de variáveis de
ambiente (ver .env.example). Nenhum segredo é versionado (ADR-07).
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def carregar_dotenv(caminho: Path) -> None:
    """Lê KEY=VALOR do arquivo .env sem sobrescrever variáveis já definidas no ambiente.

    Dispensa o `export $(grep ...)` do README e funciona igual no Windows, Linux e macOS.
    Defina ACESSASUS_SEM_DOTENV=1 para ignorar o arquivo (os testes fazem isso).
    """
    if os.environ.get("ACESSASUS_SEM_DOTENV") or not caminho.is_file():
        return
    for linha in caminho.read_text(encoding="utf-8-sig").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.removeprefix("export ").split("=", 1)
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "'\"":
            valor = valor[1:-1]
        os.environ.setdefault(chave.strip(), valor)


carregar_dotenv(BASE_DIR / ".env")


def env_bool(nome: str, padrao: bool = False) -> bool:
    return os.environ.get(nome, str(padrao)).strip().lower() in {"1", "true", "sim", "yes"}


def env_bool_ou_auto(nome: str, automatico: bool) -> bool:
    """Como env_bool, mas variável ausente ou vazia (ex.: `DJANGO_EMAIL_USE_TLS=`) usa o valor automático."""
    valor = os.environ.get(nome, "").strip()
    return automatico if not valor else valor.lower() in {"1", "true", "sim", "yes"}


SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
DEBUG = env_bool("DJANGO_DEBUG", False)
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "chave-apenas-para-desenvolvimento-local"  # noqa: S105
    else:
        raise RuntimeError("Defina DJANGO_SECRET_KEY (veja .env.example).")

ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.forms",
    "apps.contas",
    "apps.projetos",
    "apps.normas",
    "apps.auditorias",
    "apps.relatorios",
    "apps.tarefas",
    "apps.atividades",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "config.seguranca.CabecalhosSegurancaMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "apps.contas.middleware.AcessoObrigatorioMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.contas.context_processors.perfil",
                "apps.contas.context_processors.sistema",
            ],
        },
    },
]

FORM_RENDERER = "django.forms.renderers.TemplatesSetting"  # permite templates/django/forms/field.html

WSGI_APPLICATION = "config.wsgi.application"

# ADR-02: PostgreSQL em demonstração/CI; SQLite para execução local rápida.
if os.environ.get("POSTGRES_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ["POSTGRES_DB"],
            "USER": os.environ.get("POSTGRES_USER", "acessasus"),
            "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
            "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
MEDIA_URL = "media/"
MEDIA_ROOT = Path(os.environ.get("DJANGO_MEDIA_ROOT", BASE_DIR / "media"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
FORMS_URLFIELD_ASSUME_HTTPS = True

# RF006 / RNF007 — autenticação e sessão
LOGIN_URL = "contas:entrar"
LOGIN_REDIRECT_URL = "painel"
LOGOUT_REDIRECT_URL = "contas:entrar"
SESSION_COOKIE_AGE = 30 * 60  # 30 minutos
SESSION_SAVE_EVERY_REQUEST = True  # expira por inatividade
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", not DEBUG)
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
LOGIN_MAX_TENTATIVAS = 5
LOGIN_BLOQUEIO_SEGUNDOS = 15 * 60  # contador persistido no banco (TentativaLogin, RA-02)

# DT-02 — HTTPS atrás do proxy reverso (docker-compose.https.yml, Caddy com TLS)
if env_bool("DJANGO_HTTPS", False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_REDIRECT_EXEMPT = [r"^saude/$"]  # health check interno do container
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_HSTS_SECONDS", "3600"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# ADR-03 — evidências em arquivo
EVIDENCIA_TAMANHO_MAXIMO = 5 * 1024 * 1024  # 5 MB
EVIDENCIA_FORMATOS = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}
FILE_UPLOAD_MAX_MEMORY_SIZE = EVIDENCIA_TAMANHO_MAXIMO

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simples": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
        "json": {"()": "config.logs.FormatadorJSON"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "json" if env_bool("ACESSASUS_LOG_JSON", False) else "simples"}
    },
    "loggers": {
        "acessasus": {"handlers": ["console"], "level": os.environ.get("ACESSASUS_LOG_LEVEL", "INFO")},
        "django.request": {"handlers": ["console"], "level": "ERROR", "propagate": False},
    },
}

# Recuperação de senha e avisos por e-mail (RF006, RF007) — ver "Configurar o e-mail" no README.
# Sem DJANGO_EMAIL_HOST, as mensagens são impressas no terminal (desenvolvimento).
# Com DJANGO_EMAIL_HOST, o envio é SMTP real: porta 587 → STARTTLS; porta 465 → SSL implícito.
EMAIL_HOST = os.environ.get("DJANGO_EMAIL_HOST", "").strip()
EMAIL_PORT = int(os.environ.get("DJANGO_EMAIL_PORT", "").strip() or 587)
EMAIL_HOST_USER = os.environ.get("DJANGO_EMAIL_HOST_USER", "").strip()
EMAIL_HOST_PASSWORD = os.environ.get("DJANGO_EMAIL_HOST_PASSWORD") or os.environ.get("DJANGO_EMAIL_PASSWORD", "")  # nome antigo aceito
if "gmail" in EMAIL_HOST.lower():
    EMAIL_HOST_PASSWORD = EMAIL_HOST_PASSWORD.replace(" ", "")  # senha de app é exibida em blocos com espaços
EMAIL_USE_SSL = env_bool_ou_auto("DJANGO_EMAIL_USE_SSL", EMAIL_PORT == 465)
EMAIL_USE_TLS = env_bool_ou_auto("DJANGO_EMAIL_USE_TLS", not EMAIL_USE_SSL and EMAIL_PORT in (587, 2525))
if EMAIL_USE_SSL and EMAIL_USE_TLS:
    raise RuntimeError("Use DJANGO_EMAIL_USE_TLS (porta 587) ou DJANGO_EMAIL_USE_SSL (porta 465), não os dois.")
EMAIL_TIMEOUT = int(os.environ.get("DJANGO_EMAIL_TIMEOUT", "").strip() or 20)
EMAIL_SSL_CAFILE = os.environ.get("DJANGO_EMAIL_SSL_CAFILE", "")
_BACKENDS_EMAIL = {
    "smtp": "apps.contas.email.SMTPBackend",
    "console": "django.core.mail.backends.console.EmailBackend",
    "arquivo": "django.core.mail.backends.filebased.EmailBackend",
}
_backend_email = os.environ.get("DJANGO_EMAIL_BACKEND", "").strip() or ("smtp" if EMAIL_HOST else "console")
EMAIL_BACKEND = _BACKENDS_EMAIL.get(_backend_email, _backend_email)
EMAIL_FILE_PATH = BASE_DIR / "emails-enviados"  # usado só com DJANGO_EMAIL_BACKEND=arquivo
DEFAULT_FROM_EMAIL = os.environ.get("DJANGO_DEFAULT_FROM_EMAIL", "").strip() or (
    f"AcessaSUS <{EMAIL_HOST_USER}>" if "@" in EMAIL_HOST_USER else "AcessaSUS <noreply@acessasus.local>"
)
SERVER_EMAIL = DEFAULT_FROM_EMAIL
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24  # 24 horas
# Endereço público usado nos links dos e-mails (ex.: https://acessasus.exemplo.gov.br). Vazio = host da requisição.
ACESSASUS_URL_PUBLICA = os.environ.get("ACESSASUS_URL_PUBLICA", "").strip().rstrip("/")
RECUPERACAO_MAX_PEDIDOS = 5  # por IP e por e-mail, na janela de LOGIN_BLOQUEIO_SEGUNDOS

# Fila de tarefas (ADR-10). 0 = executa na hora (desenvolvimento); 1 = worker `processar_tarefas` (produção/Docker).
TAREFAS_EM_SEGUNDO_PLANO = env_bool("ACESSASUS_TAREFAS_EM_SEGUNDO_PLANO", False)

# Monitoramento de erros (opcional): defina SENTRY_DSN para enviar exceções ao Sentry (sem dados pessoais).
SENTRY_DSN = os.environ.get("SENTRY_DSN", "").strip()
if SENTRY_DSN:  # pragma: no cover - depende de serviço externo
    import sentry_sdk

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=os.environ.get("SENTRY_AMBIENTE", "producao"),
        traces_sample_rate=float(os.environ.get("SENTRY_TRACES", "0") or 0),
        send_default_pii=False,
    )

# Verificação automática com axe-core (ADR-12). Por segurança (SSRF), endereços internos são bloqueados,
# exceto em desenvolvimento ou com ACESSASUS_VERIFICACAO_REDE_LOCAL=1.
VERIFICACAO_PERMITIR_REDE_LOCAL = env_bool("ACESSASUS_VERIFICACAO_REDE_LOCAL", DEBUG)
VERIFICACAO_TEMPO_LIMITE = int(os.environ.get("ACESSASUS_VERIFICACAO_TEMPO_LIMITE", "").strip() or 45)

# Trilha de atividades: registros mais antigos são apagados pelo worker (LGPD: guardar só o necessário).
ATIVIDADES_RETENCAO_DIAS = int(os.environ.get("ACESSASUS_ATIVIDADES_RETENCAO_DIAS", "").strip() or 730)

# Termo de uso e política de privacidade (LGPD). Mudou o texto? Aumente a versão: todos aceitam de novo no próximo acesso.
TERMO_VERSAO = "2026-12"
EXIGIR_ACEITE_TERMO = env_bool("ACESSASUS_EXIGIR_ACEITE_TERMO", True)
TROCA_EMAIL_VALIDADE = 60 * 60 * 24  # link de confirmação do novo e-mail: 24 horas

# Verificação em duas etapas: "obrigatoria" exige do Gestor de TI e do administrador; "opcional" deixa a critério de cada um.
DOIS_FATORES_GESTOR = os.environ.get("ACESSASUS_2FA_GESTOR", "").strip().lower() or ("opcional" if DEBUG else "obrigatoria")

# Modo de demonstração: serve /demo/pagina-com-barreiras/ (portal fictício com barreiras propositais), que a verificação
# automática analisa sem acesso à rede. Ligado por padrão só em desenvolvimento; desligue em produção.
ACESSASUS_MODO_DEMO = env_bool_ou_auto("ACESSASUS_MODO_DEMO", DEBUG)


def ler_versao() -> str:
    """Versão do produto, lida do pyproject.toml (fonte única), para identificar na tela o que está rodando."""
    import tomllib

    try:
        with open(BASE_DIR / "pyproject.toml", "rb") as arquivo:
            return tomllib.load(arquivo)["project"]["version"]
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return "desconhecida"


ACESSASUS_VERSAO = ler_versao()
# Ambiente mostrado na tela e no /saude/ (ex.: "local", "homologação", "produção").
ACESSASUS_AMBIENTE = os.environ.get("ACESSASUS_AMBIENTE", "").strip() or ("local" if DEBUG else "produção")
