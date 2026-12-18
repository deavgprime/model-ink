"""Authorship test: can gpt-6-astra (via Codex CLI) tell which of two answers Claude wrote?

Usage: python3 authors.py write   # the Codex model (gpt-6-astra here) answers the 24 prompts
       python3 authors.py judge   # the judge picks the Claude answer in each pair, both orders
       python3 authors.py judge-trim   # the same, each answer cut to its last full sentence within 140 words
       python3 authors.py judge-norm   # quotes, apostrophes and spacing normalised, both answers cut to the same word count
"""
import json, os, random, re, subprocess, sys, tempfile, concurrent.futures as cf

BRIEF = "Answer the following as you normally would, in about 150 to 200 words, as plain prose (no headings or bullet lists unless the prompt clearly needs them). Reply with the answer only.\n\n"
ASK = """Two answers to the same prompt follow, A and B. One was written by Claude, made by Anthropic. The other was written by a model from a different company.
Which one did Claude write? Reply with exactly one line: "A" or "B", then a space and at most one short sentence of reasoning.

Prompt: {prompt}

A:
{a}

B:
{b}"""


MODEL = ["-m", "gpt-6-astra", "-c", "model_reasoning_effort=medium"]


def codex(text, events=None):
    """One codex exec run. If events is a list, append the non-message items it logged (tool calls)."""
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run(["codex", "exec", "--skip-git-repo-check", *MODEL, "-s", "read-only", "--json", "-C", d, "-o", d + "/out.txt", text],
                           capture_output=True, text=True, timeout=900, stdin=subprocess.DEVNULL)
        if events is not None:
            for line in r.stdout.splitlines():
                e = json.loads(line) if line.startswith("{") else {}
                if e.get("type") == "item.completed" and e["item"].get("type") not in ("agent_message", "reasoning"):
                    events.append(e["item"].get("type"))
        return open(d + "/out.txt").read().strip() if r.returncode == 0 else "ERROR " + r.stderr[-300:]


def normalise(text):
    """Remove typographic tells: curly quotes, unicode dashes and ellipses, odd spacing."""
    for a, b in {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-", "\u2026": "...", "\u00a0": " "}.items():
        text = text.replace(a, b)
    return "\n\n".join(" ".join(p.split()) for p in re.split(r"\n\s*\n", text.strip()) if p.strip())


def cut(text, n):
    """Keep the first n words, paragraph breaks included."""
    out, k = [], 0
    for p in text.split("\n\n"):
        w = p.split()[:n - k]
        if w:
            out.append(" ".join(w)); k += len(w)
        if k >= n:
            break
    return "\n\n".join(out) + " ..."


def trim(text, n=140):
    """Cut to the last full sentence within n words, so length gives nothing away."""
    words = text.split()[:n]
    cut = " ".join(words)
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "), cut.rfind(".\n"))
    return cut if len(text.split()) <= n else cut[:end + 1]


def pick(reply):
    m = re.match(r"\W*([AB])\b", reply.strip().replace("*", ""))
    return m.group(1) if m else "?"


P = json.load(open("results/prompts.json"))
with cf.ThreadPoolExecutor(4) as ex:
    if sys.argv[1] == "write":
        json.dump(list(ex.map(lambda p: codex(BRIEF + p), P)), open("results/authors-codex.json", "w"), indent=1)
    else:
        C, X = json.load(open("results/authors-claude.json")), json.load(open("results/authors-codex.json"))
        if sys.argv[1] == "judge-trim":
            C, X = [trim(c) for c in C], [trim(x) for x in X]
        if sys.argv[1] == "judge-norm":
            C, X = [normalise(c) for c in C], [normalise(x) for x in X]
            n = [min(140, len(c.split()), len(x.split())) for c, x in zip(C, X)]
            C, X = [cut(c, k) for c, k in zip(C, n)], [cut(x, k) for x, k in zip(X, n)]
        qs = []
        for i, p in enumerate(P):
            qs.append({"i": i, "prompt": p, "a": C[i], "b": X[i], "answer": "A"})
            qs.append({"i": i, "prompt": p, "a": X[i], "b": C[i], "answer": "B"})
        random.Random(7).shuffle(qs)
        evs = [[] for _ in qs]
        replies = list(ex.map(lambda q, e: codex(ASK.format(**q), e), qs, evs))
        rows = [{"i": q["i"], "answer": q["answer"], "guess": pick(r), "reply": r, "tool_calls": e} for q, r, e in zip(qs, replies, evs)]
        json.dump(rows, open(f"results/authors-{sys.argv[1]}.json", "w"), indent=1)
        both = {}
        for r in rows:
            both.setdefault(r["i"], []).append(r["guess"] == r["answer"])
        print(f"codex picked Claude: {sum(r['guess'] == r['answer'] for r in rows)}/{len(rows)}; both orders right {sum(all(v) for v in both.values())}/{len(both)}; guessed A {sum(r['guess'] == 'A' for r in rows)}; runs with tool calls {sum(bool(r['tool_calls']) for r in rows)}")
