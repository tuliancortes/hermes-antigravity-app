import { useState, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import api from '../api/client'

const TABS = ['Volume', 'Batch', 'Hub Penalty', 'Forecast Split']

export default function Constraints() {
  const [tab, setTab] = useState(0)

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">Constraints</h1>

      {/* Tab bar */}
      <div className="border-b border-gray-200">
        <nav className="-mb-px flex gap-6">
          {TABS.map((name, i) => (
            <button
              key={name}
              onClick={() => setTab(i)}
              className={`py-3 px-1 text-sm font-medium border-b-2 transition-colors ${
                tab === i
                  ? 'border-brand-600 text-brand-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
              }`}
            >
              {name}
            </button>
          ))}
        </nav>
      </div>

      {tab === 0 && <VolumeTab />}
      {tab === 1 && <BatchTab />}
      {tab === 2 && <HubPenaltyTab />}
      {tab === 3 && <ForecastSplitTab />}
    </div>
  )
}

/* ──────────────────────────────────────────────────────────── */
/* Volume constraints                                          */
/* ──────────────────────────────────────────────────────────── */

const EMPTY_VOLUME = { carrier: '', volume_min: 0, volume_max: '' }

function VolumeTab() {
  const qc = useQueryClient()
  const [adding, setAdding] = useState(false)
  const [form, setForm] = useState(EMPTY_VOLUME)

  const { data: rows = [], isLoading } = useQuery({
    queryKey: ['constraints', 'volume'],
    queryFn: () => api.get('/constraints/volume').then((r) => r.data),
  })

  const save = useMutation({
    mutationFn: (body) => api.post('/constraints/volume', body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['constraints', 'volume'] })
      toast.success('Saved')
      setAdding(false)
      setForm(EMPTY_VOLUME)
    },
    onError: (e) => toast.error(e.response?.data?.detail ?? 'Save failed'),
  })

  const del = useMutation({
    mutationFn: (carrier) => api.delete(`/constraints/volume/${carrier}`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['constraints', 'volume'] })
      toast.success('Deleted')
    },
    onError: (e) => toast.error(e.response?.data?.detail ?? 'Delete failed'),
  })

  const handleSave = () => {
    const body = {
      carrier: form.carrier.toLowerCase().trim(),
      volume_min: Number(form.volume_min),
      volume_max: form.volume_max === '' ? null : Number(form.volume_max),
    }
    save.mutate(body)
  }

  return (
    <div className="space-y-4">
      <div className="text-sm text-gray-500">
        Hard constraints — the optimizer guarantees every carrier's minimum is met.
      </div>

      <div className="card p-0 overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-gray-200">
              <th className="table-th">Carrier</th>
              <th className="table-th text-right">Min Packages</th>
              <th className="table-th text-right">Max Packages</th>
              <th className="table-th" />
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {isLoading && (
              <tr><td colSpan={4} className="table-td text-center text-gray-400">Loading…</td></tr>
            )}
            {rows.map((row) => (
              <tr key={row.carrier} className="hover:bg-gray-50">
                <td className="table-td font-medium uppercase">{row.carrier}</td>
                <td className="table-td text-right">{row.volume_min?.toLocaleString()}</td>
                <td className="table-td text-right">{row.volume_max?.toLocaleString() ?? '—'}</td>
                <td className="table-td text-right">
                  <button
                    onClick={() => del.mutate(row.carrier)}
                    className="btn-danger py-1 px-2 text-xs"
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}

            {/* Add row */}
            {adding && (
              <tr className="bg-brand-50">
                <td className="table-td">
                  <input
                    className="form-input py-1"
                    placeholder="carrier"
                    value={form.carrier}
                    onChange={(e) => setForm({ ...form, carrier: e.target.value })}
                  />
                </td>
                <td className="table-td">
                  <input
                    type="number"
                    min={0}
                    className="form-input py-1 text-right"
                    value={form.volume_min}
                    onChange={(e) => setForm({ ...form, volume_min: e.target.value })}
                  />
                </td>
                <td className="table-td">
                  <input
                    type="number"
                    min={0}
                    className="form-input py-1 text-right"
                    placeholder="none"
                    value={form.volume_max}
                    onChange={(e) => setForm({ ...form, volume_max: e.target.value })}
                  />
                </td>
                <td className="table-td text-right space-x-2">
                  <button onClick={handleSave} className="btn-primary py-1 px-3 text-xs">
                    Save
                  </button>
                  <button
                    onClick={() => { setAdding(false); setForm(EMPTY_VOLUME) }}
                    className="btn-secondary py-1 px-3 text-xs"
                  >
                    Cancel
                  </button>
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {!adding && (
        <button onClick={() => setAdding(true)} className="btn-secondary">
          + Add Carrier Constraint
        </button>
      )}
    </div>
  )
}

/* ──────────────────────────────────────────────────────────── */
/* Batch constraints                                           */
/* ──────────────────────────────────────────────────────────── */

const EMPTY_BATCH = { warehouse: '', carrier: '', order_type: '', max_batch_allowed: 1 }

function BatchTab() {
  const qc = useQueryClient()
  const [adding, setAdding] = useState(false)
  const [form, setForm] = useState(EMPTY_BATCH)

  const { data: rows = [], isLoading } = useQuery({
    queryKey: ['constraints', 'batch'],
    queryFn: () => api.get('/constraints/batch').then((r) => r.data),
  })

  const save = useMutation({
    mutationFn: (body) => api.post('/constraints/batch', body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['constraints', 'batch'] })
      toast.success('Saved')
      setAdding(false)
      setForm(EMPTY_BATCH)
    },
    onError: (e) => toast.error(e.response?.data?.detail ?? 'Save failed'),
  })

  const del = useMutation({
    mutationFn: (id) => api.delete(`/constraints/batch/${id}`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['constraints', 'batch'] })
      toast.success('Deleted')
    },
    onError: (e) => toast.error(e.response?.data?.detail ?? 'Delete failed'),
  })

  return (
    <div className="space-y-4">
      <div className="text-sm text-gray-500">
        Filter constraints — lots that exceed max_batch_allowed are excluded from SA entirely.
      </div>

      <div className="card p-0 overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-gray-200">
              <th className="table-th">Warehouse</th>
              <th className="table-th">Carrier</th>
              <th className="table-th">Order Type</th>
              <th className="table-th text-right">Max Batch</th>
              <th className="table-th" />
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {isLoading && (
              <tr><td colSpan={5} className="table-td text-center text-gray-400">Loading…</td></tr>
            )}
            {rows.map((row) => (
              <tr key={row.id} className="hover:bg-gray-50">
                <td className="table-td">{row.warehouse}</td>
                <td className="table-td uppercase">{row.carrier}</td>
                <td className="table-td uppercase">{row.order_type}</td>
                <td className="table-td text-right">{row.max_batch_allowed}</td>
                <td className="table-td text-right">
                  <button
                    onClick={() => del.mutate(row.id)}
                    className="btn-danger py-1 px-2 text-xs"
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}

            {adding && (
              <tr className="bg-brand-50">
                {['warehouse', 'carrier', 'order_type'].map((field) => (
                  <td key={field} className="table-td">
                    <input
                      className="form-input py-1"
                      placeholder={field}
                      value={form[field]}
                      onChange={(e) => setForm({ ...form, [field]: e.target.value })}
                    />
                  </td>
                ))}
                <td className="table-td">
                  <input
                    type="number"
                    min={1}
                    className="form-input py-1 text-right"
                    value={form.max_batch_allowed}
                    onChange={(e) => setForm({ ...form, max_batch_allowed: e.target.value })}
                  />
                </td>
                <td className="table-td text-right space-x-2">
                  <button
                    onClick={() => save.mutate({
                      ...form,
                      carrier: form.carrier.toLowerCase().trim(),
                      order_type: form.order_type.toLowerCase().trim(),
                      max_batch_allowed: Number(form.max_batch_allowed),
                    })}
                    className="btn-primary py-1 px-3 text-xs"
                  >
                    Save
                  </button>
                  <button
                    onClick={() => { setAdding(false); setForm(EMPTY_BATCH) }}
                    className="btn-secondary py-1 px-3 text-xs"
                  >
                    Cancel
                  </button>
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {!adding && (
        <button onClick={() => setAdding(true)} className="btn-secondary">
          + Add Batch Constraint
        </button>
      )}
    </div>
  )
}

/* ──────────────────────────────────────────────────────────── */
/* Hub penalty config                                          */
/* ──────────────────────────────────────────────────────────── */

const EMPTY_HUB = { warehouse: '', max_free_hubs: 7, penalty_per_extra: 20000 }

function HubPenaltyTab() {
  const qc = useQueryClient()
  const [adding, setAdding] = useState(false)
  const [form, setForm] = useState(EMPTY_HUB)

  const { data: rows = [], isLoading } = useQuery({
    queryKey: ['constraints', 'hub-penalty'],
    queryFn: () => api.get('/constraints/hub-penalty').then((r) => r.data),
  })

  const save = useMutation({
    mutationFn: (body) => api.post('/constraints/hub-penalty', body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['constraints', 'hub-penalty'] })
      toast.success('Saved')
      setAdding(false)
      setForm(EMPTY_HUB)
    },
    onError: (e) => toast.error(e.response?.data?.detail ?? 'Save failed'),
  })

  const del = useMutation({
    mutationFn: (warehouse) => api.delete(`/constraints/hub-penalty/${warehouse}`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['constraints', 'hub-penalty'] })
      toast.success('Deleted')
    },
    onError: (e) => toast.error(e.response?.data?.detail ?? 'Delete failed'),
  })

  return (
    <div className="space-y-4">
      <div className="text-sm text-gray-500">
        Soft constraint — each hub above the free limit adds a configurable dollar penalty
        to the objective function.
      </div>

      <div className="card p-0 overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-gray-200">
              <th className="table-th">Warehouse</th>
              <th className="table-th text-right">Free Hubs</th>
              <th className="table-th text-right">Penalty / Extra Hub</th>
              <th className="table-th" />
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {isLoading && (
              <tr><td colSpan={4} className="table-td text-center text-gray-400">Loading…</td></tr>
            )}
            {rows.map((row) => (
              <tr key={row.warehouse} className="hover:bg-gray-50">
                <td className="table-td">{row.warehouse}</td>
                <td className="table-td text-right">{row.max_free_hubs}</td>
                <td className="table-td text-right">
                  ${row.penalty_per_extra?.toLocaleString()}
                </td>
                <td className="table-td text-right">
                  <button
                    onClick={() => del.mutate(row.warehouse)}
                    className="btn-danger py-1 px-2 text-xs"
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}

            {adding && (
              <tr className="bg-brand-50">
                <td className="table-td">
                  <input
                    className="form-input py-1"
                    placeholder="warehouse"
                    value={form.warehouse}
                    onChange={(e) => setForm({ ...form, warehouse: e.target.value })}
                  />
                </td>
                <td className="table-td">
                  <input
                    type="number"
                    min={0}
                    className="form-input py-1 text-right"
                    value={form.max_free_hubs}
                    onChange={(e) => setForm({ ...form, max_free_hubs: e.target.value })}
                  />
                </td>
                <td className="table-td">
                  <input
                    type="number"
                    min={0}
                    className="form-input py-1 text-right"
                    value={form.penalty_per_extra}
                    onChange={(e) => setForm({ ...form, penalty_per_extra: e.target.value })}
                  />
                </td>
                <td className="table-td text-right space-x-2">
                  <button
                    onClick={() => save.mutate({
                      warehouse: form.warehouse.trim(),
                      max_free_hubs: Number(form.max_free_hubs),
                      penalty_per_extra: Number(form.penalty_per_extra),
                    })}
                    className="btn-primary py-1 px-3 text-xs"
                  >
                    Save
                  </button>
                  <button
                    onClick={() => { setAdding(false); setForm(EMPTY_HUB) }}
                    className="btn-secondary py-1 px-3 text-xs"
                  >
                    Cancel
                  </button>
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {!adding && (
        <button onClick={() => setAdding(true)} className="btn-secondary">
          + Add Warehouse Config
        </button>
      )}
    </div>
  )
}

/* ──────────────────────────────────────────────────────────── */
/* Forecast split config                                        */
/* ──────────────────────────────────────────────────────────── */

const DEFAULTS = {
  type_a_pct: 0.91, type_c_pct: 0.362, type_e_pct: 0.265,
  seg_a_batch_pct: 0.83, seg_b_batch_pct: 0.87, seg_c_batch_pct: 0.78,
  type_a_wh: 'wh_01', type_b_wh: 'wh_01',
  type_c_wh: 'wh_02', type_d_wh: 'wh_02',
  type_e_wh: 'wh_02', type_f_wh: 'wh_02',
}

function ForecastSplitTab() {
  const qc = useQueryClient()
  const [form, setForm] = useState(null)

  const { data, isLoading } = useQuery({
    queryKey: ['constraints', 'forecast-split'],
    queryFn: () => api.get('/constraints/forecast-split').then((r) => r.data),
  })

  useEffect(() => {
    if (data !== undefined && form === null) {
      setForm(data ?? DEFAULTS)
    }
  }, [data])

  const save = useMutation({
    mutationFn: (body) => api.post('/constraints/forecast-split', body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['constraints', 'forecast-split'] })
      toast.success('Saved')
    },
    onError: (e) => toast.error(e.response?.data?.detail ?? 'Save failed'),
  })

  const f = form ?? DEFAULTS
  const set = (key) => (e) => setForm({ ...f, [key]: e.target.value })

  const pctInput = (key, label) => (
    <div>
      <label className="block text-xs text-gray-500 mb-1">{label}</label>
      <div className="flex items-center gap-1">
        <input
          type="number" min={0} max={100} step={0.1}
          className="form-input py-1 w-24 text-right"
          value={Math.round(f[key] * 1000) / 10}
          onChange={(e) => setForm({ ...f, [key]: Number(e.target.value) / 100 })}
        />
        <span className="text-sm text-gray-500">%</span>
      </div>
    </div>
  )

  const whInput = (key, label) => (
    <div>
      <label className="block text-xs text-gray-500 mb-1">{label}</label>
      <input
        className="form-input py-1 w-24"
        value={f[key]}
        onChange={set(key)}
      />
    </div>
  )

  if (isLoading || !form) return <div className="text-gray-400 text-sm">Loading…</div>

  return (
    <div className="space-y-6">
      <div className="text-sm text-gray-500">
        Used to convert alternative format forecasts (seg_a_volume, seg_b_volume, seg_c_volume) into
        demand by order type and batch. Applied at upload time — re-upload the forecast after
        changing these values.
      </div>

      <div className="card p-6 space-y-6">
        <div>
          <h3 className="text-sm font-semibold text-gray-700 mb-3">Order Type Split</h3>
          <div className="grid grid-cols-3 gap-4">
            {pctInput('type_a_pct', 'Type A % of Seg A')}
            {pctInput('type_c_pct', 'Type C % of Seg B')}
            {pctInput('type_e_pct', 'Type E % of Seg C')}
          </div>
          <p className="text-xs text-gray-400 mt-2">Remainder goes to Type B / Type D / Type F respectively.</p>
        </div>

        <div>
          <h3 className="text-sm font-semibold text-gray-700 mb-3">Batch 1 %</h3>
          <div className="grid grid-cols-3 gap-4">
            {pctInput('seg_a_batch_pct', 'Seg A Batch 1 %')}
            {pctInput('seg_b_batch_pct', 'Seg B Batch 1 %')}
            {pctInput('seg_c_batch_pct', 'Seg C Batch 1 %')}
          </div>
          <p className="text-xs text-gray-400 mt-2">Remainder is assigned to Batch 2 (split-only lots).</p>
        </div>

        <div>
          <h3 className="text-sm font-semibold text-gray-700 mb-3">Warehouse Assignment</h3>
          <div className="grid grid-cols-3 gap-4">
            {whInput('type_a_wh', 'Type A')}
            {whInput('type_b_wh', 'Type B')}
            {whInput('type_c_wh', 'Type C')}
            {whInput('type_d_wh', 'Type D')}
            {whInput('type_e_wh', 'Type E')}
            {whInput('type_f_wh', 'Type F')}
          </div>
        </div>
      </div>

      <button
        onClick={() => save.mutate(f)}
        disabled={save.isPending}
        className="btn-primary"
      >
        {save.isPending ? 'Saving…' : 'Save'}
      </button>
    </div>
  )
}
