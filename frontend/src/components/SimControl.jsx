import Icon from './Icon'
import React, { useState } from 'react'
import { api, auth } from '../api'
import { useLive } from '../store'
import { Modal } from './ui'

const SCENARIOS = [
  { kind: 'surge', label: 'Crowd surge at Ramkund (UC-06)', params: { zone_id: 'Z-RK', intensity: 2.6 } },
  { kind: 'surge', label: 'Crowd surge at Trimbakeshwar temple', params: { zone_id: 'Z-TT', intensity: 2.4 } },
  { kind: 'bottleneck', label: 'Counter-flow at Ramkund entry (CR-03)', params: { zone_id: 'Z-RE' } },
  { kind: 'fall', label: 'Person fall at water edge (UC-08)', params: {} },
  { kind: 'abandoned_object', label: 'Abandoned object', params: {} },
  { kind: 'women_safety', label: 'Woman hailing / isolation', params: {} },
  { kind: 'watchlist_match', label: 'Watch-list match (restricted)', params: {} },
  { kind: 'vehicle_intrusion', label: 'Vehicle in pedestrian zone', params: {} },
  { kind: 'queue_overflow', label: 'Darshan queue overflow (UC-09)', params: {} },
  { kind: 'queue_normal', label: 'Darshan arrivals back to normal', params: {} },
  { kind: 'traffic_jam', label: 'Congestion on Tapovan Road (UC-13)', params: {} },
  { kind: 'clear_traffic', label: 'Clear congestion', params: {} },
  { kind: 'camera_offline', label: 'CAM-RK-01 offline', params: { camera_id: 'CAM-RK-01', offline: true } },
  { kind: 'camera_offline', label: 'CAM-RK-01 back online', params: { camera_id: 'CAM-RK-01', offline: false } },
  { kind: 'feed_outage', label: 'VA crowd feed outage (P-06)', params: { feed_id: 'VA-CROWD', on: true } },
  { kind: 'feed_outage', label: 'VA crowd feed restored', params: { feed_id: 'VA-CROWD', on: false } },
  { kind: 'river_rise', label: 'River level rising', params: {} },
  { kind: 'river_normal', label: 'River normalising', params: {} },
  { kind: 'rain', label: 'Heavy rain', params: {} },
  { kind: 'rain_stop', label: 'Rain stops', params: {} },
  { kind: 'end_surge', label: 'End all surges', params: {} },
]

export default function SimControl() {
  const { state, toast } = useLive()
  const [open, setOpen] = useState(false)
  const role = auth.user?.role
  const canControl = ['R2', 'R3', 'R7', 'R8'].includes(role)
  if (!state) return null
  const ctl = async (body) => { try { await api.post('/api/sim/control', body) } catch (e) { toast(e.message, 'danger') } }
  const inject = async (s) => {
    try { const r = await api.post('/api/sim/inject', { kind: s.kind, params: s.params }); toast(r.message, 'ok') } catch (e) { toast(e.message, 'danger') }
  }
  return (
    <div className="sim-panel">
      {canControl && <>
        <button className="sm" title={state.running ? 'Pause simulation' : 'Resume'} onClick={() => ctl({ action: state.running ? 'pause' : 'resume' })}><Icon name={state.running ? 'pause' : 'play'} /></button>
        <button className="sm" onClick={() => setOpen(true)}><Icon name="scenario" />Scenarios</button>
      </>}
      {open && (
        <Modal title="Simulation – speed and scenarios (SIM)" onClose={() => setOpen(false)}>
          <div className="muted" style={{ marginBottom: 8 }}>Live feeds are simulated in the agreed interface formats. Scenarios drive the same pipeline, rules and workflows as real data.</div>
          <div className="row" style={{ marginBottom: 10 }}>
            <label className="row">Mode
              <select value={state.mode} onChange={(e) => ctl({ action: 'settings', mode: e.target.value })}><option value="peak">Peak</option><option value="non-peak">Non-peak</option></select>
            </label>
            <label className="row">Day profile
              <select value={state.profile} onChange={(e) => ctl({ action: 'settings', day_profile: e.target.value })}><option value="shahi_snan">Shahi Snan</option><option value="parvani">Parvani</option><option value="normal">Normal day</option></select>
            </label>
<label className="row">Speed
              <select value={state.tick_seconds} title="Real seconds per 30-s VA cycle" onChange={(e) => ctl({ action: 'speed', value: e.target.value })}>
                <option value={4}>1× (4 s/tick)</option><option value={2}>2×</option><option value={1}>4×</option><option value={0.5}>8×</option><option value={0.25}>16×</option>
              </select></label>
            <button className="sm" onClick={() => ctl({ action: 'ff', minutes: 15 })}>+15 min</button>
            <button className="sm" onClick={() => ctl({ action: 'ff', minutes: 60 })}>+60 min</button>
          </div>
          <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(250px, 1fr))', gap: 6 }}>
            {SCENARIOS.map((s, i) => <button key={i} style={{ justifyContent: 'flex-start' }} onClick={() => inject(s)}>{s.label}</button>)}
          </div>
        </Modal>
      )}
    </div>
  )
}
