# AC-015: Documentation no longer records the limitation

Task 5. The three shipped docs stop claiming caller speech cannot interrupt a pending reply, and say
what happens instead.

## AC-015-16 — No shipped doc records the old limitation
Given `docs/operations/puesta-en-marcha.md`, `docs/wiki/Flujo-llamada-de-voz-IA.md` and
`docs/wiki/Operaciones-y-pruebas-E2E.md`
When their text is read
Then none contains ``no se envía `clear` ``
And none contains `no interrumpe la respuesta`
And none has a limitations entry whose text contains both `barge-in` and `piensa`

## AC-015-17 — The docs state that barge-in covers generation
Given `docs/operations/puesta-en-marcha.md` and `docs/wiki/Flujo-llamada-de-voz-IA.md`
When their text is read lowercased
Then each contains `barge-in también mientras el llm piensa`
And each contains `se descarta`
And each contains `clear`
And `docs/wiki/Operaciones-y-pruebas-E2E.md` keeps its other two limitations and lists no barge-in one
