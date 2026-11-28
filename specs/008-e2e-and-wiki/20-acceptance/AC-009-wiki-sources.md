# AC-009: Wiki sources in Spanish

## AC-008-38 — Required pages exist
Given `docs/wiki/`
Then it contains `Home.md`, `_Sidebar.md`, `Flujo-llamada-perdida-WhatsApp.md`, `Flujo-WhatsApp-entrante.md`,
`Flujo-reserva-calendario.md`, `Flujo-llamada-de-voz-IA.md`, `Pagina-de-administracion.md`, `Configuracion-tenant.md`,
`Puesta-en-marcha.md`, `Operaciones-y-pruebas-E2E.md`

## AC-008-39 — One Mermaid sequence diagram per flow
Given each `docs/wiki/Flujo-*.md`
Then it contains at least one ```` ```mermaid ```` block whose first line is `sequenceDiagram`

## AC-008-40 — Configuration reference covers every top-level key
Given the top-level keys of `config/tenants/example.yml`
Then each key appears in `docs/wiki/Configuracion-tenant.md`

## AC-008-41 — Operations page covers E2E env vars and limitations
Given `docs/wiki/Operaciones-y-pruebas-E2E.md`
Then it names every env var of the contract in `10-tasks.md`
And contains `uv run pytest -m e2e`
And mentions barge-in mientras piensa el LLM, la firma de Twilio Media Streams, Deepgram/Google en vivo, and the Cal.com free-tier API status

## AC-008-42 — Internal wiki links resolve
Given every relative Markdown link in `docs/wiki/*.md`
Then its target (without anchor, with `.md` appended when missing) is a file in `docs/wiki/`

## AC-008-43 — Voice page states the barge-in limitation
Given `docs/wiki/Flujo-llamada-de-voz-IA.md`
Then it contains a "Limitaciones" section mentioning barge-in while the LLM is thinking
