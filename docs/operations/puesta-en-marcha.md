# Puesta en marcha: desplegar el servicio y dar de alta un cliente

**Última actualización:** 2026-11-25
**Público:** el operador (tú), que vende y opera el recepcionista a pequeños negocios.

> **Leyenda**
> - ✅ **Existe hoy** en el repositorio (`main`).
> - 🛠️ **Planificado** en las specs 003–008 (`specs/00X-*/00-informal.md`); todavía no existe.
> - ❓ **Por verificar**: dato no confirmado en una fuente primaria.

---

## 1. Qué existe hoy y qué está planificado

| Pieza | Estado | Fuente |
|---|---|---|
| Backend FastAPI con `/`, `/health`, `/v1/calls/{call_id}/outcome`, webhook de voz HMAC `/v1/webhooks/voice/{vendor}/end-of-call`, `/v1/reports/cost` | ✅ | `README.md` |
| Agente de voz autoalojado (Pipecat: Deepgram STT / DeepSeek LLM / Google TTS) | ✅ código; ❓ no probado contra proveedores reales | `docs/adr/0001-pipecat-voice-pipeline.md` |
| Calendario y SMS | ✅ solo adaptadores **en memoria** (`app/adapters/calendar/in_memory.py`, `app/adapters/sms/in_memory.py`). No hay adaptador Google Calendar ni Twilio real en `app/adapters/` | árbol de `app/adapters/` |
| Configuración | ✅ un único `.env` plano (`RECEPTIONIST_*`), un solo negocio | `.env.example` |
| Detección de emergencias bilingüe (IA + palabras clave) | ✅ | `docs/changes/002-bilingual-emergency-keywords.md` |
| Multi-tenant: un YAML por cliente en `config/tenants/<id>.yml`, secretos en env, factorías de proveedores | 🛠️ spec 003 | `specs/003-tenant-yaml-config/00-informal.md` |
| Calendarios Cal.com (cloud free) y Calendly | 🛠️ spec 004 | `specs/004-calendar-providers/00-informal.md` |
| Página de administración (formato de huecos por país) | 🛠️ spec 005 | `specs/005-admin-page/00-informal.md` |
| Llamada perdida → WhatsApp (`whatsapp_followup`) | 🛠️ spec 006 | `specs/006-missed-call-whatsapp/00-informal.md` |
| WhatsApp entrante Cita/Reserva/Otro | 🛠️ spec 007 | `specs/007-whatsapp-inbound-booking/00-informal.md` |
| E2E con sandboxes reales + wiki | 🛠️ spec 008 | `specs/008-e2e-and-wiki/00-informal.md` |
| Booksy | ❌ no se implementa (sin API pública) | `docs/research/booking-providers.md §1` |

**Conclusión honesta:** hoy el producto es una **demo de un solo negocio** con voz autoalojada (Pipecat). No puedes dar de alta varios clientes reales hasta que estén 003 (multi-tenant), 004 (calendario real) y, para WhatsApp, 006/007.

---

## 2. Arquitectura (objetivo tras 003–008)

```mermaid
flowchart LR
    subgraph Cliente final
        C[Cliente que llama / escribe]
    end
    subgraph Proveedores externos
        TW[Twilio<br/>número de voz]
        VA[Agente de voz Pipecat<br/>STT/LLM/TTS]
        MSGP[Meta WhatsApp<br/>Cloud API]
        CAL[Cal.com / Calendly]
    end
    subgraph Tu VPS (Docker)
        API[FastAPI<br/>recepcionista-ai]
        CFG[(config/tenants/*.yml)]
        ENV[(.env secretos)]
        DB[(SQLite)]
        ADM[Página admin 🛠️005]
    end
    O[Dueño del negocio]

    C -- llamada --> TW --> VA
    VA -- webhook HMAC --> API
    C -- WhatsApp --> MSGP -- webhook X-Hub-Signature-256 🛠️ --> API
    API -- mensajes/plantillas 🛠️ --> MSGP --> C
    API -- huecos / reserva 🛠️004 --> CAL
    API -- resumen --> O
    CFG --> API
    ENV --> API
    API --> DB
    O --> ADM --> CFG
```

Enrutado de cliente (🛠️ 003): por `voice.phone_number` (E.164) para voz y por `whatsapp.phone_number_id` para WhatsApp. Si no coincide ⇒ `404 UNKNOWN_TENANT`, sin caer a un tenant por defecto. La configuración se carga **solo al arrancar**: todo cambio de YAML exige reiniciar.

---

## 3. Qué tienes que contratar (una vez, como operador)

| Servicio | Para qué | Notas | Fuente |
|---|---|---|---|
| **VPS + Docker** | Alojar el backend | Recomendado por los estándares: Kamal, Dokku o SSH+Compose sobre VPS | `.standards/docs/DEPLOYMENT.md §Production Deployment` |
| **Dominio + TLS** | URL pública HTTPS para webhooks de Twilio y Meta, y `wss://` del media stream | TLS por Let's Encrypt (Kamal/Dokku/certbot) | `.standards/docs/DEPLOYMENT.md` |
| **Meta Business Portfolio + app con caso de uso WhatsApp** 🛠️ | WhatsApp Cloud API directa (decisión spec 003) | Como Tech Provider: **verificación de empresa** + **App Review** con vídeos. Alta de clientes por **Embedded Signup v4** (v2/v3 obsoletas desde 2026-10-15) | https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-tech-providers.md · `docs/research/booking-providers.md §4` |
| **Deepgram / Google TTS / DeepSeek** | STT, TTS y LLM del agente de voz (plan `ai_voice`) | Pago por uso por API | `docs/research/voz-ia-self-hosted.md` |
| **Twilio** | Número de teléfono para voz y SMS al dueño | — | `docs/changes/001-bilingual-demo-receptionist.md` |
| **Cal.com cloud (free)** o **Calendly** 🛠️ | Calendario donde se crean las citas | Normalmente es cuenta **del cliente**, no tuya (ver `datos-del-cliente.md`) | `specs/004-calendar-providers/00-informal.md` |

---

## 4. Costes mensuales estimados

Todas las cifras en USD salvo indicación. Lo que no tiene fuente es ❓.

### 4.1 Fijos del operador

| Concepto | Coste | Fuente |
|---|---|---|
| VPS 1 vCPU / 1 GB | €4.58/mes (Hetzner AX11), $4/mes (DigitalOcean), $5/mes (Vultr), $3.60/mes (EC2 t4g.nano) | `.standards/docs/DEPLOYMENT.md §VPS Provider Recommendations` (❓ precios no re-verificados en la web del proveedor) |
| Dominio | ❓ por verificar | — |
| Meta app / verificación | Sin cuota publicada en las fuentes revisadas ❓ | — |

### 4.2 Variables por cliente — plan `ai_voice` (premium)

| Concepto | Coste | Fuente |
|---|---|---|
| Voz autoalojada híbrida (STT/TTS API + DeepSeek) | ~0,0223 €/min a volumen objetivo (Retell como referencia: 0,1067 €/min) | `docs/research/voz-ia-self-hosted.md` §0 |
| Número Twilio propio (305/786 Miami, o España) | ❓ por verificar | — |
| SMS Twilio al dueño | ❓ por verificar | — |
| WhatsApp (también aplica: el flujo entrante 007 es para ambos modos) | ver 4.3 | — |

Coste real por minuto: el propio sistema lo mide con `GET /v1/reports/cost` o `uv run python -m app.cli report` (✅, `README.md`).

### 4.3 Variables por cliente — WhatsApp (`whatsapp_followup` y entrante)

| Concepto | Coste | Fuente |
|---|---|---|
| Modelo de precios | Por mensaje **entregado**, solo empresa→usuario; usuario→empresa gratis | https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing |
| Mensajes de servicio (dentro de ventana 24 h) | 1.000 gratis/número/mes; desde el 1.001 se cobran (desde 2026-10-01) | misma URL |
| Plantilla *utility* (aviso de llamada perdida) | ES $0.0200 · US $0.0034 · MX $0.0085 · AR $0.0260 · CO $0.0008 · CL $0.0200 · PE $0.0300 | https://www.twilio.com/en-us/whatsapp/pricing (tarifas Meta publicadas por Twilio) |
| Comisión Twilio | No aplica: se usa Meta Cloud API directa (spec 003) | `specs/003-tenant-yaml-config/00-informal.md` |

**Ejemplo ilustrativo (no es una cotización):** peluquería en España con 100 llamadas perdidas/mes ⇒ 100 plantillas *utility* × $0.0200 = **$2.00/mes**; las respuestas posteriores (lista, Sí/No, confirmación) van dentro de la ventana de 24 h abierta por el cliente y caen en los 1.000 mensajes de servicio gratis. Fuente de tarifas: las dos URL anteriores.

### 4.4 Calendario

| Proveedor | Coste / límite | Fuente |
|---|---|---|
| Cal.com cloud free | 1 usuario. Acceso API v2 en free **❓ no confirmado** (la tabla de precios pone "Custom APIs" en Teams, $12/usuario/mes). La spec 004 verifica primero; si está bloqueado, no se paga | https://cal.com/pricing · `docs/research/booking-providers.md §2` |
| Cal.com API v2 | 120 peticiones/min por API key por defecto | https://cal.com/docs/api-reference/v2/introduction |
| Calendly Free | API de reservas (`POST /invitees`) disponible en todos los planes, **pero** Free = 1 tipo de evento, 1 calendario | https://calendly.com/help/calendly-api-overview · https://www.calendly.com/pricing |
| Calendly de pago (varios servicios/empleados) | ❓ precio por verificar | — |

---

## 5. Despliegue inicial (una sola vez)

1. ✅ Clonar repo, `uv sync --dev`, `cp .env.example .env` y rellenar (`README.md`).
2. ✅ Generar `RECEPTIONIST_WEBHOOK_SECRET` largo y aleatorio. Si falta, todos los webhooks se rechazan con 503 (`.env.example`).
3. Contratar VPS y apuntar DNS del dominio.
4. Configurar despliegue con `.standards/scripts/init-deploy.sh --deploy-tool kamal|dokku|ssh` (`.standards/docs/DEPLOYMENT.md`). ❓ Este repo aún no tiene `Dockerfile` ni workflow de despliegue propio: por verificar/crear.
5. Comprobar `GET /health` en producción.
6. 🛠️ Crear app de Meta con WhatsApp, verificar empresa, superar App Review (vídeos: envío de mensaje y gestión de plantillas). Fuente: URL Tech Provider de §3. **Es el paso más lento**; plazo ❓.
7. 🛠️ Crear y enviar a aprobación las plantillas de WhatsApp (categoría *utility* para el aviso de llamada perdida). Máximo 100 plantillas/hora por cuenta (`docs/research/booking-providers.md §4`).
8. Claves de Deepgram, Google TTS y DeepSeek en `RECEPTIONIST_STT_API_KEY`, `RECEPTIONIST_TTS_CREDENTIALS`, `RECEPTIONIST_LLM_API_KEY`; definir `RECEPTIONIST_VOICE_MEDIA_STREAM_URL`.

---

## 6. Checklist de alta por cliente

Ver datos a pedir en [`datos-del-cliente.md`](datos-del-cliente.md).

| # | Paso | Hoy (✅ manual) | Tras 003–008 (🛠️) |
|---|---|---|---|
| 1 | Recoger datos del negocio | Manual | Manual |
| 2 | Elegir `contact_mode` (`ai_voice` / `whatsapp_followup`) | No existe (solo voz) | Campo YAML |
| 3 | Crear fichero de configuración | Editar `.env` (un solo negocio) | Copiar `config/tenants/example.yml` → `config/tenants/<id>.yml` |
| 4 | Secretos (API keys Cal.com/Calendly, token Meta) | — | Variables de entorno referenciadas por nombre (`api_key_env: CALENDAR_API_KEY_ACME`); si falta ⇒ la app no arranca |
| 5 | Número de voz (solo `ai_voice`) | Comprar en Twilio, apuntar su webhook de voz a este servicio | Igual + poner `voice.phone_number` en YAML (único entre clientes) |
| 6 | Número WhatsApp | — | Embedded Signup del cliente; anotar `whatsapp.phone_number_id` (único) |
| 7 | Calendario | Solo en memoria (no real) | Cliente crea cuenta Cal.com/Calendly, da API key, IDs de empleados (`staff`) |
| 8 | Formato de huecos | — | Página admin (005) con presets por país |
| 9 | Reiniciar el servicio | Sí | Sí (carga solo al arrancar) |
| 10 | Prueba de humo | Llamar al número, ver SMS al dueño y `/v1/reports/cost` | Llamada / WhatsApp de prueba; reserva visible en el calendario del cliente |
| 11 | Avisar al cliente | Manual | Manual |

### Esfuerzo estimado

Estimaciones propias, **no medidas** (❓ por validar con el primer cliente real):

| Tarea | Estimación |
|---|---|
| Despliegue inicial (VPS, dominio, TLS, voz) | ~1 día |
| Verificación Meta + App Review | depende de Meta; plazo ❓ |
| Alta de un cliente `ai_voice` (tras 003/004) | ~2–4 h (número, agente, YAML, prueba) |
| Alta de un cliente `whatsapp_followup` (tras 003/004/006) | ~1–2 h, más lo que tarde la migración del número WhatsApp |

---

## 7. Manual hoy vs tras specs 003–008

| Aspecto | Hoy | Tras 003–008 |
|---|---|---|
| Nº de clientes | 1 (`.env`) | N (un YAML cada uno) |
| Errores de configuración | — | La app se niega a arrancar indicando fichero y clave |
| Reservas reales | No (calendario en memoria) | Cal.com / Calendly |
| WhatsApp | No | Llamada perdida → WhatsApp, y entrante Cita/Reserva/Otro |
| Cambiar formato de huecos | — | Página admin, requiere reinicio |
| Secretos | `.env` | `.env` (nunca en YAML ni en la admin) |
| Pruebas con proveedores reales | No | E2E con sandboxes (008) |
| Documentación de flujos | Estos documentos | GitHub Wiki desde `docs/wiki/` (008) |

Relacionado: [`datos-del-cliente.md`](datos-del-cliente.md), [`casos-de-uso.md`](casos-de-uso.md), `docs/research/booking-providers.md`.


## Variables de entorno

Referencia de todas las variables `RECEPTIONIST_*` (fuentes: `app/core/config.py`, `config/tenants/example.yml`). Nunca se escriben valores en el YAML; el YAML solo guarda el *nombre* de la variable (`*_env`).

| Variable | Ámbito | Uso | Si falta |
|---|---|---|---|
| `RECEPTIONIST_WEBHOOK_SECRET` | Plataforma | Autentica los webhooks genéricos (`app/api/security.py`) | 503 `WEBHOOK_SECRET_NOT_CONFIGURED` |
| `RECEPTIONIST_TELEPHONY_AUTH_TOKEN` | Plataforma / `voice.selfhosted.telephony.auth_token_env` | Verifica `X-Twilio-Signature` (webhook de voz, `/dial-status`, handshake del media stream) | 503 `TELEPHONY_NOT_CONFIGURED` en `/v1/webhooks/twilio/voice` (números sin IA) y `/dial-status`; arranque falla (`TenantConfigError`) si el `auth_token_env` de un cliente la nombra |
| `RECEPTIONIST_TELEPHONY_ACCOUNT_SID` | `voice.selfhosted.telephony.account_sid_env` | Cuenta del proveedor de telefonía | Arranque falla (`TenantConfigError`, `app/core/tenant_loader.py`) si algún cliente con `voice.selfhosted` la referencia |
| `RECEPTIONIST_PUBLIC_BASE_URL` | Plataforma | Origen público contra el que firma Twilio | 503 `TELEPHONY_NOT_CONFIGURED` (mismos endpoints) |
| `RECEPTIONIST_MESSAGING_VERIFY_TOKEN` | Plataforma | Handshake de verificación del webhook de Meta | 503 `MESSAGING_NOT_CONFIGURED` |
| `RECEPTIONIST_MESSAGING_APP_SECRET` | Plataforma | Firma de todos los webhooks entrantes de Meta | 503 `MESSAGING_NOT_CONFIGURED` |
| `RECEPTIONIST_VOICE_MEDIA_STREAM_URL` | Plataforma | `wss://…` del servidor de media stream | Llamadas IA entrantes: 503 `MEDIA_STREAM_NOT_CONFIGURED`; handshake del media stream rechazado |
| `RECEPTIONIST_STT_API_KEY` | `voice.selfhosted.stt.api_key_env` | Clave del STT (Deepgram) | Arranque falla (`TenantConfigError`, `app/core/tenant_loader.py`) si algún cliente con `voice.selfhosted` la referencia |
| `RECEPTIONIST_LLM_API_KEY` | `voice.selfhosted.llm.api_key_env` | Clave del LLM (DeepSeek, o Groq) | Arranque falla (`TenantConfigError`, `app/core/tenant_loader.py`) si algún cliente con `voice.selfhosted` la referencia |
| `RECEPTIONIST_TTS_CREDENTIALS` | `voice.selfhosted.tts.credentials_env` | Credenciales del TTS (Google) | Arranque falla (`TenantConfigError`, `app/core/tenant_loader.py`) si algún cliente con `voice.selfhosted` la referencia |
| `RECEPTIONIST_DATABASE_URL` | Plataforma | Base de datos | Valor por defecto `sqlite:///./receptionist.db` |
| `RECEPTIONIST_TENANTS_DIR` | Plataforma | Carpeta de YAML de clientes | Valor por defecto `config/tenants` |
| `RECEPTIONIST_ADMIN_SESSION_SECRET` | Plataforma | Firma la cookie de sesión del panel admin | Arranque falla (`TenantConfigError`, `app/main.py`) si algún cliente tiene bloque `admin` |
| `RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS` | Plataforma | Días de retención del registro de mensajes (entero 1–365) | Valor por defecto 90 |

Variables por cliente con nombre libre (referenciadas vía `*_env` en el YAML): `calendar.api_key_env`, `whatsapp.access_token_env`, `admin.password_hash_env`, `voice.api_key_env`. Cualquier `*_env` que apunte a una variable vacía o ausente hace fallar el arranque (`_check_env_refs`, `app/core/tenant_loader.py`).

## Cambios incompatibles

| Spec | Cambio | Acción del operador |
|---|---|---|
| 005 | `display_format` solo acepta presets | Sustituir formatos libres por un preset |
| 005 | `max_options` limitado a 1–10 | Ajustar valores fuera de rango |
| 005 | Nueva `RECEPTIONIST_ADMIN_SESSION_SECRET` | Definirla si se usa el panel admin |
| 007 | Nueva `RECEPTIONIST_MESSAGING_APP_SECRET` (secreto de firma único de plataforma) | Definirla |
| 007 | Eliminado `whatsapp.app_secret_env` del YAML | Borrar la clave del YAML |
| 007 | Nueva `RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS` (1–365, defecto 90) | Opcional |
| 011 | La antigua variable de token específica de Twilio pasa a llamarse `RECEPTIONIST_TELEPHONY_AUTH_TOKEN` | Renombrar la variable |
| 011 | El antiguo código de error específico de Twilio pasa a ser `TELEPHONY_NOT_CONFIGURED` | Actualizar alertas/monitorización |
| 011 | Nueva `RECEPTIONIST_VOICE_MEDIA_STREAM_URL` | Definirla para voz IA |
| 011 | Python ≥ 3.11 obligatorio | Actualizar el host (ver `docs/adr/0002-python-311-floor.md`) |

Barge-in también mientras el LLM piensa: si el llamante habla antes de que la respuesta esté lista, se descarta esa respuesta pendiente y se envía un `clear` al stream de Twilio.

## Limitaciones conocidas de la voz

- **Fallo del TTS del aviso inicial**: si falla la locución del aviso (disclosure), se ignora lo que diga el llamante.
- **Firma del handshake de Twilio Media Streams** no verificada contra Twilio real.
- **Deepgram y Google TTS** nunca se han ejecutado contra los proveedores reales (solo pruebas con dobles).
| 012 | La antigua variable de verificación de webhook específica de Meta pasa a llamarse `RECEPTIONIST_MESSAGING_VERIFY_TOKEN` | Renombrar la variable (secretos, `.env`, GitHub) |
| 012 | La antigua variable de secreto de firma específica de Meta pasa a llamarse `RECEPTIONIST_MESSAGING_APP_SECRET` | Renombrar la variable (secretos, `.env`, GitHub) |
| 012 | El antiguo código de error específico de Meta pasa a ser `MESSAGING_NOT_CONFIGURED` | Actualizar alertas/monitorización |
| 012 | Nombres de ejemplo por cliente con rol (`CALENDAR_API_KEY_*`, `MESSAGING_ACCESS_TOKEN_*`) | Solo documentación; sus nombres reales son libres |
