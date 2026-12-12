# Demo web app

FastAPI backend and one static page. It shows any traced run under `results/` case by case: the record shown up front,
the recommendation next to the clinician's decision (or the pseudo-label), and the agent's steps from the trace:
fetched documents, guideline searches, the evidence ledger, the cited claims, the automatic checks (re-run with the
current code) and the official output. Runs come from Kaggle (`notebooks/05_model_comparison_run.ipynb`); unzip a
downloaded run into `results/` to browse it.

    .venv/bin/python -m uvicorn webapp.app:app --host 127.0.0.1 --port 8000

The pages read patient data from `results/` and `data/`: keep the server on localhost.
