"""Score every text with the right key and a wrong key. Writes results/scores.json and prints a summary."""
import json, statistics as st, wm
KEY = "model-ink-demo-key"
WRONG = "not-the-key"
rows = [json.loads(l) for l in open("results/texts.jsonl")]
assert len({(r["kind"], r["i"]) for r in rows}) == len(rows), "duplicate (kind, i) rows in texts.jsonl"
out = []
for r in rows:
    ids = wm.tokenize(r["text"])
    m, n = wm.score(ids, KEY); mw, nw = wm.score(ids, WRONG)
    lens = {}
    for L in (25, 50, 100, 150, 200):
        if len(ids) >= L:
            lens[L] = wm.weighted_z(ids[:L], KEY)
    out.append({**{k: r[k] for k in ("kind", "i")}, "tokens": len(ids), "mean": m, "z_plain": wm.z(m, n), "z": wm.weighted_z(ids, KEY), "z_wrong": wm.weighted_z(ids, WRONG), "z_by_len": lens})
json.dump(out, open("results/scores.json", "w"), indent=1)
T = 4.0
print(f"threshold z > {T}")
for k in dict.fromkeys(r["kind"] for r in out):
    s = [r for r in out if r["kind"] == k]
    zs = [r["z"] for r in s]
    print(f"{k:11} plain-mean flagged {sum(r['z_plain'] > T for r in s):2}/{len(s)} |", end=" ")
    print(f"n={len(s):2} tokens~{st.median(r['tokens'] for r in s):4.0f}  z median {st.median(zs):5.1f}  min {min(zs):5.1f}  max {max(zs):5.1f}  flagged {sum(z > T for z in zs):2}/{len(s)}  wrong-key max {max(r['z_wrong'] for r in s):4.1f}")
print("detection by length (marked):", {L: f"{sum(r['z_by_len'].get(L, 0) > T for r in out if r['kind']=='marked')}/{sum(L in r['z_by_len'] for r in out if r['kind']=='marked')}" for L in (25, 50, 100, 150, 200)})
print("false alarms by length (human+plain):", {L: f"{sum(r['z_by_len'].get(L, 0) > T for r in out if r['kind'] in ('human','plain'))}/{sum(L in r['z_by_len'] for r in out if r['kind'] in ('human','plain'))}" for L in (25, 50, 100, 150, 200)})
