#!/bin/bash
# Source inside an allocated Slurm job; do not serve models on the login node.
export PATH="$HOME/.local/opt/ollama-0.40.16/bin:$PATH"
export OLLAMA_MODELS="$HOME/.local/share/ollama/models"
export OLLAMA_HOST=127.0.0.1:11434
export OLLAMA_CONTEXT_LENGTH=32768
export OLLAMA_NUM_PARALLEL=1
export OLLAMA_MAX_LOADED_MODELS=1
export OLLAMA_NO_CLOUD=1
