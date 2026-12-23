import { useCallback, useEffect, useState } from 'react'
import { Menu } from 'lucide-react'
import Sidebar from './components/Sidebar.jsx'
import ChatWindow from './components/ChatWindow.jsx'
import CitationDrawer from './components/CitationDrawer.jsx'

function getSessionId() {
  let id = localStorage.getItem('session-id')
  if (!id) {
    id = crypto.randomUUID()
    localStorage.setItem('session-id', id)
  }
  return id
}
const SESSION_ID = getSessionId()

async function api(path, { body, ...options } = {}) {
  const isForm = body instanceof FormData
  const response = await fetch(`/api/${path}`, {
    ...options,
    headers: {
      'X-Session-Id': SESSION_ID,
      ...(body && !isForm && { 'Content-Type': 'application/json' }),
    },
    body: body && (isForm ? body : JSON.stringify(body)),
  })
  const data = await response.json().catch(() => null)
  if (!response.ok || !data) {
    const detail = typeof data?.detail === 'string' ? data.detail : null
    throw new Error(detail || 'The server did not respond properly. Try again.')
  }
  return data
}

export default function App() {
  const [documents, setDocuments] = useState([])
  const [selected, setSelected] = useState([])
  const [messages, setMessages] = useState([])
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [citation, setCitation] = useState(null)
  const [menuOpen, setMenuOpen] = useState(false)

  useEffect(() => {
    api('documents')
      .then((data) => setDocuments(data.documents))
      .catch((e) => setError(e.message))
  }, [])

  // Runs one request at a time and shows any error in the sidebar and chat.
  const run = useCallback(async (label, task) => {
    setBusy(label)
    setError('')
    try {
      await task()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy('')
    }
  }, [])

  const upload = (file) =>
    run('upload', async () => {
      const form = new FormData()
      form.append('file', file)
      const doc = await api('ingest', { method: 'POST', body: form })
      // Update locally: Pinecone can take a few seconds to list new vectors.
      setDocuments((docs) => [...docs.filter((d) => d.doc_name !== doc.doc_name), doc])
    })

  const remove = (name) =>
    run('delete', async () => {
      await api('delete', { method: 'POST', body: { doc_name: name } })
      setDocuments((docs) => docs.filter((d) => d.doc_name !== name))
      setSelected((names) => names.filter((n) => n !== name))
    })

  const ask = (question) => {
    setMessages((list) => [...list, { role: 'user', text: question }])
    run('chat', async () => {
      const data = await api('chat', {
        method: 'POST',
        body: { question, doc_names: selected.length ? selected : null },
      })
      setMessages((list) => [...list, { role: 'assistant', text: data.answer, sources: data.sources }])
    })
  }

  const toggle = (name) =>
    setSelected((names) =>
      names.includes(name) ? names.filter((n) => n !== name) : [...names, name])

  return (
    <div className="flex h-full">
      <Sidebar
        open={menuOpen} onClose={() => setMenuOpen(false)}
        documents={documents} selected={selected} busy={busy}
        onUpload={upload} onDelete={remove} onToggle={toggle} onError={setError}
      />
      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-ink/10 bg-white px-4 py-3 md:hidden">
          <button onClick={() => setMenuOpen(true)} aria-label="Show documents">
            <Menu size={20} />
          </button>
          <span className="font-serif text-lg font-semibold">RAG Copilot</span>
        </header>
        <ChatWindow
          messages={messages} busy={busy} error={error}
          hasDocuments={documents.length > 0} onAsk={ask} onCite={setCitation}
        />
      </main>
      {citation && <CitationDrawer citation={citation} onClose={() => setCitation(null)} />}
    </div>
  )
}
