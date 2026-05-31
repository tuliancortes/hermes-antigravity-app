const STATUS_STYLES = {
  pending:  'bg-yellow-100 text-yellow-800',
  running:  'bg-blue-100 text-blue-800',
  done:     'bg-green-100 text-green-800',
  failed:   'bg-red-100 text-red-800',
}

const STATUS_DOTS = {
  pending: 'bg-yellow-500',
  running: 'bg-blue-500 animate-pulse',
  done:    'bg-green-500',
  failed:  'bg-red-500',
}

export default function StatusBadge({ status }) {
  const styles = STATUS_STYLES[status] ?? 'bg-gray-100 text-gray-700'
  const dot = STATUS_DOTS[status] ?? 'bg-gray-400'

  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${styles}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${dot}`} />
      {status}
    </span>
  )
}
