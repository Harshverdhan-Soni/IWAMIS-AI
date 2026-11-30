import React, { useState } from 'react'
import { api, setToken } from '../api.js'

export default function Login({ domain, onLogin }) {
  const [u, setU] = useState(''); const [p, setP] = useState(''); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true)
    try { const r = await api('/auth/login', { method: 'POST', body: { username: u, password: p } }); setToken(r.token); onLogin(r.user) }
    catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  return (
    <div className="login card">
      <h1>IWAMIS<span style={{ color: 'var(--accent)' }}>·AI</span></h1>
      <div className="sub">{domain?.long_name || 'Sign in'}</div>
      <form onSubmit={submit}>
        <label>Username</label><input value={u} onChange={(e) => setU(e.target.value)} autoComplete="username" />
        <label>Password</label><input type="password" value={p} onChange={(e) => setP(e.target.value)} autoComplete="current-password" />
        {err && <div className="err">{err}</div>}
        <button className="primary" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
      </form>
    </div>
  )
}
