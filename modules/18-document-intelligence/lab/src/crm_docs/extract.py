"""Fill a schema from page text: with rules (free, offline) or with an LLM (structured output).

The LLM path is module 05's `ask_json`: the prompt asks for JSON matching the Pydantic schema, and
the reply is validated (and retried once) before anyone uses it.
"""

from __future__ import annotations

from typing import Any, Literal

from crm_llm.config import Settings as LLMSettings
from crm_llm.llm import LLM
from pydantic import BaseModel

from crm_docs import rules
from crm_docs.config import LAB_DIR
from crm_docs.documents import SCHEMAS

Extractor = Literal["rules", "llm"]
SYSTEM = "You extract data from business documents into JSON. You never invent a value."


def make_llm(client: Any = None) -> LLM:  # noqa: ANN401 - tests pass a fake client
    """Module 05's client, with this lab's prompts. Reads LLM_* from .env like module 05."""
    return LLM(LLMSettings(prompts_dir=LAB_DIR / "prompts"), client)


def extract(text: str, kind: str, extractor: Extractor = "rules", llm: LLM | None = None) -> BaseModel:
    """The record for one page of type `kind`."""
    if extractor == "rules":
        return rules.extract(text, kind)
    llm = llm or make_llm()
    prompt = llm.prompt("extract", kind=kind.replace("_", " "), text=text)
    record, _answer = llm.ask_json(prompt, SCHEMAS[kind], system=SYSTEM)
    return record
