// Thin fetch wrapper: timeouts, friendly errors, and no throwing on non-JSON bodies.
export class ApiError extends Error {
  constructor(message, status = 0, offline = false) {
    super(message);
    this.status = status;
    this.offline = offline;
  }
}

function detailOf(data, fallback) {
  const d = data && data.detail;
  if (typeof d === 'string') return d;
  if (Array.isArray(d) && d[0] && d[0].msg) return d[0].msg;
  return fallback;
}

async function request(method, url, body, { timeout = 15000, headers = {}, raw = false } = {}) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeout);
  const init = { method, signal: ctrl.signal, headers: { ...headers } };
  if (body !== undefined) {
    if (raw) init.body = body;
    else { init.body = JSON.stringify(body); init.headers['Content-Type'] = 'application/json'; }
  }
  let res;
  try {
    res = await fetch(url, init);
  } catch (err) {
    throw new ApiError(err.name === 'AbortError' ? 'timeout' : 'offline', 0, true);
  } finally {
    clearTimeout(timer);
  }
  const type = res.headers.get('content-type') || '';
  let data = null;
  if (type.includes('application/json')) data = await res.json().catch(() => null);
  else if (res.ok && type.startsWith('audio/')) return res.blob();
  else if (res.ok) return res.text();
  if (!res.ok) throw new ApiError(detailOf(data, `HTTP ${res.status}`), res.status);
  return data;
}

export const api = {
  get: (url, opts) => request('GET', url, undefined, opts),
  post: (url, body, opts) => request('POST', url, body, opts),
  put: (url, body, opts) => request('PUT', url, body, opts),
  audio: (url, blob, mime, opts) => request('POST', url, blob, { ...opts, raw: true, headers: { 'Content-Type': mime } }),
};
