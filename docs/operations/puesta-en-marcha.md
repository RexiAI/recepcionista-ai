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
| Adaptador de voz Retell (live) | ✅ | `README.md` |
| Adaptador de voz Vapi | ✅ solo stub (normaliza payloads, no conectado a tráfico real) | `README.md` |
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

**Conclusión honesta:** hoy el producto es una **demo de un solo negocio** con voz Retell. No puedes dar de alta varios clientes reales hasta que estén 003 (multi-tenant), 004 (calendario real) y, para WhatsApp, 006/007.

---

## 2. Arquitectura (objetivo tras 003–008)

```mermaid
flowchart LR
    subgraph Cliente final
        C[Cliente que llama / escribe]
    end
    subgraph Proveedores externos
        TW[Twilio<br/>número de voz]
        VA[Retell / Vapi<br/>agente de voz IA]
        META[Meta WhatsApp<br/>Cloud API]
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
    C -- WhatsApp --> META -- webhook X-Hub-Signature-256 🛠️ --> API
    API -- mensajes/plantillas 🛠️ --> META --> C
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
| **Dominio + TLS** | URL pública HTTPS para webhooks de Retell/Vapi y Meta | TLS por Let's Encrypt (Kamal/Dokku/certbot) | `.standards/docs/DEPLOYMENT.md` |
| **Meta Business Portfolio + app con caso de uso WhatsApp** 🛠️ | WhatsApp Cloud API directa (decisión spec 003) | Como Tech Provider: **verificación de empresa** + **App Review** con vídeos. Alta de clientes por **Embedded Signup v4** (v2/v3 obsoletas desde 2026-10-15) | https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-tech-providers.md · `docs/research/booking-providers.md §4` |
| **Retell AI** (o Vapi) | Agente de voz IA (plan `ai_voice`) | Pago por uso, $10 de crédito gratis | https://www.retellai.com/pricing |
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
| Retell, agente de voz | $0.07–$0.31 / min (ejemplo de la calculadora: $0.11/min) | https://www.retellai.com/pricing |
| Retell, infraestructura de voz | $0.055 / min (incluido en lo anterior) | https://www.retellai.com/pricing |
| Telefonía vía Retell/Twilio (EE. UU.) | $0.015 / min; sin cargo con SIP/telefonía propia | https://www.retellai.com/pricing |
| Número de teléfono Retell | $2.00 / mes (sin cargo con número propio) | https://www.retellai.com/pricing |
| Concurrencia | 20 llamadas simultáneas gratis; $8/concurrencia/mes extra | https://www.retellai.com/pricing |
| Número Twilio propio (305/786 Miami, o España) | ❓ por verificar | — |
| SMS Twilio al dueño | ❓ por verificar | — |
| Vapi | ❓ por verificar | — |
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
8. Cuenta Retell: crear agente bilingüe, apuntar su webhook a `https://<dominio>/v1/webhooks/voice/retell/end-of-call` con el secreto HMAC.

---

## 6. Checklist de alta por cliente

Ver datos a pedir en [`datos-del-cliente.md`](datos-del-cliente.md).

| # | Paso | Hoy (✅ manual) | Tras 003–008 (🛠️) |
|---|---|---|---|
| 1 | Recoger datos del negocio | Manual | Manual |
| 2 | Elegir `contact_mode` (`ai_voice` / `whatsapp_followup`) | No existe (solo voz) | Campo YAML |
| 3 | Crear fichero de configuración | Editar `.env` (un solo negocio) | Copiar `config/tenants/example.yml` → `config/tenants/<id>.yml` |
| 4 | Secretos (API keys Cal.com/Calendly, token Meta) | — | Variables de entorno referenciadas por nombre (`api_key_env: CALCOM_API_KEY_ACME`); si falta ⇒ la app no arranca |
| 5 | Número de voz (solo `ai_voice`) | Comprar en Twilio, conectar a Retell | Igual + poner `voice.phone_number` en YAML (único entre clientes) |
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
| Despliegue inicial (VPS, dominio, TLS, Retell) | ~1 día |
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
