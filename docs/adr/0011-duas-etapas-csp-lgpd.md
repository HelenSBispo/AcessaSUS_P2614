# ADR-11 — Verificação em duas etapas, CSP e direitos do titular (LGPD)

- **Status:** Aceita — implementada na v2.0
- **Data:** 2026-12-02
- **Drivers/ASR:** RNF007 (segurança), LGPD arts. 8º, 16, 18 e 46

## Contexto

O Gestor de TI aprova contas e vê todos os dados do órgão: uma senha vazada comprometeria o órgão inteiro. Faltavam também os direitos do titular (acesso, correção, eliminação) e o registro do consentimento com o termo de uso.

## Decisão

- **TOTP (RFC 6238)** implementado em `apps/contas/dois_fatores.py` (HMAC-SHA1, 6 dígitos, 30 s, tolerância de ±1 intervalo, sem reuso do mesmo intervalo), testado com os vetores oficiais da RFC. QR code gerado no servidor (segno), chave também em texto para quem não usa câmera.
- 10 **códigos de recuperação** de uso único, guardados só como hash SHA-256. O Gestor de TI pode remover a 2FA de quem perdeu o celular.
- Obrigatória para Gestor de TI e administrador quando `DJANGO_DEBUG=0` (`ACESSASUS_2FA_GESTOR`); opcional para Auditores. O `/admin/login/` passa pela mesma tela.
- **CSP** com nonce por requisição (`config/seguranca.py`): scripts só do próprio site; sem frames, plugins ou origens externas. Estilos inline permitidos (barras de progresso).
- **LGPD**: aceite versionado do termo (`AceiteTermo`, nova versão exige novo aceite); Minha conta com correção de nome, troca de e-mail confirmada por link assinado, exportação JSON e exclusão por **anonimização** — auditorias permanecem (interesse público, art. 16) sem identificar a pessoa; IPs da trilha são apagados.

## Alternativas consideradas

`django-otp`/`django-two-factor-auth` (completos, mas trazem telas e fluxos próprios difíceis de manter acessíveis); SMS (custo, SIM swap); WebAuthn/passkeys (melhor segurança, mas exige HTTPS em todo ambiente de teste e suporte desigual nos dispositivos das equipes — candidato para versão futura). Exclusão física da conta (quebraria a autoria das auditorias, que são registros do órgão).

## Consequências

(+) Senha vazada não basta para entrar como Gestor. (+) XSS armazenado não executa script mesmo que escape do template. (+) Direitos do titular atendidos na própria interface. (−) O segredo TOTP fica em texto no banco (como em quase todas as implementações); proteger o banco e os backups é essencial. (−) Quem perde celular e códigos depende do Gestor de TI.
