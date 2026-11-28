# Flujo: WhatsApp entrante (Cita / Reserva / Otro)

Cualquier texto que escribe un cliente recibe un menú con tres botones. Ver [configuración del tenant](Configuracion-tenant) para `handoff.quiet_hours`.

```mermaid
sequenceDiagram
    participant C as Cliente
    participant M as Meta WhatsApp
    participant S as Servicio
    participant D as Dueño
    C->>M: Escribe cualquier texto
    M->>S: Webhook firmado
    S->>M: Menú: Cita, Reserva, Otro
    C->>M: Pulsa «Cita» o «Reserva»
    M->>S: Webhook firmado
    S->>M: Lista de huecos
    C->>M: Elige hueco y «Sí»
    S->>M: Confirmación de la reserva
    C->>M: Pulsa «Otro»
    S->>M: Aviso de traspaso (una vez)
    S->>D: Aviso al dueño
    Note over S,C: Durante quiet_hours el bot no responde
```

«Cita» y «Reserva» siguen el mismo camino de [reserva](Flujo-reserva-calendario). Tras «Otro», el servicio guarda silencio durante `handoff.quiet_hours` horas.
