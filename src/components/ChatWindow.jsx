import { useEffect, useRef, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import { Send } from 'lucide-react'

const CITATION = /\[([^[\]]+?),\s*p\.\s*(\d+)\]/g

// Turns each [doc, p. X] that matches a retrieved chunk into a clickable mark.
function Answer({ text, sources = [], onCite }) {
  const cites = []
  const linked = text.replace(CITATION, (match, name, page) => {
    const found = sources.some((s) => s.doc_name === name.trim() && s.page === Number(page))
    if (!found) return match
    cites.push({ doc_name: name.trim(), page: Number(page) })
    return `[${name.trim()}, p. ${page}](#cite-${cites.length - 1})`
  })

  return (
    <div className="answer font-serif text-lg leading-relaxed">
      <ReactMarkdown
        components={{
          a: ({ href, children }) => {
            const cite = href?.startsWith('#cite-') && cites[Number(href.slice(6))]
            if (!cite) return <span>{children}</span>
            return (
              <button
                onClick={() => onCite({ ...cite, sources })}
                className="mx-0.5 rounded-sm bg-mark px-1.5 font-sans text-sm font-medium hover:brightness-95"
              >
                {children}
              </button>
            )
          },
        }}
      >
        {linked}
      </ReactMarkdown>
    </div>
  )
}

export default function ChatWindow({ messages, busy, error, hasDocuments, onAsk, onCite }) {
  const [draft, setDraft] = useState('')
  const end = useRef(null)

  useEffect(() => {
    end.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, busy])

  function submit(event) {
    event.preventDefault()
    const question = draft.trim()
    if (!question || busy) return
    setDraft('')
    onAsk(question)
  }

  return (
    <>
      <div className="flex-1 overflow-y-auto px-4 py-8">
        <div className="mx-auto max-w-2xl space-y-6">
          {messages.length === 0 && (
            <div className="pt-16">
              <h2 className="font-serif text-3xl font-semibold">Ask your documents</h2>
              <p className="mt-2 text-ink/70">
                {hasDocuments
                  ? 'Every answer cites its page. Click a highlighted citation to read the source.'
                  : 'Upload a PDF to start.'}
              </p>
            </div>
          )}
          {messages.map((message, i) =>
            message.role === 'user' ? (
              <p key={i} className="ml-auto w-fit max-w-[85%] rounded-lg bg-ink px-4 py-2 text-white">
                {message.text}
              </p>
            ) : (
              <article key={i} className="rounded-lg bg-white p-5">
                <Answer text={message.text} sources={message.sources} onCite={onCite} />
              </article>
            ),
          )}
          {busy === 'chat' && <p className="text-ink/60">Searching your documents…</p>}
          {error && <p role="alert" className="rounded-md bg-red-50 px-4 py-3 text-red-800">{error}</p>}
          <div ref={end} />
        </div>
      </div>

      <form onSubmit={submit} className="border-t border-ink/10 bg-white p-4">
        <div className="mx-auto flex max-w-2xl gap-2">
          <input
            value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={500}
            disabled={!hasDocuments} aria-label="Your question"
            placeholder={hasDocuments ? 'Ask a question' : 'Upload a PDF first'}
            className="min-w-0 flex-1 rounded-md border border-ink/20 px-3 py-2.5 focus:outline-2 focus:outline-link disabled:bg-desk"
          />
          <button
            type="submit" disabled={!draft.trim() || !!busy || !hasDocuments}
            className="flex items-center gap-2 rounded-md bg-link px-4 font-medium text-white disabled:opacity-40"
          >
            <Send size={16} /> Ask
          </button>
        </div>
      </form>
    </>
  )
}
