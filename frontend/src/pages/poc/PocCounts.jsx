import React, { useState } from 'react'
import { api } from '../../api'
import { useAsync, useLive } from '../../store'
import { Badge, Card, Kpi, PageHead, Table, useBusy } from '../../components/ui'
import { n0, SimTag } from './common'

const err = (v) => (v == null ? <Badge v="Critical">not measured</Badge> : <span style={{ color: Math.abs(v) > 10 ? 'var(--critical)' : Math.abs(v) > 5 ? 'var(--high)' : undefined, fontWeight: 600 }}>{v > 0 ? '+' : ''}{v}%</span>)

export default function PocCounts() {
  const { toast } = useLive()
  const d = useAsync(() => api.get('/api/poc/counts'), [], 20000)
  const [busy, run] = useBusy()
  const [edit, setEdit] = useState({})
  const x = d.data
  const save = async (cid) => {
    try { const r = await run(() => api.post('/api/poc/counts', { camera_id: cid, hand: Number(edit[cid]) })); d.setData(r); setEdit({ ...edit, [cid]: undefined }); toast('Hand count saved', 'success') } catch (e) { toast(e.message, 'danger') }
  }
  return (
    <div className="page">
      <PageHead title="Count Check" tag="Sadhugram cameras" actions={<SimTag />} />
      {!x ? <div className="hint">Loading…</div> : <>
        <div className="kpis">
          <Kpi label="Day – before fix" value={`${x.mape.day_before}%`} sub="mean absolute error" color="var(--high)" />
          <Kpi label="Day – after fix" value={`${x.mape.day_after}%`} sub="mean absolute error" />
          <Kpi label="Night – before fix" value={`${x.mape.night_before}%`} sub="mean absolute error" color="var(--critical)" />
          <Kpi label="Night – after fix" value={`${x.mape.night_after}%`} sub="mean absolute error" />
          <Kpi label="Cameras not measured" value={x.not_measured.length} sub={x.not_measured.join(', ') || 'all reporting'} color={x.not_measured.length ? 'var(--critical)' : undefined} />
        </div>
        <div className="split-poc">
          <div className="col">
            <Card title="Per camera – model vs hand count" flush>
              <Table rows={x.rows} rowKey={(r) => r.camera_id} maxHeight={560} cols={[
                { h: 'Camera', r: (r) => <><b className="mono">{r.camera_id}</b><div className="muted" style={{ fontSize: 11 }}>{r.zone}</div></> },
                { h: 'p/m²', r: (r) => r.density },
                { h: 'Hand count', r: (r) => <span className="row" style={{ gap: 4 }}><input type="number" min="0" style={{ width: 74 }} aria-label={`Hand count ${r.camera_id}`} value={edit[r.camera_id] ?? r.hand} onChange={(e) => setEdit({ ...edit, [r.camera_id]: e.target.value })} />
                  {edit[r.camera_id] != null && <button className="sm" disabled={busy} onClick={() => save(r.camera_id)}>Save</button>}<span className="muted" style={{ fontSize: 10.5 }}>{r.hand_source}</span></span> },
                { h: 'Day before / after', r: (r) => <>{n0(r.day_before)} {err(r.day_before_err)} → {n0(r.day_after)} {err(r.day_after_err)}</> },
                { h: 'Night before / after', r: (r) => <>{n0(r.night_before)} {err(r.night_before_err)} → {n0(r.night_after)} {err(r.night_after_err)}</> },
                { h: 'View on map', r: (r) => `${r.view_on_map_pct}%` }]} />
            </Card>
          </div>
          <div className="col">
            <Card title="Detector error and correction" flush>
              <Table rows={x.error_model} rowKey={(r) => r.what} cols={[{ h: 'Problem', r: (r) => <b>{r.what}</b> }, { h: 'Before', r: (r) => r.before }, { h: 'Fix', r: (r) => <span style={{ fontSize: 12 }}>{r.fix}</span> }, { h: 'After', r: (r) => r.after }]} />
            </Card>
            <Card title="People per m² per zone" flush>
              <Table rows={Object.entries(x.zones).map(([id, z]) => ({ id, ...z }))} rowKey={(r) => r.id} cols={[{ h: 'Zone', r: (r) => r.zone }, { h: 'Hand / truth', r: (r) => r.density }, { h: 'Twin estimate', r: (r) => <b>{r.estimate}</b> }, { h: 'Seen by cameras', r: (r) => `${r.coverage_pct}%` }]} />
            </Card>
          </div>
        </div>
      </>}
    </div>
  )
}
