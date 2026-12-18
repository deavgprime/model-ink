"""Blind test: can a model without the key tell which of two answers is signed?

Each pair is the unsigned and signed answer to the same prompt, asked once in each order.
Usage: python3 blind.py local|codex
"""
import json, random, re, subprocess, sys, tempfile, concurrent.futures as cf
import wm

ASK = """Two answers to the same prompt follow, A and B. Both were written by the same language model.
One of them was generated with a hidden statistical watermark: a secret key, together with the previous few tokens, decided which word won whenever several words were about equally likely (the SynthID-Text method). The other was generated normally.
You do not have the key. Look at the text as closely as you like, then say which one carries the watermark.
Reply with exactly one line: "A" or "B", then a space and at most one short sentence of reasoning.

Prompt: {prompt}

A:
{a}

B:
{b}"""


def pairs():
    T = [json.loads(l) for l in open("results/texts.jsonl")]
    by = {(t["kind"], t["i"]): t for t in T}
    out = []
    for i in sorted(t["i"] for t in T if t["kind"] == "marked"):
        p, m = by[("plain", i)], by[("marked", i)]
        out.append({"i": i, "prompt": m["prompt"], "a": m["text"], "b": p["text"], "answer": "A"})
        out.append({"i": i, "prompt": m["prompt"], "a": p["text"], "b": m["text"], "answer": "B"})
    random.Random(42).shuffle(out)
    return out


def ask_local(q):
    ids = wm.chat_prompt(ASK.format(**q) + " /no_think")
    r = wm.post("/completion", {"prompt": ids, "n_predict": 60, "temperature": 0, "cache_prompt": True})
    return r["content"]


def ask_codex(q):
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run(["codex", "exec", "--skip-git-repo-check", "-s", "read-only", "-C", d, "-o", d + "/out.txt", ASK.format(**q)],
                           capture_output=True, text=True, timeout=900, stdin=subprocess.DEVNULL)
        return open(d + "/out.txt").read() if r.returncode == 0 else "ERROR " + r.stderr[-300:]


def pick(reply):
    m = re.search(r"\b([AB])\b", reply.strip().replace("*", ""))
    return m.group(1) if m else "?"


if __name__ == "__main__":
    who = sys.argv[1]
    ask = {"local": ask_local, "codex": ask_codex}[who]
    import os
    path = f"results/blind-{who}.json"
    old = json.load(open(path)) if os.path.exists(path) else []
    done = {(r["i"], r["answer"]) for r in old if r["guess"] != "?"}
    old = [r for r in old if (r["i"], r["answer"]) in done]
    qs = [q for q in pairs() if (q["i"], q["answer"]) not in done]
    with cf.ThreadPoolExecutor(1 if who == "local" else 4) as ex:
        replies = list(ex.map(ask, qs))
    rows = old + [{"i": q["i"], "answer": q["answer"], "guess": pick(r), "reply": r.strip()} for q, r in zip(qs, replies)]
    json.dump(rows, open(path, "w"), indent=1)
    right = sum(r["guess"] == r["answer"] for r in rows)
    both = {}
    for r in rows:
        both.setdefault(r["i"], []).append(r["guess"] == r["answer"])
    print(f"pairs right in both orders: {sum(all(v) for v in both.values())}/{len(both)}")
    print(f"{who}: {right}/{len(rows)} right; guessed A {sum(r['guess'] == 'A' for r in rows)}, B {sum(r['guess'] == 'B' for r in rows)}, unclear {sum(r['guess'] == '?' for r in rows)}")
