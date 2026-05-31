import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import api from '../api/client'
import StatusBadge from '../components/StatusBadge'
import { useAuth } from '../contexts/AuthContext'

function fmt(n) {
  if (n == null) return '—'
  return `$${Number(n).toLocaleString('en-US', { maximumFractionDigits: 0 })}`
}

function fmtDate(d) {
  if (!d) return '—'
  return new Date(d).toLocaleString()
}

export default function Dashboard() {
  const { user } = useAuth()

  const { data: runs = [], isLoading } = useQuery({
    queryKey: ['runs'],
    queryFn: () => api.get('/runs').then((r) => r.data),
    refetchInterval: 10_000,
  })

  const recent = runs.slice(0, 5)
  const done = runs.filter((r) => r.status === 'done').length
  const running = runs.filter((r) => r.status === 'running' || r.status === 'pending').length

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
        <p className="text-sm text-gray-500 mt-1">Welcome back, {user?.email}</p>
      </div>

      {/* Stat cards */}
      <div className="grid grid-cols-3 gap-4">
        <StatCard label="Total Runs" value={runs.length} />
        <StatCard label="Completed" value={done} color="text-green-600" />
        <StatCard label="In Progress" value={running} color="text-blue-600" />
      </div>

      {/* Recent runs */}
      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-base font-semibold text-gray-900">Recent Runs</h2>
          <Link to="/runs" className="text-sm text-brand-600 hover:text-brand-700 font-medium">
            View all →
          </Link>
        </div>

        {isLoading ? (
          <div className="py-8 text-center text-sm text-gray-500">Loading…</div>
        ) : recent.length === 0 ? (
          <div className="py-8 text-center text-sm text-gray-500">
            No runs yet.{' '}
            <Link to="/runs/new" className="text-brand-600 hover:underline">
              Start your first optimization
            </Link>
          </div>
        ) : (
          <table className="w-full">
            <thead>
              <tr className="border-b border-gray-200">
                <th className="table-th">Ship Month</th>
                <th className="table-th">Status</th>
                <th className="table-th">Total Cost</th>
                <th className="table-th">Packages</th>
                <th className="table-th">Started</th>
                <th className="table-th" />
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {recent.map((run) => (
                <tr key={run.id} className="hover:bg-gray-50">
                  <td className="table-td font-mono">{run.ship_month?.slice(0, 7)}</td>
                  <td className="table-td">
                    <StatusBadge status={run.status} />
                  </td>
                  <td className="table-td">{fmt(run.result_summary?.total_cost)}</td>
                  <td className="table-td">
                    {run.result_summary?.total_packages?.toLocaleString() ?? '—'}
                  </td>
                  <td className="table-td text-gray-400">{fmtDate(run.created_at)}</td>
                  <td className="table-td text-right">
                    <Link
                      to={`/runs/${run.id}`}
                      className="text-brand-600 hover:text-brand-700 text-sm font-medium"
                    >
                      View
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Quick actions */}
      <div className="grid grid-cols-2 gap-4">
        <Link to="/runs/new" className="card hover:shadow-md transition-shadow group">
          <div className="text-brand-600 text-lg font-semibold group-hover:text-brand-700">
            + New Optimization Run
          </div>
          <p className="text-sm text-gray-500 mt-1">
            Upload forecast and launch a carrier allocation optimization.
          </p>
        </Link>
        <Link to="/upload" className="card hover:shadow-md transition-shadow group">
          <div className="text-brand-600 text-lg font-semibold group-hover:text-brand-700">
            ↑ Upload Reference Data
          </div>
          <p className="text-sm text-gray-500 mt-1">
            Update carrier rates, zip-zone maps, and product weights.
          </p>
        </Link>
      </div>
    </div>
  )
}

function StatCard({ label, value, color = 'text-gray-900' }) {
  return (
    <div className="card">
      <div className="text-sm text-gray-500">{label}</div>
      <div className={`text-3xl font-bold mt-1 ${color}`}>{value}</div>
    </div>
  )
}
