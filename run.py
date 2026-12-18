"""Generate the texts and every variant used in the post. Writes results/texts.jsonl."""
import ast, glob, json, os, random, re, subprocess, wm

KEY = "model-ink-demo-key"
PROMPTS = [
    "Describe a harbour at dawn in one paragraph.",
    "Write a short email asking a colleague to review a pull request.",
    "Explain what a database index is to a new developer.",
    "Write a product description for a waterproof hiking backpack.",
    "Give advice to someone starting their first job as a nurse.",
    "Summarise the plot of a mystery story set on a train. Invent the story.",
    "Explain why the sky looks blue, in plain words.",
    "Write a cover letter opening for a junior data analyst role.",
    "Describe the smell and noise of a busy street market.",
    "Explain the difference between a virus and a bacterium.",
    "Write a polite complaint to a landlord about a broken heater.",
    "Explain how a bill becomes law, in general terms.",
    "Write a short speech for a friend's retirement party.",
    "Describe how to make a simple tomato soup.",
    "Explain what a merge conflict is in git and how to resolve one.",
    "Write a review of an imaginary small Italian restaurant.",
    "Explain compound interest with an everyday example.",
    "Describe a thunderstorm arriving over farmland.",
    "Write release notes for a minor update to a note-taking app.",
    "Give tips for writing a clear bug report.",
    "Explain why sleep matters for learning.",
    "Describe the first day of spring in a small town.",
    "Write a short welcome message for new members of a running club.",
    "Explain what an API is, using a restaurant analogy.",
]
LOW = [
    "List the numbers from 1 to 40, separated by commas.",
    "Write the English alphabet, one letter per line.",
    "Write a Python function that returns the sum of a list of numbers. Only the code.",
    "What is the capital of each of these countries: France, Japan, Brazil, Egypt, Canada? One per line.",
    "Copy this sentence exactly: The quick brown fox jumps over the lazy dog.",
]


def human_chunks(n=40, words=200):
    srcs = [open("/usr/share/common-licenses/GPL-3").read()]
    srcs.append(subprocess.run("man -P cat bash", shell=True, capture_output=True, text=True).stdout)
    for f in sorted(glob.glob("/usr/lib/python3.12/*.py")):
        try:
            d = ast.get_docstring(ast.parse(open(f).read()))
        except Exception:
            d = None
        if d and len(d.split()) > words:
            srcs.append(d)
    rng, out = random.Random(7), []
    pool = []
    for s in srcs:
        w = s.split()
        pool += [" ".join(w[i:i + words]) for i in range(0, len(w) - words, words * 3)]
    rng.shuffle(pool)
    return pool[:n]


def complete(user, seed, n=400):
    r = wm.post("/completion", {"prompt": wm.chat_prompt(user), "n_predict": n, "temperature": 0.7, "seed": seed, "cache_prompt": False})
    return r["content"].strip()


def edit(text, frac, seed):
    """Replace a fraction of the words with other words from the same text."""
    rng = random.Random(seed); w = text.split(" ")
    idx = rng.sample(range(len(w)), int(len(w) * frac))
    for i in idx:
        w[i] = rng.choice(w)
    return " ".join(w)


done = set()
if os.path.exists("results/texts.jsonl"):
    for l in open("results/texts.jsonl"):
        r = json.loads(l); done.add((r["kind"], r["i"]))
with open("results/texts.jsonl", "a") as f:
    def put(**r):
        f.write(json.dumps(r) + "\n"); f.flush()
    for i, h in enumerate(human_chunks()):
        if ("human", i) not in done:
            put(kind="human", i=i, text=h)
    only = {int(x) for x in os.environ.get("ONLY", "").split(",") if x}
    for i, p in enumerate(PROMPTS):
        if only and i not in only:
            continue
        if ("roundtrip", i) in done:
            continue
        plain = wm.detokenize(wm.generate(p, None, seed=i, max_tokens=250))
        marked = wm.detokenize(wm.generate(p, KEY, seed=i, max_tokens=250))
        put(kind="plain", i=i, prompt=p, text=plain)
        put(kind="marked", i=i, prompt=p, text=marked)
        for frac in (0.1, 0.25, 0.5):
            put(kind=f"edit{int(frac * 100)}", i=i, text=edit(marked, frac, i))
        put(kind="paraphrase", i=i, text=complete("Rewrite the following text in your own words. Keep the meaning and the length. Reply with the rewritten text only.\n\n" + marked + " /no_think", i))
        de = complete("Translate this text into German. Reply with the translation only.\n\n" + marked + " /no_think", i)
        put(kind="german", i=i, text=de)
        put(kind="roundtrip", i=i, text=complete("Translate this text into English. Reply with the translation only.\n\n" + de + " /no_think", i))
        print("prompt", i, flush=True)
    for i, p in enumerate(LOW):
        if ("low-marked", i) in done:
            continue
        put(kind="low-plain", i=i, prompt=p, text=wm.detokenize(wm.generate(p, None, seed=i, max_tokens=250)))
        put(kind="low-marked", i=i, prompt=p, text=wm.detokenize(wm.generate(p, KEY, seed=i, max_tokens=250)))
    print("done", flush=True)
