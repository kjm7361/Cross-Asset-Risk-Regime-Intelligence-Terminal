export function readWeights(text: string) {
  const weights: Record<string, number> = Object.create(null);
  for (const line of text.split("\n").filter(line => line.trim())) {
    const [ticker, allocation, extra] = line.trim().split(/\s+/);
    const value = Number(allocation);
    if (!/^[A-Z][A-Z0-9.-]*$/i.test(ticker) || !Number.isFinite(value) || value < 0 || extra ||
        Object.hasOwn(weights, ticker.toUpperCase())) return null;
    weights[ticker.toUpperCase()] = value / 100;
  }
  return Math.abs(Object.values(weights).reduce((sum, value) => sum + value, 0) - 1) <= 1e-6 ? weights : null;
}
