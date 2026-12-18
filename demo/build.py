"""Builds demo/index.html: the quiz pairs and the signed paragraph, scored by wm.py."""
import json, random, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wm
KEY = "model-ink-demo-key"
QUIZ = [3, 5, 8, 12, 15, 17, 18, 21]
here = os.path.dirname(os.path.abspath(__file__))
T = {}
for l in open(os.path.join(here, "../results/texts.jsonl")):
    d = json.loads(l)
    if d["kind"] in ("plain", "marked"):
        T[(d["kind"], d["i"])] = d["text"]
P = json.load(open(os.path.join(here, "../results/prompts.json")))


def excerpt(t, maxw=110):
    ex = " ".join(t.split(" ")[:maxw])
    m = max(ex.rfind(". "), ex.rfind(".\n"))
    return ex[:m + 1] if m > 200 else ex


rng = random.Random(7)
pairs = []
for i in QUIZ:
    s, u = excerpt(T[("marked", i)]), excerpt(T[("plain", i)])
    zs, zu = wm.weighted_z(wm.tokenize(s), KEY), wm.weighted_z(wm.tokenize(u), KEY)
    first = rng.random() < 0.5
    pairs.append({"prompt": P[i] if isinstance(P[i], str) else P[i]["prompt"], "a": s if first else u, "b": u if first else s,
                  "signed": "a" if first else "b", "za": round(zs if first else zu, 1), "zb": round(zu if first else zs, 1)})
harbour = T[("marked", 0)]
ids = wm.tokenize(harbour)
data = {"key": KEY, "pairs": pairs, "harbour": harbour, "harbourIds": ids, "harbourZ": round(wm.weighted_z(ids, KEY), 2)}
det = open(os.path.join(here, "detector.js")).read().replace("export ", "")
html = open(os.path.join(here, "page.html")).read().replace("/*DATA*/", "const DATA = " + json.dumps(data) + ";").replace("/*DETECTOR*/", det)
open(os.path.join(here, "index.html"), "w").write(html)
print("signed side:", "".join(p["signed"] for p in pairs), [(p["za"], p["zb"]) for p in pairs], data["harbourZ"])


# CodePen prefill: everything goes in the HTML panel, since the script is an ES module.
import html as _html
body = html.split("<body>", 1)[1].rsplit("</body>", 1)[0].strip()
style = html.split("<style>", 1)[1].split("</style>", 1)[0]
pen = {"title": "Beat the judge, erase the signature (model-ink)",
       "description": "A SynthID-Text style watermark on Qwen3 1.7B. Round 1: spot the signed answer. Round 2: erase the signature with the live detector. Code and data: github.com/deavgprime/model-ink",
       "html": "<style>" + style + "</style>\n" + body, "css": "", "js": "", "editors": "100", "layout": "top"}
open(os.path.join(here, "codepen.html"), "w").write(
    '<!doctype html><meta charset="utf-8"><title>Create the model-ink pen</title>'
    '<body style="font:16px system-ui;background:#241A4F;color:#F4EEFF;padding:40px">'
    '<h2>Create the model-ink demo on CodePen</h2><p>Sign in to CodePen in this browser first. The button opens a new pen with the demo filled in; then click <b>Save</b> on CodePen and copy the pen URL.</p>'
    '<form action="https://codepen.io/pen/define" method="POST" target="_blank">'
    '<input type="hidden" name="data" value="' + _html.escape(json.dumps(pen), quote=True) + '">'
    '<button style="padding:12px 22px;font:700 16px system-ui;background:#F2C94C;border:0;border-radius:10px;cursor:pointer">Create pen on CodePen</button></form>')
