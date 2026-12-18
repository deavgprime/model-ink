# model-ink

A small text watermark in the style of SynthID-Text, built on a local model, and an experiment that measures how well it can be detected and how easily it is removed.

It accompanies the post *Your AI Judge Can Tell Who Wrote It. Hiding the Name Doesn't Help.*

This is **not** Anthropic's watermark, key or detector. It follows the published method (Dathathri et al., "Scalable watermarking for identifying large language model outputs", *Nature*, 2024) on a 1.7B model, so the numbers show how the method behaves, not how strong any vendor's watermark is.

**Try it in the browser:** [Beat the judge, erase the signature](https://codepen.io/deavgprime/pen/ByRgpbq), a quiz and a live detector built from this data.

## What's here

| path | what |
|---|---|
| `wm.py` | the watermark: keyed sampling and the detector |
| `run.py`, `analyze.py` | generate the texts, then score them |
| `blind.py`, `authors.py` | the two judge tests |
| `results/` | every generated text, score and judge reply behind the post |
| `demo/` | source of the in-browser quiz and detector |
| `images/` | the post's cover and charts |

## How it works

- `wm.py` asks the model for its 40 most likely next tokens, then reweights them with 30 rounds of keyed coin flips. Each coin flip comes from SHA-256 of the key, the previous 4 tokens and the candidate token. It draws a token from the reweighted list and repeats, up to 250 tokens. This is a simplified variant: unlike DeepMind's reference code, it does not skip repeated contexts during generation.
- Detection recomputes the coin flips for every (context, token) pair in a text and takes the weighted mean from the paper, with early rounds counting more. The result is a score that centres on 0 for unsigned text. Above 4 counts as signed.

## The experiment

`run.py` writes `results/texts.jsonl`:

| kind | what it is |
|---|---|
| `human` | 40 chunks of 200 words from the GPL-3 licence, the bash manual and Python 3.12 standard library docstrings |
| `plain` | 24 prompts answered without the watermark (temperature 1, top 40 tokens) |
| `marked` | the same 24 prompts answered with it |
| `edit10/25/50` | marked text with a nominal 10, 25 or 50% of space-separated fields replaced at random by other fields from the same text |
| `paraphrase` | marked text rewritten by the same model, without the watermark (temperature 0.7, unfiltered) |
| `german`, `roundtrip` | marked text translated to German, and that translated back to English (unfiltered; some hit the 400-token limit or keep stray `/no_think` text) |
| `low-plain`, `low-marked` | 5 prompts with almost no choice of words (counting, the alphabet, a small function, copying a sentence) |

`analyze.py` scores every text with the right key and with a wrong one, at several lengths, writes `results/scores.json` and prints a summary (saved here as `results/summary.txt`).

## The blind tests

- `blind.py` shows a judge model the unsigned and signed answer to each prompt, without the key, and asks which is signed. Each pair is asked in both orders.
- `authors.py` asks the judge which of two answers Claude wrote: one by Claude Opus 5.5, one by the judge's own model, from the same brief. The Claude answers (`results/authors-claude.json`) were written by Claude Opus 5.5 in Claude Code from the same brief; `authors.py write` produces only the other side. `judge-norm` normalises quotes, apostrophes and spacing and cuts both answers to the same 140 words, so typography and length give nothing away. Runs are logged with `--json`, and any tool call is recorded per row.

The judge was gpt-6-astra, run with `codex exec` (Codex CLI 0.178.0, medium reasoning effort, read-only sandbox). `authors.py judge` and `judge-trim` are the earlier runs, before typography was normalised (45 and 43 of 48). `blind.py local` runs the same watermark test with the local Qwen model; it was too slow on this machine to finish for the post.

## Setup used

- Model: `Qwen3-1.7B-Q8_0.gguf`, sha256 `061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a`
- Server: llama.cpp, image pinned by digest in `server.sh`, 4 threads, one slot

## Run it

```bash
pip install -r requirements.txt   # nothing beyond the standard library; kept for clarity
./server.sh                       # needs Docker and the model file in ./models
python3 run.py                    # hours on 4 shared CPU cores
python3 analyze.py > results/summary.txt
python3 blind.py codex
python3 authors.py write && python3 authors.py judge-norm
cd demo && python3 build.py   # builds the in-browser quiz and detector, demo/index.html
```

The demo key is in `run.py` and `analyze.py` on purpose. Change it in both and the old texts score as unsigned.

## Licence

Apache 2.0. The human control text keeps its own licence: GPL-3 text, the bash manual (GFDL/GPL) and Python docstrings (PSF licence).
