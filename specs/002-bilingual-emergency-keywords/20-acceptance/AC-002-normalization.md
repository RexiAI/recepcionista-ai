# AC-002: Accent- and case-insensitive matching

## AC-002-01 — Unaccented Spanish matches accented keyword
Given a caller whose problem description is "hay una inundacion en el sotano"
And a declared urgency of SOON
When the urgency is classified
Then is_emergency is true

## AC-002-02 — Uppercase accented text matches
Given a problem description "INUNDACIÓN EN LA COCINA"
And a declared urgency of SOON
When the urgency is classified
Then is_emergency is true

## AC-002-03 — Accent-free "esta" matches "se está saliendo el agua"
Given a problem description "se esta saliendo el agua del calentador"
And a declared urgency of SOON
When the urgency is classified
Then is_emergency is true
