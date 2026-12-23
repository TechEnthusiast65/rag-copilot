import { FileText, Loader2, Trash2, Upload, X } from 'lucide-react'

const MAX_BYTES = 4 * 1024 * 1024

export default function Sidebar({
  open, onClose, documents, selected, busy, onUpload, onDelete, onToggle, onError,
}) {
  function pick(event) {
    const file = event.target.files[0]
    event.target.value = '' // lets the same file be picked again
    if (!file) return
    if (file.size > MAX_BYTES) {
      onError(`${file.name} is larger than 4 MB. Choose a smaller PDF.`)
      return
    }
    onUpload(file)
  }

  return (
    <aside className={`${open ? 'fixed inset-0 z-20 flex' : 'hidden'} w-full flex-col gap-4 bg-ink p-5 text-white md:static md:flex md:w-72 md:shrink-0`}>
      <div className="flex items-center justify-between">
        <h1 className="font-serif text-2xl font-semibold">RAG Copilot</h1>
        <button className="md:hidden" onClick={onClose} aria-label="Close documents">
          <X size={20} />
        </button>
      </div>

      <label className="flex cursor-pointer items-center justify-center gap-2 rounded-md bg-mark px-3 py-2.5 font-medium text-ink focus-within:ring-2 focus-within:ring-white">
        {busy === 'upload' ? <Loader2 size={18} className="animate-spin" /> : <Upload size={18} />}
        {busy === 'upload' ? 'Reading PDF…' : 'Upload PDF'}
        <input type="file" accept="application/pdf" className="sr-only" onChange={pick} disabled={!!busy} />
      </label>
      <p className="text-sm text-white/60">Up to 3 files, 4 MB each. Don’t upload private documents.</p>

      {documents.length > 0 && (
        <p className="text-sm text-white/60">
          {selected.length ? `Searching ${selected.length} selected` : 'Searching all files. Tick to filter.'}
        </p>
      )}

      <ul className="space-y-1 overflow-y-auto">
        {documents.map((doc) => (
          <li key={doc.doc_name} className="flex items-center gap-2 rounded-md px-2 py-2 hover:bg-white/10">
            <input
              type="checkbox" id={doc.doc_name} className="accent-mark"
              checked={selected.includes(doc.doc_name)} onChange={() => onToggle(doc.doc_name)}
            />
            <FileText size={16} className="shrink-0" />
            <label htmlFor={doc.doc_name} className="min-w-0 flex-1 truncate" title={doc.doc_name}>
              {doc.doc_name}
            </label>
            <button onClick={() => onDelete(doc.doc_name)} disabled={!!busy} aria-label={`Delete ${doc.doc_name}`}>
              <Trash2 size={16} className="text-white/60 hover:text-white" />
            </button>
          </li>
        ))}
      </ul>
    </aside>
  )
}
