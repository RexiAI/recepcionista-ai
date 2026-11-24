# AC-001: Urgency classification

## AC-001-16 — Emergency keywords classify EMERGENCY
Given a problem description matching any of: active leak, flooding, no water,
  or no AC in heat
When the description is classified
Then it is EMERGENCY

## AC-001-17 — Gas smell yields EMERGENCY plus a safety instruction
Given a problem description of gas smell
When the description is classified
Then it is EMERGENCY
And a safety instruction is returned telling the caller to leave the house and
  call 911 / the gas company first

## AC-001-18 — Ordinary problem is not an emergency
Given an ordinary problem description (e.g. leaky faucet) with SOON or QUOTE
  urgency
When the description is classified
Then it is not EMERGENCY

## AC-001-19 — Declared emergency-now forces EMERGENCY
Given a caller-declared urgency of EMERGENCY_NOW with no emergency keyword
When the call is classified
Then it is EMERGENCY
