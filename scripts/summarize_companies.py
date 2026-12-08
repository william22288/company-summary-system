"""Generate and validate deterministic, source-grounded company summaries."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
AS_OF = date(2025, 12, 31)
DEFAULT_INPUT = ROOT / "data" / "companies.jsonl"
DEFAULT_OUTPUT = ROOT / "summaries" / "rule-based-v1.jsonl"
MIN_WORDS = 60
MAX_WORDS = 200

Company = dict[str, Any]


def load_jsonl(path: Path) -> list[Company]:
    """Read a JSONL file with useful line numbers in parse errors."""
    rows: list[Company] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"Invalid JSON on line {line_number} of {path}: {error.msg}") from error
        if not isinstance(row, dict):
            raise ValueError(f"Expected a JSON object on line {line_number} of {path}")
        rows.append(row)
    return rows


def money(value: Any) -> str | None:
    if not isinstance(value, (int, float)):
        return None
    amount = float(value)
    sign = "-" if amount < 0 else ""
    amount = abs(amount)
    if amount >= 1_000_000:
        return f"RM {sign}{amount / 1_000_000:,.2f}m"
    if amount >= 100_000:
        return f"RM {sign}{amount / 1_000:,.0f}k"
    if amount >= 1_000:
        return f"RM {sign}{amount / 1_000:,.1f}k"
    return f"RM {sign}{amount:,.0f}"


def ratio(value: Any) -> str | None:
    return f"{value:.2f}" if isinstance(value, (int, float)) else None


def percentage(value: Any) -> str | None:
    return f"{value:.1f}%" if isinstance(value, (int, float)) else None


def signed_money(value: Any) -> str | None:
    """Format a financial result without making a loss look like a negative profit."""
    if not isinstance(value, (int, float)):
        return None
    formatted = money(abs(value))
    if formatted is None:
        return None
    return f"loss of {formatted}" if value < 0 else formatted


def revenue_change(current: Any, previous: Any) -> str | None:
    if not isinstance(current, (int, float)) or not isinstance(previous, (int, float)):
        return None
    if previous > 0:
        change = (current - previous) / previous * 100
        direction = "up" if change > 0 else "down" if change < 0 else "unchanged"
        return f"{direction} {abs(change):.1f}% year on year" if change else "unchanged year on year"
    if previous == 0:
        return "up from zero year on year" if current > 0 else "unchanged year on year"
    return f"increased by {money(current - previous)} year on year" if current > previous else (
        f"decreased by {money(previous - current)} year on year"
    )


def profit_comparison(current: Any, previous: Any) -> str | None:
    if not isinstance(current, (int, float)) or not isinstance(previous, (int, float)):
        return None
    if current == 0 and previous < 0:
        return f"reached break-even after a loss of {money(abs(previous))} in the prior year"
    if current == 0 and previous > 0:
        return f"fell to break-even from profit of {money(previous)} in the prior year"
    if current < 0 and previous == 0:
        return "moved to a loss from break-even in the prior year"
    if current > 0 and previous == 0:
        return f"returned to profit from break-even in the prior year"
    if current < 0 and previous < 0:
        movement = "widened" if abs(current) > abs(previous) else "narrowed" if abs(current) < abs(previous) else "was unchanged"
        return f"loss {movement} from {money(abs(previous))} in the prior year"
    if current > 0 > previous:
        return f"returned to profit after a loss of {money(abs(previous))} in the prior year"
    if current < 0 < previous:
        return f"moved to a loss from profit of {money(previous)} in the prior year"
    change = current - previous
    if change > 0:
        if previous > 0:
            return f"up {change / previous * 100:.1f}% year on year"
        return f"increased from {money(previous)} in the prior year"
    if change < 0:
        if previous > 0:
            return f"down {abs(change) / previous * 100:.1f}% year on year"
        return f"decreased from {money(previous)} in the prior year"
    return "unchanged year on year"


def find_ratio(financial_year: Company, group_name: str, key: str) -> Any:
    groups = financial_year.get("ratiosAndMetrics", {})
    if not isinstance(groups, dict):
        return None
    group = groups.get(group_name, {})
    return group.get(key) if isinstance(group, dict) else None


def profile_paragraph(company: Company) -> str:
    profile = company.get("profile", {})
    name = profile.get("companyName", "Company name not supplied")
    status = profile.get("status", "status not supplied")
    company_type = str(profile.get("companyType", "company type not supplied")).lower()
    incorporation = profile.get("incorporationDate")
    article = "an" if company_type[:1] in "aeiou" else "a"
    pieces = [f'**{name}** has recorded status "{status}" and is {article} {company_type}']
    if incorporation:
        pieces.append(f"incorporated on {incorporation}")
    sentence = " ".join(pieces) + "."
    sentence += f" The supplied record is as at {AS_OF.strftime('%d %B %Y')}."

    industry = profile.get("industry")
    state = profile.get("state")
    nature = profile.get("natureOfBusiness")
    activity: list[str] = []
    if industry:
        activity.append(str(industry))
    if state:
        activity.append(str(state))
    if activity:
        sentence += f" It operates in {', '.join(activity)}"
        if nature:
            sentence += f": {nature}"
        sentence += "."
    elif nature:
        sentence += f" Business activity: {nature}."

    former_names = profile.get("formerNames", [])
    if former_names:
        sentence += f" Formerly known as {', '.join(str(name) for name in former_names)}."
    return sentence


def ownership_paragraph(company: Company) -> str:
    relationships = company.get("relationships", {})
    directors = relationships.get("directors", [])
    shareholders = relationships.get("shareholders", [])
    sentence = f"**Ownership & governance.** The record lists {len(directors)} directors and {len(shareholders)} shareholders."
    valid_holders = [
        holder
        for holder in shareholders
        if isinstance(holder.get("percentage"), (int, float))
    ]
    if not valid_holders:
        return sentence + " Shareholding details are not supplied."

    leader = max(valid_holders, key=lambda holder: holder["percentage"])
    holder_name = leader.get("name", "Unnamed holder")
    holding = percentage(leader["percentage"])
    director_names = {director.get("name") for director in directors}
    relationship = " (also listed as a director)" if holder_name in director_names else ""
    if leader.get("type") == "company":
        relationship += " (corporate shareholder)"
    sentence += f" Largest disclosed holding: {holder_name}{relationship}, {holding}."
    if leader["percentage"] > 50:
        sentence += " This is a majority holding."
    return sentence


def financials_paragraph(company: Company) -> str:
    financials = company.get("financials", {})
    years = financials.get("years", []) if isinstance(financials, dict) else []
    if not years:
        return "**Financials.** No financial years are supplied in the record."

    ordered = sorted(years, key=lambda item: item.get("financialYear", 0))
    latest = ordered[-1]
    prior = ordered[-2] if len(ordered) > 1 else None
    adjacent_prior = bool(prior and latest.get("financialYear") == prior.get("financialYear") + 1)
    year = latest.get("financialYear", "latest")
    statements = latest.get("statements", {})
    prior_statements = prior.get("statements", {}) if prior else {}
    sentence = f"**Financials (FY{year}).**"

    revenue = statements.get("revenue")
    revenue_text = money(revenue)
    if revenue_text:
        sentence += f" Revenue was {revenue_text}"
        change = revenue_change(revenue, prior_statements.get("revenue")) if adjacent_prior else None
        if change:
            sentence += f" ({change})"
        elif prior:
            sentence += f" (previous supplied figure: {money(prior_statements.get('revenue'))} in FY{prior.get('financialYear')})"
        else:
            sentence += " (no prior year supplied)"
        sentence += "."

    profit = statements.get("profitAfterTax")
    profit_text = money(abs(profit)) if isinstance(profit, (int, float)) else None
    if profit_text and profit == 0:
        sentence += " Net result was break-even."
        comparison = profit_comparison(profit, prior_statements.get("profitAfterTax")) if prior else None
        sentence += f" It {comparison}." if comparison else (" No prior year was supplied." if not prior else "")
    elif profit_text:
        sentence += f" Net {'loss' if profit < 0 else 'profit'}: {profit_text}"
        comparison = profit_comparison(profit, prior_statements.get("profitAfterTax")) if adjacent_prior else None
        if comparison:
            sentence += f"; {comparison}"
        elif prior:
            sentence += f"; previous supplied result was {signed_money(prior_statements.get('profitAfterTax'))} in FY{prior.get('financialYear')}"
        else:
            sentence += "; no prior year supplied"
        sentence += "."

    cash_flow = statements.get("operatingCashFlow")
    cash_flow_text = money(abs(cash_flow)) if isinstance(cash_flow, (int, float)) else None
    if cash_flow_text:
        sign = "negative" if cash_flow < 0 else "positive"
        sentence += f" Operating cash flow was {sign}, at {cash_flow_text}."

    metrics: list[str] = []
    quick_ratio = ratio(find_ratio(latest, "liquidityAndCashFlow", "quickRatio"))
    leverage = ratio(find_ratio(latest, "capitalStructure", "leverageRatio"))
    if quick_ratio is not None:
        metrics.append(f"quick ratio {quick_ratio}")
    if leverage is not None:
        metrics.append(f"leverage ratio {leverage}")
    if metrics:
        sentence += " Reported " + " and ".join(metrics) + "."

    audit = latest.get("audit", {})
    opinion = audit.get("opinion") if isinstance(audit, dict) else None
    if opinion:
        sentence += f" Audit opinion: {opinion}."
    earlier_exceptions = [
        f"FY{year.get('financialYear')}: {year['audit']['opinion']}"
        for year in ordered[:-1]
        if isinstance(year.get("audit"), dict)
        and year["audit"].get("opinion")
        and year["audit"]["opinion"] != "Unqualified"
    ]
    if earlier_exceptions:
        sentence += " Earlier audit opinions: " + "; ".join(earlier_exceptions) + "."
    return sentence


def litigation_paragraph(company: Company) -> str:
    litigation = company.get("litigation", {})
    cases = litigation.get("cases", []) if isinstance(litigation, dict) else []
    if not cases:
        return "**Litigation.** No court cases are listed in the record."

    roles = Counter(case.get("role", "role not supplied") for case in cases)
    role_parts = [f"{count} as {role}" for role, count in sorted(roles.items())]
    sentence = f"**Litigation.** {len(cases)} cases are listed"
    if role_parts:
        sentence += ": " + ", ".join(role_parts)
    sentence += "."

    defendant_cases = [case for case in cases if case.get("role") == "defendant"]
    plaintiff_cases = [case for case in cases if case.get("role") == "plaintiff"]
    status_groups: list[str] = []
    for role, role_cases in (("defendant", defendant_cases), ("plaintiff", plaintiff_cases)):
        for status in ("Pending", "Judgment entered"):
            count = sum(case.get("status") == status for case in role_cases)
            if count:
                role_label = "defendant" if role == "defendant" else "plaintiff"
                case_label = "case" if count == 1 else "cases"
                status_groups.append(f'{count} {role_label} {case_label} marked "{status}"')
    if status_groups:
        sentence += " Recorded statuses include " + ", ".join(status_groups) + "."

    selected_cases = defendant_cases or plaintiff_cases or cases
    claimed_cases = [case for case in selected_cases if isinstance(case.get("claimAmount"), (int, float))]
    if claimed_cases:
        largest = max(claimed_cases, key=lambda case: case["claimAmount"])
        role = largest.get("role", "role not supplied")
        amount = money(largest["claimAmount"])
        case_type = largest.get("caseType", "case type not supplied")
        status = largest.get("status")
        sentence += f" Largest recorded {role} claim: {amount} for {case_type}"
        if status:
            sentence += f" (recorded status: {status})"
        sentence += "; claim amounts are not necessarily awards."

    pending_petitions = [
        case
        for case in defendant_cases
        if case.get("caseType") == "Winding-up petition" and case.get("status") == "Pending"
    ]
    largest_is_pending_petition = bool(
        claimed_cases
        and max(claimed_cases, key=lambda case: case["claimAmount"]).get("caseType") == "Winding-up petition"
        and max(claimed_cases, key=lambda case: case["claimAmount"]).get("status") == "Pending"
    )
    if pending_petitions and not largest_is_pending_petition:
        sentence += " A pending defendant winding-up petition is also listed."
    return sentence


def summarize(company: Company) -> dict[str, str]:
    registration_number = company.get("registrationNumber")
    if not isinstance(registration_number, str) or not registration_number:
        raise ValueError("Each company must have a registrationNumber")
    paragraphs = [
        profile_paragraph(company),
        ownership_paragraph(company),
        financials_paragraph(company),
        litigation_paragraph(company),
    ]
    return {"registrationNumber": registration_number, "summary": "\n\n".join(paragraphs)}


def validate_output(source: list[Company], generated: list[dict[str, str]]) -> dict[str, int]:
    source_ids = [row.get("registrationNumber") for row in source]
    output_ids = [row.get("registrationNumber") for row in generated]
    duplicate_sources = [identifier for identifier, count in Counter(source_ids).items() if count > 1]
    duplicate_outputs = [identifier for identifier, count in Counter(output_ids).items() if count > 1]
    if duplicate_sources:
        raise ValueError(f"Duplicate source registration numbers: {duplicate_sources}")
    if duplicate_outputs:
        raise ValueError(f"Duplicate output registration numbers: {duplicate_outputs}")
    if set(source_ids) != set(output_ids):
        missing = sorted(set(source_ids) - set(output_ids))
        unexpected = sorted(set(output_ids) - set(source_ids))
        raise ValueError(f"ID coverage mismatch; missing={missing}, unexpected={unexpected}")

    source_by_id = {row["registrationNumber"]: row for row in source}
    word_counts: list[int] = []
    for row in generated:
        if set(row) != {"registrationNumber", "summary"}:
            raise ValueError(f"Unexpected JSONL fields for {row.get('registrationNumber')}")
        summary = row["summary"]
        if not isinstance(summary, str) or not summary.strip():
            raise ValueError(f"Empty summary for {row['registrationNumber']}")
        count = len(summary.split())
        if not MIN_WORDS <= count <= MAX_WORDS:
            raise ValueError(f"Summary for {row['registrationNumber']} has {count} words, outside {MIN_WORDS}-{MAX_WORDS}")
        if row != summarize(source_by_id[row["registrationNumber"]]):
            raise ValueError(f"Summary for {row['registrationNumber']} differs from the current deterministic generator")
        word_counts.append(count)
    return {"companies": len(generated), "min_words": min(word_counts), "max_words": max(word_counts)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Input company JSONL")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Summary JSONL output")
    parser.add_argument("--validate", action="store_true", help="Validate an existing output instead of regenerating it")
    args = parser.parse_args()

    source = load_jsonl(args.input)
    if args.validate:
        generated = load_jsonl(args.output)
        stats = validate_output(source, generated)
        print(f"Validated {stats['companies']} summaries ({stats['min_words']} to {stats['max_words']} words each).")
        return

    generated = [summarize(company) for company in source]
    stats = validate_output(source, generated)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    contents = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in generated)
    args.output.write_text(contents, encoding="utf-8")
    print(f"Wrote {stats['companies']} summaries to {args.output} ({stats['min_words']} to {stats['max_words']} words each).")


if __name__ == "__main__":
    main()
