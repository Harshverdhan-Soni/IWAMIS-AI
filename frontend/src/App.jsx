import React, { useEffect, useState } from 'react'
import { api, hasToken, setToken } from './api.js'
import Login from './pages/Login.jsx'
import Dashboard from './pages/Dashboard.jsx'
import ModulePage from './pages/ModulePage.jsx'
import Sidebar from './components/Sidebar.jsx'
import Header from './components/Header.jsx'
import Copilot from './components/Copilot.jsx'
import { setBrand } from './export.js'

export default function App() {
  const [domain, setDomain] = useState(null)
  const [user, setUser] = useState(null)
  const [modules, setModules] = useState([])
  const [active, setActive] = useState('home')
  const [aiOpen, setAiOpen] = useState(false)

  useEffect(() => { api('/domain').then((d) => {
    setDomain(d)
    setBrand({ product: d.name, assistant: d.theme?.assistant_name, file: (d.theme?.brand || 'iwams').toLowerCase() })
    if (d.name) document.title = d.name
  }).catch(() => {}) }, [])
  useEffect(() => { if (hasToken()) api('/me').then(setUser).catch(() => setToken('')) }, [])
  useEffect(() => { if (user) api('/modules').then(setModules) }, [user])
  useEffect(() => { document.body.classList.toggle('wai-open', aiOpen) }, [aiOpen])

  if (!user) return <Login domain={domain} onLogin={setUser} />
  const mod = modules.find((m) => m.id === active)
  const logout = () => { setToken(''); setUser(null); setAiOpen(false) }

  return (
    <>
      <Sidebar domain={domain} modules={modules} active={active} onOpen={setActive} />
      <div className="page">
        <Header domain={domain} user={user} onToggleSide={() => document.body.classList.toggle('shrink')}
                onToggleAi={() => setAiOpen((o) => !o)} onLogout={logout} />
        <div className="breadcrumb-holder">
          <a onClick={() => setActive('home')}>Home</a>
          {mod && <><span className="sep">›</span><span className="active">{mod.menu_label || mod.name}</span></>}
        </div>
        {domain?.show_data_notice && (domain.data_mode === 'demo'
          ? <div className="notice demo"><i className="fas fa-circle-info" />Figures shown are sample data for review.</div>
          : <div className="notice"><i className="fas fa-database" />Offline snapshot of the J&amp;K PWD database ({domain.data_as_of}).</div>)}
        <main className="content">
          {mod ? <ModulePage key={mod.id} module={mod} onAsk={() => setAiOpen(true)} />
               : <Dashboard modules={modules} onOpen={setActive} />}
        </main>
      </div>
      <Copilot open={aiOpen} onClose={() => setAiOpen(false)} module={mod?.id} moduleName={mod?.name}
               moduleSummary={mod?.summary}
               suggestions={mod ? (mod.suggestions || []) : (domain?.home_suggestions || [])}
               name={domain?.theme?.assistant_name || 'IWAMS Sahayak'} user={user} />
    </>
  )
}
