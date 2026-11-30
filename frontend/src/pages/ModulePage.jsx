import React, { useEffect, useState } from 'react'
import { api } from '../api.js'
import KpiCard from '../components/KpiCard.jsx'
import ResultTable from '../components/ResultTable.jsx'
import Chat from '../components/Chat.jsx'

// Per-module analytics: KPI cards, a list of ready analyses (run on click), and module-scoped chat.
export default function ModulePage({ module }) {
  const [data, setData] = useState(null); const [err, setErr] = useState(''); const [result, setResult] = useState(null)
  useEffect(() => { api(`/modules/${module.id}/kpis`).then(setData).catch((e) => setErr(e.message)) }, [module.id])
  const run = async (t) => { setResult({ title: t.title, loading: true }); try { setResult(await api(`/templates/${t.id}/run`, { method: 'POST', body: { params: {} } })) } catch (e) { setResult({ title: t.title, error: e.message }) } }
  const analyses = module.templates.filter((t) => !t.kpi)
  return (
    <>
      <h1>{module.no} · {module.name}</h1>
      <div className="sub">{module.summary} {data && `Scope: ${data.scope}.`}</div>
      {err && <div className="err">{err}</div>}
      <div className="grid">{data?.kpis.map((k) => <KpiCard key={k.id} kpi={k} />)}</div>
      <div className="card" style={{ marginTop: 14 }}>
        <h3>Analyses</h3>
        <div className="chips">{analyses.map((t) => <button key={t.id} className="chip" onClick={() => run(t)}>{t.title}</button>)}</div>
        {result && <div style={{ marginTop: 10 }}>
          <b>{result.title}</b> {result.scope && <span className="sub">· {result.scope}</span>}
          {result.loading ? <div className="sub">Running…</div> : result.error ? <div className="err">{result.error}</div> : <ResultTable rows={result.rows} labels={result.labels} />}
        </div>}
      </div>
      <div style={{ marginTop: 14 }}><Chat module={module.id} examples={analyses.slice(0, 3).map((t) => t.title)} /></div>
    </>
  )
}
