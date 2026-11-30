import React, { useState } from 'react'
import { api } from '../api.js'
import ResultTable from './ResultTable.jsx'

export default function Chat({ module, examples = [] }) {
  const [msgs, setMsgs] = useState([]); const [q, setQ] = useState(''); const [busy, setBusy] = useState(false)
  const ask = async (text) => {
    const message = (text ?? q).trim(); if (!message) return
    setQ(''); setBusy(true); setMsgs((m) => [...m, { who: 'user', text: message }])
    try { const r = await api('/chat', { method: 'POST', body: { message, module } }); setMsgs((m) => [...m, { who: 'bot', r }]) }
    catch (e) { setMsgs((m) => [...m, { who: 'bot', r: { answer: e.message, mode: 'error' } }]) }
    finally { setBusy(false) }
  }
  return (
    <div className="card chat">
      <h3>Ask in plain English</h3>
      {examples.length > 0 && <div className="chips">{examples.map((e) => <button className="chip" key={e} onClick={() => ask(e)}>{e}</button>)}</div>}
      {msgs.map((m, i) => m.who === 'user'
        ? <div key={i} className="msg user">{m.text}</div>
        : <div key={i} className="msg bot">
            {m.r.answer}
            {m.r.verification && <div><span className={`badge ${m.r.verification.status}`}>
              {m.r.verification.status === 'flagged' ? 'AI text withheld — computed figures shown' : m.r.verification.status === 'verified' ? 'Figures verified against WAMIS data' : 'Computed from WAMIS data'}
            </span></div>}
            {m.r.shape === 'table' && <div style={{ marginTop: 8 }}><ResultTable rows={m.r.rows} labels={m.r.labels} /></div>}
            {m.r.suggestions?.length > 0 && <div className="chips">{m.r.suggestions.map((s) => <button className="chip" key={s.id} onClick={() => ask(s.title)}>{s.title}</button>)}</div>}
            {m.r.template && <div className="sub" style={{ margin: '6px 0 0' }}>Analysis: {m.r.title} · {m.r.scope}</div>}
          </div>)}
      <div className="row">
        <input value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && ask()} placeholder="e.g. Which works are delayed in my division?" maxLength={500} />
        <button className="primary" onClick={() => ask()} disabled={busy}>{busy ? '…' : 'Ask'}</button>
      </div>
    </div>
  )
}
