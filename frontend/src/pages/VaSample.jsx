import React, { useMemo, useState } from 'react'
import { api } from '../api'
import { useAsync } from '../store'
import { Badge, Card, Kpi, LineChart, PageHead, Table } from '../components/ui'
import VaModels from '../components/VaModels'

// Video analytics in this edition: a fixed sample file of vendor webhook alerts.
// Nothing here is live, updated or simulated. Names and camera addresses are hidden.
const n0 = (v) => Number(v || 0).toLocaleString('en-IN')
const tFmt = (t) => (t ? new Date(t).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'medium', timeZone: 'Asia/Kolkata' }) : '—')
const tShort = (t) => (t ? new Date(t).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit', timeZone: 'Asia/Kolkata' }) : '—')
const PRI = { P1: 'Critical', P2: 'High', P3: 'Medium', P4: 'Low' }
const COLORS = ['#4dabf7', '#f39c12', '#2ecc71', '#e91e63']

function Box({ box }) {
  if (!box?.length) return <span className="muted">—</span>
  const xs = box.map((p) => p.x), ys = box.map((p) => p.y)
  const x = Math.min(...xs), y = Math.min(...ys), w = Math.max(...xs) - x, h = Math.max(...ys) - y
  return (
    <svg width="64" height="36" viewBox="0 0 1 1" preserveAspectRatio="none" style={{ background: 'var(--bg2, #0b1424)', border: '1px solid var(--line, #2a3a55)', borderRadius: 3 }}
      data-explain="Where the face was in the camera frame (position only – no image is kept).">
      <rect x={x} y={y} width={w} height={h} fill="none" stroke="#f39c12" strokeWidth="0.04" />
    </svg>
  )
}

export default function VaSample() {
  const d = useAsync(() => api.get('/api/va/sample'), [])
  const [type, setType] = useState('')
  const [pri, setPri] = useState('')
  const v = d.data
  const rows = useMemo(() => (v?.alerts || []).filter((a) => (!type || a.type === type) && (!pri || a.priority === pri)), [v, type, pri])
  if (d.error) return <div className="page"><PageHead title="Video analytics alerts" /><Card><div className="err">{String(d.error.message || d.error)}</div></Card></div>
  if (!v) return <div className="page muted">Loading the sample file…</div>

  const span = `${tFmt(v.first)} → ${tFmt(v.last)}`
  const crowdSeries = (v.crowd || []).map((c, i) => ({ c, series: [
    { name: 'Crowd estimate', color: COLORS[i % COLORS.length], points: c.points.map((p, k) => [k + 1, p.estimate]) },
    { name: 'Average', color: '#95a5a6', dash: true, points: c.points.map((p, k) => [k + 1, p.average]) }] }))
  const f = v.faces || {}

  return (
    <div className="page">
      <PageHead title="Video analytics alerts" tag="SAMPLE"
        desc="Alerts from a video-analytics vendor's sandbox, read from one fixed file. They are not live, not updated and not simulated. Faces are shown only as “Watch-list match” or “Not enrolled”, with no names and no camera addresses." />

      <div className="kpis">
        <Kpi label="Alerts in the file" value={n0(v.total)} sub={span} x="All alerts in the sample file and the time they cover." />
        {Object.entries(v.by_type || {}).map(([k, n]) => <Kpi key={k} label={k} value={n0(n)} sub="alerts" />)}
        <Kpi label="Priority P1" value={n0(v.by_priority?.P1)} color={v.by_priority?.P1 ? 'var(--high)' : undefined} sub="watch-list matches" x="Highest-priority alerts in the file." />
        <Kpi label="Cameras" value={n0(v.cameras?.length)} sub="in the sample" />
      </div>

      <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: 12 }}>
        {crowdSeries.map(({ c, series }) => (
          <Card key={c.id} title={`Crowd estimation – ${c.camera}`} right={<span className="muted" style={{ fontSize: 12 }}>{c.points.length} readings · peak {c.peak} · low {c.low}</span>}>
            <LineChart series={series} height={170} xFormat={(x) => `#${x}`} />
            <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>
              {tFmt(c.points[0]?.t)} → {tShort(c.points.at(-1)?.t)} · region {c.points[0]?.region} · status {[...new Set(c.points.map((p) => p.status))].join(', ')}
            </div>
          </Card>
        ))}
        <Card title="Facial recognition">
          <div className="kpis" style={{ marginBottom: 8 }}>
            <Kpi label="Faces detected" value={n0(f.total)} />
            <Kpi label="Watch-list match" value={n0(f.watchlist)} color={f.watchlist ? 'var(--high)' : undefined} />
            <Kpi label="Not enrolled" value={n0(f.not_enrolled)} />
          </div>
          <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
            {Object.entries(f.profiles || {}).map(([k, n]) => <span key={k} className="chip">{k} profile <b>{n}</b></span>)}
            {f.avg_detection_conf != null && <span className="chip">average detection confidence <b>{f.avg_detection_conf}%</b></span>}
            {v.repeats > 0 && <span className="chip" data-explain="Alerts from the same camera with the same result within a short time.">repeats <b>{v.repeats}</b></span>}
          </div>
        </Card>
      </div>

      <Card title="Cameras in the sample" flush>
        <div className="hint" style={{ padding: '0 12px 6px' }}>The vendor's test cameras are not at the Kumbh site, so they are listed here and not placed on the Nashik map.</div>
        <Table rows={v.cameras || []} rowKey={(r) => r.id} cols={[
          { h: 'Camera', r: (r) => <b>{r.name}</b> }, { h: 'Analytics', k: 'type' }, { h: 'Alerts', r: (r) => n0(r.alerts) },
          { h: 'From', r: (r) => tFmt(r.first) }, { h: 'To', r: (r) => tShort(r.last) }, { h: 'Group', k: 'site' }]} />
      </Card>

      <Card title={`Alerts (${rows.length})`} flush right={<div className="row" style={{ gap: 6 }}>
        <select value={type} onChange={(e) => setType(e.target.value)} aria-label="Alert type"><option value="">All types</option>{Object.keys(v.by_type || {}).map((k) => <option key={k}>{k}</option>)}</select>
        <select value={pri} onChange={(e) => setPri(e.target.value)} aria-label="Priority"><option value="">All priorities</option>{Object.keys(v.by_priority || {}).sort().map((k) => <option key={k}>{k}</option>)}</select>
      </div>}>
        <Table rows={rows} rowKey={(r) => r.id} maxHeight={460} cols={[
          { h: 'Time (IST)', r: (r) => <span className="mono">{tFmt(r.time)}</span> },
          { h: 'Type', k: 'type' },
          { h: 'Priority', r: (r) => <Badge v={PRI[r.priority] || 'Low'}>{r.priority}</Badge> },
          { h: 'Camera', k: 'camera' },
          { h: 'Result', r: (r) => <b>{r.label}</b> },
          { h: 'Details', r: (r) => <span style={{ fontSize: 12 }}>{Object.entries(r.attributes || {}).map(([k, x]) => `${k}: ${x}`).join(' · ')}</span> },
          { h: 'Position', r: (r) => <Box box={r.box} /> }]} />
      </Card>
      <div className="muted" style={{ fontSize: 12 }}>{v.source}</div>
      <div style={{ marginTop: 12 }}><VaModels note="This edition runs no video analytics of its own: the table says what a VA engine is expected to detect, and the counts below come only from an external VA webhook feed (POST /api/ingest/va) once it sends detections. Religious items – trishul, gada, chakra, danda, chimta, shankh, dhwaja – are never treated as weapons." /></div>
    </div>
  )
}
