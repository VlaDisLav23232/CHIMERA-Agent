# Demo web app

FastAPI backend and one static page with two views.

- **New case.** A referral form: the record a urologist sees up front (age, PSA history, PI-RADS, volume, DRE, prior
  biopsy) and the documents the agent has to open itself (MRI report, previous note). Submitting writes the case in the
  challenge's input format under `data/live/` and runs agent_v3 on it with the same runner as the Kaggle runs
  (`chimera_agent.run`). The page follows the run and then shows the report: the decision and the rule behind it, the
  cited claims with their sources, the steps the agent took, the automatic checks and the Task 1 submission.
- **Recorded cases.** Any traced run under `results/` (from `notebooks/08_model_comparison_run.ipynb`), case by case,
  next to the urologist's decision or the pseudo-label.

## Running

    .venv/bin/python -m uvicorn webapp.app:app --host 127.0.0.1 --port 8000

Recorded cases need nothing else. Live runs need the guideline embedding model in
`external/chimera-agent-baseline/model/embedding_model` and a model server at `http://localhost:11434`. The embedding
model (`google/embeddinggemma-300m`, about 1.2 GB; accept its license on Hugging Face and put `HF_TOKEN` in `.env`):

    .venv/bin/python -c 'from dotenv import load_dotenv; import runpy; load_dotenv(".env"); runpy.run_path("external/chimera-agent-baseline/scripts/download_embedding_model.py", run_name="__main__")' \
        --output-dir "$PWD/external/chimera-agent-baseline/model" --force

## Model server on Modal

The Mac does not run Gemma, so Ollama runs on a Modal GPU (`modal_ollama.py`, L4) with the exact model tag of the
baseline, `gemma4:e2b-it-q8_0`, and the context length the runner checks. `forward.py` serves it at localhost:11434,
where the agent expects Ollama, so the runner and its readiness checks are unchanged.

    uvx modal setup                                  # once: log in
    uvx modal deploy webapp/modal_ollama.py          # builds the image with the model; prints the URL

Create a proxy auth token in the Modal dashboard (Settings → Proxy tokens) and add the environment the app is deployed
in (`main` by default); a token without it gets 401. Then, with the URL `modal deploy` printed:

    MODAL_OLLAMA_URL=https://<workspace>--chimera-ollama-ollama.<region>.modal.run MODAL_KEY=wk-... MODAL_SECRET=ws-... \
        .venv/bin/python -m webapp.forward

The container scales to zero after ten idle minutes; the first case after that waits about a minute for the model to
load.

## Data

Everything the agent sends to the model leaves this machine, so live runs take only cases typed into the form; the
examples in the form are made up. The recorded views read patient data from `results/` and `data/`: keep the server on
localhost.
