# Flujo: reserva en el calendario

Cada miembro del personal tiene su `event_type_id`. Los huecos se listan y se reservan por persona en Cal.com o Calendly.

```mermaid
sequenceDiagram
    participant S as Servicio
    participant G as Pasarela de calendario
    participant P as Cal.com o Calendly
    S->>G: Huecos libres (rango dentro del horizonte)
    G->>P: Consulta de huecos por tipo de evento
    P-->>G: Huecos
    G-->>S: Lista ordenada
    S->>G: Reservar hueco con datos del cliente
    G->>P: Crea la reserva (email sintético)
    alt Hueco ocupado
        P-->>G: Error de hueco ocupado
        G-->>S: Resultado SLOT_TAKEN (sin excepción)
    else Reserva creada
        P-->>G: Identificador de la reserva
        G-->>S: Ok con identificador
    end
```

- El email del asistente es sintético: `<dígitos>@<booking_email_domain>`.
- Calendly nunca recibe el teléfono del cliente (enviaría SMS); Cal.com lo recibe en las notas.
- Estado de la API gratuita de Cal.com: ver [Operaciones y pruebas E2E](Operaciones-y-pruebas-E2E).
