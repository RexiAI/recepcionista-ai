# Puesta en marcha

1. Clona el repositorio y ejecuta `uv sync --dev`.
2. Copia `config/tenants/example.yml` a `config/tenants/<cliente>.yml` y rellénalo ([Configuración del tenant](Configuracion-tenant)).
3. Define los secretos como variables de entorno con nombre de rol, por ejemplo `RECEPTIONIST_TELEPHONY_AUTH_TOKEN`, `RECEPTIONIST_MESSAGING_APP_SECRET`, `RECEPTIONIST_MESSAGING_ACCESS_TOKEN`, `RECEPTIONIST_CALENDAR_API_KEY`.
4. Arranca con `uv run uvicorn app.main:app` y comprueba `GET /health`.
5. Configura en Twilio el webhook de voz y en Meta el webhook de WhatsApp apuntando a la URL pública (`RECEPTIONIST_PUBLIC_BASE_URL`).
6. Despliegue en producción: `docs/runbooks/deploy.md` (Kamal sobre un VPS).

Para validar con proveedores reales, ver [Operaciones y pruebas E2E](Operaciones-y-pruebas-E2E). La guía completa del operador está en `docs/operations/puesta-en-marcha.md`.
