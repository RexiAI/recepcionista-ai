# Flujo: llamada perdida → WhatsApp

Si el dueño no contesta, Twilio avisa al webhook `POST /v1/webhooks/twilio/dial-status`. El servicio envía una plantilla de WhatsApp con el botón «Ver citas» y, tras la confirmación del cliente, reserva en el calendario. Ver también [Flujo de reserva](Flujo-reserva-calendario).

```mermaid
sequenceDiagram
    participant C as Cliente
    participant T as Twilio
    participant S as Servicio
    participant M as Meta WhatsApp
    participant K as Calendario
    C->>T: Llama al número del negocio
    T->>S: dial-status (no-answer) con X-Twilio-Signature
    S->>M: Plantilla con botón «Ver citas»
    M->>C: Mensaje de WhatsApp
    C->>M: Pulsa «Ver citas»
    M->>S: Webhook firmado (X-Hub-Signature-256)
    S->>K: Consulta huecos libres
    S->>M: Lista de huecos
    C->>M: Elige hueco y responde «Sí»
    M->>S: Webhook firmado
    S->>K: Reserva
    S->>M: Confirmación
```

- Una llamada repetida con el mismo `CallSid` no envía una segunda plantilla.
- Firma de Twilio inválida: 403. Firma de Meta inválida: 401.
- «No» vuelve a ofrecer huecos sin reservar.
