import { X } from 'lucide-react'

export default function CitationDrawer({ citation, onClose }) {
  const isCited = (s) => s.doc_name === citation.doc_name && s.page === citation.page
  // The cited passage first, then the other retrieved chunks.
  const sources = [...citation.sources].sort((a, b) => isCited(b) - isCited(a))

  return (
    <aside className="fixed inset-y-0 right-0 z-30 flex w-full max-w-md flex-col border-l border-ink/10 bg-white shadow-xl lg:static lg:w-96 lg:shrink-0 lg:shadow-none">
      <div className="flex items-center justify-between border-b border-ink/10 px-5 py-4">
        <h2 className="font-semibold">Retrieved passages</h2>
        <button onClick={onClose} aria-label="Close passages">
          <X size={20} />
        </button>
      </div>
      <div className="flex-1 space-y-6 overflow-y-auto p-5">
        {sources.map((s) => (
          <section key={`${s.doc_name}-${s.chunk_index}`}>
            <h3 className="font-medium">{s.doc_name}, p. {s.page}</h3>
            <p className="text-sm text-ink/60">
              Chunk {s.chunk_index}, fusion score {s.score}
            </p>
            <p className={`mt-2 font-serif leading-relaxed ${isCited(s) ? 'bg-mark/50 p-3' : 'text-ink/70'}`}>
              {s.text}
            </p>
          </section>
        ))}
      </div>
    </aside>
  )
}
