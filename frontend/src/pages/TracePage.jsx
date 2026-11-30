import React, { useEffect, useState } from 'react'
import { api, fmt } from '../api.js'
import DataTable from '../components/DataTable.jsx'
import Download from '../components/Download.jsx'
import { downloadCSV, downloadXLSX, kpiRows } from '../export.js'

// Work Trace — one work's journey: proposal → approvals → tender & contract →
// execution (site inspections, EOT) → quality → bills → maintenance.
// Each section is fetched under the user's role; sections the role cannot
// open are shown as such (never silently hidden).
const ICON = { tender: 'fas fa-file-signature', eot: 'fas fa-calendar-plus', site: 'fas fa-person-digging',
  quality: 'fas fa-clipboard-check', bills: 'fas fa-file-invoice-dollar', maintenance: 'fas fa-screwdriver-wrench' }

function Search({ onPick, initial = '' }) {
  const [q, setQ] = useState(initial); const [res, setRes] = useState(null); const [busy, setBusy] = useState(false)
  const run = async (text) => {
    if (!text.trim()) return
    setBusy(true)
    try { const r = await api(`/trace/search?q=${encodeURIComponent(text.trim())}`); setRes(r.rows)
      if (r.rows.length === 1 && /^\d+$/.test(text.trim())) onPick(r.rows[0].project_id) }
    catch (err) { setRes({ error: err.message }) } finally { setBusy(false) }
  }
  const go = (e) => { e?.preventDefault(); run(q) }
  useEffect(() => { if (initial) run(initial) }, [])
  return (
    <div className="card">
      <div className="card-header"><i className="fas fa-magnifying-glass" />Find a work</div>
      <div className="card-body">
        <form className="trace-search" onSubmit={go}>
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Work ID, or words from the work title (e.g. Akhnoor road)" maxLength={80} autoFocus />
          <button className="btn btn-primary" disabled={busy}><i className="fas fa-route" /> Trace</button>
        </form>
        {res?.error && <div className="err mt">{res.error}</div>}
        {Array.isArray(res) && (res.length === 0 ? <div className="empty mt">No work matches within your scope.</div> : (
          <div className="trace-results mt">{res.map((r) => (
            <button key={r.project_id} type="button" className="trace-hit" onClick={() => onPick(r.project_id)}>
              <b>{r.project_title}</b><span>Work {r.project_id} · {r.division_name} · progress {fmt(r.progress_pct)}%</span>
            </button>))}</div>))}
      </div>
    </div>
  )
}

function Stage({ label, date, done, sub }) {
  return <div className={`ts ${done ? 'done' : ''}`}><i />{label}<b>{date ? fmt(date) : '—'}</b>{sub && <small>{sub}</small>}</div>
}

export default function TracePage({ workId, query = '', onPick, onAsk }) {
  const [tr, setTr] = useState(null)
  useEffect(() => {
    if (!workId) { setTr(null); return }
    setTr({ loading: true })
    api(`/trace/${workId}`).then(setTr).catch((e) => setTr({ error: e.message }))
  }, [workId])
  const o = tr?.overview; const L = tr?.overview_labels || {}
  const sec = (g) => tr?.sections?.find((s) => s.group === g)
  const tender = sec('tender')?.rows?.[0]
  const bills = sec('bills')?.rows || []
  const exportBook = () => downloadXLSX(null, null, `work trace ${workId}`, { template: 'work_trace', scope: tr.scope }, [
    { name: 'Overview', title: `Work ${workId} — ${o.project_title}`, rows: kpiRows(o, L) },
    ...tr.sections.filter((s) => s.status === 'ok').map((s) => ({ name: s.title, title: `${s.title} — work ${workId}`,
      rows: s.rows.length ? s.rows : [{ note: 'No records for this work.' }], labels: s.labels })),
  ])
  const exportAll = () => downloadCSV([
    ...kpiRows(o, L).map((r) => ({ section: 'Overview', ...r })),
    ...tr.sections.flatMap((s) => s.rows.map((r) => ({ section: s.title, metric: '', value: '',
      ...Object.fromEntries(Object.entries(r).map(([k, v]) => [s.labels?.[k] || k, v])) })))],
  null, `work trace ${workId}`, { template: 'work_trace' })

  return (
    <>
      <h1 className="page-title"><i className="fas fa-route" style={{ color: 'var(--wm-gold)', marginRight: 8 }} />Work Trace</h1>
      <div className="sub">The full journey of one work across modules. Sections follow your role and division scope.</div>
      {!workId && <Search onPick={onPick} initial={query} />}
      {tr?.loading && <div className="empty">Loading…</div>}
      {tr?.error && <><div className="err">{tr.error}</div><Search onPick={onPick} /></>}
      {o && <>
        <div className="card trace-head">
          <div className="card-header"><i className="fas fa-hard-hat" /><span className="no">Work {o.project_id}</span>{o.project_title}
            <span style={{ marginLeft: 'auto', display: 'flex', gap: 8 }}>
              <button className="btn btn-outline sm" onClick={() => onPick(null)}><i className="fas fa-magnifying-glass" /> Another work</button>
              <Download label="Download" csv={exportAll} xlsx={exportBook} />
            </span></div>
          <div className="card-body">
            <div className="trace-facts">
              {['division_name', 'district_name', 'scheme_name', 'asset_type', 'aa_amount', 'ts_amount', 'scheduled_completion', 'last_inspection_date'].map((k) => (
                <div key={k}><span>{L[k] || k}</span><b>{fmt(o[k])}</b></div>))}
            </div>
            <div className="trace-progress" title={`${fmt(o.progress_pct)}% physical progress`}>
              <div className="bar"><div style={{ width: `${Math.min(100, o.progress_pct || 0)}%` }} /></div>
              <b>{fmt(o.progress_pct)}%</b><span>physical progress</span>
            </div>
            <div className="trace-stages">
              <Stage label="Proposed" date={o.proposed_on} done={!!o.proposed_on} />
              <Stage label="AA accorded" date={o.aa_approval_date} done={!!o.aa_approval_date} sub={o.aa_approval_no} />
              <Stage label="TS accorded" date={o.ts_approval_date} done={!!o.ts_approval_date} sub={o.ts_approval_no} />
              <Stage label="Tendered" date={tender?.tender_date} done={!!tender} />
              <Stage label="Agreement" date={tender?.agreement_date} done={!!tender?.agreement_date} sub={tender?.agreement_number} />
              <Stage label="Work started" date={o.commence_date} done={!!o.commence_date} />
              <Stage label="Last RA bill" date={bills[0]?.bill_date} done={bills.length > 0} sub={bills.length ? `${bills.length} bill(s)` : ''} />
              <Stage label="Completed" date={o.progress_pct >= 100 ? (o.last_inspection_date || '') : null} done={o.progress_pct >= 100} />
            </div>
          </div>
        </div>
        <div className="trace-sections">
          {tr.sections.map((s) => (
            <div key={s.id} className="card">
              <div className="card-header"><i className={ICON[s.group] || 'fas fa-table'} />{s.title}
                <span className="sub" style={{ margin: '0 0 0 8px' }}>· {s.module_name}</span>
                {s.rows.length > 0 && <Download csv={() => downloadCSV(s.rows, s.labels, `work ${workId} ${s.title}`, { template: s.id, scope: tr.scope })} />}</div>
              <div className="card-body">
                {s.status === 'not_permitted' ? <div className="empty"><i className="fas fa-lock" /> Not available to your role.</div>
                  : s.rows.length === 0 ? <div className="empty">No records for this work.</div>
                  : s.rows.length === 1 ? <div className="trace-facts">{Object.entries(s.rows[0]).filter(([k]) => !k.endsWith('_id')).map(([k, v]) => (
                      <div key={k}><span>{s.labels?.[k] || k.replaceAll('_', ' ')}</span><b>{fmt(v)}</b></div>))}</div>
                  : <DataTable rows={s.rows} labels={s.labels} index={false} />}
              </div>
            </div>
          ))}
        </div>
        <div className="sub mt">Scope: {tr.scope}. <a onClick={onAsk}>Ask IWAMS Sahayak</a> about this work's division or scheme.</div>
      </>}
    </>
  )
}
