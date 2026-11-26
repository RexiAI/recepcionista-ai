# Costes y precios — recepcionista IA multi-tenant

**Investigado:** 2026-11-25. **Moneda base de cálculo:** EUR. **Tipo de cambio:** 1 USD = 0,9122 EUR (BCE vía Frankfurter, referencia del 2026-11-24) — https://api.frankfurter.dev/v1/latest?base=USD&symbols=EUR

**Regla de este documento:** toda cifra lleva URL. Lo que no pudo confirmarse contra una fuente primaria se marca **❓ no verificado** y no debe usarse para cerrar un precio sin volver a comprobarlo.

Complementa a [`booking-providers.md`](booking-providers.md) (mismo día) y a
[`../operations/puesta-en-marcha.md`](../operations/puesta-en-marcha.md) §4, cuyas
cifras de VPS y dominio este documento re-verifica contra la web del proveedor.

---

## 1. Resumen ejecutivo: precios propuestos

Tres planes, margen bruto ≥ 70 % **incluyendo** ya el soporte estimado y la
infraestructura amortizada.

| Plan | Qué incluye | Precio/mes | Alta (una vez) | Margen @10 clientes | Margen @50 clientes |
|---|---|---|---|---|---|
| **WhatsApp Salón** | 150 avisos de llamada perdida + 300 conversaciones WhatsApp entrantes | **69 €** | 199 € | 72,0 % | 73,8 % |
| **Voz Starter** | 300 min de llamada IA | **149 €** | 249 € | 72,4 % | 73,3 % |
| **Voz Pro** | 900 min (~300 llamadas × 3 min) | **359 €** | 399 € | 70,7 % | 71,1 % |
| **Voz Heavy** | 2.400 min (~800 llamadas × 3 min) | **929 €** | 549 € | 71,5 % | 71,6 % |

Excedentes que mantienen margen: **voz 0,45 €/min** (coste 0,107 €/min),
**aviso WhatsApp extra 0,06 €** (coste 0,018 € en España), **conversación extra 0,05 €**.

Detalle del cálculo en §10 y §12.

---

## 2. Costes fijos del operador

### 2.1 Infraestructura

| Concepto | Precio | Fuente |
|---|---|---|
| VPS producción Hetzner **CPX22** (2 vCPU AMD, 4 GB, 80 GB NVMe, Helsinki) | **16,99 €/mes** sin IVA | https://www.hetzner.com/cloud/regular-performance/ |
| VPS mínimo Hetzner **CPX12** (1 vCPU, 2 GB) — alternativa barata | 9,99 €/mes | misma URL |
| VPS Hetzner **CPX02** (1 vCPU, 1 GB) | 5,49 €/mes | misma URL |
| Backups Hetzner (7 ranuras) | desde **1,098 €/mes**, ligado a la instancia | https://www.hetzner.com/cloud/regular-performance/ (bloque *Backups*) |
| VPS crecimiento Hetzner **CPX32** (4 vCPU, 8 GB) | 30,49 €/mes | misma URL |
| DigitalOcean Droplet 1 vCPU/2 GB | 12,00 $/mes (10,94 €) | https://www.digitalocean.com/pricing/droplets |
| DigitalOcean Droplet 2 vCPU/4 GB | 24,00 $/mes (21,89 €) | misma URL |
| Backups DigitalOcean | 20 % semanal / 30 % diario del coste del Droplet | misma URL (bloque *Additional product pricing*) |
| **OVHcloud VPS** | **❓ no verificado** — `ovhcloud.com/vps` devuelve bucle de redirecciones (>10) y no se pudo leer la tarifa | — |

Tráfico incluido en Hetzner EU: 20 TB/mes por instancia; 1,00 €/TB extra.

**Supuesto declarado:** la copia de seguridad se calcula como el 20 % de la
instancia (práctica habitual del proveedor); Hetzner solo publica el importe
«desde 1,098 €» sin la fórmula. ❓

### 2.2 Dominio, TLS, monitorización y correo

| Concepto | Precio | Fuente |
|---|---|---|
| Dominio **.com** (Porkbun, registro y renovación al mismo precio) | **11,81 $/año** = 10,77 €/año = **0,90 €/mes** | https://porkbun.com/products/domains (fila `.com`) |
| Dominio **.es** | **❓ no verificado.** Promoción de alta gratis en Nominalia, renovación no publicada en HTML estático; cdmon y dinahosting cargan tarifas por JS. Supuesto de trabajo: **15 €/año = 1,25 €/mes** | https://www.nominalia.com/dominios/tld/es/ |
| TLS | 0 € (Let's Encrypt, estándar del repo: Kamal/Dokku/certbot) | `.standards/docs/DEPLOYMENT.md` |
| Monitorización | **0 €** — UptimeRobot Free: 50 monitores, intervalo 5 min | https://uptimerobot.com/pricing/ |
| Correo transaccional | **0 €** — Resend Free: 3.000 emails/mes (100/día), 3 dominios | https://resend.com/pricing |
| Meta Business Portfolio / verificación de empresa | Sin cuota publicada en las fuentes revisadas | https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-tech-providers.md |

Nota sobre el dominio `.es`: para registrar un `.es` el contacto
administrativo/técnico/facturación debe ser persona física residente en España —
https://www.cdmon.com/es/dominios/es («Requisitos para registrar dominios .ES»).

### 2.3 Total fijo y amortización

| Escenario | Composición | Total/mes | Por cliente |
|---|---|---|---|
| **≤ 20 clientes** (1 VPS) | CPX22 16,99 + backup 3,40 + .com 0,90 + .es 1,25 | **22,54 €** | **2,25 €** (a 10 clientes) |
| **50 clientes** (prod + staging) | CPX32 30,49 + backup 6,10 + CPX12 staging 9,99 + backup 2,00 + dominios 2,15 | **50,73 €** | **1,01 €** (a 50 clientes) |

El fijo es irrelevante frente al variable: 2,25 €/cliente a 10 clientes, 1,01 € a 50.
El coste real de escalar es el minuto de voz, no el servidor.

**Lo que NO está aquí:** mano de obra del operador. Se contabiliza aparte como
**5 €/cliente/mes de soporte estimado** (≈10 min a 30 €/h) y **2–4 h de alta** por
cliente (§6 y §12). Ambas son estimaciones propias, no medidas.

---

## 3. Voz IA por minuto (Retell vs Vapi)

### 3.1 Retell AI — desglose real, no el titular

Retell publica «0,07–0,31 $/min» y su calculadora arranca en **0,11 $/min**. El
desglose por componente es lo que permite bajar el número:

| Componente | Precio | Fuente |
|---|---|---|
| Infraestructura de voz Retell (obligatoria) | **0,055 $/min** | https://www.retellai.com/pricing |
| TTS voces propias (Retell/Minimax/Fish/Cartesia/OpenAI) | **0,015 $/min** | misma URL |
| TTS ElevenLabs Flash / Multilingual v2 / v3 | 0,040 / 0,06 / 0,10 $/min | misma URL |
| LLM más barato (Gemini 3.1 Flash Lite) | 0,008 $/min | misma URL |
| LLM recomendado (GPT 6.1 Terra) | 0,032 $/min | misma URL |
| LLM más caro (GPT 6.2 Astra) | 0,256 $/min | misma URL |
| Telefonía Twilio/Telnyx gestionada por Retell (España incluida en la lista) | 0,015 $/min | misma URL |
| Telefonía propia (SIP trunk) | 0 $/min | misma URL |
| Número en Retell | 2,00 $/mes | misma URL |
| Número verificado (anti-spam) | 10,00 $/mes | misma URL |
| Concurrencia adicional | 8,00 $/concurrencia/mes (20 incluidas gratis) | misma URL |
| Knowledge base adicional (10 gratis) | 8,00 $/mes | misma URL |
| Add-ons (denoising, guardrails, PII, batch, branded call) | 0,005–0,10 $/min o por llamada | misma URL |

**Configuración canónica de este modelo:**

- **Base (la que uso para precios):** 0,055 + 0,015 + 0,032 + 0,015 = **0,117 $/min**
  → **0,1067 €/min**
- **Económica:** 0,055 + 0,015 + 0,008 + 0,015 = **0,093 $/min** → **0,0848 €/min**

Dos avisos de facturación de Retell que muerden (misma URL, «How LLM minutes are
billed»): una llamada <10 s con saludo dinámico se factura como 10 s, y un prompt
medio >4.000 tokens factura tiempo extra proporcional (4.800 tokens ⇒ +20 %).

### 3.2 Vapi — hosting fijo por minuto + modelos a coste

| Componente | Precio | Fuente |
|---|---|---|
| Hosting Vapi (siempre) | **0,05 $/min**, prepago | https://vapi.ai/pricing |
| Transcripción Deepgram | 0,0095–0,0099 $/min | misma URL |
| Modelo (OpenAI) | 0,0077–0,0452 $/min | misma URL |
| Voz ElevenLabs | 0,0146–0,0238 $/min | misma URL |
| Telefonía: Vapi SIP / WebSocket / WebRTC | 0 $/min | misma URL |
| Telefonía: Twilio entrante / saliente | 0,008 / 0,014 $/min | misma URL |
| Telnyx / Vonage | 0,0055 / 0,00814 $/min | misma URL |
| Paquete **Core** (10 concurrentes, 5 números, SLA 2 días) | **29 $/mes** | misma URL |
| Paquete **Pro** (30 concurrentes) | 10 % del hosting, **mínimo 999 $/mes** | misma URL |
| Concurrencia adicional | 10 $/línea/mes | misma URL |

**Total Vapi:** 0,05 + 0,0099 + 0,0077 + 0,0146 = **0,082 $/min** (suelo) hasta
**0,129 $/min** (techo). Su propia calculadora da 82–129 $ por 1.000 minutos.

### 3.3 Concurrencia — dónde duele de verdad

| | Retell | Vapi |
|---|---|---|
| Incluidas | **20** | **4** sin paquete · 10 con Core (29 $/mes) · 30 con Pro |
| Ampliación | 8 $/concurrencia/mes | 10 $/línea/mes |

Dimensionado: 800 llamadas/mes en 26 días × 8 h ≈ 3,8 llamadas/hora de media; con
picos de 10× y 3 min de duración son ~2 concurrentes. **La concurrencia no es el
cuello de botella hasta decenas de clientes**; con Vapi sin paquete (4) sí puede
serlo en un pico, por lo que para el plan de voz el paquete Core (29 $/mes =
26,45 €) es casi obligatorio si se elige Vapi.

**Decisión de coste:** Retell base (0,1067 €/min) para precios; Retell económico
(0,0848 €/min) como palanca de margen; Vapi equivalente en precio (±10 %), mejor
si se quiere control del modelo y peor en concurrencia inicial.

---

## 4. Telefonía

### 4.1 Twilio — tarifas verificadas

| Concepto | España | Estados Unidos | Fuente |
|---|---|---|---|
| Número local | **5,50 $/mes** | **1,15 $/mes** | https://www.twilio.com/en-us/voice/pricing/es · https://www.twilio.com/en-us/voice/pricing/us |
| Número toll-free | 32,00 $/mes | 2,15 $/mes | mismas URL |
| Llamada **entrante** | **❓ no verificado**: la página de España publica la columna «To receive calls» vacía | **0,0085 $/min** (y 1,15 $/mes) | https://www.twilio.com/en-us/voice/pricing/us |
| Llamada **saliente** local | **0,0178 $/min** | 0,0140 $/min | https://www.twilio.com/en-us/voice/pricing/es |
| Saliente a **móvil español desde EEE** | **0,0486 $/min** | — | misma URL |
| Saliente a **móvil español desde fuera del EEE** | 0,1800 $/min | — | misma URL |
| Saliente a servicios especiales ES (90x) | 0,7210 $/min | — | misma URL |
| Grabación / almacenamiento | 0,0025 $/min · 0,0005 $/min/mes | igual | https://www.twilio.com/en-us/voice/pricing/es |
| Detección de buzón | 0,0075 $/llamada | igual | misma URL |
| Media Streams / SIPREC | 0,0044 $/min | igual | misma URL |

Confirmación cruzada de las tarifas salientes contra el CSV oficial de Twilio
(`OutboundVoicePricing.csv`): `ES … 0.01780`, `ES … Mobile 0.18000`,
`ES … Mobile From Eea 0.04860`.

**Coste del desvío de llamada:** Twilio cobra las dos patas. Desviar al móvil del
dueño una llamada que entra por nuestro número cuesta **≈ 0,0486 $/min** (móvil ES
desde EEE) además de la pata entrante. Es el coste oculto de «transfiero al
dueño», y es 3× el coste del minuto de IA: **transferir es más caro que atender**.

### 4.2 Requisitos regulatorios para números españoles

Twilio exige, para número local en España — https://www.twilio.com/en-us/guidelines/es/regulatory

- **Persona física:** nombre + **DNI/NIF/NIE** + **dirección dentro de la localidad o
  región del prefijo** (no vale apartado de correos), con tipo de vía, número,
  portal, escalera, piso, puerta, CP, municipio y provincia.
- **Empresa:** nombre + **CIF** + dirección de empresa en la zona del prefijo.
- Documentos aceptados: DNI/pasaporte/tarjeta de residencia, factura de suministros,
  aviso fiscal, recibo de alquiler o escritura.
- **Desde el 17 de octubre de 2026** (ya en vigor) está **prohibido** usar cualquier
  número que no sea del rango **+34 400** para llamadas comerciales salientes en
  España. Un recepcionista que solo *recibe* no se ve afectado; cualquier campaña
  saliente o recordatorio llamando al cliente, sí.

Consecuencia operativa: el alta de un número español necesita **CIF y dirección del
cliente**, no solo su nombre. Es un paso del checklist de alta, y puede tardar
(la propia dinahosting avisa de 12–24 h para `.es`).

### 4.3 Alternativas

| Proveedor | Número US | Voz US | España | Fuente |
|---|---|---|---|---|
| **Telnyx** | desde **1,00 $/mes** (+0,10 $/mes si se añade SMS) | 0,002 $/min API + SIP (0,005 saliente / 0,0032 entrante) ≈ **0,007 $/min** | **❓ no verificado** (el price sheet global es descarga) | https://telnyx.com/pricing/numbers · https://telnyx.com/pricing/voice-api |
| **Vonage** | 0,90–1,00 $/mes (según tabla comparativa de Telnyx) | 0,0139 saliente / 0,0049 entrante | **❓ no verificado** | https://telnyx.com/pricing/voice-api (tabla *Compare*, dato de tercero) |
| **Zadarma** | — | — | **❓ no verificado** (no se pudo leer la tarifa) | — |

Telnyx es **~2× más barato que Twilio en voz US** (0,007 vs 0,014 $/min saliente) y
ya es una de las telefonías que Retell ofrece a 0,015 $/min; Retell/Vapi absorben
la diferencia. Para España ninguna alternativa tiene tarifa publicada legible, así
que **el modelo usa Twilio y marca el entrante ES como pendiente**.

---

## 5. WhatsApp Cloud API (Meta)

### 5.1 Modelo de cobro

- Se cobra **por mensaje entregado**, solo **empresa → usuario**; usuario → empresa
  es gratis. Cinco categorías: marketing, utility, authentication, service, Meta
  Business Agent — https://developers.facebook.com/docs/whatsapp/pricing/
- **1.000 mensajes de servicio gratis por número de teléfono y mes**, sin arrastre;
  desde el 1.001 se cobran (el cobro de servicio volvió el **2026-10-01**, misma URL).
- Mensajes no-plantilla solo dentro de la **ventana de 24 h** que abre el usuario.
- Ventana de *free entry point* (clic-a-WhatsApp desde anuncio): hasta **7 días** sin
  cargo en marketing/utility/authentication/service.
- Tramos de volumen: solo utility y authentication.
- **Meta Business Agent**: 2,00 $ por 1 M tokens, ~20–25 k tokens/mensaje ≈ **4–5 ¢
  por mensaje**, sin tramos ni capa gratuita. Es la alternativa a poner tu propio
  LLM; nosotros usamos el nuestro (§9), que sale ~200× más barato.

### 5.2 Tarifas por mercado (USD por mensaje entregado)

Tarifas de Meta publicadas en el CSV de Twilio (descargado el 2026-11-25) —
https://www.twilio.com/content/dam/twilio-com/pricing-data/en/WhatsAppPricing-pricing-details.csv

| Mercado | Marketing | Utility | Authentication | Service |
|---|---|---|---|---|
| **España (ES)** | 0,0707 | **0,0200** | 0,0200 | **0,0200** |
| **EE. UU. (US, región North America)** | **no se ofrece** (`x` en el CSV) | 0,0034 | 0,0034 | 0,0034 |
| **México (MX)** | 0,0397 | 0,0085 | 0,0085 | 0,0085 |
| Referencia LatAm: Brasil / Argentina / Colombia / Chile / Perú | 0,0625 / 0,0618 / 0,0125 / 0,0889 / 0,0703 | 0,0068 / 0,0260 / 0,0008 / 0,0200 / 0,0300 | igual que utility | igual que utility |

En EUR (×0,9122): ES utility/servicio **0,0182 €**; ES marketing **0,0645 €**;
US utility **0,0031 €**; MX utility **0,0078 €**.

Advertencias:

- La tarjeta oficial en **EUR** de Meta no se pudo descargar (los enlaces CSV de la
  página se generan por JS) ⇒ **❓ no verificado** el importe en euros directo de
  Meta. Se usa la tarjeta USD + conversión, que es lo que factura un BSP.
- Twilio añade **0,005 $/mensaje** propio; **no aplica** aquí porque la spec 003
  decidió Meta Cloud API directa (`specs/003-tenant-yaml-config/00-informal.md`).
- US marketing aparece como no disponible en la tabla de Twilio; **❓ no verificado**
  contra la tarjeta de Meta (ya señalado en `booking-providers.md`).

### 5.3 Implicación de diseño

Un salón con 150 llamadas perdidas y 300 conversaciones entrantes consume
150 plantillas utility (0,02 $) + ~1.200 mensajes de servicio, de los que 1.000 son
gratis. **La capa gratuita cubre justo un negocio pequeño**: en cuanto un cliente
pasa de ~250 conversaciones/mes con 4 respuestas cada una, el servicio empieza a
costar 0,0182 €/mensaje y el margen del plan WhatsApp se erosiona. El plan debe
llevar tope de conversaciones y excedente (§12).

---

## 6. Calendarios

| Proveedor | Plan | Precio | Acceso API | Fuente |
|---|---|---|---|---|
| **Calendly Free** | 1 tipo de evento, 1 calendario, 1-a-1 | **0 €** | API v2 **en todos los planes, incluido Free**: `POST /invitees` reserva sin UI, con límites de rate | https://www.calendly.com/pricing · https://calendly.com/help/calendly-api-overview |
| **Calendly Standard** | tipos ilimitados, varios calendarios, automatizaciones | **10 $/asiento/mes** anual (≈12 $/mes mensual, «save 17 %») | igual | https://www.calendly.com/pricing |
| **Calendly Teams** | round-robin, enrutado | 16 $/asiento/mes anual (≈20 $/mes) | igual | misma URL |
| **Cal.com Free** | 1 usuario, enlaces y calendarios ilimitados, webhooks | **0 €** | «Custom APIs» figuran en **Teams**; el acceso a API v2 en free **no está contractualmente garantizado** ⇒ **❓ no verificado** | https://cal.com/pricing |
| **Cal.com Teams** | equipo, round-robin, APIs custom | **12 $/usuario/mes** anual (16 $/mes mensual) | sí | misma URL |
| **Cal.com API v2** | — | — | 120 req/min por API key | https://cal.com/docs/api-reference/v2/introduction |

**Coste para el operador: 0 €.** La cuenta de calendario es del cliente (así lo fija
`specs/004-calendar-providers/00-informal.md` y `datos-del-cliente.md`). El único
coste real es de diseño: Calendly Free solo permite **un tipo de evento**, así que
un salón con 4 servicios necesita Standard (10 $/mes) *en su cuenta* — es un
argumento de venta («te incluimos la configuración»), no una línea de coste nuestra.

---

## 7. LLM para intención en WhatsApp

Clasificar «quiere cita / quiere precio / pregunta / queja» y extraer campos no
necesita un modelo grande.

| Modelo | Entrada /1M | Salida /1M | Fuente |
|---|---|---|---|
| **gpt-5-nano** | **0,05 $** | **0,40 $** | https://platform.openai.com/docs/pricing |
| gpt-5.4-nano | 0,20 $ | 1,25 $ | misma URL |
| gpt-5-mini | 0,25 $ | 2,00 $ | misma URL |
| gpt-4o-mini | 0,15 $ | 0,60 $ | misma URL |

**Cálculo por conversación** (estimación propia): ~2.000 tokens de entrada
(histórico + catálogo de servicios + instrucciones) y ~200 de salida, con
`gpt-5-nano`:

`2.000 × 0,05/1M + 200 × 0,40/1M = 0,0001 + 0,00008 = **0,00018 $ ≈ 0,00016 €**`

300 conversaciones/mes ⇒ **0,05 €/mes**. Es ruido contable: dos órdenes de
magnitud por debajo del coste de Meta y tres por debajo del minuto de voz.
Cachead la parte fija del prompt y baja otro 10–90 % (cached input de `gpt-5-nano`:
0,005 $/1M).

---

## 8. Monitorización y correo

| Servicio | Capa gratuita | Fuente |
|---|---|---|
| UptimeRobot | 50 monitores, intervalo 5 min, monitor de puerto/ping/palabra clave, 1 página de estado; alertas SMS/voz se compran aparte | https://uptimerobot.com/pricing/ |
| Resend | 3.000 emails/mes (100/día), 3 dominios, 3 bandejas, DKIM/SPF/DMARC | https://resend.com/pricing |

Ambos cubren la operación hasta bastantes decenas de clientes. **Coste: 0 €.** El
siguiente escalón, si hiciera falta: UptimeRobot Solo 9 €/mes (60 s de intervalo) y
Resend Pro 20 $/mes (50.000 emails).

---

## 9. Modelo de costes por perfil de cliente

Tipo de cambio 1 USD = 0,9122 EUR. Soporte estimado **5 €/cliente/mes**
(≈10 min a 30 €/h, supuesto propio). Fijo amortizado según §2.3.

### 9.1 Perfil A — `whatsapp_followup`, salón pequeño (150 llamadas perdidas, 300 conversaciones)

| Concepto | Cálculo | €/mes |
|---|---|---|
| Número Twilio España | 5,50 $ × 0,9122 | 5,02 |
| Minutos entrantes | 150 × 0,5 min = 75 min × 0,0085 $ **❓ tarifa ES no publicada, se usa la de US como proxy** | 0,58 |
| Plantilla *utility* de llamada perdida | 150 × 0,0200 $ | 2,74 |
| Mensajes de servicio | 300 conv × 4 = 1.200 − 1.000 gratis = 200 × 0,0200 $ | 3,65 |
| LLM de intención | 300 × 0,00018 $ | 0,05 |
| Calendario (cuenta del cliente) | — | 0,00 |
| **Variable** | | **12,04** |
| Soporte estimado | | 5,00 |
| Fijo amortizado (10 clientes) | | 2,25 |
| **Coste total** | | **19,29** |
| **Precio propuesto 69 € ⇒ margen** | | **72,0 %** |

Sensibilidad: si el salón pasa a 400 conversaciones/mes, los mensajes de servicio
suben a 1.600 → 600 facturables = 10,94 € y el coste total va a 24,5 €; el margen
cae a 64,5 %. **Por eso el plan lleva tope de 300 conversaciones** y excedente.

### 9.2 Perfil B — `ai_voice`, 300 llamadas × 3 min = 900 min

| Concepto | Cálculo | €/mes |
|---|---|---|
| Retell, configuración base | 900 × 0,117 $ × 0,9122 | 96,03 |
| Número en Retell | 2,00 $ | 1,82 |
| **Variable** | | **97,85** |
| Soporte estimado | | 5,00 |
| Fijo amortizado (10 clientes) | | 2,25 |
| **Coste total** | | **105,10** |
| **Precio propuesto 359 € ⇒ margen** | | **70,7 %** |
| *Variante económica (Gemini 3.1 Flash Lite, 0,093 $/min)* | 76,34 + 1,82 + 5 + 2,25 = 85,41 | **margen 76,2 %** a 359 € |

Con 50 clientes el fijo baja a 1,01 € ⇒ coste 103,86 € ⇒ margen **71,1 %**.

### 9.3 Perfil C — `ai_voice` intensivo, 800 llamadas × 3 min = 2.400 min

| Concepto | Cálculo | €/mes |
|---|---|---|
| Retell, configuración base | 2.400 × 0,117 $ × 0,9122 | 256,08 |
| Número en Retell | 2,00 $ | 1,82 |
| **Variable** | | **257,90** |
| Soporte estimado | | 5,00 |
| Fijo amortizado (10 clientes) | | 2,25 |
| **Coste total** | | **265,16** |
| **Precio propuesto 929 € ⇒ margen** | | **71,5 %** |
| *Variante económica* | 203,57 + 1,82 + 5 + 2,25 = 212,64 | **margen 77,1 %** a 929 € |

### 9.4 Dónde se rompe el modelo

| Riesgo | Efecto | Mitigación |
|---|---|---|
| Llamadas más largas de 3 min (5 min) | +67 % de coste de voz; el plan de 900 min pasa de 105 € a 164 € y el margen cae a 54 % | el plan vende **minutos**, no llamadas; excedente 0,45 €/min |
| Transferencia al móvil del dueño | +0,0443 €/min (0,0486 $) por la pata saliente, más que el minuto de IA | transferir solo por regla explícita; preferir «te llamo yo» o SMS |
| Servicio WhatsApp por encima de 1.000 | 0,0182 €/mensaje | tope de conversaciones en el plan |
| LLM «recomendado» sube de precio | Retell revisa componentes por separado | palanca: cambiar a Gemini Flash Lite sin tocar el producto |
| Picos de concurrencia con Vapi | 4 concurrentes sin paquete | Retell (20) o paquete Core (29 $/mes) |

---

## 10. Competencia — qué cobra el mercado

| Competidor | Mercado | Planes | Precio | Notas | Fuente |
|---|---|---|---|---|---|
| **Dialzara** | US, multi-idioma (ES incluido) | Lite 60 min · Pro 220 · Plus 500 · Elite 1.000 | **29 / 99 / 199 / 349 $/mes**; excedente 0,48 / 0,45 / 0,40 / 0,35 $/min | **sin alta**; número US 3 $/mes; SMS 19 $/mes + 0,05 $/msg; «Done for you» desde 1.500 $/mes | https://dialzara.com/pricing |
| **Dialzara** (equivalente a nuestro Pro) | — | 900 min = 500 incl. + 400 extra | **199 + 400 × 0,40 = 359 $ ≈ 327 €** | validación directa de nuestro 359 € | cálculo sobre la misma URL |
| **Goodcall** | US | Starter 100 clientes únicos (~150 llamadas) · Growth 500 (~750) · Scale 2.000 (~3.000) | **79 / 129 / 299 $/mes**; excedente 0,79 / 0,26 / 0,15 $ por cliente único | **sin cargo por minuto**: cobra personas distintas atendidas | https://www.goodcall.com/pricing |
| **Smith.ai (AI-first)** | US, legal/home services | Free 25 llamadas · Pro 75 · Enterprise 300 | **0 / 150 / 500 $/mes** (2,00 → 1,67 $/llamada) | incluye escalado a recepcionista humana | https://smith.ai/pricing/ai-receptionist |
| **Smith.ai (humano)** | US | 30 / 90 / 300 llamadas | **300 / 810 / 2.100 $/mes**; excedente 11,50 / 10,50 / 8,50 $/llamada | reserva 1,50 $, SMS 0,50 $, línea española 1,00 $ | https://www.smith.ai/pricing |
| **Landbot** (Barcelona, el competidor real en España) | ES/LatAm, web + WhatsApp | Free · Starter · Professional · Professional WA | **0 / 40 / 100 / 160 €/mes** (anual 32 / 80); WhatsApp +100 €/mes; AI chat extra 0,10 € | servicio WhatsApp: 1–1.000 gratis, luego **solo tarifa Meta**; marketing/utility/auth = coste Meta + 0,05 € | https://landbot.io/pricing |
| **Rosie** | US | — | **❓ no verificado** — el sitio responde con challenge anti-bot y no se pudo leer la tarifa | — | — |
| **Nuestro propio precio Miami** (spec 001) | US home services | instalación + cuota | **1.200 $ alta + 600 $/mes** | segmento de mayor disposición a pagar | `docs/changes/001-bilingual-demo-receptionist.md` |

Lectura del mercado:

1. **Nadie cobra el alta salvo nosotros** en el segmento self-serve (Dialzara,
   Goodcall, Smith.ai: «no setup fees»). El alta se justifica porque hacemos
   configuración real (número, plantillas, agenda, guion), no self-serve.
2. **Dialzara a 359 $ por 900 min es el ancla exacta** de nuestro plan Pro (359 €
   son 327 €, un 9 % por debajo) — estamos en precio, no baratos.
3. **Landbot cobra 200 €/mes por WhatsApp + IA**; nuestro plan WhatsApp a 69 € es
   un 65 % más barato con el mismo motor de Meta. Marge de subida a 89 € si el
   producto madura.
4. **Goodcall y Smith.ai facturan por llamada o por persona, no por minuto.** Es
   una pista de packaging: el cliente entiende «300 llamadas» mejor que «900
   minutos», aunque internamente se compre minuto.

---

## 11. Estructura de precios propuesta

### 11.1 Planes

| Plan | Incluye | Precio/mes | Excedente | Alta |
|---|---|---|---|---|
| **WhatsApp Salón** | 150 avisos de llamada perdida · 300 conversaciones WhatsApp · agenda Calendly Free | **69 €** | 0,06 €/aviso · 0,05 €/conversación | **199 €** |
| **Voz Starter** | 300 min · número español · agenda · resumen al dueño | **149 €** | 0,45 €/min | **249 €** |
| **Voz Pro** | 900 min (~300 llamadas) | **359 €** | 0,40 €/min | **399 €** |
| **Voz Heavy** | 2.400 min (~800 llamadas) | **929 €** | 0,35 €/min | **549 €** |
| **Pack Salón (WhatsApp + Voz Starter)** | ambos, un solo número | **199 €** | según plan | **349 €** |

Los cuatro primeros son los perfiles A/B/C pedidos; el pack existe porque el salón
real quiere las dos cosas y compartir número abarata la telefonía.

### 11.2 Margen por plan y escala

| Plan | Coste @10 (var + 5 soporte + 2,25 fijo) | Margen @10 | Coste @50 (+1,01 fijo) | Margen @50 |
|---|---|---|---|---|
| WhatsApp Salón 69 € | 19,29 € | **72,0 %** | 18,05 € | **73,8 %** |
| Voz Starter 149 € | 41,08 € | **72,4 %** | 39,84 € | **73,3 %** |
| Voz Pro 359 € | 105,10 € | **70,7 %** | 103,86 € | **71,1 %** |
| Voz Heavy 929 € | 265,16 € | **71,5 %** | 263,92 € | **71,6 %** |

Todos ≥ 70 % **con** soporte y fijo dentro del coste. Sin soporte (margen de
contribución puro) el plan WhatsApp da 79,3 % y el de voz ~74 %.

### 11.3 Alta

Coste del alta (estimación propia, `puesta-en-marcha.md` §6: 1–2 h WhatsApp, 2–4 h
voz): **2 h a 30 €/h = 60 €** (WhatsApp) y **4 h = 120 €** (voz), más el número.

| Plan | Alta | Coste estimado | Margen |
|---|---|---|---|
| WhatsApp Salón | 199 € | 60 € | **69,8 %** |
| Voz Starter / Pro | 249 / 399 € | 120 € | 51,8 % / **69,9 %** |
| Voz Heavy | 549 € | 120 € | **78,1 %** |

El alta del plan barato no llega al 70 % con 30 €/h: o se sube a 219 €, o se
asume como coste de adquisición (razonable: el alta filtra curiosos).

### 11.4 Precio para US/Miami

El segmento de la spec 001 (fontanería, HVAC, roofing) tiene disposición a pagar
mucho mayor y WhatsApp es **6× más barato** allí (0,0034 $ vs 0,0200 $), así que el
margen es estructuralmente mejor:

| Plan | Precio US | Coste voz @900 min | Margen |
|---|---|---|---|
| Instalación + 600 $/mes (800 llamadas, precio ya fijado en 001) | 1.200 $ + 600 $ | 105,30 $ + 2 + 5 + 1 = 113,30 $ | **81,1 %** |

Es decir: **en Miami se puede sostener el precio de la spec 001 con 81 % de margen**,
mientras en España el mismo servicio a 359 € da 71 %. El margen no está en el
producto, está en el mercado.

---

## 12. Riesgos y partidas no verificadas

| # | Partida | Estado | Qué haría falta |
|---|---|---|---|
| 1 | Tarifa **entrante de Twilio España** por minuto | ❓ no publicada en la página ES | consultar el CSV de números con la cuenta, o preguntar a soporte |
| 2 | Precio de **dominio .es** (registro y renovación) | ❓ JS en cdmon/dinahosting; Nominalia solo publica promo | cuenta real o PDF de tarifas de dinahosting |
| 3 | **OVHcloud VPS** | ❓ bucle de redirecciones | navegador real |
| 4 | Tarjeta de Meta en **EUR** | ❓ CSV generado por JS | descarga manual desde el panel de Meta |
| 5 | **Rosie** (competidor) | ❓ challenge anti-bot | navegador real |
| 6 | Tarifas **Telnyx / Vonage / Zadarma en España** | ❓ no publicadas o tras descarga | price sheet global de Telnyx |
| 7 | Marketing **US** en WhatsApp | ❓ Twilio lo marca no disponible | tarjeta oficial de Meta |
| 8 | Backups Hetzner = 20 % de la instancia | supuesto | confirmar en la calculadora de Hetzner |
| 9 | Soporte 5 €/cliente/mes y alta 2–4 h | estimación propia, no medida | medir con el primer cliente real (`puesta-en-marcha.md` §6 ya lo advierte) |
| 10 | Precio de Retell estable a 12 meses | riesgo contractual | Retell revisa componentes por separado; el plan vende minutos, no precios de proveedor |

---

## 13. Fuentes (todas consultadas el 2026-11-25)

- Tipo de cambio BCE: https://api.frankfurter.dev/v1/latest?base=USD&symbols=EUR
- Hetzner Cloud (precios, backups, tráfico): https://www.hetzner.com/cloud/regular-performance/ · https://www.hetzner.com/cloud/
- DigitalOcean Droplets (precios, backups): https://www.digitalocean.com/pricing/droplets
- Porkbun dominios (.com 11,81 $/año): https://porkbun.com/products/domains
- Nominalia `.es`: https://www.nominalia.com/dominios/tld/es/ · cdmon `.es` (requisitos): https://www.cdmon.com/es/dominios/es
- Retell AI: https://www.retellai.com/pricing
- Vapi: https://vapi.ai/pricing
- Twilio voz España: https://www.twilio.com/en-us/voice/pricing/es
- Twilio voz EE. UU.: https://www.twilio.com/en-us/voice/pricing/us
- Twilio CSV saliente: https://assets.cdn.prod.twilio.com/pricing-csv/OutboundVoicePricing.csv
- Twilio CSV números (entrante US/MX): https://assets.cdn.prod.twilio.com/pricing-csv/SiteNumbersPricing.csv
- Twilio requisitos España: https://www.twilio.com/en-us/guidelines/es/regulatory
- Twilio WhatsApp (comisión 0,005 $, sandbox, CSV de tarifas Meta): https://www.twilio.com/en-us/whatsapp/pricing · https://www.twilio.com/content/dam/twilio-com/pricing-data/en/WhatsAppPricing-pricing-details.csv
- Meta WhatsApp pricing (modelo, 1.000 gratis, Meta Business Agent): https://developers.facebook.com/docs/whatsapp/pricing/
- Telnyx números: https://telnyx.com/pricing/numbers · Telnyx voz: https://telnyx.com/pricing/voice-api
- Calendly: https://www.calendly.com/pricing · API en todos los planes: https://calendly.com/help/calendly-api-overview
- Cal.com: https://cal.com/pricing · API v2 rate limit: https://cal.com/docs/api-reference/v2/introduction
- OpenAI precios: https://platform.openai.com/docs/pricing
- UptimeRobot: https://uptimerobot.com/pricing/
- Resend: https://resend.com/pricing
- Dialzara: https://dialzara.com/pricing
- Goodcall: https://www.goodcall.com/pricing
- Smith.ai (AI-first): https://smith.ai/pricing/ai-receptionist · Smith.ai (humano): https://www.smith.ai/pricing
- Landbot: https://landbot.io/pricing
