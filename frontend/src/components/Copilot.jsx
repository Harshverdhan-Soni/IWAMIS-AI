import React, { useEffect, useRef, useState } from 'react'
import { api, fmt } from '../api.js'
import DataTable from './DataTable.jsx'
import { ChartFor, ForecastChart } from './Charts.jsx'
import Download from './Download.jsx'
import { downloadCSV, downloadPNG, downloadSVG, downloadChat, forecastRows, digestRows, kpiRows, stageRows, specFor } from '../export.js'

// IWAMS Sahayak — docked assistant rail (same structure/classes as the WAMIS app
// panel: #wamisAiPanel / .wai-*). Suggested questions follow the module the user
// is in (modules.yaml → suggestions; dashboard → domain.yaml home_suggestions).

function Badge({ v }) {
  if (!v) return null
  if (v.status === 'verified') return <span className="wai-badge ok"><i className="fas fa-shield-halved" /> Figures verified against the data</span>
  if (v.status === 'flagged') return <span className="wai-badge warn"><i className="fas fa-triangle-exclamation" /> AI text withheld — computed figures shown</span>
  return <span className="wai-badge ok"><i className="fas fa-calculator" /> Computed from the data</span>
}

function exportsFor(r) {
  const name = r.title || 'copilot answer', meta = { template: r.template, source: 'copilot', scope: r.scope }
  if (r.shape === 'forecast' && r.forecast?.ok) {
    const spec = { kind: 'forecast', f: r.forecast }
    return { csv: () => downloadCSV(forecastRows(r.forecast), null, name, meta), png: () => downloadPNG(spec, name, r.scope || '', meta), svg: () => downloadSVG(spec, name, r.scope || '', meta) }
  }
  if (r.shape === 'digest' && r.parts?.length) return { csv: () => downloadCSV(digestRows(r.parts), null, name, meta) }
  if (!r.rows?.length) return {}
  const isStages = r.shape === 'scalar' && r.chart?.type === 'segments'
  const rows = isStages ? stageRows(r.rows[0], r.chart.parts, r.labels) : r.shape === 'scalar' ? kpiRows(r.rows[0], r.labels) : r.rows
  const spec = specFor(r.chart, r.rows, null, r.labels)
  return { csv: () => downloadCSV(rows, r.shape === 'table' ? r.labels : null, name, meta),
           png: spec ? () => downloadPNG(spec, name, r.scope || '', meta) : null, svg: spec ? () => downloadSVG(spec, name, r.scope || '', meta) : null }
}

function BotMsg({ r, ask, onTrace }) {
  const ex = exportsFor(r)
  return (
    <div className="wai-msg bot">
      {r.answer}
      {r.shape === 'table' && r.rows?.length > 0 && r.chart && <div style={{ marginTop: 8 }}><ChartFor chart={r.chart} rows={r.rows} labels={r.labels} compactRows /></div>}
      {r.shape === 'table' && r.rows?.length > 0 && <DataTable rows={r.rows} labels={r.labels} compact prefer={r.chart?.value} onTrace={onTrace} />}
      {r.shape === 'scalar' && r.chart?.type === 'segments' && <div style={{ marginTop: 8 }}><ChartFor chart={r.chart} rows={r.rows} labels={r.labels} compactRows /></div>}
      {r.shape === 'forecast' && r.forecast?.ok && <div style={{ marginTop: 8 }}><ForecastChart f={r.forecast} height={170} historyMonths={12} /></div>}
      {r.shape === 'digest' && r.parts?.map((p) => (
        <div key={p.template} className="wai-part"><b>{p.title}</b>
          {p.chart?.type === 'segments'
            ? <ChartFor chart={p.chart} rows={p.rows} labels={p.labels} compactRows />
            : Object.entries(p.rows?.[0] || {}).map(([k, v]) => <div className="kv" key={k}><span>{p.labels?.[k] || k}</span><b>{fmt(v)}</b></div>)}
        </div>
      ))}
      {r.shape === 'trace' && r.trace && onTrace && <div style={{ marginTop: 8 }}>
        <button className="wai-chip on" type="button" onClick={() => onTrace(r.trace.project_id)}><i className="fas fa-route" /> Open Work Trace · {r.trace.project_id}</button></div>}
      {r.shape === 'trace_pick' && r.works?.length > 0 && <div className="wai-picks">{r.works.map((w) => (
        <button key={w.project_id} type="button" className="trace-hit" onClick={() => onTrace?.(w.project_id)}>
          <b>{w.title}</b><span>Work {w.project_id} · {w.division}</span></button>))}</div>}
      <div><Badge v={r.verification} /></div>
      {r.suggestions?.length > 0 && <div className="btns" style={{ marginTop: 8 }}>{r.suggestions.map((s) => <button key={s.id} className="wai-chip" onClick={() => ask(s.title)}>{s.title}</button>)}</div>}
      {r.template && <div className="meta">Analysis: {r.title}{r.scope ? ` · ${r.scope}` : ''}</div>}
      {(ex.csv || ex.png) && <Download label="Download" {...ex} />}
    </div>
  )
}

export default function Copilot({ open, onClose, module, moduleName, moduleSummary, suggestions = [], name = 'IWAMS Sahayak', user, onTrace }) {
  const [msgs, setMsgs] = useState([])
  const [q, setQ] = useState('')
  const [busy, setBusy] = useState(false)
  const body = useRef(null); const input = useRef(null)
  useEffect(() => { body.current && (body.current.scrollTop = body.current.scrollHeight) }, [msgs, busy])
  useEffect(() => { if (open) setTimeout(() => input.current?.focus(), 60) }, [open])

  const ask = async (text) => {
    const message = (text ?? q).trim(); if (!message || busy) return
    setQ(''); setBusy(true); setMsgs((m) => [...m, { me: true, text: message, at: new Date().toLocaleString('en-IN') }])
    try { const r = await api('/chat', { method: 'POST', body: { message, module } }); setMsgs((m) => [...m, { r }]) }
    catch (e) { setMsgs((m) => [...m, { r: { answer: e.message } }]) }
    finally { setBusy(false) }
  }

  return (
    <aside className={`wamis-ai-panel${open ? ' open' : ''}`} aria-hidden={!open}>
      <div className="wai-head">
        <div className="wai-orb"><i className="fas fa-wand-magic-sparkles" /></div>
        <div className="wai-head-txt"><b>{name}</b><small>AI assistant · online</small></div>
        {msgs.length > 0 && <button className="wai-dl" type="button" title="Download this conversation — questions, answers, tables and charts (HTML; print to PDF)" onClick={() => downloadChat(msgs, user)}><i className="fas fa-file-arrow-down" /> Chat</button>}
        <button className="wai-x" type="button" onClick={onClose} aria-label="Close" style={msgs.length ? { marginLeft: 6 } : {}}><i className="fas fa-xmark" /></button>
      </div>
      <div className="wai-body" ref={body}>
        <div className="wai-msg bot"><b>Namaskar</b>{'\n'}{moduleName
          ? <>You are in <b>{moduleName}</b>. Ask me about {moduleSummary ? moduleSummary.replace(/\.$/, '').toLowerCase() : 'this module'} — or try a suggestion below.</>
          : <>Ask me about any of your modules — works, proposals, tenders, bills, quality, safety or citizen services.</>} Every figure I give is computed from the data, never guessed.</div>
        {msgs.map((m, i) => m.me ? <div key={i} className="wai-msg me">{m.text}</div> : <BotMsg key={i} r={m.r} ask={ask} onTrace={onTrace} />)}
        {busy && <div className="wai-msg bot"><span className="typing"><span /><span /><span /></span></div>}
      </div>
      {suggestions.length > 0 && <div className="wai-quick">
        <div className="wai-quick-h"><i className="fas fa-lightbulb" /> Suggested{moduleName ? ` for ${moduleName}` : ''}</div>
        {suggestions.map((sg) => <button key={sg.label} className="wai-chip" type="button" title={sg.q} onClick={() => ask(sg.q)}>{sg.label}</button>)}
      </div>}
      <div className="wai-input">
        <input ref={input} value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && ask()} placeholder={moduleName ? `Ask about ${moduleName}…` : "Ask IWAMS Sahayak…"} maxLength={500} />
        <button type="button" onClick={() => ask()} disabled={busy} aria-label="Send"><i className="fas fa-paper-plane" /></button>
      </div>
    </aside>
  )
}
