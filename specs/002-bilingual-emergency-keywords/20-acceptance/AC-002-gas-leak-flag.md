# AC-002: Structured gasLeakSuspected flag (primary detection layer)

## AC-002-35 — Flag true with no gas words triggers emergency and instruction
Given a problem description "the furnace is making a weird noise"
And gas_leak_suspected is true and urgency is QUOTE
When the urgency is classified
Then is_emergency is true
And safety_instruction equals SAFETY_INSTRUCTION

## AC-002-36 — Flag true regardless of declared language
Given a problem description "algo raro en la cocina"
And gas_leak_suspected is true, declared language EN, urgency SOON
When the urgency is classified
Then is_emergency is true
And safety_instruction equals SAFETY_INSTRUCTION

## AC-002-37 — Flag false still falls back to keyword backstop
Given a problem description "huele a gas en la casa"
And gas_leak_suspected is false and urgency is SOON
When the urgency is classified
Then is_emergency is true
And safety_instruction equals SAFETY_INSTRUCTION

## AC-002-38 — Flag false and no keywords is not an emergency
Given a problem description "question about my gas bill"
And gas_leak_suspected is false and urgency is QUOTE
When the urgency is classified
Then is_emergency is false
And safety_instruction is None

## AC-002-39 — Absent flag is accepted and uses keyword backstop
Given a POST /v1/calls/c4/outcome payload without gasLeakSuspected
And problemDescription "olor a gas en el patio"
When the request is sent
Then the response status is 200
And isEmergency is true
And safetyInstruction equals SAFETY_INSTRUCTION

## AC-002-40 — Flag true over HTTP returns emergency and instruction
Given a POST /v1/calls/c5/outcome payload with gasLeakSuspected true
And problemDescription "the heater is acting up"
When the request is sent
Then the response status is 200
And isEmergency is true
And safetyInstruction equals SAFETY_INSTRUCTION

## AC-002-41 — Invalid flag type is rejected
Given a POST /v1/calls/c6/outcome payload with gasLeakSuspected "maybe"
When the request is sent
Then the response status is 422
And no booking or owner notification is attempted
