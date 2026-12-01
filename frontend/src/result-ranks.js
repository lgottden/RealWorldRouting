export function rankResults(results) {
  const successful = results.filter((result) => result.status === 'ok' && Number.isFinite(result.runtime_ms))
    .sort((a, b) => a.runtime_ms - b.runtime_ms);
  return new Map(successful.map((result) => [result.algorithm,
    successful.findIndex((entry) => entry.runtime_ms === result.runtime_ms) + 1]));
}

export function ordinal(rank) {
  const suffix = rank % 100 >= 11 && rank % 100 <= 13 ? 'th'
    : ({ 1: 'st', 2: 'nd', 3: 'rd' }[rank % 10] || 'th');
  return `${rank}${suffix}`;
}
