// Same detector as wm.weighted_z: keyed coin flips from SHA-256, weighted by layer.
export const LAYERS = 30, CONTEXT = 4;
const WEIGHTS = Array.from({ length: LAYERS }, (_, l) => 10 - 9 * l / (LAYERS - 1));
const SD = 0.5 * Math.sqrt(WEIGHTS.reduce((a, w) => a + w * w, 0));
const enc = new TextEncoder();

async function bits(key, ctx, tok) {
  const h = new Uint8Array(await crypto.subtle.digest('SHA-256', enc.encode(`${key}|${ctx.join(',')}|${tok}`)));
  return ((h[0] << 24) | (h[1] << 16) | (h[2] << 8) | h[3]) >>> 0;
}

// Returns the score and, per token, whether its flips leaned heads (for colouring).
export async function detect(ids, key) {
  const seen = new Set(), lean = new Array(ids.length).fill(0);
  let total = 0, n = 0;
  for (let i = CONTEXT; i < ids.length; i++) {
    const ctx = ids.slice(i - CONTEXT, i), k = ctx.join(',') + '|' + ids[i];
    if (seen.has(k)) continue;
    seen.add(k);
    const b = await bits(key, ctx, ids[i]);
    let s = 0;
    for (let l = 0; l < LAYERS; l++) s += WEIGHTS[l] * (((b >>> l) & 1) - 0.5);
    total += s; n++; lean[i] = s > 0 ? 1 : -1;
  }
  return { z: n ? total / (SD * Math.sqrt(n)) : 0, lean };
}
