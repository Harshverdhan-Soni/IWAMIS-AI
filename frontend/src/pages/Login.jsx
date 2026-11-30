import React, { useState } from 'react'
import { api, setToken } from '../api.js'

export default function Login({ domain, onLogin }) {
  const t = domain?.theme || {}
  const [u, setU] = useState(''); const [p, setP] = useState(''); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true)
    try { const r = await api('/auth/login', { method: 'POST', body: { username: u, password: p } }); setToken(r.token); onLogin(r.user) }
    catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  return (
    <div className="login-wrap">
      <div className="login-card">
        <div className="login-side">
          <img className="wm-brand-logo" src={t.logo || '/iwams.png'} alt="IWAMS" />
          <div className="wm-brand">{t.brand || 'IWAMIS'} <span className="wm-brand-gold">{t.brand_gold || 'AI'}</span></div>
          <div className="wm-divider" />
          <span className="wm-dept">{t.dept}</span>
          <span className="wm-dept-sub">{t.dept_sub}</span>
          <p>AI-assisted analytics for the IWAMS modules. Standalone analytics on the J&K PWD data (dump / demo) — not connected to the live IWAMS application. Figures are computed in code; AI text is verified before it is shown.</p>
        </div>
        <form className="login-form" onSubmit={submit}>
          <h2>Sign in</h2>
          <div className="sub">{domain?.long_name}</div>
          <label>Username</label><input value={u} onChange={(e) => setU(e.target.value)} autoComplete="username" />
          <label>Password</label><input type="password" value={p} onChange={(e) => setP(e.target.value)} autoComplete="current-password" />
          {err && <div className="err" style={{ marginTop: 10 }}>{err}</div>}
          <button className="btn btn-primary" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
        </form>
      </div>
    </div>
  )
}
