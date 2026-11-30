// Minimal, dependency-free .xlsx writer for formatted table exports.
// Produces a real Office Open XML workbook (opens in Excel / LibreOffice /
// Google Sheets) with: title + scope + timestamp rows, navy header row with
// white bold text, zebra rows, borders, Indian digit grouping, real dates,
// %-columns, sensible column widths, frozen header and an autofilter.
// Files are zipped uncompressed ("stored") — small tables stay small.

// ── zip (stored) ─────────────────────────────────────────────────────
const CRC = (() => {
  const t = new Uint32Array(256)
  for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0 }
  return t
})()
const crc32 = (b) => { let c = 0xffffffff; for (let i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0 }

function zip(files) {             // files: [{name, data: Uint8Array}]
  const enc = new TextEncoder(), parts = [], central = []
  let offset = 0
  const d = new Date()
  const dosTime = (d.getHours() << 11) | (d.getMinutes() << 5) | (d.getSeconds() >> 1)
  const dosDate = ((d.getFullYear() - 1980) << 9) | ((d.getMonth() + 1) << 5) | d.getDate()
  for (const f of files) {
    const name = enc.encode(f.name), data = f.data, crc = crc32(data)
    const h = new DataView(new ArrayBuffer(30))
    h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(6, 0x0800, true); h.setUint16(8, 0, true)
    h.setUint16(10, dosTime, true); h.setUint16(12, dosDate, true); h.setUint32(14, crc, true)
    h.setUint32(18, data.length, true); h.setUint32(22, data.length, true); h.setUint16(26, name.length, true); h.setUint16(28, 0, true)
    parts.push(new Uint8Array(h.buffer), name, data)
    const c = new DataView(new ArrayBuffer(46))
    c.setUint32(0, 0x02014b50, true); c.setUint16(4, 20, true); c.setUint16(6, 20, true); c.setUint16(8, 0x0800, true); c.setUint16(10, 0, true)
    c.setUint16(12, dosTime, true); c.setUint16(14, dosDate, true); c.setUint32(16, crc, true)
    c.setUint32(20, data.length, true); c.setUint32(24, data.length, true); c.setUint16(28, name.length, true)
    c.setUint32(42, offset, true)
    central.push(new Uint8Array(c.buffer), name)
    offset += 30 + name.length + data.length
  }
  const csize = central.reduce((a, b) => a + b.length, 0)
  const e = new DataView(new ArrayBuffer(22))
  e.setUint32(0, 0x06054b50, true); e.setUint16(8, files.length, true); e.setUint16(10, files.length, true)
  e.setUint32(12, csize, true); e.setUint32(16, offset, true)
  return new Blob([...parts, ...central, new Uint8Array(e.buffer)], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' })
}

// ── workbook ─────────────────────────────────────────────────────────
const x = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))
  .replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, '')
const colName = (i) => { let s = ''; i += 1; while (i) { const m = (i - 1) % 26; s = String.fromCharCode(65 + m) + s; i = Math.floor((i - 1) / 26) } return s }
// live DB returns dates as 2025-03-14 and timestamps as 2025-03-14T10:22:00 → both become Excel dates
const DATE_RE = /^\d{4}-\d{2}-\d{2}(?:[T ][\d:.]+(?:Z|[+-]\d{2}:?\d{2})?)?$/
const MONTH_RE = /^\d{4}-\d{2}$/
const serial = (iso) => { const [y, m, d] = iso.slice(0, 10).split('-').map(Number); return (Date.UTC(y, m - 1, d || 1) - Date.UTC(1899, 11, 30)) / 86400000 }

// Indian grouping (12,34,56,789) in Excel's own number-format language
const IND_INT = '[>=10000000]##\\,##\\,##\\,##0;[>=100000]##\\,##\\,##0;##,##0'
const IND_DEC = '[>=10000000]##\\,##\\,##\\,##0.00;[>=100000]##\\,##\\,##0.00;##,##0.00'

// style ids (cellXfs order below)
const S = { body: 0, title: 1, sub: 2, head: 3, text: 4, textZ: 5, int: 6, intZ: 7, dec: 8, decZ: 9, date: 10, dateZ: 11, pct: 12, pctZ: 13, month: 14, monthZ: 15, foot: 16, headR: 17 }

const STYLES = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<numFmts count="5"><numFmt numFmtId="164" formatCode="${x(IND_INT)}"/><numFmt numFmtId="165" formatCode="${x(IND_DEC)}"/>
<numFmt numFmtId="166" formatCode="dd-mmm-yyyy"/><numFmt numFmtId="167" formatCode="0.0"/><numFmt numFmtId="168" formatCode="mmm yyyy"/></numFmts>
<fonts count="5">
<font><sz val="10.5"/><color rgb="FF233242"/><name val="Calibri"/></font>
<font><b/><sz val="14"/><color rgb="FF0D2C5F"/><name val="Calibri"/></font>
<font><i/><sz val="10"/><color rgb="FF6B7A8C"/><name val="Calibri"/></font>
<font><b/><sz val="10.5"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>
<font><sz val="9"/><color rgb="FF6B7A8C"/><name val="Calibri"/></font>
</fonts>
<fills count="4"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FF0D2C5F"/><bgColor indexed="64"/></patternFill></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FFF4F6FA"/><bgColor indexed="64"/></patternFill></fill></fills>
<borders count="3"><border><left/><right/><top/><bottom/><diagonal/></border>
<border><left style="thin"><color rgb="FFE0E5EC"/></left><right style="thin"><color rgb="FFE0E5EC"/></right><top style="thin"><color rgb="FFE0E5EC"/></top><bottom style="thin"><color rgb="FFE0E5EC"/></bottom><diagonal/></border>
<border><left/><right/><top/><bottom style="medium"><color rgb="FFC8962A"/></bottom><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="18">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>
<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>
<xf numFmtId="0" fontId="3" fillId="2" borderId="2" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
<xf numFmtId="0" fontId="0" fillId="3" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
<xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment vertical="top"/></xf>
<xf numFmtId="164" fontId="0" fillId="3" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="top"/></xf>
<xf numFmtId="165" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment vertical="top"/></xf>
<xf numFmtId="165" fontId="0" fillId="3" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="top"/></xf>
<xf numFmtId="166" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="top"/></xf>
<xf numFmtId="166" fontId="0" fillId="3" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="top"/></xf>
<xf numFmtId="167" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment vertical="top"/></xf>
<xf numFmtId="167" fontId="0" fillId="3" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="top"/></xf>
<xf numFmtId="168" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="top"/></xf>
<xf numFmtId="168" fontId="0" fillId="3" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="top"/></xf>
<xf numFmtId="0" fontId="4" fillId="0" borderId="0" xfId="0" applyFont="1"/>
<xf numFmtId="0" fontId="3" fillId="2" borderId="2" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center" wrapText="1"/></xf>
</cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>`

// Column kind from its values (and name): text | int | dec | date | month | pct
function kindOf(col, rows) {
  const vals = rows.map((r) => r[col]).filter((v) => v !== null && v !== undefined && v !== '')
  if (!vals.length) return 'text'
  if (/(_pct|percent)$/i.test(col) && vals.every((v) => typeof v === 'number')) return 'pct'
  if (/_id$/.test(col)) return vals.every((v) => typeof v === 'number') ? 'id' : 'text'
  if (vals.every((v) => typeof v === 'number')) return vals.every((v) => Number.isInteger(v)) ? 'int' : 'dec'
  if (vals.every((v) => typeof v === 'string' && DATE_RE.test(v))) return 'date'
  if (col === 'month' && vals.every((v) => typeof v === 'string' && MONTH_RE.test(v))) return 'month'
  return 'text'
}

// Column name → readable heading when the analysis gives no label
const humanHead = (c) => {
  if (c === 'project_id') return 'Work ID'
  return c.replace(/_pct$/, ' (%)').replace(/_id$/, ' ID').replaceAll('_', ' ').replace(/\s+\(/, ' (').replace(/^./, (m) => m.toUpperCase())
}

function sheetXML({ rows, labels, title, sub, foot }) {
  rows = rows || []; labels = labels || {}
  const cols = rows.length ? Object.keys(rows[0]) : []
  const kinds = cols.map((c) => kindOf(c, rows))
  const head = cols.map((c) => labels[c] || humanHead(c))
  const out = []
  const cellStr = (ref, v, s) => `<c r="${ref}" t="inlineStr" s="${s}"><is><t xml:space="preserve">${x(v)}</t></is></c>`
  const cellNum = (ref, v, s) => `<c r="${ref}" s="${s}"><v>${v}</v></c>`
  let r = 1
  out.push(`<row r="${r}" ht="22" customHeight="1">${cellStr('A1', title, S.title)}</row>`); r++
  if (sub) { out.push(`<row r="${r}">${cellStr('A' + r, sub, S.sub)}</row>`); r++ }
  r++                                                       // blank spacer row
  const hr = r
  out.push(`<row r="${hr}" ht="30" customHeight="1">${head.map((h, i) => cellStr(colName(i) + hr, h, ['int', 'dec', 'pct'].includes(kinds[i]) ? S.headR : S.head)).join('')}</row>`)
  rows.forEach((row, k) => {
    const z = k % 2 === 1, rr = hr + 1 + k
    out.push(`<row r="${rr}">${cols.map((c, i) => {
      const v = row[c], ref = colName(i) + rr, kd = kinds[i]
      if (v === null || v === undefined || v === '') return `<c r="${ref}" s="${z ? S.textZ : S.text}"/>`
      if (typeof v === 'boolean') return cellStr(ref, v ? 'Yes' : 'No', z ? S.textZ : S.text)
      if (kd === 'int' || kd === 'id') return cellNum(ref, v, kd === 'id' ? (z ? S.textZ : S.text) : (z ? S.intZ : S.int))
      if (kd === 'dec') return cellNum(ref, v, z ? S.decZ : S.dec)
      if (kd === 'pct') return cellNum(ref, v, z ? S.pctZ : S.pct)
      if (kd === 'date') return cellNum(ref, serial(v), z ? S.dateZ : S.date)
      if (kd === 'month') return cellNum(ref, serial(v + '-01'), z ? S.monthZ : S.month)
      // mixed columns (e.g. metric/value lists): type each cell on its own
      if (typeof v === 'number') return cellNum(ref, v, Number.isInteger(v) ? (z ? S.intZ : S.int) : (z ? S.decZ : S.dec))
      if (typeof v === 'string' && DATE_RE.test(v)) return cellNum(ref, serial(v), z ? S.dateZ : S.date)
      return cellStr(ref, v, z ? S.textZ : S.text)
    }).join('')}</row>`)
  })
  const last = hr + rows.length
  if (foot) out.push(`<row r="${last + 2}">${cellStr('A' + (last + 2), foot, S.foot)}</row>`)
  const widths = cols.map((c, i) => {
    const lens = rows.slice(0, 300).map((row) => {
      const v = row[c]; if (v === null || v === undefined) return 0
      if (kinds[i] === 'date') return 11
      if (typeof v === 'number') return v.toLocaleString('en-IN', { maximumFractionDigits: 2 }).length
      return String(v).length
    })
    const longestWord = Math.max(...head[i].split(/\s+/).map((w) => w.length))
    return Math.max(8, Math.min(55, Math.max(longestWord + 2, Math.min(head[i].length, 22) + 2, ...lens.map((l) => l + 2))))
  })
  const ncol = Math.max(1, cols.length)
  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheetPr><pageSetUpPr fitToPage="1"/></sheetPr>
<dimension ref="A1:${colName(ncol - 1)}${Math.max(last, 1)}"/>
<sheetViews><sheetView workbookViewId="0" showGridLines="0">${rows.length ? `<pane ySplit="${hr}" topLeftCell="A${hr + 1}" activePane="bottomLeft" state="frozen"/>` : ''}</sheetView></sheetViews>
<sheetFormatPr defaultRowHeight="16"/>
${cols.length ? `<cols>${widths.map((w, i) => `<col min="${i + 1}" max="${i + 1}" width="${w}" customWidth="1"/>`).join('')}</cols>` : ''}
<sheetData>${out.join('')}</sheetData>
${rows.length ? `<autoFilter ref="A${hr}:${colName(ncol - 1)}${last}"/>` : ''}
<pageMargins left="0.5" right="0.5" top="0.6" bottom="0.6" header="0.3" footer="0.3"/>
<pageSetup orientation="${ncol > 6 ? 'landscape' : 'portrait'}" fitToWidth="1" fitToHeight="0" paperSize="9"/>
<headerFooter><oddFooter>&amp;L${x(title).slice(0, 80)}&amp;RPage &amp;P of &amp;N</oddFooter></headerFooter>
</worksheet>`
}

const safeSheet = (s, used) => {
  let n = String(s || 'Sheet').replace(/[\[\]:*?/\\]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 31) || 'Sheet'
  let k = 2; const base = n
  while (used.has(n.toLowerCase())) n = `${base.slice(0, 28)} ${k++}`
  used.add(n.toLowerCase()); return n
}

// sheets: [{name, rows, labels, title, sub, foot}]
export function workbook(sheets, meta = {}) {
  const enc = new TextEncoder(), used = new Set()
  const names = sheets.map((s) => safeSheet(s.name || s.title, used))
  const now = new Date().toISOString().replace(/\.\d+Z$/, 'Z')
  const files = [
    ['[Content_Types].xml', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
${sheets.map((_, i) => `<Override PartName="/xl/worksheets/sheet${i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>`).join('')}
<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
</Types>`],
    ['_rels/.rels', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
</Relationships>`],
    ['docProps/core.xml', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<dc:title>${x(meta.title || sheets[0]?.title || '')}</dc:title><dc:creator>${x(meta.creator || 'IWAMS AI')}</dc:creator>
<dcterms:created xsi:type="dcterms:W3CDTF">${now}</dcterms:created></cp:coreProperties>`],
    ['xl/workbook.xml', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheets>${names.map((n, i) => `<sheet name="${x(n)}" sheetId="${i + 1}" r:id="rId${i + 1}"/>`).join('')}</sheets>
<definedNames>${sheets.map((s, i) => (s.rows?.length ? `<definedName name="_xlnm._FilterDatabase" localSheetId="${i}" hidden="1">'${x(names[i]).replace(/'/g, "''")}'!$A$${s.sub ? 4 : 3}:$${colName(Object.keys(s.rows[0]).length - 1)}$${(s.sub ? 4 : 3) + s.rows.length}</definedName>` : '')).join('')}</definedNames>
</workbook>`],
    ['xl/_rels/workbook.xml.rels', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
${sheets.map((_, i) => `<Relationship Id="rId${i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet${i + 1}.xml"/>`).join('')}
<Relationship Id="rId${sheets.length + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>`],
    ['xl/styles.xml', STYLES],
    ...sheets.map((s, i) => [`xl/worksheets/sheet${i + 1}.xml`, sheetXML(s)]),
  ]
  return zip(files.map(([name, s]) => ({ name, data: enc.encode(s) })))
}
