# AC-004: Swappable LLM provider

## AC-004-01 — DeepSeek selected from YAML
Given a tenant with llm.provider "deepseek"
When the conversation LLM client is built
Then it is the DeepSeek client
And its request has thinking disabled and includes tools find_slots and book_slot

## AC-004-02 — Groq selected from YAML
Given the same tenant with llm.provider changed to "groq"
When the conversation LLM client is built
Then it is the Groq client with tools find_slots and book_slot
