# Configuración del tenant

Un fichero YAML por cliente en `config/tenants/<tenant_id>.yml`; `config/tenants/example.yml` documenta todas las claves. Los secretos se referencian por nombre de variable de entorno (claves `*_env`), nunca en el YAML. Ver [Puesta en marcha](Puesta-en-marcha).

| Clave | Descripción |
|---|---|
| `tenant_id` | Identificador; igual al nombre del fichero sin `.yml`. |
| `display_name` | Nombre comercial. |
| `timezone` | Zona horaria IANA. |
| `locale` | Idioma BCP-47 (`es-ES`). |
| `country` | País ISO-3166-1 alpha-2. |
| `contact_mode` | `ai_voice` o `whatsapp_followup`. |
| `owner_phone` | Teléfono E.164 del dueño (recibe avisos). |
| `calendar` | Proveedor (`in_memory`, `calcom`, `calendly`), `api_key_env` y `booking_email_domain`. |
| `whatsapp` | Proveedor, `phone_number_id`, plantillas y `access_token_env`. |
| `handoff` | `quiet_hours`, `transport` e `inbox_token_sha256` del traspaso «Otro». |
| `voice` | Voz IA: proveedor, número y bloque `selfhosted` (telefonía, STT, LLM, TTS). |
| `telephony` | Número que Twilio reenvía (necesario en `whatsapp_followup`). |
| `business` | Dirección y moneda opcionales. |
| `staff` | Lista con `name`, `provider_id`, `event_type_id`. |
| `slots` | `max_options`, `slot_length_minutes`, `booking_horizon_days`, `display_format`. |
| `plan` | `id`, minutos de voz y seguimientos de WhatsApp por mes. |
| `admin` | Opcional: `password_hash_env` activa la página de administración. |
