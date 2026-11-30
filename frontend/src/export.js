// Client-side exports: formatted Excel (.xlsx), raw CSV, chart SVG/PNG, chat transcript HTML.
// Exports contain only data the user already sees (same RBAC scope); each
// export is recorded in the audit log via /api/audit/export.
import { api } from './api.js'
import { workbook } from './xlsx.js'

// Brand names come from the domain pack (set once by App)
let BRAND = { product: 'IWAMS AI', assistant: 'IWAMS Sahayak', file: 'iwams' }
export const setBrand = (b) => { BRAND = { ...BRAND, ...b } }

const NAVY = '#0d2c5f', GOLD = '#c8962a', INK = '#14202e', MUTED = '#6b7a8c', LINE = '#e6eaf0'
const RAMP = ['#b9c8e3', '#7a96c6', '#3d6199', '#0d2c5f']

// ── helpers ───────────────────────────────────────────────────────────
const stamp = () => {
  const d = new Date(), p = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}`
}
const human = (k) => String(k).replaceAll('_', ' ')
export const slug = (s) => String(s || 'export').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60)
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))
const fmtN = (v) => (typeof v === 'number' ? v.toLocaleString('en-IN', { maximumFractionDigits: 2 }) : v ?? '—')
const compact = (v) => {
  if (typeof v !== 'number') return fmtN(v)
  const a = Math.abs(v)
  if (a >= 1e7) return `${(v / 1e7).toFixed(1)} Cr`
  if (a >= 1e5) return `${(v / 1e5).toFixed(1)} L`
  return fmtN(v)
}
const monthLabel = (s) => {
  const [y, m] = String(s).split('-'); const d = new Date(+y, +m - 1, 1)
  return isNaN(d) ? s : d.toLocaleString('en-IN', { month: 'short' }) + ' ' + String(y).slice(2)
}

function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a'); a.href = url; a.download = filename
  document.body.appendChild(a); a.click(); a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1500)
}

function audit(what, meta = {}) {
  api('/audit/export', { method: 'POST', body: { what, ...meta } }).catch(() => {})
}

// ── CSV ───────────────────────────────────────────────────────────────
const cell = (v) => {
  if (v === null || v === undefined) return ''
  const s = String(v)
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
}
export function toCSV(rows, labels) {
  labels = labels || {}
  if (!rows?.length) return ''
  const cols = Object.keys(rows[0])
  const head = cols.map((c) => cell(labels[c] || human(c))).join(',')
  return [head, ...rows.map((r) => cols.map((c) => cell(r[c])).join(','))].join('\r\n')
}
// Table downloads offer two formats from the same call site: the Download menu
// runs the caller's csv() callback inside asFormat('xlsx', …) for the Excel item.
let TABLE_FORMAT = 'csv'
export function asFormat(fmt, fn) { const prev = TABLE_FORMAT; TABLE_FORMAT = fmt; try { fn() } finally { TABLE_FORMAT = prev } }

const generated = () => `Generated ${new Date().toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })} · ${BRAND.product}`
const FOOT = () => `Computed directly from the data by ${BRAND.product}; contains only records within the downloading user's access. Amounts are in ₹ lakh where the column says so.`
const titleCase = (s) => String(s || '').replace(/^./, (m) => m.toUpperCase())

// Formatted Excel workbook: one sheet, or several (sheets: [{name, rows, labels, title}])
export function downloadXLSX(rows, labels, name, meta = {}, sheets = null) {
  const { scope, ...auditMeta } = meta
  const sub = [scope ? `Scope: ${scope}` : '', generated()].filter(Boolean).join('   ·   ')
  const list = (sheets || [{ name, rows, labels, title: titleCase(name) }]).map((sh) => ({ ...sh, title: titleCase(sh.title || sh.name), sub, foot: FOOT() }))
  saveBlob(workbook(list, { title: titleCase(name), creator: BRAND.product }), `${BRAND.file}_${slug(name)}_${stamp()}.xlsx`)
  audit('xlsx', { name, ...auditMeta })
}

export function downloadCSV(rows, labels, name, meta = {}) {
  if (TABLE_FORMAT === 'xlsx') return downloadXLSX(rows, labels, name, meta)
  const { scope, ...auditMeta } = meta
  const csv = '\ufeff' + toCSV(rows, labels)             // BOM → Excel reads UTF-8 correctly
  saveBlob(new Blob([csv], { type: 'text/csv;charset=utf-8' }), `${BRAND.file}_${slug(name)}_${stamp()}.csv`)
  audit('csv', { name, ...auditMeta })
}

// Shape adapters → rows for CSV
export const kpiRows = (values = {}, labels = {}) =>
  Object.entries(values).map(([k, v]) => ({ metric: labels[k] || human(k), value: v }))
export const stageRows = (values = {}, parts = [], labels = {}) => {
  const tot = parts.reduce((a, p) => a + (Number(values[p]) || 0), 0)
  return parts.map((p) => ({ stage: labels[p] || human(p), count: values[p] ?? 0, share_pct: tot ? Math.round((values[p] || 0) / tot * 1000) / 10 : 0 }))
}
export const forecastRows = (f) => [
  ...(f.history || []).map((h) => ({ month: h.month, type: 'actual', value: h.value, lower_80: '', upper_80: '' })),
  ...(f.points || []).map((p) => ({ month: p.month, type: 'forecast', value: p.value, lower_80: p.lo, upper_80: p.hi })),
]
export const digestRows = (parts = []) => parts.flatMap((p) =>
  Object.entries(p.rows?.[0] || {}).map(([k, v]) => ({ workflow: p.title, stage: p.labels?.[k] || human(k), count: v })))

// ── chart → standalone SVG (for SVG/PNG download & chat transcript) ───
function frame(title, sub, w, h, body) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" font-family="Segoe UI, Roboto, Arial, sans-serif">
<rect width="${w}" height="${h}" fill="#ffffff"/>
<rect width="${w}" height="4" fill="${GOLD}"/>
<text x="20" y="32" font-size="16" font-weight="700" fill="${INK}">${esc(title)}</text>
<text x="20" y="52" font-size="11.5" fill="${MUTED}">${esc(sub)}</text>
${body}
<text x="${w - 20}" y="${h - 12}" font-size="10" fill="${MUTED}" text-anchor="end">${esc(BRAND.product)} · computed from data · ${esc(new Date().toLocaleString('en-IN'))}</text>
</svg>`
}

function svgHBar({ rows, label, value, unit = '' }, title, sub) {
  const data = (rows || []).slice(0, 15), w = 900, rowH = 26, top = 74, h = top + data.length * rowH + 40
  const max = Math.max(...data.map((r) => Math.abs(r[value] || 0)), 1)
  const lx = 20, lw = 330, bx = lx + lw + 10, bw = w - bx - 120
  const body = data.map((r, i) => {
    const y = top + i * rowH, len = Math.max(2, (Math.abs(r[value] || 0) / max) * bw)
    const lab = String(r[label] ?? '—'); const short = lab.length > 52 ? lab.slice(0, 50) + '…' : lab
    return `<text x="${lx}" y="${y + 15}" font-size="12" fill="${INK}">${esc(short)}</text>
<rect x="${bx}" y="${y + 4}" width="${len}" height="14" rx="3" fill="${NAVY}"/>
<text x="${w - 20}" y="${y + 15}" font-size="12" font-weight="700" fill="${INK}" text-anchor="end">${esc(compact(r[value]) + unit)}</text>`
  }).join('\n')
  return frame(title, sub, w, h, body)
}

function svgSegments({ values, parts, labels }, title, sub) {
  labels = labels || {}
  const w = 900, h = 190, x0 = 20, bw = w - 40, y = 74
  const vals = parts.map((p) => Math.max(0, Number(values?.[p]) || 0)); const tot = vals.reduce((a, b) => a + b, 0) || 1
  const ramp = RAMP.slice(RAMP.length - parts.length)
  let x = x0
  const blocks = vals.map((v, i) => {
    const wd = Math.max(0, (v / tot) * bw - 2); const out = `<rect x="${x}" y="${y}" width="${wd}" height="30" rx="4" fill="${ramp[i]}"/>` +
      (v / tot >= 0.09 ? `<text x="${x + wd / 2}" y="${y + 20}" font-size="12" font-weight="700" fill="${i < 2 && ramp.length > 2 ? INK : '#fff'}" text-anchor="middle">${Math.round(v / tot * 100)}%</text>` : '')
    x += wd + 2; return out
  }).join('\n')
  const legend = parts.map((p, i) => `<rect x="${x0 + (i % 2) * 440}" y="${y + 48 + Math.floor(i / 2) * 22}" width="10" height="10" rx="2" fill="${ramp[i]}"/>
<text x="${x0 + 16 + (i % 2) * 440}" y="${y + 57 + Math.floor(i / 2) * 22}" font-size="12" fill="${INK}">${esc(labels[p] || human(p))}: ${esc(fmtN(vals[i]))}</text>`).join('\n')
  return frame(title, sub, w, h + Math.max(0, Math.ceil(parts.length / 2) - 2) * 22, blocks + legend)
}

function lineGeom(points, w, h, pad, vmaxIn, isMonth = true) {
  const iw = w - pad.l - pad.r, ih = h - pad.t - pad.b
  const vmax = vmaxIn * 1.08 || 1
  const X = (i) => pad.l + (points.length === 1 ? iw / 2 : (i / (points.length - 1)) * iw)
  const Y = (v) => pad.t + ih - ((v || 0) / vmax) * ih
  const grid = [0, .25, .5, .75, 1].map((f) => {
    const v = (vmax / 1.08) * f
    return `<line x1="${pad.l}" x2="${w - pad.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="${LINE}"/><text x="${pad.l - 8}" y="${Y(v) + 4}" font-size="11" fill="${MUTED}" text-anchor="end">${esc(compact(Math.round(v)))}</text>`
  }).join('')
  const step = Math.ceil(points.length / 10)
  const xl = points.map((p, i) => (i % step === 0 || i === points.length - 1) ?
    `<text x="${X(i)}" y="${h - pad.b + 18}" font-size="11" fill="${MUTED}" text-anchor="middle">${esc(isMonth ? monthLabel(p.month) : p.month)}</text>` : '').join('')
  return { X, Y, grid, xl, ih }
}

function svgLine({ rows, x, value }, title, sub) {
  const pts = [...(rows || [])].sort((a, b) => String(a[x]).localeCompare(String(b[x]))).map((r) => ({ month: r[x], v: r[value] || 0 }))
  const w = 900, h = 360, pad = { l: 64, r: 24, t: 70, b: 40 }
  const { X, Y, grid, xl } = lineGeom(pts, w, h, pad, Math.max(...pts.map((p) => p.v), 1), x === 'month')
  const d = pts.map((p, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)},${Y(p.v).toFixed(1)}`).join('')
  return frame(title, sub, w, h, `${grid}${xl}<path d="${d}" fill="none" stroke="${NAVY}" stroke-width="2.2" stroke-linejoin="round"/>`)
}

function svgForecast(f, title, sub) {
  const hist = (f.history || []).slice(-24).map((p) => ({ month: p.month, v: p.value }))
  const fut = (f.points || []).map((p) => ({ month: p.month, v: p.value, lo: p.lo, hi: p.hi }))
  const all = [...hist, ...fut]
  const w = 900, h = 380, pad = { l: 64, r: 24, t: 70, b: 56 }
  const { X, Y, grid, xl, ih } = lineGeom(all, w, h, pad, Math.max(...hist.map((p) => p.v), ...fut.map((p) => p.hi), 1))
  const h0 = hist.length - 1
  const hp = hist.map((p, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)},${Y(p.v).toFixed(1)}`).join('')
  const fp = `M${X(h0)},${Y(hist[h0].v)}` + fut.map((p, k) => `L${X(h0 + k + 1).toFixed(1)},${Y(p.v).toFixed(1)}`).join('')
  const band = `M${X(h0)},${Y(hist[h0].v)}` + fut.map((p, k) => `L${X(h0 + k + 1)},${Y(p.hi)}`).join('') +
    [...fut].reverse().map((p, k) => `L${X(all.length - 1 - k)},${Y(p.lo)}`).join('') + 'Z'
  const lg = `<g font-size="11" fill="${INK}"><line x1="20" x2="40" y1="${h - 26}" y2="${h - 26}" stroke="${NAVY}" stroke-width="2"/><text x="46" y="${h - 22}">Actual</text>
<line x1="110" x2="130" y1="${h - 26}" y2="${h - 26}" stroke="${NAVY}" stroke-width="2" stroke-dasharray="5 4"/><text x="136" y="${h - 22}">Forecast</text>
<rect x="210" y="${h - 31}" width="16" height="10" fill="${NAVY}" opacity=".14"/><text x="232" y="${h - 22}">80% range</text></g>`
  return frame(title, sub, w, h, `${grid}${xl}
<rect x="${X(h0)}" y="${pad.t}" width="${X(all.length - 1) - X(h0)}" height="${ih}" fill="#faf3e2" opacity=".6"/>
<line x1="${X(h0)}" x2="${X(h0)}" y1="${pad.t}" y2="${pad.t + ih}" stroke="${GOLD}"/>
<path d="${band}" fill="${NAVY}" opacity=".12"/><path d="${hp}" fill="none" stroke="${NAVY}" stroke-width="2.2"/>
<path d="${fp}" fill="none" stroke="${NAVY}" stroke-width="2.2" stroke-dasharray="6 5"/>${lg}`)
}

function svgColumns({ rows, x, series, labels }, title, sub) {
  labels = labels || {}
  const pts = [...(rows || [])].sort((a, b) => String(a[x]).localeCompare(String(b[x])))
  const w = 900, h = 380, pad = { l: 72, r: 24, t: 92, b: 44 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b
  const vmax = Math.max(...pts.flatMap((p) => series.map((s) => p[s] || 0)), 1) * 1.1
  const Y = (v) => pad.t + ih - ((v || 0) / vmax) * ih
  const slot = iw / Math.max(1, pts.length), bw = Math.min(40, (slot * .7 - 2) / series.length)
  const COLS = ['#0d2c5f', '#c8962a', '#3d8b7a']
  const lab0 = labels[series[0]]
  const fmtAx = (v) => /lakh/i.test(lab0 || '') ? (v >= 100 ? `${Math.round(v / 100).toLocaleString('en-IN')} Cr` : `${Math.round(v)} L`) : compact(Math.round(v))
  const grid = [0, .25, .5, .75, 1].map((f) => { const v = vmax / 1.1 * f
    return `<line x1="${pad.l}" x2="${w - pad.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="${LINE}"/><text x="${pad.l - 8}" y="${Y(v) + 4}" font-size="11" fill="${MUTED}" text-anchor="end">${esc(fmtAx(v))}</text>` }).join('')
  const bars = pts.map((p, i) => {
    const x0 = pad.l + i * slot + (slot - (bw * series.length + 2 * (series.length - 1))) / 2
    return series.map((s, k) => `<rect x="${x0 + k * (bw + 2)}" y="${Y(p[s])}" width="${bw}" height="${Math.max(1, pad.t + ih - Y(p[s]))}" rx="3" fill="${COLS[k]}"/>`).join('') +
      `<text x="${pad.l + i * slot + slot / 2}" y="${h - pad.b + 18}" font-size="11" fill="${MUTED}" text-anchor="middle">${esc(String(p[x]).length > Math.floor(slot / 6.5) ? String(p[x]).slice(0, Math.floor(slot / 6.5) - 1) + '…' : String(p[x]))}</text>`
  }).join('')
  const lg = series.map((s, k) => `<rect x="${20 + k * 260}" y="66" width="10" height="10" rx="2" fill="${COLS[k]}"/><text x="${36 + k * 260}" y="75" font-size="12" fill="${INK}">${esc(labels[s] || human(s))}</text>`).join('')
  return frame(title, sub, w, h, grid + bars + lg)
}

// spec: {kind:'hbar'|'segments'|'line'|'forecast'|'columns', ...data}
export function chartSVG(spec, title, sub) {
  if (spec.kind === 'hbar') return svgHBar(spec, title, sub)
  if (spec.kind === 'segments') return svgSegments(spec, title, sub)
  if (spec.kind === 'line') return svgLine(spec, title, sub)
  if (spec.kind === 'forecast') return svgForecast(spec.f, title, sub)
  if (spec.kind === 'columns') return svgColumns(spec, title, sub)
  return null
}

export function downloadSVG(spec, title, sub, meta = {}) {
  const svg = chartSVG(spec, title, sub); if (!svg) return
  saveBlob(new Blob([svg], { type: 'image/svg+xml' }), `${BRAND.file}_${slug(title)}_${stamp()}.svg`)
  audit('svg', { name: title, ...meta })
}

export function downloadPNG(spec, title, sub, meta = {}) {
  const svg = chartSVG(spec, title, sub); if (!svg) return
  const img = new Image()
  img.onload = () => {
    const s = 2, c = document.createElement('canvas'); c.width = img.width * s; c.height = img.height * s
    const ctx = c.getContext('2d'); ctx.scale(s, s); ctx.drawImage(img, 0, 0)
    c.toBlob((b) => b && saveBlob(b, `${BRAND.file}_${slug(title)}_${stamp()}.png`), 'image/png')
  }
  img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg)
  audit('png', { name: title, ...meta })
}

// Template chart config + rows → export spec
export function specFor(chart, rows, values, labels) {
  if (!chart) return null
  if (chart.type === 'hbar') return { kind: 'hbar', rows, label: chart.label, value: chart.value, unit: chart.unit || '' }
  if (chart.type === 'line') return { kind: 'line', rows, x: chart.x, value: chart.value }
  if (chart.type === 'columns') return { kind: 'columns', rows, x: chart.x, series: chart.series, labels }
  if (chart.type === 'segments') return { kind: 'segments', values: values || rows?.[0] || {}, parts: chart.parts, labels }
  return null
}

// ── chat transcript (self-contained HTML; print → PDF from the browser) ──
function tableHTML(rows, labels, max = 200) {
  labels = labels || {}
  if (!rows?.length) return ''
  const cols = Object.keys(rows[0])
  return `<table><thead><tr>${cols.map((c) => `<th>${esc(labels[c] || human(c))}</th>`).join('')}</tr></thead><tbody>${
    rows.slice(0, max).map((r) => `<tr>${cols.map((c) => `<td class="${typeof r[c] === 'number' ? 'n' : ''}">${esc(fmtN(r[c]))}</td>`).join('')}</tr>`).join('')}</tbody></table>`
}

export function downloadChat(msgs, user) {
  const parts = msgs.map((m) => {
    if (m.me) return `<div class="q"><b>Question</b> · ${esc(m.at || '')}<p>${esc(m.text)}</p></div>`
    const r = m.r || {}
    let extra = ''
    if (r.shape === 'forecast' && r.forecast?.ok) extra += chartSVG({ kind: 'forecast', f: r.forecast }, r.title || 'Forecast', r.scope || '') + tableHTML(forecastRows(r.forecast))
    else if (r.shape === 'digest') extra += r.parts.map((p) => (p.chart ? chartSVG(specFor(p.chart, p.rows, null, p.labels), p.title, r.scope || '') : '') + tableHTML([p.rows?.[0] || {}], p.labels)).join('')
    else {
      const sp = specFor(r.chart, r.rows, null, r.labels)
      if (sp && r.rows?.length) extra += chartSVG(sp, r.title || '', r.scope || '')
      if (r.shape === 'table') extra += tableHTML(r.rows, r.labels)
      if (r.shape === 'scalar' && r.rows?.length) extra += tableHTML(kpiRows(r.rows[0], r.labels))
    }
    const v = r.verification?.status === 'verified' ? 'Figures verified against the data'
      : r.verification?.status === 'flagged' ? 'AI text withheld — computed figures shown' : r.verification ? 'Computed from the data' : ''
    return `<div class="a"><b>${esc(BRAND.assistant)}</b>${r.title ? ` · ${esc(r.title)}` : ''}<p>${esc(r.answer || '').replace(/\n/g, '<br>')}</p>${extra}${v ? `<div class="v">${esc(v)}${r.scope ? ' · ' + esc(r.scope) : ''}</div>` : ''}</div>`
  }).join('\n')
  const html = `<!doctype html><html><head><meta charset="utf-8"><title>${esc(BRAND.assistant)} chat ${stamp()}</title><style>
body{font-family:Segoe UI,Roboto,Arial,sans-serif;color:${INK};max-width:960px;margin:24px auto;padding:0 16px}
header{border-bottom:3px solid ${GOLD};padding-bottom:10px;margin-bottom:16px} header h1{margin:0;font-size:20px;color:${NAVY}}
header div{color:${MUTED};font-size:12.5px;margin-top:4px}
.q,.a{border:1px solid ${LINE};border-radius:10px;padding:10px 14px;margin:10px 0} .q{background:#eef1f7} .a p{white-space:normal}
table{border-collapse:collapse;width:100%;font-size:12.5px;margin:10px 0} th{background:#f7f9fc;color:${NAVY};text-align:left;text-transform:uppercase;font-size:11px}
th,td{border-bottom:1px solid ${LINE};padding:6px 8px} td.n{text-align:right} .v{font-size:11.5px;color:#067647;margin-top:6px}
svg{max-width:100%;height:auto;margin-top:8px;border:1px solid ${LINE};border-radius:8px}
@media print{.q,.a{break-inside:avoid}}</style></head><body>
<header><h1>${esc(BRAND.product)} · ${esc(BRAND.assistant)} — conversation</h1><div>${esc(user?.full_name || user?.username || '')} · ${esc(user?.role_label || '')} · exported ${esc(new Date().toLocaleString('en-IN'))}</div></header>
${parts}</body></html>`
  saveBlob(new Blob([html], { type: 'text/html;charset=utf-8' }), `${BRAND.file}_chat_${stamp()}.html`)
  audit('chat', { name: 'chat transcript', count: msgs.length })
}
