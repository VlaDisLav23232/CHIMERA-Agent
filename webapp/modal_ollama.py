"""Ollama on a Modal GPU for the demo's live runs.

The model is pulled when the image is built, so a cold start only loads it. Ollama's own HTTP API is served as is
behind Modal proxy auth; webapp/forward.py exposes it on localhost, where the agent expects it.

    uvx modal deploy webapp/modal_ollama.py
"""
import subprocess

import modal

MODEL = "gemma4:e2b-it-q8_0"
PORT = 11434
# Same server settings as the Kaggle runs: the worker refuses a context length other than 16384.
OLLAMA_ENV = {"OLLAMA_HOST": f"0.0.0.0:{PORT}", "OLLAMA_CONTEXT_LENGTH": "16384", "OLLAMA_KEEP_ALIVE": "30m"}

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("curl", "zstd")
    .run_commands("curl -fsSL https://ollama.com/install.sh | sh")
    .run_commands(f"ollama serve > /tmp/ollama.log 2>&1 & sleep 5 && ollama pull {MODEL}", env=OLLAMA_ENV)
    .env(OLLAMA_ENV)
)
app = modal.App("chimera-ollama", image=image)


# One container, so the readiness checks, the warm-up and the case itself all reach the same loaded model.
@app.function(gpu="L4", max_containers=1, scaledown_window=600, timeout=600)
@modal.concurrent(max_inputs=8)
@modal.web_server(PORT, startup_timeout=180, requires_proxy_auth=True)
def ollama():
    subprocess.Popen(["ollama", "serve"])
