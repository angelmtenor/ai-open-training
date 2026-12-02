"""`crm-llm` command: hello, summary, email, ask, cost."""

from __future__ import annotations

import argparse
import logging
import sys
from typing import Literal

from pydantic import BaseModel, Field

from crm_llm.assistant import ask_with_tools
from crm_llm.config import get_settings
from crm_llm.crm import CRM
from crm_llm.llm import LLM, Answer


class AccountSummary(BaseModel):
    """The structured output of `summary`: data your code can use, not just prose."""

    customer_id: str
    health: Literal["healthy", "watch", "at_risk"]
    summary: str = Field(max_length=500)
    risks: list[str] = Field(max_length=3)
    next_action: str


def summarise(llm: LLM, crm: CRM, customer_id: str) -> tuple[AccountSummary, Answer]:
    """Account brief in, validated AccountSummary out."""
    return llm.ask_json(llm.prompt("summary", brief=crm.brief(customer_id)), AccountSummary, llm.prompt("system"))


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)-7s %(message)s")
    parser = argparse.ArgumentParser(prog="crm-llm", description="LLM scripts for the CRM Copilot (module 05).")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("hello", help="one call, with tokens, time and cost")
    sub.add_parser("summary", help="structured account summary").add_argument("customer_id")
    sub.add_parser("email", help="draft a follow-up email").add_argument("customer_id")
    sub.add_parser("ask", help="a question answered with CRM tools").add_argument("question")
    sub.add_parser("cost", help="estimate the cost of summarising every active customer")
    args = parser.parse_args(argv)

    settings = get_settings()
    llm, crm = LLM(settings), CRM(settings.data_dir)
    if args.command == "hello":
        answer = llm.ask("In one sentence: what is customer churn, and why does it matter to a SaaS company?")
        print(answer.text, f"\n\n{answer.stats()}")  # noqa: T201
    elif args.command == "summary":
        summary, answer = summarise(llm, crm, args.customer_id)
        print(summary.model_dump_json(indent=2), f"\n\n{answer.stats()}")  # noqa: T201
    elif args.command == "email":
        answer = llm.ask(llm.prompt("email", brief=crm.brief(args.customer_id)), llm.prompt("system"))
        print(answer.text, f"\n\n{answer.stats()}")  # noqa: T201
    elif args.command == "ask":
        print(ask_with_tools(llm, crm, args.question))  # noqa: T201
    else:
        active = [c["customer_id"] for c in crm.tables["customers"] if crm.is_active(c["customer_id"])]
        _, answer = summarise(llm, crm, active[0])
        total = answer.cost * len(active)
        print(f"one summary: {answer.stats()}")  # noqa: T201
        print(f"all {len(active)} active customers: ~${total:.2f} and ~{answer.seconds * len(active) / 60:.0f} min")  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
