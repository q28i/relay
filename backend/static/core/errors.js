// Relay Studio — Centralized Error Normalization

export function normalizeErrorMessage(err, fallback = 'An unexpected error occurred.') {
  if (!err) return fallback;
  if (typeof err === 'string') {
    const trimmed = err.trim();
    if (!trimmed || trimmed === '[object Object]' || trimmed === 'undefined' || trimmed === 'null') {
      return fallback;
    }
    if (trimmed.startsWith('<') && trimmed.includes('</')) {
      return fallback;
    }
    return trimmed;
  }
  if (err instanceof Error) {
    return normalizeErrorMessage(err.message, fallback);
  }
  if (Array.isArray(err)) {
    const msgs = err.map((item) => normalizeErrorMessage(item?.msg || item?.message || item, '')).filter(Boolean);
    return msgs.length ? msgs.join('; ') : fallback;
  }
  if (typeof err === 'object') {
    if (err.detail !== undefined) return normalizeErrorMessage(err.detail, fallback);
    if (err.message !== undefined) return normalizeErrorMessage(err.message, fallback);
    if (err.error !== undefined) return normalizeErrorMessage(err.error, fallback);
  }
  return fallback;
}
