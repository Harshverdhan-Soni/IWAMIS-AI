import React, { useEffect, useState } from 'react'
import { api } from '../api.js'
import KpiTiles from '../components/KpiTiles.jsx'
import DataTable from '../components/DataTable.jsx'

// Per-module analytics: KPI tile groups, one-click analyses (tables), scope note.
export default function ModulePage({ module, onAsk }) {
  const [data, setData] = useState(null); const [err, setErr] = useState('')
  const [sel, setSel] = useState(null); const [result, setResult] = useState(null)
  useEffect(() => { api(`/modules/${module.id}/kpis`).then(setData).catch((e) => setErr(e.message)) }, [module.id])
  const run = async (t) => {
    setSel(t.id); setResult({ loading: true })
    try { setResult(await api(`/templates/${t.id}/run`, { method: 'POST', body: { params: {} } })) }
    catch (e) { setResult({ error: e.message }) }
  }
  const analyses = module.templates.filter((t) => !t.kpi)
  return (
    <>
      <h1 className="page-title"><i className={module.icon} style={{ color: 'var(--wm-gold)', marginRight: 8 }} />{module.name}</h1>
      <div className="sub">{module.summary}{data ? ` Scope: ${data.scope}.` : ''}</div>
      {err && <div className="err">{err}</div>}
      {data?.kpis.map((k) => (
        <div key={k.id} className="mt">
          <div className="sub" style={{ margin: '0 0 8px', fontWeight: 700, color: 'var(--wm-primary)' }}>{k.title}</div>
          {k.error ? <div className="err">{k.error}</div> : <KpiTiles values={k.values} labels={k.labels} />}
        </div>
      ))}
      <div className="card mt">
        <div className="section-head"><i className="fas fa-table-list" /> Analyses</div>
        <div className="card-body">
          <div className="btns">
            {analyses.map((t) => <button key={t.id} className={`btn btn-outline${sel === t.id ? ' on' : ''}`} onClick={() => run(t)}>{t.title}</button>)}
            <button className="btn btn-primary" onClick={onAsk}><i className="fas fa-wand-magic-sparkles" /> Ask the Copilot</button>
          </div>
          {result && <div className="mt">
            {result.loading ? <div className="empty">Running…</div> : result.error ? <div className="err">{result.error}</div> : (
              <>
                <div className="sub" style={{ margin: '0 0 8px' }}><b style={{ color: 'var(--wm-ink)' }}>{result.title}</b> · {result.scope}</div>
                <DataTable rows={result.rows} labels={result.labels} />
              </>
            )}
          </div>}
        </div>
      </div>
    </>
  )
}
