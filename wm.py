"""A small SynthID-Text style watermark on a local llama.cpp model.

At each step the model's top 40 candidate tokens are reweighted by 30 rounds
of keyed coin flips (g-values), each seeded by the secret key, the previous
4 tokens and the candidate. Detection recomputes the coin flips and averages
them: about 0.5 for unmarked text, higher for marked text.
"""
import hashlib, json, random, urllib.request

URL = "http://127.0.0.1:18098"
LAYERS, CONTEXT, TOPK = 30, 4, 40


def post(path, data):
    req = urllib.request.Request(URL + path, json.dumps(data).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=3600))


def tokenize(text, special=False):
    return post("/tokenize", {"content": text, "add_special": False, "parse_special": special})["tokens"]


def detokenize(ids):
    return post("/detokenize", {"tokens": ids})["content"]


def chat_prompt(user):
    p = post("/apply-template", {"messages": [{"role": "user", "content": user}], "chat_template_kwargs": {"enable_thinking": False}})["prompt"]
    return tokenize(p, special=True)


def g_values(key, context, token):
    h = hashlib.sha256(f"{key}|{','.join(map(str, context))}|{token}".encode()).digest()
    bits = int.from_bytes(h[:4], "big")
    return [(bits >> i) & 1 for i in range(LAYERS)]


def reweight(probs, gs):
    """SynthID tournament with two contestants per match, in closed form."""
    p = dict(probs)
    for layer in range(LAYERS):
        mean = sum(p[t] * gs[t][layer] for t in p)
        p = {t: p[t] * (1 + gs[t][layer] - mean) for t in p}
    s = sum(p.values())
    return {t: v / s for t, v in p.items()}


def generate(user, key=None, seed=0, max_tokens=300):
    """Sample a reply token by token. key=None samples without a watermark."""
    rng = random.Random(seed)
    prompt = chat_prompt(user)
    out, stops = [], set(tokenize("<|im_end|><|endoftext|>", special=True))
    for _ in range(max_tokens):
        req = {"prompt": prompt + out, "n_predict": 1, "temperature": 1, "top_k": TOPK, "top_p": 1,
               "min_p": 0, "n_probs": TOPK, "post_sampling_probs": True, "cache_prompt": True}
        cps = post("/completion", req).get("completion_probabilities") or []
        if not cps or not cps[0].get("top_probs"):
            # llama.cpp holds back probabilities while a sampled token ends mid UTF-8 character (an emoji,
            # say); asking for a few tokens lets the character finish. The first entry is still this step.
            print(f"retrying step {len(out)}: no probabilities returned", flush=True)
            cps = post("/completion", {**req, "n_predict": 4}).get("completion_probabilities") or []
            if not cps or not cps[0].get("top_probs"):
                raise RuntimeError(f"no probabilities at step {len(out)}")
        top = cps[0]["top_probs"]
        probs = {c["id"]: c["prob"] for c in top}
        s = sum(probs.values()); probs = {t: v / s for t, v in probs.items()}
        if key is not None:
            ctx = (prompt + out)[-CONTEXT:]
            probs = reweight(probs, {t: g_values(key, ctx, t) for t in probs})
        x, acc = rng.random(), 0.0
        for t, v in probs.items():
            acc += v
            if x <= acc:
                break
        if t in stops:
            break
        out.append(t)
    return out


def score(ids, key):
    """Mean g-value over all scored tokens; a repeated (4-token context, token) pair counts once."""
    seen, total, n = set(), 0, 0
    for i in range(CONTEXT, len(ids)):
        ctx = tuple(ids[i - CONTEXT:i])
        if (ctx, ids[i]) in seen:
            continue
        seen.add((ctx, ids[i]))
        total += sum(g_values(key, ctx, ids[i])); n += 1
    return (total / (n * LAYERS) if n else 0.5), n


WEIGHTS = [10 - 9 * l / (LAYERS - 1) for l in range(LAYERS)]


def weighted_z(ids, key):
    """SynthID's weighted-mean detector: early tournament layers count more."""
    seen, total, n = set(), 0.0, 0
    for i in range(CONTEXT, len(ids)):
        ctx = tuple(ids[i - CONTEXT:i])
        if (ctx, ids[i]) in seen:
            continue
        seen.add((ctx, ids[i]))
        total += sum(w * (g - 0.5) for w, g in zip(WEIGHTS, g_values(key, ctx, ids[i]))); n += 1
    sd = 0.5 * sum(w * w for w in WEIGHTS) ** 0.5
    return total / (sd * n ** 0.5) if n else 0.0


def z(mean, n):
    return (mean - 0.5) / (0.5 / (n * LAYERS) ** 0.5) if n else 0.0
