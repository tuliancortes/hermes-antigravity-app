import { useState, useRef } from 'react'
import toast from 'react-hot-toast'
import api from '../api/client'

const BUCKET1_TABLES = [
  { value: 'carrier_rate',           label: 'Carrier Rates' },
  { value: 'carrier_zip_zone',       label: 'Carrier Zip-Zone Map' },
  { value: 'carrier_hubs',           label: 'Carrier Hubs' },
  { value: 'products_weights',       label: 'Product Weights (optional)' },
  { value: 'historical_avg_weight',  label: 'Historical Avg Weight (optional)' },
]

function UploadSection({ title, description, onUpload, loading, accept = '.xlsx,.csv' }) {
  const inputRef = useRef()
  const [fileName, setFileName] = useState('')

  const handleChange = (e) => {
    const file = e.target.files[0]
    if (file) {
      setFileName(file.name)
      onUpload(file)
    }
  }

  return (
    <div>
      <h3 className="text-sm font-semibold text-gray-700 mb-1">{title}</h3>
      <p className="text-xs text-gray-500 mb-3">{description}</p>
      <div
        onClick={() => inputRef.current?.click()}
        className="border-2 border-dashed border-gray-300 rounded-lg p-6 text-center cursor-pointer hover:border-brand-400 hover:bg-brand-50 transition-colors"
      >
        <input
          ref={inputRef}
          type="file"
          accept={accept}
          className="hidden"
          onChange={handleChange}
          disabled={loading}
        />
        {loading ? (
          <div className="flex items-center justify-center gap-2 text-sm text-gray-500">
            <div className="h-4 w-4 border-2 border-brand-600 border-t-transparent rounded-full animate-spin" />
            Uploading…
          </div>
        ) : fileName ? (
          <div className="text-sm text-green-700">✓ {fileName}</div>
        ) : (
          <div className="text-sm text-gray-500">
            Click to select file <span className="text-gray-400">(.xlsx or .csv)</span>
          </div>
        )}
      </div>
    </div>
  )
}

export default function Upload() {
  const [bucket1Table, setBucket1Table] = useState('carrier_rate')
  const [loadingB1, setLoadingB1] = useState(false)
  const [loadingB2, setLoadingB2] = useState(false)
  const [forecastMonth, setForecastMonth] = useState('')

  const uploadBucket1 = async (file) => {
    setLoadingB1(true)
    try {
      const fd = new FormData()
      fd.append('file', file)
      await api.post(`/data/bucket1/${bucket1Table}`, fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      toast.success(`${bucket1Table} uploaded successfully`)
    } catch (err) {
      toast.error(err.response?.data?.detail ?? 'Upload failed')
    } finally {
      setLoadingB1(false)
    }
  }

  const uploadBucket2 = async (file) => {
    if (!forecastMonth) {
      toast.error('Select a ship month before uploading')
      return
    }
    setLoadingB2(true)
    try {
      const fd = new FormData()
      fd.append('file', file)
      const shipMonth = `${forecastMonth}-01`
      await api.post(`/data/bucket2/forecast?ship_month=${shipMonth}`, fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      toast.success('Forecast uploaded successfully')
    } catch (err) {
      toast.error(err.response?.data?.detail ?? 'Upload failed')
    } finally {
      setLoadingB2(false)
    }
  }

  return (
    <div className="space-y-8 max-w-2xl">
      <h1 className="text-2xl font-bold text-gray-900">Upload Data</h1>

      {/* Bucket 1 */}
      <div className="card space-y-5">
        <div>
          <h2 className="text-base font-semibold text-gray-900">Bucket 1 — Reference Data</h2>
          <p className="text-sm text-gray-500 mt-1">
            Updated quarterly. Includes carrier rates, zip-zone maps, hubs, and product weights.
          </p>
        </div>

        <div>
          <label className="form-label" htmlFor="b1-table">Table</label>
          <select
            id="b1-table"
            value={bucket1Table}
            onChange={(e) => setBucket1Table(e.target.value)}
            className="form-select"
          >
            {BUCKET1_TABLES.map((t) => (
              <option key={t.value} value={t.value}>{t.label}</option>
            ))}
          </select>
        </div>

        <UploadSection
          key={bucket1Table}
          title={`Upload: ${BUCKET1_TABLES.find((t) => t.value === bucket1Table)?.label}`}
          description="The file will be converted to Parquet and stored for the current tenant."
          onUpload={uploadBucket1}
          loading={loadingB1}
        />
      </div>

      {/* Bucket 2 */}
      <div className="card space-y-5">
        <div>
          <h2 className="text-base font-semibold text-gray-900">Bucket 2 — Forecast</h2>
          <p className="text-sm text-gray-500 mt-1">
            Per-run demand data. Accepts both the standard engine format and the
            EMPRESA_EJEMPLO active-users format (auto-detected by <code>gb_active</code> column).
          </p>
        </div>

        <div>
          <label className="form-label" htmlFor="forecast-month">Ship Month</label>
          <input
            id="forecast-month"
            type="month"
            value={forecastMonth}
            onChange={(e) => setForecastMonth(e.target.value)}
            className="form-input"
          />
          <p className="mt-1 text-xs text-gray-500">
            Used to name the stored file (e.g. 2026-03).
          </p>
        </div>

        <UploadSection
          title="Upload Forecast"
          description="Standard format: warehouse, zip, order_type, batch_indicator, quantity. EMPRESA_EJEMPLO format: zip, gb_active, boxy_active, icon_active (auto-detected)."
          onUpload={uploadBucket2}
          loading={loadingB2}
        />
      </div>
    </div>
  )
}
