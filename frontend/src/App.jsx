import React, { useEffect, useState } from 'react'
import { api, hasToken, setToken } from './api.js'
import Login from './pages/Login.jsx'
import Dashboard from './pages/Dashboard.jsx'
import ModulePage from './pages/ModulePage.jsx'

export default function App() {
  const [domain, setDomain] = useState(null)
  const [user, setUser] = useState(null)
  const [modules, setModules] = useState([])
  const [active, setActive] = useState('home')

  useEffect(() => { api('/domain').then(setDomain).catch(() => {}) }, [])
  useEffect(() => {
    if (!hasToken()) return
    api('/me').then(setUser).catch(() => setToken(''))
  }, [])
  useEffect(() => { if (user) api('/modules').then(setModules) }, [user])
  useEffect(() => {
    const t = domain?.theme; if (!t) return
    const r = document.documentElement.style
    Object.entries({ '--primary': t.primary, '--accent': t.accent, '--surface': t.surface, '--text': t.text })
      .forEach(([k, v]) => v && r.setProperty(k, v))
  }, [domain])

  if (!user) return <Login domain={domain} onLogin={(u) => setUser(u)} />
  const mod = modules.find((m) => m.id === active)

  return (
    <>
      <div className="topbar">
        <div className="logo">IWAMIS<b>·AI</b></div>
        <div style={{ fontSize: 13, opacity: .85 }}>{domain?.long_name}</div>
        <div className="spacer" />
        <div className="who">{user.full_name || user.username} · {user.role_label} · {user.scope_level === 'state' ? 'All divisions' : `${user.scope_ids.length} division(s)`}</div>
        <button onClick={() => { setToken(''); setUser(null) }}>Sign out</button>
      </div>
      {domain?.data_as_of && <div className="notice">Data snapshot: {domain.data_as_of}. Figures are computed directly from WAMIS records; AI text is checked against them.</div>}
      <div className="layout">
        <div className="nav">
          <button className={active === 'home' ? 'active' : ''} onClick={() => setActive('home')}>Dashboard</button>
          {modules.map((m) => (
            <button key={m.id} className={active === m.id ? 'active' : ''} onClick={() => setActive(m.id)}>
              <span className="no">{m.no}</span>{m.name}
            </button>
          ))}
        </div>
        <div className="main">
          {active === 'home' || !mod
            ? <Dashboard modules={modules} domain={domain} onOpen={setActive} />
            : <ModulePage key={mod.id} module={mod} />}
        </div>
      </div>
    </>
  )
}
