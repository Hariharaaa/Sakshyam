// Surge statistics from the spec: EWMA baseline + one-sided Poisson tail test.

/** P(X >= k) for X ~ Poisson(lambda). */
export function poissonTail(k: number, lambda: number): number {
  if (k <= 0) return 1;
  let term = Math.exp(-lambda);
  let cdf = term;
  for (let i = 1; i < k; i++) {
    term *= lambda / i;
    cdf += term;
  }
  return Math.max(0, 1 - cdf);
}

/**
 * Expected count for each week, using only earlier weeks.
 * First `warmup` weeks return null (not enough history to judge).
 */
export function ewmaBaselines(counts: number[], alpha = 0.3, floor = 0.5, warmup = 4): (number | null)[] {
  const out: (number | null)[] = [];
  let s = counts.slice(0, warmup).reduce((a, b) => a + b, 0) / warmup;
  counts.forEach((c, i) => {
    if (i < warmup) return out.push(null);
    out.push(Math.max(floor, s));
    s = alpha * c + (1 - alpha) * s;
  });
  return out;
}
