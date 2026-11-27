# Casos de uso y flujos

**Última actualización:** 2026-11-25

> ✅ implementado hoy · 🛠️ planificado (spec indicada) · ❓ por verificar.
> Diagramas de flujo funcional: los nombres de endpoints nuevos de WhatsApp aún no existen.

| # | Caso | Estado | Fuente |
|---|---|---|---|
| 1 | Reserva por voz con IA | ✅ demo (calendario en memoria) · 🛠️ calendario real (004) y multi-tenant (003) | `docs/changes/001-*.md`, `README.md` |
| 1b | Emergencia / olor a gas | ✅ | `docs/changes/002-*.md` |
| 2 | Llamada perdida → WhatsApp → reserva | 🛠️ 006 | `specs/006-missed-call-whatsapp/00-informal.md` |
| 3 | WhatsApp entrante: Cita / Reserva | 🛠️ 007 | `specs/007-whatsapp-inbound-booking/00-informal.md` |
| 4 | WhatsApp entrante: Otro | 🛠️ 007 | ídem |
| 5 | Hueco ocupado entre medias | 🛠️ 004/006 | specs 004, 006 |
| 6 | Cliente responde "No" | 🛠️ 006 | spec 006 |
| 7 | Cliente (tenant) desconocido | 🛠️ 003 | spec 003 |
| 8 | Proveedor caído | ✅ en voz (fallo de reserva ⇒ promesa de rellamada + SMS) · 🛠️ reintentos/timeouts (004) | `docs/changes/001-*.md`, spec 004 |

---

## 1. Reserva por voz con IA (`ai_voice`) ✅/🛠️

Hoy: aviso bilingüe IA + grabación, el agente recoge datos, ofrece huecos, reserva, SMS resumen al dueño, registro de coste. Webhook autenticado con HMAC; sin secreto configurado ⇒ 503.

```mermaid
sequenceDiagram
    actor C as Cliente
    participant T as Twilio (número)
    participant V as Agente de voz (Pipecat)
    participant A as Backend
    participant K as Calendario
    actor D as Dueño
    C->>T: Llama
    T->>V: Conecta llamada
    V->>C: Aviso IA + grabación (EN/ES)
    V->>C: Pregunta nombre, teléfono, dirección, problema, urgencia, franja
    V->>A: POST /v1/calls/{id}/outcome
    A->>K: Huecos libres + reservar
    K-->>A: Reserva OK
    A-->>V: Hora reservada
    V->>C: Confirma cita
    V->>A: POST /v1/webhooks/voice/{vendor}/end-of-call (HMAC)
    A->>D: SMS resumen
    Note over A: Registra duración, idioma, resultado, coste
```

🛠️ 003: el backend identificará al negocio por el número llamado (`voice.phone_number`); hoy el webhook solo trae `call_id`. 🛠️ 004: `K` pasa de en memoria a Cal.com/Calendly.

### 1b. Emergencia ✅

Doble capa: el agente IA envía `urgency` y `gasLeakSuspected`; además palabras clave bilingües ("huele a gas", "gas leak", "inundación"…). Si hay gas: indicar salir de casa y llamar al 911 / compañía de gas. La cita y el SMS van marcados EMERGENCY.

---

## 2. Llamada perdida → WhatsApp → reserva (`whatsapp_followup`) 🛠️ 006

```mermaid
sequenceDiagram
    actor C as Cliente
    participant TEL as Telefonía (❓ proveedor)
    participant A as Backend
    participant M as Meta WhatsApp
    participant K as Cal.com / Calendly
    actor D as Dueño
    C->>TEL: Llama, nadie contesta
    TEL->>A: Evento llamada perdida
    A->>A: Idempotencia (una sola vez por llamada)
    A->>M: Plantilla utility + botón "Ver citas"
    M->>C: WhatsApp
    C->>M: Pulsa "Ver citas"
    M->>A: Webhook (X-Hub-Signature-256)
    A->>K: Huecos disponibles
    K-->>A: Huecos
    A->>M: Lista (≤ max_options, ≤ 10 filas)
    C->>M: Elige hueco
    M->>A: Webhook
    A->>M: Resumen (cuándo, dónde, con quién, precio) + Sí / No
    C->>M: Sí
    M->>A: Webhook
    A->>K: Crear reserva (idempotente)
    K-->>A: OK
    A->>M: Confirmación
    A->>D: Aviso de nueva reserva
```

Solo para tenants `whatsapp_followup`; los `ai_voice` nunca reciben esto.

---

## 3. WhatsApp entrante: Cita / Reserva 🛠️ 007

```mermaid
sequenceDiagram
    actor C as Cliente
    participant M as Meta WhatsApp
    participant A as Backend
    participant K as Calendario
    C->>M: "Hola, ¿tenéis hueco?"
    M->>A: Webhook (firma verificada; sin firma válida ⇒ rechazo)
    A->>M: Botones: Cita · Reserva · Otro
    C->>M: Cita (o Reserva, mismo flujo)
    M->>A: Webhook
    A->>K: Huecos
    A->>M: Lista de huecos
    Note over C,K: Continúa igual que el caso 2: elegir → Sí/No → reserva automática
```

Funciona en ambos modos de contacto.

---

## 4. WhatsApp entrante: Otro 🛠️ 007

```mermaid
sequenceDiagram
    actor C as Cliente
    participant M as Meta WhatsApp
    participant A as Backend
    actor D as Dueño
    C->>M: Mensaje
    M->>A: Webhook
    A->>M: Botones Cita · Reserva · Otro
    C->>M: Otro
    M->>A: Webhook
    A->>M: "El responsable te contestará"
    A->>A: Conversación en silencio
    C->>M: Más mensajes
    M->>A: Webhook
    A--xM: (no responde)
    D->>C: Contesta él mismo
    Note over A: Vuelve a responder tras 24 h de inactividad (por defecto conservador) o si el dueño lo reinicia
```

❓ Cómo lee el dueño los mensajes si el número está en Cloud API y no en la app: ver `datos-del-cliente.md §2`.

---

## 5. Hueco ocupado entre medias 🛠️ 004/006

```mermaid
sequenceDiagram
    actor C as Cliente
    participant A as Backend
    participant K as Calendario
    C->>A: Sí (hueco 10:30)
    A->>K: Crear reserva
    K-->>A: Hueco no disponible (Result de error, no excepción)
    A->>C: Disculpa + nueva lista de huecos
```

---

## 6. Cliente responde "No" 🛠️ 006

```mermaid
sequenceDiagram
    actor C as Cliente
    participant A as Backend
    participant K as Calendario
    A->>C: Resumen + Sí / No
    C->>A: No
    A->>K: Huecos actualizados
    A->>C: Vuelve a ofrecer lista
```

---

## 7. Tenant desconocido 🛠️ 003

```mermaid
sequenceDiagram
    participant P as Twilio / Meta
    participant A as Backend
    P->>A: Webhook con número / phone_number_id no configurado
    A->>A: Busca tenant (sin fallback a "default")
    A-->>P: 404 UNKNOWN_TENANT
    Note over A: Se registra en el log
```

Al arrancar: números/IDs duplicados entre tenants, YAML inválido, claves desconocidas o variable de entorno de secreto ausente ⇒ **la app no arranca** y dice qué fichero/clave falla.

---

## 8. Proveedor caído

### Voz ✅

```mermaid
sequenceDiagram
    actor C as Cliente
    participant V as Agente de voz (Pipecat)
    participant A as Backend
    participant K as Calendario
    actor D as Dueño
    V->>A: outcome
    A->>K: Reservar
    K--xA: Error / caído
    A-->>V: No reservado
    V->>C: "Alguien le devolverá la llamada"
    A->>D: SMS "NOT BOOKED - call back"
```

### WhatsApp / calendario 🛠️ 004

Timeouts + reintento con backoff hacia el proveedor; el cuerpo de error del proveedor **nunca** llega al cliente (mensaje genérico). Comportamiento exacto ante caída persistente en WhatsApp (¿avisar al dueño?): ❓ por definir en 004/006.

Relacionado: [`puesta-en-marcha.md`](puesta-en-marcha.md), [`datos-del-cliente.md`](datos-del-cliente.md). La spec 008 publicará estos flujos en la GitHub Wiki (`docs/wiki/`).
