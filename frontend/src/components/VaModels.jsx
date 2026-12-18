import React, { useState } from 'react'
import { api } from '../api'
import { useAsync } from '../store'
import { Badge, Card, Table } from './ui'

const NAMES = { weapon: 'Weapon', traffic_jam: 'Traffic jam', vehicle_count: 'Vehicle count', loitering: 'Loitering', women_safety: 'Woman in distress',
  fall: 'Person fall', abandoned_object: 'Abandoned object', vehicle_intrusion: 'Vehicle in pedestrian zone', watchlist_match: 'Watch-list match',
  crowd: 'Crowd count', face: 'Face (not enrolled)' }

// What the camera analytics are trained to detect, what came in from the feeds, vehicle counts on the road cameras.
export default function VaModels({ note, minutes = 60 }) {
  const d = useAsync(() => api.get(`/api/va/analytics?minutes=${minutes}`), [minutes], 5000)
  const [type, setType] = useState('')
  const x = d.data
  if (!x) return null
  const ev = x.events.filter((e) => e.type !== 'vehicle_count' && (!type || e.type === type))
  return (
    <>
      <Card title="Video-analytics models – what the cameras detect" right={<span className="muted" style={{ fontSize: 11 }}>last {x.minutes} min · {x.total} detections · {x.feeds_seen.join(', ') || 'no feed yet'}</span>} flush>
        <Table rows={x.catalogue} onRow={(r) => setType(type === r.id ? '' : r.id)} selected={type}
          cols={[{ h: 'Analytic', r: (r) => <><b>{r.name}</b><div className="muted" style={{ fontSize: 11 }}>{r.outputs}</div></> },
            { h: 'Model', r: (r) => <span style={{ fontSize: 12 }}>{r.model}</span> },
            { h: 'Trained / tuned on', r: (r) => <span style={{ fontSize: 12 }}>{r.trained_on}{r.exempt && <div style={{ marginTop: 4 }}><Badge v="Active">Exempt: {r.exempt}</Badge></div>}</span> },
            { h: 'Alert → department', r: (r) => <span style={{ fontSize: 12 }}>{r.alert}<div className="muted">{r.dept}</div></span> },
            { h: 'Seen', w: 60, r: (r) => r.seen ? <b>{r.seen}</b> : <span className="muted">0</span> }]} />
        {x.models && <div className="row" style={{ padding: '6px 10px', gap: 6, flexWrap: 'wrap' }}><span className="muted" style={{ fontSize: 12 }}>Models on this server (for live video):</span>
          {x.models.map((m) => <Badge key={m.id} v={m.state === 'ready' ? 'Active' : 'Draft'}>{m.label}: {m.state === 'ready' ? 'running' : m.state}</Badge>)}</div>}
        <div className="hint" style={{ padding: '6px 10px' }}>{note || 'Religious items carried by pilgrims and sadhus – trishul, gada, chakra, danda, chimta, shankh, dhwaja – are classes of their own in the weapon model: they are logged as “religious item, not a weapon” and never raise an alert.'} Click a row to filter the detections.</div>
      </Card>
      <div className="split-even">
        <Card title={`Detections${type ? ` – ${NAMES[type] || type}` : ''}`} flush>
          <Table rows={ev.slice(0, 60)} maxHeight={320} empty="Nothing detected in the last hour" rowKey={(r, i) => `${r.tsec}-${i}`}
            cols={[{ h: 'Time', w: 52, r: (r) => r.time?.slice(11, 16) },
              { h: 'Detection', r: (r) => <><b>{NAMES[r.type] || r.type}</b>{r.label && <div className="muted" style={{ fontSize: 11 }}>{r.label}</div>}</> },
              { h: 'Camera', r: (r) => <span style={{ fontSize: 12 }}>{r.camera_id || r.vendor_camera || '—'}</span> },
              { h: 'Result', r: (r) => r.note ? <Badge v="Active">{r.note}</Badge> : r.alert_id ? <Badge v="High">{r.alert_id}</Badge> : <span className="muted">logged</span> },
              { h: 'Source', r: (r) => <span style={{ fontSize: 11 }}>{r.source}</span> }]} />
        </Card>
        <Card title="Vehicle count – road cameras (per min)" flush>
          <Table rows={x.vehicles} rowKey={(r) => r.camera_id} empty="No vehicle-count feed in the last 15 min"
            cols={[{ h: 'Camera', r: (r) => <b>{r.name}</b> },
              { h: 'Vehicles / min', r: (r) => <b>{r.per_min}</b> },
              { h: 'Car · 2W · Auto · Bus · Truck', r: (r) => <span style={{ fontSize: 12 }}>{['car', '2w', 'auto', 'bus', 'truck'].map((k) => r.by_class?.[k] ?? '–').join(' · ')}</span> },
              { h: 'Speed', r: (r) => r.speed_kmh != null ? <span style={{ color: r.speed_kmh < 10 ? 'var(--critical)' : undefined }}>{r.speed_kmh} km/h</span> : '—' },
              { h: 'Source', r: (r) => <span style={{ fontSize: 11 }}>{r.source}</span> }]} />
        </Card>
      </div>
    </>
  )
}
