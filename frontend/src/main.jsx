import React, { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Activity, ArrowDown, ArrowUp, BookOpen, Check, ChevronDown, ChevronRight,
  CircleHelp, Command, File, FileText, FileUp, Files, Gauge, KeyRound,
  LoaderCircle, MessageSquare, MoreHorizontal, Plus, RefreshCw, Search,
  Send, Settings2, ShieldCheck, Sparkles, Trash2, UploadCloud, X,
} from 'lucide-react'
import './styles.css'

const API = ''
const initialKey = () => sessionStorage.getItem('rag-api-key') || ''

function App() {
  const [page, setPage] = useState('chat')
  const [documents, setDocuments] = useState([])
  const [messages, setMessages] = useState([])
  const [question, setQuestion] = useState('')
  const [topK, setTopK] = useState(4)
  const [busy, setBusy] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [apiKey, setApiKey] = useState(initialKey)
  const [needsKey, setNeedsKey] = useState(false)
  const [apiOnline, setApiOnline] = useState(true)
  const [stats, setStats] = useState(null)
  const [filter, setFilter] = useState('')
  const [dragging, setDragging] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [expandedSources, setExpandedSources] = useState({})
  const fileInput = useRef(null)
  const chatEnd = useRef(null)
  const textarea = useRef(null)

  const headers = () => apiKey ? { 'X-API-Key': apiKey } : {}
  const request = async (url, options = {}) => {
    const response = await fetch(`${API}${url}`, {
      ...options,
      headers: { ...headers(), ...(options.headers || {}) },
    })
    if (response.status === 401) {
      setNeedsKey(true)
      throw new Error('This protected action requires your backend API key. Add it in connection settings.')
    }
    if (!response.ok) {
      let detail = `Request failed (${response.status})`
      try { detail = (await response.json()).detail || detail } catch { /* no JSON body */ }
      throw new Error(detail)
    }
    return response.status === 204 ? null : response.json()
  }

  const loadDocuments = async () => {
    try {
      const rows = await request('/documents')
      setDocuments(rows)
      setNeedsKey(false)
    } catch (err) { setError(err.message) }
  }
  const loadStats = async () => {
    try { setStats(await request('/observability/stats')) }
    catch (err) { if (!needsKey) setError(err.message) }
  }
  useEffect(() => { fetch('/health').then(response => setApiOnline(response.ok)).catch(() => setApiOnline(false)); loadDocuments() }, [])
  useEffect(() => { if (page === 'activity') loadStats() }, [page])
  useEffect(() => { chatEnd.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, busy])

  const saveKey = async () => {
    if (apiKey) sessionStorage.setItem('rag-api-key', apiKey)
    else sessionStorage.removeItem('rag-api-key')
    setSettingsOpen(false)
    setError('')
    await loadDocuments()
  }
  const uploadFiles = async (files) => {
    const accepted = Array.from(files || []).filter(file => /\.(pdf|md|txt)$/i.test(file.name))
    if (!accepted.length) { setError('Choose a PDF, Markdown, or TXT file.'); return }
    setUploading(true); setError(''); setNotice('')
    let uploaded = 0
    try {
      for (const file of accepted) {
        const form = new FormData(); form.append('file', file)
        const result = await request('/documents', { method: 'POST', body: form })
        uploaded += 1
        setNotice(result.duplicate ? `${file.name} was already indexed.` : `${file.name} added · ${result.chunks} chunks`)
      }
      await loadDocuments()
    } catch (err) { setError(err.message) }
    finally { setUploading(false); if (uploaded) setPage('documents') }
  }
  const deleteDocument = async (doc) => {
    if (!window.confirm(`Remove “${doc.filename}” and its indexed passages?`)) return
    try { await request(`/documents/${doc.id}`, { method: 'DELETE' }); setDocuments(items => items.filter(item => item.id !== doc.id)); setNotice(`${doc.filename} removed.`) }
    catch (err) { setError(err.message) }
  }
  const ask = async (value = question) => {
    const clean = value.trim()
    if (clean.length < 3 || busy) return
    const userMessage = { id: crypto.randomUUID(), role: 'user', content: clean }
    setMessages(items => [...items, userMessage]); setQuestion(''); setBusy(true); setError(''); setNotice('')
    if (textarea.current) textarea.current.style.height = 'auto'
    try {
      const result = await request('/ask', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: clean, top_k: topK }),
      })
      setMessages(items => [...items, { id: crypto.randomUUID(), role: 'assistant', content: result.answer, sources: result.sources || [], requestId: null }])
    } catch (err) {
      setMessages(items => [...items, { id: crypto.randomUUID(), role: 'error', content: err.message }])
      setError(err.message)
    } finally { setBusy(false) }
  }
  const startNewChat = () => { setMessages([]); setError(''); setNotice(''); setPage('chat') }
  const filteredDocs = documents.filter(doc => doc.filename.toLowerCase().includes(filter.toLowerCase()))
  const formatDate = value => { const date = new Date(value); return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' }) }

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Sparkles size={18}/></div><div><div className="brand-name">Nexus<span>RAG</span></div><div className="brand-caption">KNOWLEDGE WORKSPACE</div></div></div>
      <button className="new-chat" onClick={startNewChat}><Plus size={16}/> New conversation <span>⌘ K</span></button>
      <div className="nav-label">WORKSPACE</div>
      <nav className="nav-list">
        <button className={page === 'chat' ? 'nav-item active' : 'nav-item'} onClick={() => setPage('chat')}><MessageSquare size={17}/> Chat <span className="nav-count">{messages.length ? '1' : ''}</span></button>
        <button className={page === 'documents' ? 'nav-item active' : 'nav-item'} onClick={() => setPage('documents')}><Files size={17}/> Knowledge base <span className="nav-count">{documents.length}</span></button>
        <button className={page === 'activity' ? 'nav-item active' : 'nav-item'} onClick={() => setPage('activity')}><Activity size={17}/> Activity</button>
      </nav>
      <div className="sidebar-divider"/>
      <div className="sidebar-section-head"><span>YOUR LIBRARY</span><button title="Refresh documents" onClick={loadDocuments}><RefreshCw size={13}/></button></div>
      <div className="library-list">
        {documents.slice(0, 7).map(doc => <button key={doc.id} className="library-file" onClick={() => setPage('documents')} title={doc.filename}><FileText size={14}/><span>{doc.filename}</span></button>)}
        {!documents.length && <div className="library-empty">Your documents will appear here.</div>}
        {documents.length > 7 && <button className="library-more" onClick={() => setPage('documents')}>View all {documents.length} documents</button>}
      </div>
      <div className="sidebar-bottom">
        <div className="system-card"><div className="system-top"><span className="pulse-dot"/> SYSTEM STATUS</div><div className="system-status">Connected to your RAG API</div><div className="system-sub">Documents stay in your configured store.</div></div>
        <button className="profile-row" onClick={() => setSettingsOpen(true)}><div className="avatar">R</div><div className="profile-copy"><strong>RAG Workspace</strong><span>Connection settings</span></div><Settings2 size={16}/></button>
      </div>
    </aside>

    <main className="main-area">
      <header className="topbar"><div className="breadcrumbs"><span>Workspace</span><ChevronRight size={14}/><strong>{page === 'chat' ? 'Chat' : page === 'documents' ? 'Knowledge base' : 'Activity'}</strong></div><div className="top-actions"><div className="api-status"><span className={apiOnline ? "pulse-dot" : "pulse-dot offline"}/>{apiOnline ? "API connected" : "API unavailable"}</div><button className="icon-button" onClick={() => setSettingsOpen(true)} title="Connection settings"><KeyRound size={17}/></button><a className="docs-link" href="/docs" target="_blank" rel="noreferrer">API docs <ArrowUp size={13}/></a></div></header>
      {(error || notice) && <div className={error ? 'toast error-toast' : 'toast success-toast'}><span>{error || notice}</span><button onClick={() => {setError('');setNotice('')}}><X size={15}/></button></div>}

      {page === 'chat' && <section className="chat-page">
        <div className="chat-heading"><div><div className="eyebrow"><span className="eyebrow-line"/> DOCUMENT INTELLIGENCE</div><h1>Ask your knowledge base.</h1><p>Get grounded answers from your documents, with sources you can verify.</p></div><div className="indexed-pill"><BookOpen size={15}/><strong>{documents.length}</strong> indexed {documents.length === 1 ? 'document' : 'documents'}</div></div>
        <div className="chat-workspace">
          <div className="conversation" aria-live="polite">
            {messages.length === 0 ? <div className="welcome-state"><div className="welcome-icon"><Sparkles size={23}/></div><div className="welcome-kicker">YOUR DOCUMENTS, IN CONTEXT</div><h2>What would you like to know?</h2><p>Ask a question and I'll search your indexed documents before answering.</p>
              <div className="suggestion-grid">
                <button onClick={() => ask('Summarise the key points in my documents.')}><span className="suggestion-icon"><FileText size={16}/></span><span><strong>Summarise my documents</strong><small>Get a concise overview of your files.</small></span><ArrowUp size={14}/></button>
                <button onClick={() => ask('What are the most important policies or rules?')}><span className="suggestion-icon"><ShieldCheck size={16}/></span><span><strong>Find important policies</strong><small>Surface rules, requirements and details.</small></span><ArrowUp size={14}/></button>
                <button onClick={() => ask('Compare the main ideas across my documents.')}><span className="suggestion-icon"><Files size={16}/></span><span><strong>Compare information</strong><small>Connect details across multiple files.</small></span><ArrowUp size={14}/></button>
                <button onClick={() => setPage('documents')}><span className="suggestion-icon"><UploadCloud size={16}/></span><span><strong>Add a document</strong><small>PDF, Markdown or plain text.</small></span><ArrowUp size={14}/></button>
              </div>
              {!documents.length && <div className="empty-library-hint">Start by adding a document to your knowledge base. <button onClick={() => setPage('documents')}>Upload a file <ArrowUp size={12}/></button></div>}
            </div> : <div className="message-list">
              {messages.map(message => <article key={message.id} className={`message message-${message.role}`}>
                <div className="message-avatar">{message.role === 'user' ? 'Y' : message.role === 'assistant' ? <Sparkles size={15}/> : <CircleHelp size={15}/>}</div>
                <div className="message-body"><div className="message-meta"><strong>{message.role === 'user' ? 'You' : message.role === 'assistant' ? 'Nexus RAG' : 'Request issue'}</strong><span>{message.role === 'assistant' ? 'GROUNDED RESPONSE' : message.role === 'user' ? 'YOUR QUESTION' : 'ERROR'}</span></div>
                  <div className="message-content">{message.content}</div>
                  {message.sources?.length > 0 && <div className="sources-block"><div className="sources-heading"><span><BookOpen size={14}/> Retrieved sources</span><small>{message.sources.length} passages</small></div>
                    {message.sources.map((source, index) => <div className="source-card" key={`${source.document_id}-${source.chunk_position}-${index}`}><button className="source-toggle" onClick={() => setExpandedSources(prev => ({...prev, [`${message.id}-${index}`]: !prev[`${message.id}-${index}`]}))}><span className="source-number">{index + 1}</span><span className="source-info"><strong>{source.filename}</strong><small>Chunk {source.chunk_position + 1} · Document #{source.document_id}</small></span><span className="score-label">{Number(source.score).toFixed(4)}</span>{expandedSources[`${message.id}-${index}`] ? <ChevronDown size={15}/> : <ChevronRight size={15}/>}</button>
                      {expandedSources[`${message.id}-${index}`] && <div className="source-text">{source.text}</div>}</div>)}
                  </div>}
                </div>
              </article>)}
              {busy && <article className="message message-assistant"><div className="message-avatar"><Sparkles size={15}/></div><div className="message-body"><div className="message-meta"><strong>Nexus RAG</strong><span>SEARCHING & GENERATING</span></div><div className="thinking"><span/><span/><span/> Searching your documents and preparing an answer…</div></div></article>}
              <div ref={chatEnd}/>
            </div>}
          </div>
          <div className="composer-wrap"><div className="composer"><textarea ref={textarea} rows="1" value={question} onChange={e => {setQuestion(e.target.value); e.target.style.height='auto'; e.target.style.height=`${Math.min(e.target.scrollHeight, 150)}px`}} onKeyDown={e => {if(e.key === 'Enter' && !e.shiftKey){e.preventDefault();ask()}}} placeholder="Ask a question about your documents…" disabled={busy}/><div className="composer-bottom"><div className="composer-hints"><span><Command size={12}/> Enter to send</span><span>·</span><span>Shift + Enter for a new line</span></div><div className="composer-controls"><label className="topk-control">Sources <select value={topK} onChange={e => setTopK(Number(e.target.value))}>{[2,3,4,5,6,8,10].map(n => <option key={n} value={n}>{n}</option>)}</select></label><button className="send-button" disabled={busy || question.trim().length < 3} onClick={() => ask()}>{busy ? <LoaderCircle className="spin" size={16}/> : <Send size={16}/>} <span>Send</span></button></div></div></div><div className="privacy-note"><ShieldCheck size={12}/> Answers are generated from retrieved passages. Always verify important details in the sources.</div></div>
        </div>
      </section>}

      {page === 'documents' && <section className="content-page"><div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line"/> KNOWLEDGE MANAGEMENT</div><h1>Your knowledge base.</h1><p>Upload, organise and manage the documents your assistant can search.</p></div><button className="primary-button" onClick={() => fileInput.current?.click()}><Plus size={16}/> Add documents</button></div>
        <div className="stats-row"><div className="stat-card"><div className="stat-icon purple"><Files size={17}/></div><div><span>TOTAL DOCUMENTS</span><strong>{documents.length}</strong></div></div><div className="stat-card"><div className="stat-icon blue"><BookOpen size={17}/></div><div><span>INDEXED CHUNKS</span><strong>{documents.reduce((sum, doc) => sum + doc.chunks, 0)}</strong></div></div><div className="stat-card"><div className="stat-icon green"><ShieldCheck size={17}/></div><div><span>SUPPORTED FORMATS</span><strong>PDF · MD · TXT</strong></div></div></div>
        <input ref={fileInput} type="file" accept=".pdf,.md,.txt" multiple hidden onChange={e => {uploadFiles(e.target.files);e.target.value=''}}/><div className={`dropzone ${dragging ? 'dragging' : ''}`} onDragOver={e => {e.preventDefault();setDragging(true)}} onDragLeave={() => setDragging(false)} onDrop={e => {e.preventDefault();setDragging(false);uploadFiles(e.dataTransfer.files)}} onClick={() => fileInput.current?.click()}><div className="drop-icon">{uploading ? <LoaderCircle className="spin" size={22}/> : <UploadCloud size={23}/>}</div><strong>{uploading ? 'Adding documents…' : 'Drop files here to upload'}</strong><span>or <u>browse files</u> from your device</span><small>PDF, Markdown or TXT · Up to the server's configured file-size limit</small></div>
        <div className="table-header"><div><h2>Indexed documents</h2><p>Your searchable source library</p></div><div className="table-tools"><div className="search-box"><Search size={15}/><input value={filter} onChange={e => setFilter(e.target.value)} placeholder="Search documents"/></div><button className="icon-button bordered" onClick={loadDocuments} title="Refresh"><RefreshCw size={15}/></button></div></div>
        <div className="document-table"><div className="table-columns"><span>DOCUMENT</span><span>CHUNKS</span><span>ADDED</span><span/></div>{filteredDocs.map(doc => <div className="document-row" key={doc.id}><div className="doc-name"><div className="file-type"><FileText size={17}/></div><div><strong>{doc.filename}</strong><small>Document ID #{doc.id}</small></div></div><span className="chunk-count">{doc.chunks}</span><span className="doc-date">{formatDate(doc.created_at)}</span><button className="row-action" title="Delete document" onClick={() => deleteDocument(doc)}><Trash2 size={15}/></button></div>)}
          {!filteredDocs.length && <div className="table-empty"><div className="table-empty-icon"><File size={21}/></div><strong>{documents.length ? 'No matching documents' : 'Your library is empty'}</strong><p>{documents.length ? 'Try a different search term.' : 'Upload a PDF, Markdown or text file to start asking questions.'}</p>{!documents.length && <button className="secondary-button" onClick={() => fileInput.current?.click()}><Plus size={15}/> Upload your first document</button>}</div>}
        </div>
      </section>}

      {page === 'activity' && <section className="content-page"><div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line"/> SYSTEM MONITORING</div><h1>Application activity.</h1><p>Monitor requests and the time spent in each stage of your RAG pipeline.</p></div><button className="secondary-button" onClick={loadStats}><RefreshCw size={15}/> Refresh metrics</button></div>
        {!stats ? <div className="loading-panel"><LoaderCircle className="spin"/> Loading observability metrics…</div> : <><div className="stats-row"><div className="stat-card"><div className="stat-icon purple"><Activity size={17}/></div><div><span>RECORDED REQUESTS</span><strong>{stats.request_count}</strong></div></div><div className="stat-card"><div className="stat-icon blue"><Gauge size={17}/></div><div><span>TRACKED STAGES</span><strong>{Object.keys(stats.stages || {}).length}</strong></div></div><div className="stat-card"><div className="stat-icon green"><ShieldCheck size={17}/></div><div><span>METRIC SCOPE</span><strong className="scope-value">Current process</strong></div></div></div>
          <div className="table-header"><div><h2>Pipeline performance</h2><p>Average duration and recorded errors by stage</p></div></div><div className="document-table"><div className="metric-columns"><span>PIPELINE STAGE</span><span>REQUESTS</span><span>AVG. DURATION</span><span>ERRORS</span></div>{Object.entries(stats.stages || {}).map(([name, metric]) => <div className="metric-row" key={name}><strong>{name.replaceAll('_',' ')}</strong><span>{metric.count}</span><span>{metric.average_ms.toFixed(1)} ms</span><span className={metric.errors ? 'error-number' : ''}>{metric.errors}</span></div>)}{!Object.keys(stats.stages || {}).length && <div className="table-empty"><strong>No requests recorded yet</strong><p>Ask a question to start collecting pipeline metrics.</p></div>}</div>
          <div className="table-header trace-heading"><div><h2>Recent requests</h2><p>Latest traces stored in this running process</p></div></div><div className="trace-list">{(stats.recent_requests || []).slice().reverse().map(trace => <div className="trace-row" key={trace.request_id}><div className="trace-icon"><Activity size={15}/></div><div className="trace-main"><strong>{trace.request_id.slice(0, 12)}…</strong><small>{trace.source_count} retrieved sources · {trace.error_type ? `Error: ${trace.error_type}` : 'Completed'}</small></div><div className="trace-stages">{Object.entries(trace.stage_ms || {}).map(([stage, ms]) => <span key={stage}>{stage.replaceAll('_',' ')} <b>{ms.toFixed(0)}ms</b></span>)}</div><strong className="trace-total">{trace.total_ms.toFixed(0)} ms</strong></div>)}{!stats.recent_requests?.length && <div className="table-empty"><strong>No traces available</strong><p>New requests will appear here.</p></div>}</div><p className="metrics-footnote"><ShieldCheck size={13}/> Metrics are process-local and reset when the API process restarts. Prompts and document text are not shown here.</p>
        </>}
      </section>}
      <footer className="app-footer"><span>NEXUS RAG <i>·</i> DOCUMENT INTELLIGENCE</span><span>Grounded answers. Verifiable sources.</span></footer>
    </main>

    {settingsOpen && <div className="modal-backdrop" onMouseDown={e => {if(e.target === e.currentTarget)setSettingsOpen(false)}}><div className="settings-modal"><div className="modal-head"><div><div className="eyebrow">CONNECTION</div><h2>API settings</h2></div><button className="icon-button" onClick={() => setSettingsOpen(false)}><X size={17}/></button></div><p className="modal-description">If your API protects document and monitoring endpoints, enter its API key here. The key is kept in this browser tab only.</p><label className="field-label">X-API-KEY</label><input className="api-key-input" type="password" value={apiKey} onChange={e => setApiKey(e.target.value)} placeholder="Enter your API key" autoComplete="off"/><div className="modal-actions"><button className="secondary-button" onClick={() => {setApiKey('');sessionStorage.removeItem('rag-api-key')}}>Clear key</button><button className="primary-button" onClick={saveKey}><Check size={15}/> Save connection</button></div><div className="modal-note"><ShieldCheck size={14}/> Never paste your Gemini or model-provider key here. This field is only for your backend's API_KEY.</div></div></div>}
  </div>
}

createRoot(document.getElementById('root')).render(<React.StrictMode><App/></React.StrictMode>)
