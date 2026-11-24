# AC-002: Spanish emergency keywords

## AC-002-15 — "fuga activa"
Given a problem description "tengo una fuga activa bajo el lavabo"
And a declared urgency of SOON
When the urgency is classified
Then is_emergency is true
And safety_instruction is None

## AC-002-16 — "se inundó"
Given a problem description "el baño se inundó"
And a declared urgency of SOON
When the urgency is classified
Then is_emergency is true

## AC-002-17 — "inundado"
Given a problem description "el sotano esta inundado"
And a declared urgency of SOON
When the urgency is classified
Then is_emergency is true

## AC-002-18 — "sin agua"
Given a problem description "estamos sin agua desde ayer"
And a declared urgency of SOON
When the urgency is classified
Then is_emergency is true

## AC-002-19 — "no hay agua"
Given a problem description "no hay agua en toda la casa"
And a declared urgency of SOON
When the urgency is classified
Then is_emergency is true

## AC-002-20 — "no tengo aire" with "calor"
Given a problem description "no tengo aire y hace mucho calor"
And a declared urgency of SOON
When the urgency is classified
Then is_emergency is true
And safety_instruction is None

## AC-002-21 — "sin aire acondicionado" with "caliente"
Given a problem description "sin aire acondicionado, la casa esta caliente"
And a declared urgency of SOON
When the urgency is classified
Then is_emergency is true

## AC-002-22 — Mixed-language no-AC plus heat
Given a problem description "no AC and hace calor"
And a declared urgency of SOON
When the urgency is classified
Then is_emergency is true

## AC-002-23 — No-AC without heat is not an emergency
Given a problem description "sin aire acondicionado en la oficina"
And a declared urgency of SOON
When the urgency is classified
Then is_emergency is false

## AC-002-24 — "sin cuenta" near miss
Given a problem description "estoy sin cuenta y hace calor"
And a declared urgency of SOON
When the urgency is classified
Then is_emergency is false

## AC-002-25 — Declared EMERGENCY_NOW still wins
Given a problem description "revisión del calentador"
And a declared urgency of EMERGENCY_NOW
When the urgency is classified
Then is_emergency is true
And safety_instruction is None
