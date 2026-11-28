# Operaciones y pruebas E2E

Las pruebas E2E usan sandboxes reales (Meta WhatsApp, Cal.com, Calendly, Twilio, Deepgram, DeepSeek, Google). Están marcadas `e2e`, **no** se ejecutan con `uv run pytest` y se saltan con el motivo `missing env var(s): <NOMBRE>` si falta una credencial.

## Cómo ejecutarlas

```bash
uv run pytest -m e2e tests/e2e
```

Con `E2E_REQUIRED=1` una credencial ausente falla en vez de saltarse. El flujo programado (`.github/workflows/ci-e2e.yml`) corre cada semana y a mano; sin secretos escribe un aviso y termina en verde.

## Variables de entorno

Secretos de la aplicación (nombres por rol):

- `RECEPTIONIST_TELEPHONY_ACCOUNT_SID`
- `RECEPTIONIST_TELEPHONY_AUTH_TOKEN`
- `RECEPTIONIST_STT_API_KEY`
- `RECEPTIONIST_TTS_CREDENTIALS`
- `RECEPTIONIST_LLM_API_KEY`
- `RECEPTIONIST_MESSAGING_APP_SECRET`
- `RECEPTIONIST_MESSAGING_ACCESS_TOKEN`
- `RECEPTIONIST_CALENDAR_API_KEY`
- `RECEPTIONIST_CALENDAR_API_KEY_SECONDARY`

Solo para pruebas (nunca las lee `app/`; el teléfono real jamás se escribe en el repositorio):

- `E2E_RECIPIENT_PHONE`
- `E2E_MESSAGING_PHONE_NUMBER_ID`
- `E2E_MESSAGING_FOLLOWUP_TEMPLATE`
- `E2E_CALCOM_EVENT_TYPE_ID`
- `E2E_CALENDLY_EVENT_TYPE_URI`
- `E2E_TELEPHONY_FROM_NUMBER`
- `E2E_VOICE_NUMBER`
- `E2E_PUBLIC_BASE_URL`
- `E2E_REQUIRED`

## Limitaciones conocidas (spec 011)

1. **Barge-in mientras piensa el LLM**: no se envía `clear`; el llamante no interrumpe la respuesta.
2. **La firma de Twilio Media Streams** del handshake se valida solo con una llamada real (`E2E_PUBLIC_BASE_URL` apunta al túnel https).
3. **Deepgram/Google en vivo**: `test_s011_ac_011_32..34` los ejecutan contra los proveedores reales.

## Cal.com plan gratuito

Una sonda hace una petición a la API de huecos. Con HTTP 401/403 la prueba se salta con «Cal.com API not available on this plan» y se anota una línea `calcom-api-access denied HTTP <código>` en `reports/e2e-provider-access.txt`; con 2xx se anota `allowed`.

## Publicar esta wiki

```bash
scripts/publish_wiki.sh           # ensayo: clona <origen>.wiki.git, copia docs/wiki y muestra el diff
scripts/publish_wiki.sh --push    # publica; exige WIKI_PUSH_TOKEN (o un remoto SSH)
```

El token viaja por entorno, nunca en argumentos ni en la salida. Ningún workflow publica automáticamente.
