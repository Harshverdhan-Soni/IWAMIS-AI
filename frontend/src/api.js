// Token kept in memory + sessionStorage (cleared when the tab closes).
let token = sessionStorage.getItem('iwamis_token') || ''
export const setToken = (t) => { token = t || ''; t ? sessionStorage.setItem('iwamis_token', t) : sessionStorage.removeItem('iwamis_token') }
export const hasToken = () => !!token

export async function api(path, { method = 'GET', body } = {}) {
  const res = await fetch(`/api${path}`, {
    method,
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  })
  if (res.status === 401 && path !== '/auth/login') { setToken(''); window.location.reload() }
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.detail || `Request failed (${res.status})`)
  return data
}

// Indian digit grouping (12,34,567) — same convention as the backend formatter.
export const fmt = (v) => {
  if (v === null || v === undefined || v === '') return '—'
  if (typeof v === 'number') return v.toLocaleString('en-IN', { maximumFractionDigits: 2 })
  if (typeof v === 'boolean') return v ? 'Yes' : 'No'
  return String(v)
}
export const isNum = (v) => typeof v === 'number'
export const human = (k) => k.replaceAll('_', ' ')
