# Datos que debe entregar el cliente

**Última actualización:** 2026-11-25
**Uso:** checklist para la reunión de alta. Marca cada casilla antes de crear su configuración.

> ✅ existe hoy · 🛠️ planificado (specs 003–008) · ❓ por verificar.
> El YAML por cliente (`config/tenants/<id>.yml`) es 🛠️ spec 003; hoy solo existe `.env` de un único negocio.

---

## 1. Datos del negocio

- [ ] Nombre comercial (→ `display_name`)
- [ ] Identificador corto sin espacios (→ `tenant_id`, lo eliges tú)
- [ ] País (ISO-3166 alfa-2, p. ej. `ES`, `US`, `MX` → `country`)
- [ ] Idioma (BCP-47, p. ej. `es-ES`, `en-US` → `locale`)
- [ ] Zona horaria IANA (p. ej. `Europe/Madrid`, `America/New_York` → `timezone`)
- [ ] Dirección del local (aparece en la confirmación de WhatsApp: cuándo, dónde, con quién, precio — `specs/006-missed-call-whatsapp/00-informal.md`)
- [ ] Móvil del dueño para avisos (E.164, → `owner_phone`)

## 2. Teléfono y WhatsApp

- [ ] **Plan elegido** (`contact_mode`):
  - `ai_voice` (premium): la IA contesta las llamadas. Requiere número de voz (Twilio) conectado al agente de voz autoalojado (Pipecat).
  - `whatsapp_followup`: si nadie coge la llamada, el cliente recibe un WhatsApp con huecos.
  - Son excluyentes. En ambos casos se necesita WhatsApp (el flujo entrante de la spec 007 aplica a los dos). Fuente: `specs/003-tenant-yaml-config/00-informal.md`.
- [ ] Número de voz:
  - `ai_voice`: ¿número nuevo de Twilio o desvío desde su número actual? (desvío: ❓ por verificar operativa)
  - `whatsapp_followup`: el número al que llaman los clientes. Cómo se detecta la "llamada perdida" con el operador del cliente: ❓ por verificar (la spec 006 dice "evento missed-call/no-answer de telefonía", sin proveedor fijado).
- [ ] Número de WhatsApp para la Cloud API.

### ⚠️ Si el número ya se usa en WhatsApp o WhatsApp Business (app)

Según Meta (https://developers.facebook.com/docs/whatsapp/cloud-api/get-started/migrate-existing-whatsapp-number-to-a-business-account):

- Para usar en Cloud API un número que ya está en la app WhatsApp Business hay **dos opciones**:
  1. **Borrar la cuenta** de la app y registrar el número en Cloud API. Se **pierde el historial** y el número **no puede volver a usarse en la app** salvo que se desregistre de Cloud API. Tras borrar, puede tardar **hasta 3 minutos** en quedar disponible.
  2. Onboarding a través de un **partner que soporte "business app number onboarding"**: se pueden usar **la app y la API a la vez** y se conserva el historial.
- Si el número está en WhatsApp personal (no Business): borrar la cuenta, o pasarlo a WhatsApp Business app y luego usar un partner compatible.
- **Hacer copia de seguridad del chat antes** (Android/iOS, enlaces en la misma página).

Implicación para este producto: con Cloud API directa (decisión spec 003) **sin** ser partner compatible con coexistencia, el cliente tendría que elegir la opción 1. Que nosotros podamos ofrecer la opción 2 vía Embedded Signup: ❓ por verificar (doc: https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users). Importante para el caso **Otro** (spec 007): el dueño "lee y contesta en WhatsApp"; si el número deja de estar en la app, necesita otra herramienta para leer — ❓ por resolver.

Alternativa más simple: **un número nuevo** solo para el recepcionista.

## 3. Acceso Meta Business 🛠️

- [ ] El cliente tiene (o crea) un **Meta Business Portfolio**.
- [ ] Completa el **Embedded Signup** que le enviamos (v4; v2/v3 obsoletas desde 2026-10-15 — `docs/research/booking-providers.md §4`).
- [ ] Nos dejamos anotado el `phone_number_id` resultante.
- [ ] Límite inicial: 250 destinatarios únicos / 24 h por portfolio, ampliable con verificación de empresa (https://developers.facebook.com/documentation/business-messaging/whatsapp/messaging-limits.md). Suficiente para un pequeño negocio.

## 4. Calendario 🛠️ (spec 004)

- [ ] Proveedor: **Cal.com** (cloud free) o **Calendly**. Booksy **no** se soporta (sin API pública — `docs/research/booking-providers.md §1`).
- [ ] API key / token personal del cliente → se guarda en **variable de entorno**, nunca en YAML (p. ej. `CALENDAR_API_KEY_ACME`).
- [ ] Lista de **empleados reservables**: nombre + ID en el proveedor (→ `staff`).
- [ ] Tipos de evento / servicios configurados en su calendario.
- [ ] Limitaciones a avisar:
  - Calendly Free: 1 tipo de evento, 1 calendario ⇒ no vale para varios empleados/servicios (https://www.calendly.com/pricing).
  - Calendly: los eventos que requieren pago no se pueden reservar por API (https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-event-invitee.md).
  - Cal.com free: acceso API ❓ por verificar (spec 004, tarea 1).

## 5. Horario, servicios y precios

- [ ] Horario de apertura por día (se configura en su calendario).
- [ ] Servicios: nombre, duración, precio (el precio aparece en la confirmación de WhatsApp).
- [ ] Duración del hueco (→ `slots.slot_length_minutes`) y horizonte de reserva en días (→ `slots.booking_horizon_days`). Hoy existen como `RECEPTIONIST_SLOT_LENGTH_MINUTES=60` / `RECEPTIONIST_BOOKING_HORIZON_DAYS=7` (`.env.example`).
- [ ] Cuántas opciones mostrar (→ `slots.max_options`, máximo 10: límite de filas de lista WhatsApp — https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/interactive-list-messages.md).

## 6. Formato de los huecos 🛠️ (spec 005)

Elegir un preset o plantilla propia con `{staff} {time} {date} {weekday}`:

| Preset | Ejemplo |
|---|---|
| ES | `Juan 10:30 10/11/2026` |
| US | `Juan 10:30 AM 11/10/2026` |
| ISO | `Juan 2026-11-10 10:30` |
| MX/AR | `Juan 10:30 hs 10/11/2026` |

Fuente: `specs/005-admin-page/00-informal.md`. Ojo: el título de fila de una lista WhatsApp admite ≤ 24 caracteres (URL de listas arriba) — un formato largo puede no caber.

## 7. Consentimiento y aspectos legales

- [ ] **Aviso de IA y grabación** al inicio de cada llamada (✅ ya implementado, bilingüe; Florida exige consentimiento de todas las partes — `docs/changes/001-bilingual-demo-receptionist.md`). Para España/UE: requisitos concretos de aviso de grabación ❓ por verificar con asesoría.
- [ ] **RGPD (clientes UE)**: el negocio es responsable del tratamiento y tú encargado; firmar **contrato de encargo de tratamiento** (art. 28 RGPD) ❓ texto por preparar con asesoría. Subencargados a declarar: Deepgram, Google (TTS), DeepSeek, Twilio, Meta, Cal.com/Calendly, proveedor del VPS.
- [ ] Base legal para enviar WhatsApp tras una llamada perdida (plantilla iniciada por la empresa) ❓ por verificar con asesoría (opt-in exigido por Meta y por normativa local).
- [ ] Texto de privacidad a enlazar en mensajes ❓ por preparar.
- [ ] Llamadas salientes: **no** se hacen (riesgo TCPA, `docs/changes/001-...md`).

## 8. Ejemplo YAML (🛠️ spec 003 — formato orientativo)

Las claves salen de `specs/003-tenant-yaml-config/00-informal.md`; los nombres exactos de subclaves (`event_type_id`, `templates`, etc.) se fijarán al implementar 003/004/006 — **por verificar** contra `config/tenants/example.yml` cuando exista. Los proveedores `calcom`/`calendly`/`meta_cloud` solo se aceptarán cuando sus specs estén implementadas.

```yaml
# config/tenants/peluqueria-lola.yml  (gitignored — nunca secretos aquí)
tenant_id: peluqueria-lola
display_name: "Peluquería Lola"
timezone: Europe/Madrid
locale: es-ES
country: ES
owner_phone: "+34600000000"

contact_mode: whatsapp_followup        # o: ai_voice (premium, requiere sección voice)

whatsapp:                               # obligatorio en ambos modos
  provider: meta_cloud
  phone_number_id: "000000000000000"    # único entre clientes
  access_token_env: MESSAGING_ACCESS_TOKEN_PELUQUERIA_LOLA
  templates:
    missed_call: llamada_perdida_citas  # plantilla utility aprobada

# voice:                                # solo si contact_mode: ai_voice
#   provider: selfhosted
#   phone_number: "+34910000000"        # E.164, único entre clientes
#   selfhosted: ...                     # ver config/tenants/example.yml

calendar:
  provider: calcom                      # o calendly
  api_key_env: CALENDAR_API_KEY_PELUQUERIA_LOLA

staff:
  - name: Lola
    provider_id: "111111"
  - name: Juan
    provider_id: "222222"

slots:
  max_options: 8                        # ≤ 10 (límite lista WhatsApp)
  slot_length_minutes: 30
  booking_horizon_days: 7
  display_format: "{staff} {time} {date}"
```

Y en `.env` del servidor:

```bash
MESSAGING_ACCESS_TOKEN_PELUQUERIA_LOLA=...
CALENDAR_API_KEY_PELUQUERIA_LOLA=...
```

Relacionado: [`puesta-en-marcha.md`](puesta-en-marcha.md), [`casos-de-uso.md`](casos-de-uso.md).
