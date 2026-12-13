import json
from pathlib import Path

from chimera_agent_baseline.case_loader import render_baseline_prompt
from chimera_agent_baseline.output.schema import VARIABLES_BY_TASK, Confidence, Weight
from pydantic import BaseModel, ConfigDict, Field, field_validator

from chimera_agent.config import ROOT
from chimera_agent.inputs import CLINICAL, PROMPT

TEMPLATES = ROOT / "external/chimera-agent-baseline/templates/prompts"
VARIABLES = tuple(VARIABLES_BY_TASK[1])
# The five masked documents of the Task 1 form, as the clinical-data file and reveal_sequence name them.
DOCUMENTS = ("radiology_report", "psa_trend", "previous_notes", "laboratory_results", "family_history")

SYSTEM_PROMPT = f"""You are a consultant urologist. For the patient below, decide whether a prostate biopsy should be \
performed now. Your answer is recorded on the same structured form the treating urologist filled in at this \
consultation.

You see the structured record shown up front and the full text of every document in the patient's extended record. \
Ignore any statement in the record that documents are hidden or must be requested with tools: all documents are \
shown and no tools are available.

Fill in:
- biopsy_decision: "yes" if a prostate biopsy should be done now; "no" otherwise (for example surveillance, repeat \
imaging, PSA follow-up, treatment without a new biopsy, or no indication).
- confidence: "clear" when the decision is straightforward; "borderline" when reasonable urologists could decide \
either way; "uncertain" when key information is missing or conflicting.
- variable_weights: for each of the {len(VARIABLES)} variables, how much it drove your decision: "not_used" (not \
considered), "noted" (looked at, did not change the decision), "important" (contributed), "decisive" (determined the \
decision). Variables: bx = prior biopsy result, fh = family history, age = age, dre = digital rectal examination, \
psa = PSA level, vol = prostate volume, psad = PSA density, cspca = predicted probability of clinically significant \
prostate cancer, pirads = PI-RADS score of the MRI, comorbidity = comorbidities.
- reveal_sequence: the documents you needed for this decision, in the order you would open them; leave out documents \
you did not need.
- free_text: one or two short sentences with the main reasons, as written in a clinical note.

Base the decision on the record and on current EAU guidelines on prostate cancer. Do not state findings that are not \
in the record."""


class Label(BaseModel):
    """One labeler's answer for one case, in the vocabulary of the official Task 1 output."""
    model_config = ConfigDict(extra="forbid")

    biopsy_decision: str = Field(pattern="^(yes|no)$")
    confidence: Confidence
    variable_weights: dict[str, Weight]
    reveal_sequence: list[str]
    free_text: str = Field(min_length=10)

    @field_validator("variable_weights")
    @classmethod
    def all_variables(cls, weights):
        if set(weights) != set(VARIABLES):
            raise ValueError(f"variable_weights must have exactly {VARIABLES}")
        return weights

    @field_validator("reveal_sequence")
    @classmethod
    def known_documents(cls, sequence):
        if len(set(sequence)) != len(sequence) or not set(sequence) <= set(DOCUMENTS):
            raise ValueError(f"reveal_sequence must list distinct documents from {DOCUMENTS}")
        return sequence


JSON_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["biopsy_decision", "confidence", "variable_weights", "reveal_sequence", "free_text"],
    "properties": {
        "biopsy_decision": {"type": "string", "enum": ["yes", "no"]},
        "confidence": {"type": "string", "enum": [c.value for c in Confidence]},
        "variable_weights": {
            "type": "object", "additionalProperties": False, "required": list(VARIABLES),
            "properties": {v: {"type": "string", "enum": [w.value for w in Weight]} for v in VARIABLES},
        },
        "reveal_sequence": {"type": "array", "items": {"type": "string", "enum": list(DOCUMENTS)}},
        "free_text": {"type": "string"},
    },
}


EXAMPLES_INTRO = """

Below are earlier consultations from the same clinic, each with the form the treating urologist filled in. Use them \
to learn how this clinic decides, especially for men with a known prior biopsy result; then fill in the form for the \
new patient in the same way."""


def examples_block(case_dirs: list[Path]) -> str:
    # Reference forms are read here only for the cases passed in; run.py passes the dev split and never labels it.
    parts = []
    for i, case_dir in enumerate(case_dirs, 1):
        decision = json.loads((case_dir / "prostate-biopsy-decision.json").read_text())
        reasoning = json.loads((case_dir / "prostate-biopsy-decision-reasoning.json").read_text())
        form = {"biopsy_decision": decision, "confidence": reasoning["confidence"],
                "variable_weights": reasoning["variable_weights"], "reveal_sequence": reasoning["reveal_sequence"],
                "free_text": reasoning["free_text"]}
        parts.append(f"=== Example {i} ===\n{case_text(case_dir)}\n\n# Urologist's form\n{json.dumps(form)}")
    return EXAMPLES_INTRO + "\n\n" + "\n\n".join(parts)


def case_text(case_dir: Path) -> str:
    # Only the two agent-input files are read; the answer files in the same folder are never opened.
    payload = json.loads((case_dir / PROMPT).read_text())
    clinical = json.loads((case_dir / CLINICAL).read_text())
    if payload.get("task") != 1 or payload.get("case_id") != case_dir.name:
        raise ValueError(f"{case_dir.name}: not a Task 1 case input")
    if set(clinical) != set(DOCUMENTS):
        raise ValueError(f"{case_dir.name}: unexpected clinical documents {sorted(clinical)}")
    documents = "\n\n".join(
        f"## {name}\n{clinical[name] if isinstance(clinical[name], str) else json.dumps(clinical[name], indent=1)}"
        for name in DOCUMENTS)
    return f"{render_baseline_prompt(payload, TEMPLATES)}\n\n# Extended record documents\n\n{documents}"
