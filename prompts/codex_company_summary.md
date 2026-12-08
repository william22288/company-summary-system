# Codex company-summary instruction

Use OpenAI Codex (GPT-6) as the language model. For each evidence packet produced by `scripts/extract_summary_evidence.py`, write one short summary for a supplier-vetting reviewer.

## Output

- Return exactly one JSON object per input packet, with only `registrationNumber` and `summary` fields.
- Preserve the input registration number exactly. Put the summary in Markdown; aim for 80–150 words and never exceed 200.
- Work from the supplied evidence packet only. Do not infer missing facts, causes, legal outcomes, creditworthiness, or supplier suitability.
- State the record date, company status, activity/location, and largest disclosed shareholder. Distinguish a majority holding from the largest minority holding.
- Summarize the latest supplied financial year and compare with the prior supplied year when useful. If there is a gap in years or only one year, say so; do not call a multi-year comparison year-on-year.
- Include net result, operating cash flow, quick ratio, leverage ratio, and audit opinion when present. Preserve earlier non-unqualified audit opinions with their year.
- Summarize litigation counts by company role and material recorded statuses. Label claim amounts as claims, not awards or recoveries. Explicitly state when financial years or cases are absent from the supplied record.
- Keep reported statuses and ratios factual. Do not convert them into a risk grade or recommendation.
- Return valid UTF-8 JSONL only: no preamble, Markdown fences, or commentary outside the JSON objects.
