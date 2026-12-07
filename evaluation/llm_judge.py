"""Optional LLM-as-a-judge — for SEMANTIC equivalence only.

Use it to check things a string-equality test cannot: does an extracted reason mean the same thing as the
ground-truth reason, is a drafted appeal letter on-topic, etc.

It is deliberately NOT used to judge financial correctness (amounts, deductions, billed = paid + deduction).
Those are checked with deterministic assertions in evaluation/run_eval.py and rules.py. An LLM judge is advisory
and can be wrong; never let it decide money.

Needs an AI key (see .env). Example:
    python -m evaluation.llm_judge "Investigation charges disallowed" "Tests were not justified"
"""
import sys
from pathlib import Path

from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integration" / "tawseem"))
import llm  # noqa: E402
from pydantic_ai import Agent  # noqa: E402


class Verdict(BaseModel):
    equivalent: bool
    reason: str


_JUDGE = Agent(llm.model(), output_type=Verdict, model_settings=llm.SETTINGS, system_prompt=(
    "You compare a REFERENCE payer comment with a CANDIDATE extraction. Decide whether they mean the same "
    "thing for insurance-claims purposes. Ignore wording, spelling and language (Arabic/English). Answer with a "
    "boolean and one short reason."))


def judge(reference, candidate):
    """reference, candidate (str) -> {equivalent: bool, reason: str}."""
    return llm.run(_JUDGE, f"REFERENCE: {reference}\nCANDIDATE: {candidate}").output


if __name__ == "__main__":
    ref, cand = (sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else (
        "Investigation charges disallowed.", "Tests were not justified")
    print(judge(ref, cand))
