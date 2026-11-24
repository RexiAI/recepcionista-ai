# AC-002: Bilingual gas-smell detection

## AC-002-04 — Spanish "huele a gas" triggers safety instruction
Given a problem description "huele a gas en la casa"
And a declared language of ES and urgency of QUOTE
When the urgency is classified
Then is_emergency is true
And safety_instruction equals SAFETY_INSTRUCTION

## AC-002-05 — Spanish "olor a gas"
Given a problem description "hay olor a gas en el patio"
And a declared urgency of SOON
When the urgency is classified
Then is_emergency is true
And safety_instruction equals SAFETY_INSTRUCTION

## AC-002-06 — Spanish "fuga de gas"
Given a problem description "creo que hay una fuga de gas"
And a declared urgency of SOON
When the urgency is classified
Then safety_instruction equals SAFETY_INSTRUCTION

## AC-002-07 — Spanish "escape de gas"
Given a problem description "escape de gas en la estufa"
And a declared urgency of SOON
When the urgency is classified
Then safety_instruction equals SAFETY_INSTRUCTION

## AC-002-08 — English "gas leak"
Given a problem description "I think there is a gas leak"
And a declared urgency of SOON
When the urgency is classified
Then is_emergency is true
And safety_instruction equals SAFETY_INSTRUCTION

## AC-002-09 — English "smells like gas"
Given a problem description "the kitchen smells like gas"
And a declared urgency of SOON
When the urgency is classified
Then safety_instruction equals SAFETY_INSTRUCTION

## AC-002-10 — English "smell gas"
Given a problem description "I smell gas near the furnace"
And a declared urgency of SOON
When the urgency is classified
Then safety_instruction equals SAFETY_INSTRUCTION

## AC-002-11 — English "leaking gas"
Given a problem description "the stove is leaking gas"
And a declared urgency of SOON
When the urgency is classified
Then safety_instruction equals SAFETY_INSTRUCTION

## AC-002-12 — Declared language does not gate detection
Given a problem description "huele a gas en la casa"
And a declared language of EN and urgency of SOON
When the urgency is classified
Then is_emergency is true
And safety_instruction equals SAFETY_INSTRUCTION

## AC-002-13 — "gas bill" is not an emergency
Given a problem description "question about my gas bill"
And a declared urgency of QUOTE
When the urgency is classified
Then is_emergency is false
And safety_instruction is None

## AC-002-14 — "gasolina" is not a gas smell
Given a problem description "derrame gasolina en el garaje"
And a declared urgency of QUOTE
When the urgency is classified
Then is_emergency is false
And safety_instruction is None
