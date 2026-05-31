import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import toast from 'react-hot-toast'
import api from '../api/client'

export default function NewRun() {
  const navigate = useNavigate()
  const [shipMonth, setShipMonth] = useState('')
  const [demandSource, setDemandSource] = useState('forecast')
  const [optimizerIterations, setOptimizerIterations] = useState('')
  const [busy, setBusy] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!shipMonth) {
      toast.error('Select a ship month')
      return
    }
    setBusy(true)
    try {
      const payload = {
        ship_month: `${shipMonth}-01`,
        demand_source: demandSource,
      }
      if (optimizerIterations) {
        payload.optimizer_iterations = parseInt(optimizerIterations, 10)
      }
      const { data } = await api.post('/runs', payload)
      toast.success('Run queued!')
      navigate(`/runs/${data.id}`)
    } catch (err) {
      toast.error(err.response?.data?.detail ?? 'Failed to create run')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6 max-w-xl">
      <h1 className="text-2xl font-bold text-gray-900">New Optimization Run</h1>

      <div className="card">
        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label className="form-label" htmlFor="ship-month">
              Ship Month
            </label>
            <input
              id="ship-month"
              type="month"
              required
              value={shipMonth}
              onChange={(e) => setShipMonth(e.target.value)}
              className="form-input"
            />
            <p className="mt-1 text-xs text-gray-500">
              The calendar month for which packages will be optimized.
            </p>
          </div>

          <div>
            <label className="form-label" htmlFor="demand-source">
              Demand Source
            </label>
            <select
              id="demand-source"
              value={demandSource}
              onChange={(e) => setDemandSource(e.target.value)}
              className="form-select"
            >
              <option value="forecast">forecast — uploaded forecast file</option>
              <option value="actual">actual — historical demand file</option>
            </select>
          </div>

          <div>
            <label className="form-label" htmlFor="optimizer-iterations">
              Optimizer Iterations{' '}
              <span className="text-gray-400 font-normal">(optional — uses server default)</span>
            </label>
            <input
              id="optimizer-iterations"
              type="number"
              min={100}
              max={100_000}
              step={100}
              value={optimizerIterations}
              onChange={(e) => setOptimizerIterations(e.target.value)}
              className="form-input"
              placeholder="e.g. 20000"
            />
          </div>

          <div className="pt-2 border-t border-gray-100">
            <div className="text-xs text-gray-500 mb-4 space-y-1">
              <p>Before launching a run, make sure:</p>
              <ul className="list-disc list-inside space-y-0.5 ml-2">
                <li>Carrier rates, zip-zone maps are uploaded (Bucket 1)</li>
                <li>Forecast file is uploaded (Bucket 2)</li>
                <li>Volume and batch constraints are configured</li>
              </ul>
            </div>
            <button type="submit" disabled={busy} className="btn-primary">
              {busy ? 'Queuing…' : 'Launch Run'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
