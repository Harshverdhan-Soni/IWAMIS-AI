import React, { useEffect, useState } from 'react'
import { api } from '../api.js'
import KpiTiles from '../components/KpiTiles.jsx'
import DataTable from '../components/DataTable.jsx'
import { ChartFor } from '../components/Charts.jsx'
import ForecastCard from '../components/ForecastCard.jsx'
import Download from '../components/Download.jsx'
import FilterBar, { NotFiltered, qs } from '../components/FilterBar.jsx'
import { downloadCSV, downloadPNG, downloadSVG, kpiRows, stageRows, specFor } from '../export.js'

// Per-module analytics:
//   1. KPI tiles (headline numbers)
//   2. Visual analytics — stage bars for workflow KPIs + featured charts (trend, rankings)
//   3. Analyses — one-click tables, each with its chart above the table
export default function ModulePage({ module, onAsk, onTrace }) {
  const [data, setData] = useState(null); const [err, setErr] = useState('')
  const [featured, setFeatured] = useState({})
  const [forecasts, setForecasts] = useState({})
  const [sel, setSel] = useState(null); const [result, setResult] = useState(null)
  const [filters, setFilters] = useState({})
  const supported = [...new Set(module.templates.flatMap((t) => t.filters || []))]
  const fkey = qs(filters)
  const params = Object.fromEntries(Object.entries(filters).filter(([, v]) => v !== ''))
  const { fy, ...noFy } = params            // forecasts need full monthly history

  useEffect(() => {
    setData(null); setErr('')
    api(`/modules/${module.id}/kpis${fkey}`).then(setData).catch((e) => setErr(e.message))
    module.templates.filter((t) => t.featured && t.shape === 'table').forEach((t) =>
      api(`/templates/${t.id}/run`, { method: 'POST', body: { params } })
        .then((r) => setFeatured((f) => ({ ...f, [t.id]: r })))
        .catch((e) => setFeatured((f) => ({ ...f, [t.id]: { error: e.message } }))))
    module.templates.filter((t) => t.forecast).forEach((t) =>
      api(`/templates/${t.id}/forecast${qs(noFy)}`).then((r) => setForecasts((f) => ({ ...f, [t.id]: r })))
        .catch((e) => setForecasts((f) => ({ ...f, [t.id]: { ok: false, reason: e.message, series: t.title } }))))
    if (sel) run(module.templates.find((t) => t.id === sel))
  }, [module.id, fkey])

  const run = async (t) => {
    if (!t) return
    setSel(t.id); setResult({ loading: true })
    try { setResult(await api(`/templates/${t.id}/run`, { method: 'POST', body: { params } })) }
    catch (e) { setResult({ error: e.message }) }
  }
  const kpis = data?.kpis || []
  // A stage bar replaces the tiles only when it covers every figure (pure workflow KPIs)
  const coversAll = (k) => k.chart?.type === 'segments' && Object.keys(k.labels || {}).every((x) => k.chart.parts.includes(x))
  const tileKpis = kpis.filter((k) => !coversAll(k))
  const stageKpis = kpis.filter((k) => k.chart?.type === 'segments')
  const featuredTables = module.templates.filter((t) => t.featured && t.shape === 'table')
  const analyses = module.templates.filter((t) => !t.kpi)

  return (
    <>
      <h1 className="page-title"><i className={module.icon} style={{ color: 'var(--wm-gold)', marginRight: 8 }} />{module.name}</h1>
      <div className="sub">{module.summary}{data ? ` Scope: ${data.scope}.` : ''}</div>
      <FilterBar supported={supported} value={filters} onChange={setFilters} />
      {err && <div className="err">{err}</div>}

      {tileKpis.map((k) => (
        <div key={k.id} className="mt">
          <div className="kpi-head"><span className="t">{k.title}</span><NotFiltered keys={k.not_applied} />
            {!k.error && <Download csv={() => downloadCSV(kpiRows(k.values, k.labels), null, k.title, { template: k.id, scope: data?.scope })} />}</div>
          {k.error ? <div className="err">{k.error}</div> : <KpiTiles values={k.values} labels={k.labels} />}
        </div>
      ))}

      {module.templates.some((t) => t.forecast) && <>
        <div className="section-title"><i className="fas fa-wand-magic-sparkles" /> Outlook — next 6 months
          {fy && <span className="nf-tag" title="A forecast needs the full monthly history, so the financial-year filter is not applied to the outlook."><i className="fas fa-circle-info" /> Full history used (FY filter not applied)</span>}</div>
        <div className="viz-grid">{module.templates.filter((t) => t.forecast).map((t) => <ForecastCard key={t.id} f={forecasts[t.id]} />)}</div>
      </>}

      {(stageKpis.length > 0 || featuredTables.length > 0) && <>
        <div className="section-title"><i className="fas fa-chart-simple" /> Visual analytics</div>
        <div className="viz-grid">
          {stageKpis.map((k) => (
            <div key={k.id} className="card viz-card">
              <div className="card-header"><i className="fas fa-diagram-next" />{k.title}<NotFiltered keys={k.not_applied} />
                {!k.error && <Download csv={() => downloadCSV(stageRows(k.values, k.chart.parts, k.labels), { share_pct: 'Share (%)' }, k.title, { template: k.id, scope: data?.scope })}
                  png={() => downloadPNG(specFor(k.chart, null, k.values, k.labels), k.title, data?.scope || '', { template: k.id })}
                  svg={() => downloadSVG(specFor(k.chart, null, k.values, k.labels), k.title, data?.scope || '', { template: k.id })} />}</div>
              <div className="card-body">{k.error ? <div className="err">{k.error}</div> : <ChartFor chart={k.chart} values={k.values} labels={k.labels} />}</div>
            </div>
          ))}
          {featuredTables.map((t) => {
            const r = featured[t.id]
            return (
              <div key={t.id} className="card viz-card">
                <div className="card-header"><i className={t.chart?.type === 'line' ? 'fas fa-chart-line' : 'fas fa-chart-bar'} />{t.title}<NotFiltered keys={r?.not_applied} />
                  {r?.rows && <Download csv={() => downloadCSV(r.rows, r.labels, t.title, { template: t.id, scope: r.scope })}
                    png={() => downloadPNG(specFor(t.chart, r.rows), t.title, r.scope || '', { template: t.id })}
                    svg={() => downloadSVG(specFor(t.chart, r.rows), t.title, r.scope || '', { template: t.id })} />}</div>
                <div className="card-body">
                  {!r ? <div className="empty">Loading…</div> : r.error ? <div className="err">{r.error}</div>
                    : <ChartFor chart={t.chart} rows={r.rows} labels={r.labels} />}
                </div>
              </div>
            )
          })}
        </div>
      </>}

      <div className="card mt">
        <div className="section-head"><i className="fas fa-table-list" /> Analyses</div>
        <div className="card-body">
          <div className="btns">
            {analyses.map((t) => <button key={t.id} className={`btn btn-outline${sel === t.id ? ' on' : ''}`} onClick={() => run(t)}>
              {t.chart && <i className={t.chart.type === 'line' ? 'fas fa-chart-line' : 'fas fa-chart-bar'} style={{ marginRight: 6, opacity: .7 }} />}{t.title}</button>)}
            <button className="btn btn-primary" onClick={onAsk}><i className="fas fa-wand-magic-sparkles" /> Ask IWAMS Sahayak</button>
          </div>
          {result && <div className="mt">
            {result.loading ? <div className="empty">Running…</div> : result.error ? <div className="err">{result.error}</div> : (
              <>
                <div className="kpi-head"><span className="sub" style={{ margin: 0 }}><b style={{ color: 'var(--wm-ink)' }}>{result.title}</b> · {result.scope} <NotFiltered keys={result.not_applied} /></span>
                  <Download label="Download"
                    csv={() => downloadCSV(result.shape === 'scalar' && result.chart?.type === 'segments' ? stageRows(result.rows?.[0], result.chart.parts, result.labels) : result.rows, result.labels, result.title, { template: result.template, scope: result.scope })}
                    png={result.chart ? () => downloadPNG(specFor(result.chart, result.rows, null, result.labels), result.title, result.scope, { template: result.template }) : null}
                    svg={result.chart ? () => downloadSVG(specFor(result.chart, result.rows, null, result.labels), result.title, result.scope, { template: result.template }) : null} /></div>
                {result.chart && result.chart.type !== 'segments' && <div style={{ marginBottom: 14 }}><ChartFor chart={result.chart} rows={result.rows} labels={result.labels} /></div>}
                {result.shape === 'scalar' && result.chart?.type === 'segments'
                  ? <ChartFor chart={result.chart} rows={result.rows} labels={result.labels} />
                  : <DataTable rows={result.rows} labels={result.labels} onTrace={onTrace} />}
              </>
            )}
          </div>}
        </div>
      </div>
    </>
  )
}
