import { useQuery } from '@tanstack/react-query'
import { useParams, Link } from 'react-router-dom'
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
} from 'recharts'
import api from '../api/client'
import StatusBadge from '../components/StatusBadge'

function fmt(n) {
  if (n == null) return '—'
  return `$${Number(n).toLocaleString('en-US', { maximumFractionDigits: 0 })}`
}

export default function RunDetail() {
  const { id } = useParams()

  const { data: run } = useQuery({
    queryKey: ['run', id],
    queryFn: () => api.get(`/runs/${id}`).then((r) => r.data),
    refetchInterval: (query) => {
      const s = query.state.data?.status
      return s === 'done' || s === 'failed' ? false : 4_000
    },
  })

  const { data: result } = useQuery({
    queryKey: ['run-result', id],
    queryFn: () => api.get(`/runs/${id}/result`).then((r) => r.data),
    enabled: run?.status === 'done',
  })

  const handleDownload = () => {
    const token = localStorage.getItem('balun_token')
    fetch(`/api/runs/${id}/lot-assignments/download`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((res) => res.blob())
      .then((blob) => {
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = `balun_run_${id.slice(0, 8)}_lots.csv`
        a.click()
        URL.revokeObjectURL(url)
      })
  }

  if (!run) {
    return (
      <div className="flex justify-center py-16">
        <div className="h-8 w-8 border-4 border-brand-600 border-t-transparent rounded-full animate-spin" />
      </div>
    )
  }

  const rawHistory = result?.cost_history ?? []
  const step = rawHistory.length > 0
    ? Math.ceil((run.optimizer_iterations ?? rawHistory.length) / rawHistory.length)
    : 1
  const chartData = rawHistory.map((cost, i) => ({ iter: (i + 1) * step, cost }))

  const carrierReport = result?.carrier_volume_report ?? []
  const demandBreakdown = result?.demand_breakdown ?? []
  const lotRows = result?.lot_assignments ?? []

  return (
    <div className="space-y-6">
      {/* Breadcrumb */}
      <div className="flex items-center gap-3">
        <Link to="/runs" className="text-sm text-gray-500 hover:text-gray-700">← Runs</Link>
        <span className="text-gray-300">/</span>
        <span className="text-sm font-medium text-gray-700 font-mono">{id.slice(0, 8)}…</span>
      </div>

      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">
            Run — {run.ship_month?.slice(0, 7)}
          </h1>
          <p className="text-sm text-gray-500 mt-1">
            Demand: {run.demand_source}
            {run.optimizer_iterations && ` · ${run.optimizer_iterations.toLocaleString()} iterations`}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <StatusBadge status={run.status} />
          {run.status === 'done' && (
            <button onClick={handleDownload} className="btn-secondary">
              ↓ Download CSV
            </button>
          )}
        </div>
      </div>

      {/* Error */}
      {run.status === 'failed' && run.error_message && (
        <div className="rounded-md bg-red-50 border border-red-200 p-4 text-sm text-red-800">
          <strong>Error:</strong> {run.error_message}
        </div>
      )}

      {/* Running indicator */}
      {(run.status === 'pending' || run.status === 'running') && (
        <div className="card flex items-center gap-4 text-gray-600">
          <div className="h-6 w-6 border-4 border-brand-600 border-t-transparent rounded-full animate-spin shrink-0" />
          <span className="text-sm">
            {run.status === 'pending'
              ? 'Queued — waiting for a worker to pick up the task…'
              : 'Running optimizer — this may take several minutes…'}
          </span>
        </div>
      )}

      {/* Summary cards */}
      {result && (
        <>
          <div className="grid grid-cols-4 gap-4">
            <SummaryCard label="Total Cost" value={fmt(result.total_cost)} />
            <SummaryCard label="Total Packages" value={result.total_packages?.toLocaleString()} />
            <SummaryCard label="Avg Cost / Package" value={fmt(result.cost_per_package)} />
            <SummaryCard
              label="Hub Penalty"
              value={fmt(result.hub_penalty_total)}
              sub={result.hub_penalty_total > 0 ? '⚠ over free hub limit' : '✓ within free limit'}
              subColor={result.hub_penalty_total > 0 ? 'text-amber-600' : 'text-green-600'}
            />
          </div>

          {/* Savings vs greedy */}
          {result.savings_vs_greedy != null && (
            <div className="card flex items-center gap-6">
              <div>
                <div className="text-xs text-gray-500 uppercase tracking-wide">Savings vs Greedy</div>
                <div className="text-xl font-bold text-green-700">{fmt(result.savings_vs_greedy)}</div>
              </div>
              {result.improvement_pct != null && (
                <div>
                  <div className="text-xs text-gray-500 uppercase tracking-wide">Improvement</div>
                  <div className="text-xl font-bold text-green-700">
                    {Number(result.improvement_pct).toFixed(2)}%
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Carrier report */}
          {carrierReport.length > 0 && (
            <div className="card">
              <h2 className="text-base font-semibold text-gray-900 mb-4">Carrier Report</h2>
              <table className="w-full">
                <thead>
                  <tr className="border-b border-gray-200">
                    <th className="table-th">Carrier</th>
                    <th className="table-th text-right">Packages</th>
                    <th className="table-th text-right">Share</th>
                    <th className="table-th text-right">Min Required</th>
                    <th className="table-th text-right">Feasible</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {carrierReport.map((row) => (
                    <tr key={row.carrier} className="hover:bg-gray-50">
                      <td className="table-td font-medium uppercase">{row.carrier}</td>
                      <td className="table-td text-right">{row.packages?.toLocaleString()}</td>
                      <td className="table-td text-right">{row.share_pct}%</td>
                      <td className="table-td text-right">
                        {row.volume_min > 0 ? row.volume_min.toLocaleString() : '—'}
                      </td>
                      <td className="table-td text-right">
                        <span className={row.feasible ? 'text-green-600' : 'text-red-600'}>
                          {row.feasible ? '✓' : '✗'}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Demand breakdown by warehouse / order type / batch */}
          {demandBreakdown.length > 0 && (
            <div className="card">
              <h2 className="text-base font-semibold text-gray-900 mb-1">Demand Breakdown</h2>
              <p className="text-xs text-gray-500 mb-4">
                Packages by warehouse · order type · batch. <em>% of order type</em> shows the
                actual batch split; <em>constraint</em> shows the configured Batch 1 target.
              </p>
              <table className="w-full">
                <thead>
                  <tr className="border-b border-gray-200">
                    <th className="table-th">Warehouse</th>
                    <th className="table-th">Order Type</th>
                    <th className="table-th text-right">Batch</th>
                    <th className="table-th text-right">Packages</th>
                    <th className="table-th text-right">% of Total</th>
                    <th className="table-th text-right">% of Order Type</th>
                    <th className="table-th text-right">Constraint</th>
                    <th className="table-th text-right">Diff</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {demandBreakdown.map((row, i) => {
                    const isBatch1 = String(row.batch_indicator) === '1'
                    const expected = row.expected_b1_pct != null
                      ? (isBatch1 ? row.expected_b1_pct : 100 - row.expected_b1_pct)
                      : null
                    const diff = expected != null
                      ? (row.pct_of_order_type - expected).toFixed(1)
                      : null
                    const diffOk = diff != null && Math.abs(Number(diff)) < 2
                    return (
                      <tr key={i} className="hover:bg-gray-50">
                        <td className="table-td">{row.warehouse}</td>
                        <td className="table-td uppercase font-medium">{row.order_type}</td>
                        <td className="table-td text-right">{row.batch_indicator}</td>
                        <td className="table-td text-right">{row.packages?.toLocaleString()}</td>
                        <td className="table-td text-right text-gray-500">{row.pct_of_total}%</td>
                        <td className="table-td text-right font-medium">{row.pct_of_order_type}%</td>
                        <td className="table-td text-right text-gray-400">
                          {expected != null ? `${expected.toFixed(1)}%` : '—'}
                        </td>
                        <td className="table-td text-right">
                          {diff != null ? (
                            <span className={diffOk ? 'text-green-600' : 'text-amber-600'}>
                              {Number(diff) > 0 ? '+' : ''}{diff}pp
                            </span>
                          ) : '—'}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}

          {/* Cost convergence chart */}
          {chartData.length > 1 && (
            <div className="card">
              <h2 className="text-base font-semibold text-gray-900 mb-4">
                Cost Convergence
              </h2>
              <ResponsiveContainer width="100%" height={260}>
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                  <XAxis
                    dataKey="iter"
                    label={{ value: 'Iteration', position: 'insideBottom', offset: -4 }}
                    tick={{ fontSize: 11 }}
                  />
                  <YAxis
                    tickFormatter={(v) => `$${(v / 1_000_000).toFixed(1)}M`}
                    tick={{ fontSize: 11 }}
                    width={72}
                  />
                  <Tooltip
                    formatter={(v) => [`$${Number(v).toLocaleString()}`, 'Cost']}
                    labelFormatter={(l) => `Iteration ${l}`}
                  />
                  <Line
                    type="monotone"
                    dataKey="cost"
                    stroke="#4f46e5"
                    strokeWidth={2}
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}

          {/* Lot assignments preview */}
          {lotRows.length > 0 && (
            <div className="card">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-base font-semibold text-gray-900">
                  Lot Assignments — first {lotRows.length.toLocaleString()} rows
                </h2>
                <button onClick={handleDownload} className="btn-secondary text-xs py-1 px-3">
                  ↓ Full CSV
                </button>
              </div>
              <div className="overflow-x-auto max-h-72 overflow-y-auto">
                <table className="w-full text-xs">
                  <thead className="sticky top-0 bg-white">
                    <tr className="border-b border-gray-200">
                      {Object.keys(lotRows[0]).map((col) => (
                        <th key={col} className="table-th">{col}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100">
                    {lotRows.map((row, i) => (
                      <tr key={i} className="hover:bg-gray-50">
                        {Object.values(row).map((val, j) => (
                          <td key={j} className="table-td">
                            {typeof val === 'number' ? val.toLocaleString() : (val ?? '—')}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}

function SummaryCard({ label, value, sub, subColor = 'text-gray-500' }) {
  return (
    <div className="card">
      <div className="text-xs text-gray-500 uppercase tracking-wide">{label}</div>
      <div className="text-2xl font-bold text-gray-900 mt-1">{value ?? '—'}</div>
      {sub && <div className={`text-xs mt-1 ${subColor}`}>{sub}</div>}
    </div>
  )
}
