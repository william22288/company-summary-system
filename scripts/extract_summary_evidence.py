"""Prepare compact, source-linked evidence packets for an LLM summarizer."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "companies.jsonl"
DEFAULT_OUTPUT = ROOT / "data" / "summary_evidence.jsonl"
AS_OF = "2025-12-31"


def evidence_for(company: dict[str, Any]) -> dict[str, Any]:
    profile = company.get("profile", {})
    relationships = company.get("relationships", {})
    financial_years = company.get("financials", {}).get("years", [])
    shareholders = relationships.get("shareholders", [])

    years = []
    for financial_year in financial_years:
        ratios = financial_year.get("ratiosAndMetrics", {})
        liquidity = ratios.get("liquidityAndCashFlow", {})
        capital = ratios.get("capitalStructure", {})
        statements = financial_year.get("statements", {})
        years.append(
            {
                "year": financial_year.get("financialYear"),
                "revenueRM": statements.get("revenue"),
                "profitAfterTaxRM": statements.get("profitAfterTax"),
                "operatingCashFlowRM": statements.get("operatingCashFlow"),
                "quickRatio": liquidity.get("quickRatio"),
                "leverageRatio": capital.get("leverageRatio"),
                "auditOpinion": financial_year.get("audit", {}).get("opinion"),
            }
        )

    cases = [
        {
            "role": case.get("role"),
            "type": case.get("caseType"),
            "status": case.get("status"),
            "claimAmountRM": case.get("claimAmount"),
            "filedOn": case.get("filedOn"),
        }
        for case in company.get("litigation", {}).get("cases", [])
    ]
    return {
        "registrationNumber": company.get("registrationNumber"),
        "recordAsOf": AS_OF,
        "profile": {
            key: profile.get(key)
            for key in (
                "companyName",
                "status",
                "companyType",
                "incorporationDate",
                "industry",
                "state",
                "natureOfBusiness",
                "formerNames",
            )
        },
        "directorsCount": len(relationships.get("directors", [])),
        "shareholders": shareholders,
        "financialYears": years,
        "litigationCases": cases,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    companies = [
        json.loads(line)
        for line in args.input.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    packets = [evidence_for(company) for company in companies]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        "".join(json.dumps(packet, ensure_ascii=False) + "\n" for packet in packets),
        encoding="utf-8",
    )
    print(f"Wrote {len(packets)} evidence packets to {args.output}.")


if __name__ == "__main__":
    main()
