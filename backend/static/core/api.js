// Relay Studio — Shared API Client
import { normalizeErrorMessage } from './errors.js';

export async function apiRequest(endpoint, options = {}) {
  const opts = { ...options };
  const headers = new Headers(opts.headers || {});

  if (opts.body !== undefined && opts.body !== null) {
    const isForm = opts.body instanceof FormData || opts.body instanceof URLSearchParams || opts.body instanceof Blob;
    if (!isForm && typeof opts.body === 'object') {
      opts.body = JSON.stringify(opts.body);
      if (!headers.has('Content-Type')) {
        headers.set('Content-Type', 'application/json');
      }
    } else if (typeof opts.body === 'string' && !headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json');
    }
  }

  opts.headers = headers;
  const res = await fetch(endpoint, opts);
  const text = await res.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch (_) {
      data = text;
    }
  }

  if (!res.ok) {
    const msg = normalizeErrorMessage(data, `Request failed (${res.status})`);
    const err = new Error(msg);
    err.status = res.status;
    err.payload = data;
    throw err;
  }
  return data;
}
