# Flujo: llamada de voz IA

Twilio llama a `POST /v1/webhooks/twilio/voice`; el servicio devuelve TwiML que abre un Media Stream hacia `/v1/voice/media-stream`, donde corre el pipeline Deepgram (STT), DeepSeek (LLM) y Google (TTS).

```mermaid
sequenceDiagram
    participant C as Llamante
    participant T as Twilio
    participant S as Servicio
    participant V as Deepgram, DeepSeek, Google
    C->>T: Llama al número de voz IA
    T->>S: Webhook de voz firmado
    S-->>T: TwiML con Connect y Stream
    T->>S: WebSocket media-stream (handshake firmado)
    S->>C: Aviso inicial (disclosure)
    C->>S: Audio del llamante
    S->>V: STT, luego LLM, luego TTS
    V-->>S: Audio de respuesta
    S->>C: Respuesta hablada
    T->>S: Fin de llamada
    S->>S: Registra minutos de uso
```

Sin minutos de voz disponibles la llamada se rechaza y el cliente recibe el seguimiento por WhatsApp ([flujo](Flujo-llamada-perdida-WhatsApp)).

## Limitaciones

- **Sin barge-in mientras el LLM piensa**: si el llamante habla mientras el LLM genera la respuesta, no se envía `clear` y no se interrumpe el audio.
- La firma del handshake de Twilio Media Streams solo se validaba con dobles; la prueba E2E en vivo la comprueba.
- Deepgram y Google TTS se validan en vivo con las pruebas `test_s011_ac_011_32..34` del E2E programado.
