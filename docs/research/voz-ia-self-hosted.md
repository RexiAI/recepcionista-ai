# Voz IA autoalojada — sustituir Retell/Vapi por agente propio sobre VPS

**Investigado:** 2026-11-25. **Moneda:** EUR. **Tipo de cambio:** 1 USD = 0,9122 EUR
(referencia BCE vía Frankfurter del 2026-11-24, la misma que usa
[`costes-y-precios.md`](costes-y-precios.md)) —
https://api.frankfurter.dev/v1/latest?base=USD&symbols=EUR

**Regla del documento:** toda cifra lleva URL. Lo que no se pudo confirmar contra
una fuente primaria se marca **❓ no verificado** y no debe cerrar una decisión sin
volver a comprobarlo.

**Contexto de partida:** Retell base = **0,1067 €/min**, Vapi 0,075–0,118 €/min
(desglose y fuentes en [`costes-y-precios.md`](costes-y-precios.md) §3). A 2.400
min/mes eso son **256 €/mes por cliente** solo en voz.

**Nota metodológica:** `websearch` devolvió HTTP 402 durante toda la sesión y
Firecrawl no tiene créditos. Todo lo que sigue viene de `webfetch` directo contra
la página del proveedor o contra el documento oficial (BOE, CNMC, GitHub, Hugging
Face), más DuckDuckGo HTML como sustituto de búsqueda. Ninguna cifra procede de un
resumen de terceros salvo donde se indica.

---

## 0. Resumen: la tabla de €/min

Tres arquitecturas, coste total de infraestructura dividido por minutos servidos.
Incluye telefonía (número + minutos), LLM, STT, TTS y servidores. **No** incluye
soporte humano ni alta.

| Arquitectura | 1 cliente 900 min | 1 cliente 2.400 min | 10 clientes × 2.400 (24.000) | 50 clientes × 2.400 (120.000) |
|---|---|---|---|---|
| **A. Todo CPU autoalojado** | 0,0397 €/min | **0,0161 €/min** | 0,0133 €/min | 0,0133 €/min |
| **B. Híbrido** (orquestación propia + STT/TTS API + DeepSeek) | 0,0365 €/min | **0,0223 €/min** | 0,0174 €/min | 0,0170 €/min |
| B′. Híbrido con voz premium (Cartesia) | 0,0439 €/min | 0,0501 €/min | 0,0452 €/min | 0,0448 €/min |
| **C. GPU autoalojada** (Hetzner GEX45) | 0,2629 €/min | 0,0998 €/min | **0,0131 €/min** | **0,0111 €/min** |
| *Retell (referencia actual)* | *0,1067 €/min* | *0,1067 €/min* | *0,1067 €/min* | *0,1067 €/min* |

Lectura:

1. **A y B cuestan prácticamente lo mismo a partir de 10 clientes** (0,013–0,017
   €/min). La diferencia a 2.400 min es 26 €/mes por cliente. Eso no paga el riesgo
   de calidad ni el trabajo de operar modelos.
2. **C solo gana por encima de ~24.000 min/mes agregados.** A volumen de MVP es 4,5×
   más caro que A y B.
3. **Todas están 6–10× por debajo de Retell.** El ahorro no está en elegir la
   arquitectura más barata, está en salir del precio por minuto de Retell.
4. **Con los precios objetivo (30–60 €/mes España, 600 $/mes EE. UU.) la arquitectura
   deja de ser la restricción.** A 30 €/mes no cabe **ni un minuto** de voz con
   ninguna de las tres: el fijo por cliente (10,65 €) ya supera el coste máximo
   admisible al 70 % de margen (9,00 €). Detalle y límites de plan en **§9**.

**Recomendación: B (híbrido)**, detalle en §7. Límites de plan en §9.4.

---

## 1. Frameworks de orquestación (open source)

| Framework | Licencia | Actividad | Telefonía | Barge-in | Notas |
|---|---|---|---|---|---|
| **Pipecat** | **BSD-2-Clause** | 17,4k ⭐, 15.962 commits | Serializers de primera clase para Twilio, Telnyx, Plivo, Vonage, Exotel, Genesys; transportes WebSocket/WebRTC/LiveKit | Sí — VAD (Silero) + cancelación de frame | **Trae servicio LLM de DeepSeek nativo**, y TTS de Piper, Kokoro y XTTS como plugins |
| **LiveKit Agents** | **Apache-2.0** (modelos de turn detection bajo *LiveKit Model License*) | 15,3k ⭐ | **LiveKit SIP propio** (Apache-2.0, bridge SIP↔WebRTC), dial-in y dial-out, DTMF, digest auth | Sí — *semantic turn detection* con transformer | Framework de tests integrado con *judges*, soporte MCP, dispatch de jobs |
| **Vocode** | MIT | 3,8k ⭐, **1 issue y 2 PRs abiertos** | Servidor de telefonía propio | Sí | **Efectivamente abandonado.** README pide maintainers |
| **Asterisk + AudioSocket** | GPLv2 (+excepción OpenSSL) | Maduro, 20+ años | El más completo del mercado (SIP, PRI, IAX) | A mano — hay que implementarlo | AudioSocket = TCP con PCM 16-bit 8 kHz mono + DTMF; hay librerías Go y Node |
| **Jambonz** | MIT | 652 commits, 25 ⭐ (API server) | Sí, carrier-grade | Sí | **Peso operativo alto**: MySQL + Redis + InfluxDB + Drachtio + FreeSWITCH/RTPengine |

Fuentes: https://github.com/pipecat-ai/pipecat ·
https://github.com/livekit/agents · https://github.com/vocodedev/vocode-core ·
https://github.com/livekit/sip · https://github.com/jambonz/jambonz-api-server ·
https://docs.asterisk.org/Configuration/Channel-Drivers/AudioSocket/

**Latencia.** No hay benchmark propio reproducible en esta investigación; los
comparativos que aparecen en búsqueda son de blogs de terceros sin metodología
publicada ⇒ **❓ no verificado**. Lo que sí es estructural y verificable:

- La latencia **no la decide el framework**, la deciden STT + LLM TTFT + TTS TTFA.
  El framework añade típicamente 30–80 ms de framing y colas.
- **LiveKit Agents** tiene ventaja estructural en calidad de turno (modelo semántico
  en vez de solo silencio), que es lo que más se nota subjetivamente en español,
  donde las pausas a mitad de frase son normales.
- **Pipecat** tiene ventaja en velocidad de integración: hay ejemplo funcional de
  Twilio y de Telnyx listo para correr.

**Recomendación de framework:** Pipecat para el MVP (BSD-2, DeepSeek ya integrado,
serializer de Twilio, y migrar a Kokoro/faster-whisper después es cambiar dos
clases). LiveKit Agents si se decide usar SIP propio barato (§2), porque entonces
LiveKit SIP resuelve la pata telefónica sin escribir nada.

---

## 2. Telefonía

### 2.1 Comparativa de números y minutos

| Proveedor | Número ES | Entrante ES | Saliente ES | Número MX | Entrante MX | Número US | Entrante US |
|---|---|---|---|---|---|---|---|
| **Zadarma** | **3,40 €/mes** (1,70 € anual); rango **400 comercial 9,00 €/mes** (3,00 € anual) | **0,00 €** | ❓ no publicado en HTML | ❓ | ❓ | ❓ | ❓ |
| **Twilio** | 5,50 $/mes (5,02 €) | ❓ **columna vacía en la página ES** | 0,0178 $/min local; **0,0486 $/min móvil desde EEE**; 0,1800 $ fuera EEE | 6,25 $/mes (5,70 €) | **0,0100 $/min** | 1,15 $/mes (1,05 €) | 0,0085 $/min |
| **Telnyx** | ❓ (price sheet es descarga) | 0,0032 $/min (SIP) + 0,002 $/min API | 0,005 $/min (SIP) + 0,002 $/min API | ❓ | ❓ | **1,00 $/mes** (0,91 €) | ídem |
| Vonage / DIDWW / Voxbone | ❓ no verificados en esta pasada | — | — | — | — | 0,90–1,00 $/mes (Vonage, dato de tabla de Telnyx) | — |

Fuentes: https://zadarma.com/en/tariffs/numbers/spain/ ·
https://www.twilio.com/en-us/voice/pricing/es ·
https://www.twilio.com/en-us/voice/pricing/mx ·
https://www.twilio.com/en-us/voice/pricing/us ·
https://telnyx.com/pricing/numbers · https://telnyx.com/pricing/voice-api

**Hallazgo principal: Zadarma es 3× más barato que Twilio en número español y el
minuto entrante es gratis.** Incluye 10 líneas concurrentes por número sin coste.
Es además el único proveedor revisado que **vende públicamente el rango 400**, que
es el único legal para llamadas comerciales salientes en España (§2.3).

**Coste oculto de Zadarma:** no ofrece nada equivalente a Twilio Media Streams. Para
usarlo hay que terminar el SIP en casa: **LiveKit SIP** o **Asterisk+AudioSocket**.
Eso son UDP 5060 + 10000–20000 públicos y un componente más que operar.

**Coste oculto de Twilio (España):** el minuto entrante español **no está publicado**
—la columna «To receive calls» de la página ES sale vacía, igual que el 2026-11-25 en
`costes-y-precios.md` §4.1. Usando la tarifa US como proxy (0,0085 $/min), 2.400 min
entrantes = 18,60 €/mes, más Media Streams 0,0044 $/min (9,62 €) más número (5,02 €)
= **≈33 €/mes de telefonía**, frente a **3,40 €** con Zadarma.

### 2.2 A quién se le paga el minuto según el camino

| Camino | Entrante | Media bidireccional | Número | Total @2.400 min |
|---|---|---|---|---|
| Twilio Media Streams | 0,0085 $/min ❓ proxy | 0,0044 $/min (0,0040 €) | 5,50 $ | ≈33 €/mes |
| Twilio SIP trunk → LiveKit SIP | 0,0085 $/min ❓ | 0,0040 $/min (SIP interface) | 5,50 $ | ≈29 €/mes |
| Zadarma SIP → LiveKit SIP | **0** | 0 (SIP propio) | 3,40 € | **≈3,40 €/mes** |
| Telnyx SIP → LiveKit SIP | 0,0032 $/min (0,0029 €) | 0 | 1,00 $ ❓ ES | ≈8 €/mes si el DID ES existe |

**Consecuencia:** a 2.400 min/cliente, la elección telefónica mueve 25–30 €/mes por
cliente, más que todo el variable de LLM+STT+TTS junto (33 €). Pero exige operar SIP.

### 2.3 Requisitos regulatorios españoles

- **Rango 400 obligatorio para llamadas comerciales salientes desde el 17 de octubre
  de 2026.** Resolución de 14 de abril de 2026 de la SETID, publicada en el BOE de 16
  de abril de 2026. Los números del rango NXY=400 se destinan **exclusivamente como
  origen de llamadas comerciales salientes, sin habilitación para recibir llamadas**.
  Los operadores pueden bloquear las que salgan de otra numeración.
  https://www.boe.es/buscar/pdf/2026/BOE-A-2026-8409-consolidado.pdf ·
  https://www.cnmc.es/sites/default/files/6752256.pdf ·
  https://digital.gob.es/content/dam/portal-mtdfp/comunicacion/comunicacion_setid/2026/10/2026-10-16/PR_Rango400_maq.pdf
- **Implicación directa para el producto:** un recepcionista que **solo recibe** no se
  ve afectado. Pero el aviso por WhatsApp de «llamada perdida» que devuelve la llamada,
  o cualquier recordatorio de cita por voz, **sí es llamada comercial saliente** y
  necesita número 400 además del número geográfico de entrada. Son **dos números por
  cliente**, no uno. Zadarma vende ambos (3,40 € + 9,00 €/mes = 12,40 €/mes).
- **Alta de número español:** Zadarma pide escritura de constitución de la empresa o
  DNI/pasaporte, y dirección completa en el país del número. Twilio pide además
  dirección dentro de la localidad del prefijo (DNI/NIF/NIE para persona física).
  https://www.twilio.com/en-us/guidelines/es/regulatory
- No se verificó en esta pasada el régimen de protección de datos (RGPD/LOPDGDD) para
  grabación de llamadas con IA ⇒ **❓ no verificado**; hay obligación de informar al
  inicio de la llamada y es un requisito de producto, no de infraestructura.

### 2.4 Detección de llamada perdida / no contestada (necesaria para el aviso de WhatsApp)

Es un requisito funcional, no un extra. Cuatro eventos distintos que hay que capturar
por separado:

| Evento | Cómo se detecta | Fuente |
|---|---|---|
| El llamante cuelga antes de que conteste la IA | Timeout de ring en el SIP/TwiML + cierre del WebSocket antes del primer turno | Twilio `<Dial>` `action` + `DialCallStatus` (`no-answer`, `busy`, `failed`, `canceled`) — https://www.twilio.com/docs/voice/twiml/dial |
| Fuera de horario | Regla de negocio en el enrutado, no en la telemetría | — |
| La IA falla / no hay STT / no hay LLM | Watchdog en el orquestador: sin primer token TTS en N s ⇒ colgar y marcar como perdida | Diseño propio |
| El llamante cuelga a mitad | `stop` de Media Streams / BYE de SIP | https://www.twilio.com/docs/voice/media-streams/websocket-messages |
| Buzón de voz en saliente | Answering Machine Detection, **0,0075 $/llamada** | https://www.twilio.com/en-us/voice/pricing/es |

Nota de diseño: con la IA contestando, «llamada perdida» ya no significa «nadie
contestó», significa «no se pudo atender». El aviso de WhatsApp debe dispararse con
los cuatro casos, no solo con el timeout.

---

## 3. STT (reconocimiento de voz)

### 3.1 Autoalojado

| Motor | Licencia | Latencia en CPU | Latencia en GPU | Calidad ES |
|---|---|---|---|---|
| **faster-whisper** (CTranslate2) | MIT (código y pesos) | small int8: **13 min de audio en 102 s** con 8 hilos en i7-12700K = **7,6× tiempo real**; medium/large en CPU no son viables en streaming | large-v3 fp16: 13 min en 63 s (RTX 3070 Ti) | La referencia. large-v3 es el mejor WER multilenguaje abierto |
| **whisper.cpp** | MIT | small fp32: 13 min en 125 s (OpenVINO: 105 s) | large-v2 fp16 + flash attention: 13 min en 65 s | Equivalente a Whisper, misma arquitectura |
| **Vosk** | Apache-2.0 | **Streaming nativo, «zero-latency»**, modelos de 50 MB | No necesita GPU | Modelos pequeños; WER notablemente peor que Whisper en habla espontánea |

Fuentes: https://github.com/SYSTRAN/faster-whisper (tablas de benchmark propias) ·
https://github.com/alphacep/vosk-api

**El problema real de Whisper en teléfono no es el WER, es que no es streaming.**
Whisper es un modelo de utterance completa. Para voz en vivo hay que trocear en
ventanas de 1–3 s o usar `whisper_streaming`, y eso añade 300–800 ms de latencia
sobre el propio tiempo de inferencia. Vosk sí es streaming real, pero su precisión
en español espontáneo con ruido de teléfono es inferior.

**Estimación de coste CPU por llamada concurrente (propia, no medida):** small int8
a 8 hilos consume ~1 hilo por stream en tiempo real (8 hilos / 7,6× RT). Es decir
**≈1 vCPU por llamada concurrente** con small; ~2 con medium. **❓ no verificado con
medición propia.**

### 3.2 API baratas

| Proveedor / modelo | Precio | €/min | Streaming | Notas |
|---|---|---|---|---|
| **Groq** `whisper-large-v3-turbo` | **0,04 $/hora** | **0,00061** | ❌ **no** — endpoint de fichero (`/audio/transcriptions`) | **Mínimo facturable 10 s por petición**: 12 turnos = 120 s facturados en una llamada de 3 min |
| Groq `whisper-large-v3` | 0,111 $/hora | 0,00168 | ❌ | WER 10,3 % vs 12 % del turbo (su propia tabla) |
| **DeepSeek ASR** | 0,116 $/hora (promo 0,058) | **0,00176** (0,00088 promo) | ❓ | API propia de DeepSeek, sin documentar streaming |
| **AssemblyAI** Realtime-Agent | 0,45 $/hora | **0,00684** | ✅ | Factura **duración de sesión**, no de audio: cerrar el WebSocket al colgar |
| **Deepgram** Nova-3 monolingüe | 0,0048 $/min | **0,00438** | ✅ | Precio promocional (antes 0,0077) |
| **Deepgram** Nova-3 **multilingual** | 0,0058 $/min | **0,00529** | ✅ | El que hace falta para ES+EN en la misma llamada |
| Deepgram Flux multilingual | 0,0078 $/min | 0,00712 | ✅ | Orientado a agentes de voz |

Fuentes: https://console.groq.com/docs/speech-to-text · https://deepgram.com/pricing ·
https://www.assemblyai.com/pricing · https://api-docs.deepseek.com/quick_start/pricing

**Groq es 8× más barato que Deepgram y no sirve para esto.** El endpoint es batch, no
streaming: cada turno espera a que el llamante pare de hablar, sube el audio, espera
la transcripción completa. En una llamada eso son 500–1.500 ms por turno, encima del
mínimo facturable de 10 s. Sirve para transcribir la grabación **después** de la
llamada (para el resumen al dueño), no para el bucle en vivo.

**Coste del STT como fracción del minuto:** con Deepgram multilingual, 0,0053 €/min
sobre un objetivo de 0,022 €/min total es el 24 %. Es la partida más grande después
de la telefonía, y por eso es la primera que conviene mover a GPU cuando haya volumen.

---

## 4. TTS (síntesis de voz)

### 4.1 Autoalojado

| Motor | Licencia | CPU en tiempo real | Calidad ES | Veredicto |
|---|---|---|---|---|
| **Piper** (`rhasspy/piper`) | **MIT** pero **archivado el 2025-10-06** | Sí, es su razón de ser | Voces `es_ES`/`es_MX` decentes, planas emocionalmente | ⚠️ Archivado |
| **Piper 1** (`OHF-Voice/piper1-gpl`) | **GPL-3.0** ⚠️ | Sí | Igual | ⚠️ **GPL en un SaaS** |
| **Kokoro-82M** | **Apache-2.0** (código y pesos) | 82 M de parámetros; ❓ RTF exacto en CPU no medido | 54 voces, incluye español (`lang_code='e'`) | ✅ La opción limpia |
| **XTTS-v2** (Coqui) | **Coqui Public Model License — no comercial** ❌ | No: prefiere GPU | Muy buena, clonación con 6 s | ❌ **Inutilizable comercialmente sin licencia** |
| **F5-TTS** | MIT (código); pesos con licencia propia ❓ | No, GPU | Clonación buena | Solo si se va a GPU |

Fuentes: https://github.com/rhasspy/piper (archivado, «Development has moved») ·
https://github.com/OHF-Voice/piper1-gpl (GPL-3.0) ·
https://github.com/hexgrad/kokoro · https://huggingface.co/coqui/XTTS-v2
(«License: coqui-public-model-license») · https://github.com/coqui-ai/TTS (MPL-2.0)

**Dos trampas de licencia que hay que resolver antes de escribir código:**

1. **Piper pasó de MIT a GPL-3.0.** El repo histórico está archivado y el sucesor es
   GPL-3.0. Enlazarlo en proceso dentro de un servicio SaaS propietario es un problema
   de licencia. Mitigación razonable: ejecutarlo **como proceso separado por HTTP**
   (tiene servidor HTTP propio), que se parece más a «programas separados que se
   comunican» que a un derivado — pero **esto es interpretación, no asesoría legal** ❓.
   Alternativa sin ambigüedad: **Kokoro, Apache-2.0**.
2. **Las voces de Piper tienen licencias individuales** (`docs/LICENSING.md` del repo
   piper1-gpl): algunas son no comerciales. Hay que auditar voz por voz, no solo el
   motor.

**Coste marginal autoalojado: 0 €/min.** El coste es la CPU (0,1–0,3 vCPU por stream)
y la calidad. Kokoro a 82 M de parámetros es de los pocos modelos que caben en CPU
con calidad aceptable; ❓ el RTF exacto en un CPX22 no está medido.

### 4.2 API

| Proveedor / modelo | Precio | €/min de llamada* | Notas |
|---|---|---|---|
| **Google** WaveNet / Standard | 4 $/1M caracteres | **0,0016** | Suena a 2019 |
| **Google** Neural2 | 16 $/1M caracteres | **0,0066** | Base sólida, 1M caracteres gratis/mes |
| **Google** Chirp 3 HD | 30 $/1M caracteres | **0,0123** | 1M caracteres gratis/mes; voces `es-ES`, `es-US` |
| **Google** Gemini 3.8 Flash TTS (preview) | 0,50 $/1M tokens texto + 9 $/1M tokens audio | ❓ | 25 tokens audio/segundo de audio |
| **DeepSeek TTS** | 0,45 $/10k caracteres (0,225 promo) | 0,0185 | Caro para lo que ofrece |
| **Cartesia** Sonic-3.6 | 100k créditos Pro = 5 $ ≈ 133 min | **0,0343** | TTFA muy bajo, calidad conversacional alta |
| **ElevenLabs** Flash (0,5 créditos/car.) | Pro 99 $ / 600k créditos ≈ 2.667 min | **0,0339** | Excedente listado 0,17 $/min; Business anuncia «desde 5 ¢/min» |
| **Azure** Neural | ❓ **la página devuelve `$-`**, precios no están en el HTML estático | ❓ | 0,5 M caracteres gratis/mes en F0 |
| **Twilio** `<Say>` Neural | 0,0032 $/100 caracteres | 0,0144 | Solo si ya se usa TwiML |

\* Supuesto: **450 caracteres de habla del agente por minuto de llamada** (≈900
car./min de habla × 50 % de turno). Es una estimación propia, no medida.

Fuentes: https://cloud.google.com/text-to-speech/pricing · https://cartesia.ai/pricing ·
https://elevenlabs.io/pricing ·
https://azure.microsoft.com/en-us/pricing/details/cognitive-services/speech-services/ ·
https://api-docs.deepseek.com/quick_start/pricing

**Google Neural2 a 0,0066 €/min es la mejor relación calidad/precio del cuadro.**
Cartesia y ElevenLabs cuestan 5× más y su ventaja es emocional/latencia, no
inteligibilidad. Chirp 3 HD a 0,0123 €/min es el escalón intermedio razonable si la
voz es parte del producto (y tiene 1M de caracteres gratis al mes, que cubre ~2.200
min de habla).

---

## 5. DeepSeek como LLM

### 5.1 Precio (oficial, 2026-11-25)

| Modelo | Entrada cache-hit | Entrada cache-miss | Salida | Concurrencia |
|---|---|---|---|---|
| **`deepseek-flash`** (V4.1-Flash-1017), off-peak | 0,003 $/1M | **0,15 $/1M** | **0,60 $/1M** | **2.500** |
| `deepseek-flash`, peak | 0,006 $ | 0,30 $ | 1,20 $ | 2.500 |
| `deepseek-v4-pro`, off-peak | 0,022 $ | 0,66 $ | 1,98 $ | 500 |

Peak = 01:00–04:00 y 06:00–10:00 UTC de lunes a viernes (horas punta chinas). El
resto, incluidos fines de semana, es off-peak. Off-peak es exactamente la mitad de
peak.
https://api-docs.deepseek.com/quick_start/pricing

### 5.2 Function calling

Soportado en `deepseek-flash` y `deepseek-v4-pro`, tanto en modo pensamiento como sin
él, con formato OpenAI (`tools` / `tool_calls`) y un **modo `strict` (beta)** que
obliga al modelo a cumplir el JSON Schema — requiere `base_url=.../beta` y
`strict: true` por función. `object` exige `additionalProperties: false` y todas las
propiedades en `required`.
https://api-docs.deepseek.com/guides/tool_calls

Para reservar cita esto importa: con `strict` el esquema de `book_appointment(fecha,
hora, servicio, nombre, telefono)` deja de poder devolver JSON malformado, que es el
fallo más caro en un agente de voz (reintento = 2 s de silencio).

### 5.3 Tokens por minuto de llamada (modelo propio)

Supuestos: llamada de 3 min, 12 turnos del agente, system prompt + esquemas de tools
+ config del tenant ≈ 1.200 tokens estables al principio (cacheables), historial
creciendo ~120 tokens por turno, salida ~90 tokens por turno (respuesta hablada corta
+ JSON de tool call).

| Concepto | Tokens/llamada | Coste off-peak |
|---|---|---|
| Entrada cache-hit (prefijo estable) | ~14.400 | 0,0000432 $ |
| Entrada cache-miss (historial) | ~9.840 | 0,001476 $ |
| Salida | ~1.080 | 0,000648 $ |
| **Total** | ~25.300 | **0,00217 $ ≈ 0,00198 €** |

⇒ **≈0,00066 €/min de llamada**. Incluso cuadruplicando por prompts largos y horas
peak se queda en **0,002 €/min**. Es el 9 % del coste híbrido y el ruido contable del
total.

**Consecuencia estratégica:** el LLM no es la palanca de coste. Optimizar DeepSeek no
mueve la aguja; la mueven telefonía y STT.

### 5.4 Latencia / TTFT — el riesgo real

DeepSeek **no publica TTFT ni tokens/s** en su documentación de precios ni en la de
rate limits. Cualquier cifra que circule es de terceros ⇒ **❓ no verificado**.

Lo que sí es verificable y preocupante: DeepSeek V4.1-Flash tiene **modo pensamiento
activado por defecto** («Supports both non-thinking and thinking (default) modes»,
https://api-docs.deepseek.com/quick_start/pricing). Si no se desactiva explícitamente
(`extra_body={"thinking": {"type": "disabled"}}`, como hace su propio ejemplo de tool
calls), el modelo razona antes de responder y el primer token llega tarde para voz.

**Mitigaciones obligatorias en el MVP:**
1. `thinking: disabled` en todas las llamadas del bucle de voz.
2. Streaming de tokens con corte por primera frase → empezar el TTS antes de que el
   LLM termine.
3. Prompt corto + prefijo estable para maximizar cache-hit.
4. Respuestas de relleno pregrabadas («vale, déjame mirar…») para cubrir el hueco.
5. **Plan B de latencia:** si el TTFT medido supera ~800 ms de p50, enrutar el bucle
   de voz a un modelo de inferencia rápida (Groq/Cerebras) y dejar DeepSeek para el
   resumen posterior a la llamada y para el agente de WhatsApp, donde la latencia no
   se nota. Esto no cambia la arquitectura, solo una clase.

### 5.5 Presupuesto de latencia objetivo

| Etapa | Objetivo | Realidad esperada |
|---|---|---|
| VAD fin de turno (Silero) | 250 ms | Configurable; bajar de 250 ms corta al cliente |
| STT final (Deepgram streaming) | 200 ms | 150–300 ms |
| LLM TTFT (DeepSeek, thinking off) | 400 ms | **❓ el riesgo del proyecto** |
| TTS TTFA (Google streaming) | 250 ms | 200–400 ms |
| Red VPS ↔ telefonía | 60 ms | 20–60 ms en EU |
| **Total percibido** | **~1,2 s** | 1,2–1,8 s realista |

Referencia de mercado para voz conversacional natural: 800 ms–1,2 s. **El MVP va a
quedar algo por encima**; el plan de relleno pregrabado no es un adorno, es lo que
hace que 1,5 s se sienta como 0,9 s.

---

## 6. Dimensionado de VPS y llamadas concurrentes

### 6.1 Precios verificados

| Instancia | vCPU | RAM | €/mes (HEL1, sin IVA) | vCPU dedicada |
|---|---|---|---|---|
| CPX22 | 2 (AMD compartida) | 4 GB | **16,99** | No |
| CPX32 | 4 | 8 GB | **30,49** | No |
| CPX42 | 8 | 16 GB | **59,49** | No |
| CCX13 | 2 | 8 GB | 36,99 | **Sí** |
| CCX23 | 4 | 16 GB | 73,49 | **Sí** |
| CCX33 | 8 | 32 GB | 117,99 | **Sí** |
| **GEX45** (RTX PRO 4000 Blackwell, 24 GB) | 14 cores i5-13500 | 64 GB | **214,00 + 209,00 de alta** | Dedicada |
| GEX63 (RTX PRO 6000, 96 GB) | 20 | 128 GB | 999,00 + 999,00 alta | Dedicada |

https://www.hetzner.com/cloud/regular-performance/ ·
https://www.hetzner.com/cloud/general-purpose/ ·
https://www.hetzner.com/dedicated-rootserver/matrix-gpu/

Alternativa GPU por horas, sin alta: Runpod L4 24 GB **0,69 $/h** Secure (0,44 $
Community) → 730 h = 321 $/mes ≈ **293 €/mes**; RTX 4090 0,89 $/h ≈ 592 $/mes ≈ 540
€/mes. https://www.runpod.io/pricing

### 6.2 Llamadas concurrentes por instancia (estimación propia, ❓ no medida)

| Arquitectura | vCPU por llamada concurrente | CPX32 (4 vCPU) | CPX42 (8) | GEX45 |
|---|---|---|---|---|
| **A. Todo CPU** (faster-whisper small int8 + Piper/Kokoro + Pipecat) | ~1,3–1,5 | **2–3** | 5–6 | n/a |
| A′. Todo CPU con `medium` int8 | ~2,3 | 1–2 | 3 | n/a |
| **B. Híbrido** (solo orquestación + streaming) | ~0,15 | 20+ | 40+ | n/a |
| **C. GPU** (large-v3 + Kokoro) | ~0,08 GPU | n/a | n/a | **10–15** |

Contraste con la demanda real, ya calculada en `costes-y-precios.md` §3.3: 800
llamadas/mes en 26 días × 8 h ≈ 3,8 llamadas/hora de media; con picos de 10× y 3 min
de duración, **~2 concurrentes**.

⇒ **Un CPX32 (30,49 €/mes) cubre la arquitectura A para un cliente de 2.400 min.**
Un CPX22 (16,99 €) cubre la arquitectura B con muchísimo margen. **No hace falta GPU
para ningún escenario de MVP.**

**Advertencia sobre el CPU compartido:** CPX22/CPX32 comparten núcleos («shared
resources... you can expect about 300–500 Mbits», y en CPU lo mismo aplica). Un
faster-whisper que necesita 1 vCPU en tiempo real sobre un vecino ruidoso produce
caídas de turno. Para producción con STT autoalojado hay que ir a **CCX** (vCPU
dedicada). Para arquitectura B (solo orquestación) CPX sobra.

---

## 7. Las tres arquitecturas, con números

### A. Todo CPU autoalojado — el más barato en teoría

`Pipecat + faster-whisper small/medium int8 + Kokoro (Apache-2.0) + DeepSeek + Zadarma SIP→LiveKit SIP`

| Escenario | Servidores | Números | LLM | **Total/mes** | **€/min** |
|---|---|---|---|---|---|
| 1 cliente, 900 min | 1× CPX32 = 30,49 | 3,40 | 1,80 | **35,69** | **0,0397** |
| 1 cliente, 2.400 min | 1× CPX32 = 30,49 | 3,40 | 4,80 | **38,69** | **0,0161** |
| 10 × 900 (9.000) | 2× CPX32 = 60,98 | 34,00 | 18,00 | **112,98** | **0,0126** |
| 10 × 2.400 (24.000) | 4× CPX42 = 237,96 | 34,00 | 48,00 | **319,96** | **0,0133** |
| 50 × 900 (45.000) | 8× CPX42 = 475,92 | 170,00 | 90,00 | **735,92** | **0,0164** |
| 50 × 2.400 (120.000) | 20× CPX42 = 1.189,80 | 170,00 | 240,00 | **1.599,80** | **0,0133** |

**Latencia:** 1,6–2,4 s (Whisper no streaming añade 300–800 ms). **Riesgo de calidad:**
alto en tres frentes — WER de `small` en español telefónico, prosodia plana de Kokoro,
y sensibilidad al vecino ruidoso en CPU compartida.

### B. Híbrido — orquestación propia, STT/TTS de API

`Pipecat + Deepgram Nova-3 multilingual + Google Neural2 + DeepSeek + Zadarma SIP`
Variable: 0,00529 (STT) + 0,00656 (TTS) + 0,00198 (LLM) = **0,01383 €/min**

| Escenario | Servidores | Números | Variable | **Total/mes** | **€/min** |
|---|---|---|---|---|---|
| 1 cliente, 900 min | CPX22 = 16,99 | 3,40 | 12,45 | **32,84** | **0,0365** |
| 1 cliente, 2.400 min | CPX22 = 16,99 | 3,40 | 33,19 | **53,58** | **0,0223** |
| 10 × 900 (9.000) | 2× CPX22 = 33,98 | 34,00 | 124,47 | **192,45** | **0,0214** |
| 10 × 2.400 (24.000) | 3× CPX22 = 50,97 | 34,00 | 331,92 | **416,89** | **0,0174** |
| 50 × 900 (45.000) | 5× CPX22 = 84,95 | 170,00 | 622,35 | **877,30** | **0,0195** |
| 50 × 2.400 (120.000) | 12× CPX22 = 203,88 | 170,00 | 1.659,60 | **2.033,48** | **0,0169** |

**B′ con Cartesia** (misma estructura, TTS 0,0343 en vez de 0,00656): 0,0439 €/min a
900 min, **0,0501 €/min a 2.400 min**, 0,0448 €/min a 50 clientes.

**Latencia:** 1,2–1,8 s. **Riesgo de calidad:** bajo en STT/TTS (proveedores
gestionados), medio en LLM (TTFT de DeepSeek, §5.4).

### C. GPU autoalojada

`Pipecat + faster-whisper large-v3 + Kokoro/XTTS + DeepSeek + Zadarma SIP + GEX45`
Se amortiza el alta de 209 € a 12 meses (+17,42 €/mes) ⇒ 231,42 €/mes por servidor.

| Escenario | Servidores | Números | LLM | **Total/mes** | **€/min** |
|---|---|---|---|---|---|
| 1 cliente, 900 min | 1× GEX45 = 231,42 | 3,40 | 1,80 | **236,62** | **0,2629** |
| 1 cliente, 2.400 min | 1× GEX45 = 231,42 | 3,40 | 4,80 | **239,62** | **0,0998** |
| 10 × 900 (9.000) | 1× GEX45 | 34,00 | 18,00 | **283,42** | **0,0315** |
| 10 × 2.400 (24.000) | 1× GEX45 | 34,00 | 48,00 | **313,42** | **0,0131** |
| 50 × 900 (45.000) | 2× GEX45 = 462,84 | 170,00 | 90,00 | **722,84** | **0,0161** |
| 50 × 2.400 (120.000) | 4× GEX45 = 925,68 | 170,00 | 240,00 | **1.335,68** | **0,0111** |

**Latencia:** 0,9–1,4 s (la mejor). **Riesgo:** coste fijo brutal a volumen bajo,
alta de 209 € por servidor, y un único punto de fallo por caja (un GEX45 caído deja
sin servicio a 10 clientes).

---

## 8. Recomendación

**Arquitectura B (híbrida) para el MVP de prueba, en un CPX32, con Twilio Media
Streams primero y Zadarma + LiveKit SIP como paso 2.**

### Por qué B y no A

| Criterio | A (CPU) | B (híbrido) | Ganador |
|---|---|---|---|
| €/min @2.400 min | 0,0161 | 0,0223 | A por 26 €/mes |
| Latencia percibida | 1,6–2,4 s | 1,2–1,8 s | **B** |
| WER español telefónico | El de `small` | El de Nova-3 multi | **B** |
| Naturaleza de la voz | Kokoro plano | Neural2 natural | **B** |
| Trabajo de operación | Modelos, GPL de Piper, tuning | Casi ninguno | **B** |
| Riesgo de licencia | GPL-3.0 en Piper / voces no comerciales | Ninguno | **B** |
| Riesgo de vecino ruidoso | Alto (1 vCPU/llamada) | Nulo (0,15 vCPU/llamada) | **B** |

26 €/mes por cliente no compran ninguno de esos seis riesgos. **A solo tiene sentido
si el margen es tan ajustado que 26 €/mes decide el negocio**, y no es el caso: el
plan Voz Heavy se vende a 929 €.

### Coste del MVP frente a Retell

| | Retell base | Arquitectura B |
|---|---|---|
| 2.400 min/mes | 0,1067 €/min = **256,08 €** | **53,58 €** |
| Margen del plan Voz Heavy (929 €) | 71,5 % | **94,2 %** |
| Ahorro | — | **202,50 €/mes por cliente (−79 %)** |

### Por qué Twilio Media Streams primero y no Zadarma

Zadarma ahorra ~30 €/mes por cliente, pero exige terminar SIP en casa (LiveKit SIP o
Asterisk+AudioSocket): UDP público, componente extra, y un modo de fallo nuevo. Para
una prueba de MVP el orden correcto es:

1. **Semana 1–2:** Twilio Media Streams. Cero infraestructura SIP. Barge-in resuelto
   con el mensaje `clear` de Twilio, que vacía el buffer de audio en curso
   (https://www.twilio.com/docs/voice/media-streams/websocket-messages). Formato
   `audio/x-mulaw`, 8 kHz, mono, base64.
2. **Cuando el producto valide:** migrar a Zadarma DID + LiveKit SIP. El cambio es de
   transporte en Pipecat (serializer de Twilio → transporte LiveKit), no de lógica.
3. **Cuando el volumen pase de ~24.000 min/mes agregados:** mover STT a faster-whisper
   en GPU y TTS a Kokoro. Entonces C empieza a ganar (0,0111 €/min a 120.000 min).

### Cambios concretos frente a Retell

| Decisión | Elección | Alternativa si falla |
|---|---|---|
| Orquestador | **Pipecat** (BSD-2) | LiveKit Agents si se adopta SIP propio |
| LLM | **DeepSeek `deepseek-flash`, `thinking: disabled`** | Groq/Cerebras si TTFT > 800 ms |
| STT | **Deepgram Nova-3 multilingual** | DeepSeek ASR (más barato, streaming ❓) |
| TTS | **Google Neural2** | Chirp 3 HD si la voz vende; Cartesia si es premium |
| Telefonía MVP | **Twilio Media Streams** | Zadarma + LiveKit SIP (paso 2) |
| Servidor | **CPX32** (30,49 €) | CPX22 (16,99 €) sobra para B |

### Lo que hay que medir antes de comprometerse

1. **TTFT de DeepSeek `deepseek-flash` con `thinking: disabled`, desde un VPS en
   Helsinki, con el prompt real.** Es el número que decide si B es viable o si hay que
   enrutar el bucle de voz a otro modelo. Nadie lo publica; hay que medirlo.
2. **Latencia de ida y vuelta completa** con Twilio Media Streams → Helsinki →
   Deepgram → DeepSeek → Google. Objetivo p50 < 1,5 s.
3. **WER de Nova-3 multilingual en español de España con ruido de teléfono y nombres
   propios de salón de belleza.** El error en nombres y horas es el que rompe la
   reserva, no el WER global.
4. **Coste real de caracteres TTS**: el supuesto de 450 car./min de llamada es una
   estimación; medirlo con una llamada real.

---

## 9. Viabilidad con precios objetivo

**Precios objetivo fijados por el negocio:** Miami/EE. UU. **600 $/mes** por cliente;
Salamanca/España **30–60 €/mes**. Esta sección responde a una sola pregunta: con esos
ingresos, **cuántos minutos de voz al mes caben por cliente sin bajar del 70 % de
margen bruto**.

### 9.1 Regla de cálculo

Margen bruto ≥ 70 % ⇒ **coste total ≤ 30 % del precio**. El coste incluye, por
cliente y mes:

| Partida | España (10 clientes) | España (50 clientes) | EE. UU. | Fuente |
|---|---|---|---|---|
| VPS amortizado | **2,25 €** | **1,01 €** | 2,25 € | [`costes-y-precios.md`](costes-y-precios.md) §2.3 |
| Soporte estimado | **5,00 €** | 5,00 € | 5,00 € | §2.3 (≈10 min a 30 €/h) |
| Número español (Zadarma geográfico) | **3,40 €** | 3,40 € | — | §2 de este documento |
| Número EE. UU. (Twilio) | — | — | **1,05 €** | §2.1 de este documento |
| **Fijo por cliente** | **10,65 €** | **9,41 €** | **8,30 €** | |

Nota sobre el soporte: son 5 €/mes que **no escalan con el uso**. En un plan de 30 €
son el 17 % del ingreso antes de servir una sola llamada. Es la partida que decide
toda esta sección, así que se dan las tres lecturas (con soporte en COGS, sin número,
y sin soporte) en vez de una sola.

### 9.2 Coste variable por minuto de voz

Coste **marginal** por minuto, sin fijos: LLM + STT + TTS + cómputo + telefonía.

| Arquitectura | LLM | STT | TTS | Cómputo | Tel. ES | **Total ES** | **Total EE. UU.**¹ |
|---|---|---|---|---|---|---|---|
| **A. Todo CPU** | 0,0020 | — | — | 0,0099 | 0 | **0,0119 €** | 0,0237 € |
| **B. Híbrido** | 0,0020 | 0,0053 | 0,0066 | 0,0017 | 0 | **0,0156 €** | 0,0274 € |
| **B′. Híbrido + Cartesia** | 0,0020 | 0,0053 | 0,0343 | 0,0017 | 0 | **0,0433 €** | 0,0551 € |
| **C. GPU** | 0,0020 | — | — | 0,0077 | 0 | **0,0097 €** | 0,0215 € |

¹ EE. UU. añade entrante 0,00775 €/min + Media Streams 0,0040 €/min = **0,01175
€/min**, que se suma a la columna ES.

El cómputo marginal es el de un servidor **bien utilizado** (varios clientes por
caja). Con un solo cliente de 900 min/mes el cómputo real por minuto es 10–20×
mayor; eso ya está reflejado en la tabla de §7 y no se repite aquí.

### 9.3 Minutos máximos por cliente al 70 %

| Precio | Coste máx. (30 %) | Fijo descontado | **A** | **B** | **B′** | **C** |
|---|---|---|---|---|---|---|
| **30 €** (España, 10 clientes) | 9,00 € | **−1,65 €** ❌ | **0 min** | **0 min** | **0 min** | **0 min** |
| **30 €** (España, 50 clientes) | 9,00 € | −0,41 € ❌ | **0 min** | **0 min** | **0 min** | **0 min** |
| **60 €** (España, 10 clientes) | 18,00 € | 7,35 € | **618 min** | **471 min** | **170 min** | **758 min** |
| **60 €** (España, 50 clientes) | 18,00 € | 8,59 € | 722 min | **551 min** | 198 min | 886 min |
| **600 $ = 547,32 €** (EE. UU.) | 164,20 € | 155,90 € | 6.578 min | **5.690 min** | 2.829 min | 7.251 min |

**El resultado incómodo está en la primera fila: a 30 € no cabe ni un minuto de voz.**
El fijo solo (10,65 €) ya supera el coste máximo permitido (9,00 €). No es un problema
de arquitectura — con la arquitectura más barata sigue sin caber.

Dos lecturas alternativas a 30 €, por si el negocio quiere voz ahí igualmente:

| Variante a 30 € | Fijo | Disponible | B | A |
|---|---|---|---|---|
| **Sin DID** (el salón desvía su línea actual; el desvío lo paga él) | 7,25 € | 1,75 € | **112 min** | 147 min |
| **Sin soporte en COGS** (margen de contribución, no bruto) + con DID | 5,65 € | 3,35 € | **215 min** | 281 min |
| **Sin DID y sin soporte** | 2,25 € | 6,75 € | 433 min | 567 min |

La segunda fila es la que suele tentar («el soporte no es COGS»). Es cierta
contablemente y falsa operativamente: cada cliente de voz consume soporte real
(guion, agenda, números mal configurados). A 30 € con 215 min el margen bruto real es
**55 %**, no 70 %.

### 9.4 Límites de plan recomendados

Construidos para dar **≥70 % con soporte y número dentro del coste**, con la
arquitectura B y WhatsApp incluido donde se indica. WhatsApp usa las tarifas de
[`costes-y-precios.md`](costes-y-precios.md) §5.2 (ES utility 0,0182 €/mensaje, 1.000
mensajes de servicio gratis por número y mes; US utility 0,0031 €).

**España — 30 €/mes: WhatsApp-only, sin voz.**

| Concepto | Cantidad | Coste |
|---|---|---|
| VPS amortizado | — | 2,25 € |
| Soporte | — | 5,00 € |
| Avisos de llamada perdida (utility) | 90 | 1,64 € |
| Conversaciones WhatsApp | 250 (≈1.000 mensajes, dentro de la capa gratis) | 0,00 € |
| Voz | **0 min** | 0,00 € |
| **Total** | | **8,89 €** |
| **Margen bruto** | | **70,4 %** ✅ |

Qué se recorta frente al plan «WhatsApp Salón» de 69 € del documento de costes: los
avisos bajan de 150 a **90** y las conversaciones de 300 a **250**. Con los volúmenes
del plan de 69 € a 30 € el margen sería **54,6 %** — insostenible. El número de
WhatsApp es el móvil que el salón ya tiene (coexistencia), así que **no hay DID** y por
eso el plan puede existir.

Ojo al compromiso: sin DID quedan **1,75 €** de variable. Eso son **90 avisos** *o*
**112 min de voz** — no las dos cosas. Este plan elige los avisos porque es lo que
justifica el producto en un salón (recuperar la llamada perdida), y deja la voz para
el plan de 60 €.

**España — 60 €/mes: WhatsApp + 90 minutos de voz.**

| Concepto | Cantidad | Coste |
|---|---|---|
| VPS + soporte | — | 7,25 € |
| Número Zadarma geográfico | 1 | 3,40 € |
| Avisos de llamada perdida | 100 | 1,82 € |
| Conversaciones WhatsApp | 300 (200 mensajes facturables) | 3,64 € |
| **Voz** | **90 min** × 0,0156 € | **1,40 €** |
| **Total** | | **17,51 €** |
| **Margen bruto** | | **70,8 %** ✅ |

Alternativa si el cliente no quiere WhatsApp y solo quiere voz: **400 min** sola →
6,24 € + 10,65 € = 16,89 € ⇒ **71,9 %**.

**EE. UU. — 600 $/mes: muy holgado.**

| Concepto | Cantidad | Coste |
|---|---|---|
| VPS + soporte + número Twilio US | — | 8,30 € |
| **Voz** | **3.000 min** × 0,0274 € | **82,20 €** |
| Avisos de llamada perdida | 1.000 | 3,10 € |
| Conversaciones WhatsApp | 1.000 (3.000 mensajes facturables) | 9,30 € |
| **Total** | | **102,90 €** |
| **Margen bruto** | | **81,2 %** ✅ |
| *Techo al 70 % (solo voz)* | *5.690 min* | *164,20 €* |

3.000 min son ~1.000 llamadas de 3 min. El techo real al 70 % es **~5.200 min** con
WhatsApp incluido. Es decir: **el precio de Miami no está en tensión; el español sí.**

### 9.5 Dónde está el margen: el excedente

| Concepto | Coste real | Precio excedente propuesto | Margen sobre excedente |
|---|---|---|---|
| Minuto de voz extra (B) | 0,0156 € | **0,45 €/min** | **96,5 %** |
| Aviso WhatsApp extra (ES) | 0,0182 € | 0,06 € | 69,7 % |
| Conversación extra | 0,0182 € | 0,05 € | 63,6 % |

El plan base a 60 € deja 70,8 %, pero cada minuto por encima de 90 se vende a 0,45 €
sobre un coste de 0,0156 €. **Un cliente que se pasa 300 min al mes genera 135 € de
ingreso con 4,68 € de coste.** El negocio español a 30–60 € solo funciona si el
excedente es real, no si el plan es generoso.

### 9.6 Conclusión de viabilidad

1. **España a 30 € es un producto WhatsApp, no un producto de voz.** Es viable
   (70,4 %) solo como WhatsApp-only sin DID y con los volúmenes recortados de §9.4.
   Meter voz ahí rompe el margen con cualquier arquitectura.
2. **España a 60 € aguanta ~90 min de voz con WhatsApp, o ~400 min sin WhatsApp.**
   Es el plan que hay que vender: el que lleva voz y WhatsApp juntos.
3. **Miami a 600 $ aguanta 3.000 min con 81,2 % de margen** (techo 5.200–5.690). El
   mercado americano sostiene el negocio; el español, con estos precios, aporta
   volumen y no margen.
4. **La arquitectura B es la correcta para los tres precios** porque su coste
   marginal (0,0156 €/min ES) hace que los 90 min del plan de 60 € cuesten 1,40 € —
   el 2,3 % del ingreso. Con Retell a 0,1067 €/min esos mismos 90 min costarían
   9,60 €, el plan subiría a 25,71 € de coste y el margen caería a **57,2 %**.
5. **La restricción no es técnica, es de fijo por cliente.** 10,65 € de VPS+soporte+
   número sobre 30 € de ingreso es lo que hace inviable el plan barato. Bajarlo exige
   o quitar el soporte del COGS, o compartir número (imposible: cada salón necesita el
   suyo), o subir el precio.

---

## 10. Riesgos y partidas no verificadas

| # | Partida | Estado | Qué haría falta |
|---|---|---|---|
| 1 | **TTFT de DeepSeek** | ❓ no publicado | Medición propia desde el VPS |
| 2 | **Entrante de Twilio España por minuto** | ❓ columna vacía en la página ES | CSV de números con cuenta real o soporte |
| 3 | **Número Telnyx España** | ❓ price sheet es descarga | Descargar el global price sheet |
| 4 | **Saliente de Zadarma desde España** | ❓ no en HTML | Panel de cuenta o tarifa de llamadas |
| 5 | **DIDWW / Voxbone** | ❓ no consultados en esta pasada | Sus tarifas |
| 6 | **Azure TTS en USD** | ❓ la página renderiza `$-` | Calculadora de Azure o cuenta |
| 7 | **RTF de Kokoro en CPU** | ❓ sin medición | Benchmark en CPX22 |
| 8 | **MOS de Kokoro / Piper en español** | ❓ subjetivo | Prueba ciega con 5 personas |
| 9 | **Llamadas concurrentes reales por instancia** | estimación propia (§6.2) | Prueba de carga |
| 10 | **GPL-3.0 de Piper en un SaaS** | interpretación, no asesoría legal | Abogado, o usar Kokoro (Apache-2.0) |
| 11 | **Licencias individuales de voces Piper** | ❓ sin auditar | `docs/LICENSING.md` voz por voz |
| 12 | **Benchmarks de latencia Pipecat vs LiveKit** | ❓ solo blogs de terceros | Medición propia con el mismo stack |
| 13 | **Obligación de informar/grabar (RGPD-LOPDGDD)** | ❓ no investigado aquí | Requisito de producto, no de infra |
| 14 | **Capa gratis de 1.000 mensajes de servicio WhatsApp/número/mes** | tomada de `costes-y-precios.md` §5.1, no re-verificada hoy | Tarjeta de Meta en vivo |
| 15 | **Volúmenes de WhatsApp de los planes de §9.4** (90/100/1.000 avisos) | estimación propia | Medir con el primer cliente real |
| 16 | **Soporte 5 €/cliente/mes** | estimación propia heredada, no medida | Es la partida que decide la viabilidad a 30 € |
| 17 | **Cómputo marginal 0,0017–0,0099 €/min** | derivado de §7 con servidor bien utilizado | Prueba de carga con 2–3 clientes reales |

---

## 11. Fuentes (todas consultadas el 2026-11-25)

**LLM**
- DeepSeek modelos y precios: https://api-docs.deepseek.com/quick_start/pricing
- DeepSeek tool calls y modo `strict`: https://api-docs.deepseek.com/guides/tool_calls
- DeepSeek rate limits: https://api-docs.deepseek.com/quick_start/rate_limit/

**Orquestación**
- Pipecat: https://github.com/pipecat-ai/pipecat
- LiveKit Agents: https://github.com/livekit/agents
- LiveKit SIP: https://github.com/livekit/sip
- Vocode: https://github.com/vocodedev/vocode-core
- Jambonz: https://github.com/jambonz/jambonz-api-server
- Asterisk AudioSocket: https://docs.asterisk.org/Configuration/Channel-Drivers/AudioSocket/

**Telefonía**
- Twilio voz España: https://www.twilio.com/en-us/voice/pricing/es
- Twilio voz México: https://www.twilio.com/en-us/voice/pricing/mx
- Twilio voz EE. UU.: https://www.twilio.com/en-us/voice/pricing/us
- Twilio Media Streams: https://www.twilio.com/docs/voice/media-streams
- Twilio Media Streams, mensajes WebSocket: https://www.twilio.com/docs/voice/media-streams/websocket-messages
- Twilio requisitos España: https://www.twilio.com/en-us/guidelines/es/regulatory
- Telnyx números: https://telnyx.com/pricing/numbers
- Telnyx voz: https://telnyx.com/pricing/voice-api
- Zadarma números España: https://zadarma.com/en/tariffs/numbers/spain/

**Regulación española**
- BOE, Resolución 14 abril 2026 (rango 400): https://www.boe.es/buscar/pdf/2026/BOE-A-2026-8409-consolidado.pdf
- CNMC, resolución de asignación del rango 400: https://www.cnmc.es/sites/default/files/6752256.pdf
- SETID, preguntas frecuentes rango 400: https://digital.gob.es/content/dam/portal-mtdfp/comunicacion/comunicacion_setid/2026/10/2026-10-16/PR_Rango400_maq.pdf

**STT**
- faster-whisper (benchmarks): https://github.com/SYSTRAN/faster-whisper
- Vosk: https://github.com/alphacep/vosk-api
- Deepgram: https://deepgram.com/pricing
- AssemblyAI: https://www.assemblyai.com/pricing
- Groq STT: https://console.groq.com/docs/speech-to-text

**TTS**
- Piper (archivado): https://github.com/rhasspy/piper
- Piper 1 (GPL-3.0): https://github.com/OHF-Voice/piper1-gpl
- Kokoro: https://github.com/hexgrad/kokoro
- Coqui TTS: https://github.com/coqui-ai/TTS
- XTTS-v2 (CPML): https://huggingface.co/coqui/XTTS-v2
- Google TTS: https://cloud.google.com/text-to-speech/pricing
- Cartesia: https://cartesia.ai/pricing
- ElevenLabs: https://elevenlabs.io/pricing
- Azure Speech: https://azure.microsoft.com/en-us/pricing/details/cognitive-services/speech-services/

**Infraestructura**
- Hetzner Cloud Regular Performance: https://www.hetzner.com/cloud/regular-performance/
- Hetzner Cloud General Purpose: https://www.hetzner.com/cloud/general-purpose/
- Hetzner GPU (GEX): https://www.hetzner.com/dedicated-rootserver/matrix-gpu/
- Runpod: https://www.runpod.io/pricing
- Tipo de cambio: https://api.frankfurter.dev/v1/latest?base=USD&symbols=EUR

## Verificación spec 010

Verificación de los hechos no confirmados que la spec 010 necesita. Fecha de la verificación: 2026-11-27.

### DeepSeek: identificador de modelo

- Modelo DeepSeek: `deepseek-flash`
- Fuente oficial: https://api-docs.deepseek.com/quick_start/pricing (nota (1): «Use `deepseek-flash` as the model name»; los nombres antiguos `deepseek-v4-flash` siguen aceptándose pero están retirados).
- Fecha de verificación del modelo: 2026-11-27
- Desactivar el modo pensamiento (activo por defecto): `{"thinking": {"type": "disabled"}}` en el cuerpo de la petición OpenAI-compatible. Fuente: https://api-docs.deepseek.com/guides/thinking_mode/

### DeepSeek: TTFT medido

- Método: 24 peticiones de streaming reales a `https://api.deepseek.com/chat/completions` (`deepseek-flash`, `thinking` desactivado, `max_tokens` 40, prompt de recepcionista de ~30 tokens, sin tools), una tras otra, medido de «petición enviada» a «primer chunk con contenido» con `time.perf_counter`.
- Desde una estación de trabajo de desarrollo (no desde el VPS de producción; la red añade o resta latencia respecto al VPS).
- TTFT p50: 507 ms
- TTFT p95: 752 ms (rango nearest-rank; mínimo 377 ms, máximo 889 ms)
- Tamaño de muestra: 24
- Fecha de medición: 2026-11-27
- Una primera pasada de 24 peticiones el mismo día dio p50 576 ms y p95 771 ms (misma configuración); se repitió solo para corregir el método del percentil. Ambas están por debajo del umbral de 800 ms de p95, así que Groq sigue siendo solo el plan de reserva (documentado en `config/tenants/example.yml`). Hay que volver a medir desde el VPS real antes de comprometerse con el SLA de latencia.

### Twilio: minuto entrante en número español

- Twilio entrante ES: NO PUBLICADO. La columna «To receive calls» de la página de precios de España está vacía (solo figura «Local calls $0.0178 / min» para llamar, y «Local numbers $5.50 / mo»). Fuente consultada: https://www.twilio.com/en-us/voice/pricing/es el 2026-11-27.
- Consecuencia: sigue sin haber precio entrante verificado para ES; los cálculos que usan 0,0085 $/min (tarifa de EE. UU.) siguen siendo un proxy ❓.

## Verificación spec 011 — Pipecat

Dependencia fijada: `pipecat-ai==1.17.0` con los extras `deepgram`, `google`, `silero` y `websocket`
(ningún otro proveedor). Licencia: `BSD-2-Clause` (metadato `License-Expression` del paquete). Fecha de
comprobación: 2026-11-27. `pipecat-ai` 1.17.0 exige Python >= 3.11, por lo que el proyecto sube su mínimo a 3.11.
