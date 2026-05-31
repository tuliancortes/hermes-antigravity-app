import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import api from '../api/client'
import StatusBadge from '../components/StatusBadge'

function fmt(n) {
  if (n == null) return '—'
  return `$${Number(n).toLocaleString('en-US', { maximumFractionDigits: 0 })}`
}

function fmtDate(d) {
  if (!d) return '—'
  return new Date(d).toLocaleString()
}

export default function RunList() {
  const { data: runs = [], isLoading } = useQuery({
    queryKey: ['runs'],
    queryFn: () => api.get('/runs').then((r) => r.data),
    refetchInterval: 10_000,
  })

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900">Run History</h1>
        <Link to="/runs/new" className="btn-primary">
          + New Run
        </Link>
      </div>

      <div className="card p-0 overflow-hidden">
        {isLoading ? (
          <div className="py-16 text-center text-sm text-gray-500">Loading…</div>
        ) : runs.length === 0 ? (
          <div className="py-16 text-center text-sm text-gray-500">
            No runs yet.{' '}
            <Link to="/runs/new" className="text-brand-600 hover:underline">
              Start your first optimization.
            </Link>
          </div>
        ) : (
          <table className="w-full">
            <thead>
              <tr className="border-b border-gray-200">
                <th className="table-th">Ship Month</th>
                <th className="table-th">Status</th>
                <th className="table-th">Demand Source</th>
                <th className="table-th">Total Cost</th>
                <th className="table-th">Packages</th>
                <th className="table-th">Iterations</th>
                <th className="table-th">Created</th>
                <th className="table-th">Finished</th>
                <th className="table-th" />
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {runs.map((run) => (
                <tr key={run.id} className="hover:bg-gray-50">
                  <td className="table-td font-mono text-xs">
                    {run.ship_month?.slice(0, 7)}
                  </td>
                  <td className="table-td">
                    <StatusBadge status={run.status} />
                  </td>
                  <td className="table-td text-gray-500">{run.demand_source}</td>
                  <td className="table-td font-medium">{fmt(run.result_summary?.total_cost)}</td>
                  <td className="table-td">
                    {run.result_summary?.total_packages?.toLocaleString() ?? '—'}
                  </td>
                  <td className="table-td text-gray-500">{run.optimizer_iterations ?? '—'}</td>
                  <td className="table-td text-gray-400 text-xs">{fmtDate(run.created_at)}</td>
                  <td className="table-td text-gray-400 text-xs">{fmtDate(run.finished_at)}</td>
                  <td className="table-td text-right">
                    <Link
                      to={`/runs/${run.id}`}
                      className="text-brand-600 hover:text-brand-700 text-sm font-medium"
                    >
                      View →
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
