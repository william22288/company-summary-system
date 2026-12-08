# Company Summary System: Case Study

## What a good summary is for this team, and why

The summary is a first-pass reading aid for a team deciding which supplier or project partner records need closer review. It should quickly answer what the company does, who holds the largest disclosed stake, what the latest financial results and their direction show, and what litigation is recorded.

A good summary for this use is grounded in the record, concise, balanced, and useful for triage. It identifies missing information rather than treating it as zero. It does not turn financial ratios, audit opinions, or court claims into an unsupported approval, credit opinion, or legal conclusion. The output is 86–120 words per company, within a 60–200 word guardrail.

## What you built

I used OpenAI Codex (GPT-6) as the language model to write [summaries/codex-v1.jsonl](summaries/codex-v1.jsonl) from all 50 synthetic company records. This was a Codex model run in the current session, not a call to a separate provider API.  The model received compact evidence packets prepared by [scripts/extract_summary_evidence.py](scripts/extract_summary_evidence.py), ten records at a time. The prompt and output constraints are documented in [prompts/codex_company_summary.md](prompts/codex_company_summary.md).

Each evidence packet includes the company profile, disclosed shareholders, director count, financial years with revenue, net result, operating cash flow, quick ratio, leverage ratio and audit opinion, plus litigation role, case type, status and claim amount. The prompt asks Codex to preserve the record date, compare only supplied years, retain earlier non-unqualified audit opinions, distinguish party roles and statuses, and never describe a claim amount as an award or recovery. The packets can be regenerated with `python scripts/extract_summary_evidence.py`.

I kept [summaries/rule-based-v1.jsonl](summaries/rule-based-v1.jsonl) and [scripts/summarize_companies.py](scripts/summarize_companies.py) as a deterministic baseline for comparison. It uses the same source data but fixed templates. The Codex file is the primary model-generated version. No separate API key, provider endpoint, or inference-cost measurement was used.

## How you know whether it's good

I assessed summaries against four questions: Are the claims supported by the supplied fields? Are the key vetting dimensions present or explicitly missing? Does the summary surface meaningful changes without overstating them? Can a reviewer scan it quickly?

The comparison with the deterministic baseline helped expose cases where a rule-based template could misstate context or omit a useful detail:

| Record | Finding from the comparison |
|---|---|
| `SYN-000286` | FY2023 is absent. The first baseline draft incorrectly called the FY2022-to-FY2024 change year-on-year. I fixed the baseline to label the prior supplied year; the Codex summary also makes the two-year gap explicit. |
| `SYN-000451` | The summary preserves the difference between the Kuala Lumpur profile location and the stated Penang café activity, and reports negative equity alongside the unusually negative leverage ratio. |
| `SYN-000545` | The company is recorded as winding up despite positive FY2024 results. The summary also retains the FY2022 going-concern uncertainty and distinguishes pending cases from a withdrawn winding-up petition. |
| `SYN-001212` | The summary separates seven defendant matters from one plaintiff matter and reports the status of the largest winding-up claim without treating it as an award. |
| `SYN-001203` | The record has no financial years but does list a settled plaintiff case. The summary states both facts instead of treating missing financials as zero or implying there are no cases. |

The [summary validator](scripts/validate_summary_file.py) confirmed that `codex-v1.jsonl` has one valid JSON object for every source ID, no duplicate IDs, the viewer's two required fields, each company name, and summaries between 60 and 200 words. All **50 of 50** records pass; lengths range from **86 to 120 words**. The deterministic baseline also passes its coverage and reproducibility check, at 82–156 words.

These checks establish format and coverage, not independent factual accuracy or decision impact. I drafted each summary from its evidence packet and manually rechecked the edge cases in the table, with attention to missing years, losses, earlier audit exceptions, location differences, and litigation. This remains self-review of a model-authored first pass, not a blinded evaluation by procurement or legal reviewers. The dataset is synthetic and has no expert reference summaries or procurement outcomes, so I do not claim a measured quality score.

## What you'd do next, and how you'd keep improving it

1. Have procurement reviewers and a second reviewer independently score accuracy, coverage, usefulness, and reading time on a blinded sample. Record unsupported claims and omitted material facts, then use the adjudicated examples to improve the prompt and evidence packet.
2. Run a controlled comparison between Codex outputs and a provider-API implementation using the same evidence packets and rubric. Record the exact model, prompt, latency, cost, and any retries. Keep source evidence for each generated claim and a deterministic fallback.
3. Agree with reviewers on any thresholds before introducing risk labels. The current summaries report ratios and case statuses but do not grade supplier risk.
4. Keep versioned outputs and rerun schema, coverage, and factual review whenever the prompt, model, or extraction rules change. Validate on real, current records before relying on this workflow for supplier decisions; this assessment data is synthetic and fixed at 31 December 2025.
