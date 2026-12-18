#!/usr/bin/env bash
# Start the local model server the experiment talks to (CPU, port 18098).
# Put Qwen3-1.7B-Q8_0.gguf (from Qwen/Qwen3-1.7B-GGUF on Hugging Face) in ./models first.
set -euo pipefail
docker run -d --name model-ink-llm -p 127.0.0.1:18098:8080 -v "$PWD/models:/models:ro" \
  ghcr.io/ggml-org/llama.cpp@sha256:e36f75e3d26605eb046942c5b1c3fff9d589664b2935e07f0c775d0792ca8be5 \
  -m /models/Qwen3-1.7B-Q8_0.gguf -c 4096 -np 1 -t 4 --host 0.0.0.0 --port 8080
