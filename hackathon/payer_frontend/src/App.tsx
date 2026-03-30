import React, { useState, useEffect, useRef, useCallback } from 'react'
import axios from 'axios'
import {
  Activity, Shield, CheckCircle, XCircle, Clock, AlertTriangle,
  ChevronRight, X, RefreshCw, Bell, FileText, User,
  TrendingUp, BarChart2, Layers, Wifi, WifiOff, Eye,
  ThumbsUp, ThumbsDown, HelpCircle, Filter, Search,
  Download, AlertCircle, FileImage, Mail, Send, ExternalLink
} from 'lucide-react'

const PAYER_API = 'http://localhost:8020'

// ── Types ─────────────────────────────────────────────────────────────────────
interface QueueItem {
  request_id:       string
  patient_name:     string
  patient_id:       string
  payer_id:         string
  status:           string
  ai_recommendation:string
  submitted_at:     string
}

interface PolicyRule {
  rule_id:    string
  description:string
  status:     'passed' | 'failed' | 'warning'
  detail:     string
}

interface PolicyEvaluation {
  rules:          PolicyRule[]
  passed_count:   number
  failed_count:   number
  warning_count:  number
  ai_decision:    string
  denial_code:    string | null
  confidence_score: number
}

interface UploadedFile {
  name: string
  url:  string
  size: number
  type: string
}

interface AppealData {
  request_id:                      string
  patient_name:                    string
  patient_id:                      string
  denial_code:                     string | null
  appeal_letter:                   string
  evidence_gaps:                   string[]
  policy_alignment:                string
  submission_ready:                boolean
  generated_at:                    string
  submitted?:                      boolean
  submitted_at?:                   string
  appeal_decision?:                'Approved' | 'Denied' | null
  appeal_decided_at?:              string
  appeal_reviewer?:                string
  estimated_reversal_probability?: number
  denial_categories?:              string[]
}

interface RequestDetail {
  request_id:              string
  patient_id:              string
  patient_name:            string
  payer_id:                string
  status:                  string
  submitted_at:            string
  received_at:             string
  fhir_payload:            Record<string, any>
  clinical_data:           Record<string, any>
  policy_evaluation:       PolicyEvaluation
  ai_recommendation:       string
  final_decision:          string | null
  decision_justification:  string | null
  denial_code:             string | null
  reviewer:                string | null
  decided_at:              string | null
  appeal_triggered:        boolean
  appeal:                  AppealData | null
  uploaded_files:          UploadedFile[]   // ← from orchestrator
}

interface Stats {
  total:         number
  approved:      number
  denied:        number
  pending:       number
  appealed:      number
  approval_rate: number
}

// ── File icon helper ──────────────────────────────────────────────────────────
const FileIcon: React.FC<{ name?: string; size?: number }> = ({ name = '', size = 14 }) => {
  const ext = name.split('.').pop()?.toLowerCase() || ''
  if (['jpg','jpeg','png','bmp','tiff','gif'].includes(ext)) return <FileImage size={size} className="text-purple-500" />
  if (ext === 'pdf') return <FileText size={size} className="text-red-500" />
  return <FileText size={size} className="text-blue-500" />
}

// ── File Viewer Modal ─────────────────────────────────────────────────────────
const FileViewer: React.FC<{ file: UploadedFile; onClose: () => void }> = ({ file, onClose }) => {
  const fileName = file.name || 'unknown_file'
  const ext  = fileName.split('.').pop()?.toLowerCase() || ''
  const isPdf   = ext === 'pdf'
  const isImage = ['jpg','jpeg','png','bmp','tiff','gif'].includes(ext)

  return (
    <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-[200] flex items-center justify-center p-6" onClick={onClose}>
      <div className="bg-white rounded-3xl shadow-2xl w-full max-w-4xl max-h-[90vh] flex flex-col overflow-hidden" onClick={e => e.stopPropagation()}>
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100">
          <div className="flex items-center gap-3">
            <FileIcon name={file.name} size={20} />
            <div>
              <p className="font-bold text-slate-800">{file.name}</p>
              <p className="text-xs text-slate-400">{(file.size / 1024).toFixed(1)} KB</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <a href={file.url} target="_blank" rel="noreferrer"
              className="px-3 py-1.5 bg-blue-50 text-blue-600 rounded-xl text-xs font-bold flex items-center gap-1.5 hover:bg-blue-100 transition">
              <Download size={13} /> Download
            </a>
            <a href={file.url} target="_blank" rel="noreferrer"
              className="px-3 py-1.5 bg-slate-50 text-slate-600 rounded-xl text-xs font-bold flex items-center gap-1.5 hover:bg-slate-100 transition">
              <ExternalLink size={13} /> Open
            </a>
            <button onClick={onClose} className="p-2 hover:bg-slate-100 rounded-xl transition"><X size={18} /></button>
          </div>
        </div>
        <div className="flex-1 overflow-auto bg-slate-100 flex items-center justify-center p-6 min-h-[400px]">
          {isImage && <img src={file.url} alt={file.name} className="max-w-full max-h-full rounded-2xl shadow-lg object-contain" />}
          {isPdf   && <iframe src={file.url} className="w-full min-h-[60vh] rounded-2xl" title={file.name} />}
          {!isImage && !isPdf && (
            <div className="text-center text-slate-500">
              <FileText size={64} className="mx-auto mb-4 text-slate-300" />
              <p className="font-bold">Preview not available for this format</p>
              <a href={file.url} target="_blank" rel="noreferrer"
                className="mt-4 inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-xl text-sm font-bold hover:bg-blue-700">
                <Download size={15} /> Download to View
              </a>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

// ── Appeal Letter Viewer Modal ────────────────────────────────────────────────
// ── Appeal Letter Viewer Modal (Payer Review Side) ────────────────────────────
const AppealViewer: React.FC<{ appeal: AppealData; requestId: string; onClose: () => void; onDecide: (decision: 'Approved' | 'Denied') => void }> = ({ appeal, requestId, onClose, onDecide }) => {
  const [submitting, setSubmitting] = useState(false)
  const submitted  = appeal.submitted || false
  const decision   = appeal.appeal_decision
  const isDecided  = !!decision

  const handleDecision = async (d: 'Approved' | 'Denied') => {
    setSubmitting(true)
    try {
      await axios.post(`${PAYER_API}/payer/appeal-decide/${requestId}`, {
        decision: d,
        justification: d === 'Approved' ? 'Appeal clinical evidence sufficient for reversal.' : 'Appeal evidence does not meet criteria for reversal.',
        reviewer: 'Payer Case Manager'
      })
      onDecide(d)
    } catch (e) {
      alert('Decision failed. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  const downloadLetter = () => {
    const blob = new Blob([appeal.appeal_letter], { type: 'text/plain' })
    const url  = URL.createObjectURL(blob)
    const a    = document.createElement('a')
    a.href     = url
    a.download = `Appeal_${requestId}.txt`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-[200] flex items-center justify-center p-6" onClick={onClose}>
      <div className="bg-white rounded-3xl shadow-2xl w-full max-w-4xl max-h-[92vh] flex flex-col" onClick={e => e.stopPropagation()}>
        {/* Header */}
        <div className={`px-8 py-5 border-b flex items-center justify-between rounded-t-3xl
          ${isDecided ? (decision === 'Approved' ? 'bg-emerald-50 border-emerald-100' : 'bg-red-50 border-red-100') : 'bg-amber-50 border-slate-100'}`}>
          <div className="flex items-center gap-3">
            <div className={`w-10 h-10 rounded-xl flex items-center justify-center
              ${isDecided ? (decision === 'Approved' ? 'bg-emerald-100 text-emerald-600' : 'bg-red-100 text-red-600') : 'bg-amber-100 text-amber-600'}`}>
              <Mail size={20} />
            </div>
            <div>
              <p className="font-extrabold text-slate-800">Appeal Letter Review</p>
              <p className="text-xs text-slate-500">Patient: {appeal.patient_name || 'Unknown'} · Req: {requestId}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {appeal.estimated_reversal_probability && (
              <div className="px-3 py-1.5 bg-white border border-slate-200 rounded-xl text-xs font-bold text-emerald-700">
                AI Reversal Odds: {(appeal.estimated_reversal_probability * 100).toFixed(0)}%
              </div>
            )}
            <button onClick={downloadLetter}
              className="px-3 py-1.5 bg-blue-50 text-blue-600 rounded-xl text-xs font-bold flex items-center gap-1.5 hover:bg-blue-100 transition">
              <Download size={13} /> Download
            </button>
            <button onClick={onClose} className="p-2 hover:bg-slate-100 rounded-xl transition"><X size={18} /></button>
          </div>
        </div>

        {/* Status Banner */}
        {submitted && !isDecided && (
          <div className="px-8 py-3 bg-blue-50 border-b border-blue-100 text-blue-800 text-xs font-bold flex items-center gap-2">
            <Clock size={14} /> SUBMITTED BY PHYSICIAN — Awaiting Payer Action
          </div>
        )}
        {isDecided && (
          <div className={`px-8 py-3 border-b text-xs font-bold flex items-center gap-2
            ${decision === 'Approved' ? 'bg-emerald-100 border-emerald-200 text-emerald-800' : 'bg-red-100 border-red-200 text-red-800'}`}>
            {decision === 'Approved' ? <ThumbsUp size={14} /> : <ThumbsDown size={14} />}
            APPEAL {decision.toUpperCase()} — Processed by {appeal.appeal_reviewer || 'System'}
          </div>
        )}

        {/* Evidence Gaps */}
        {appeal.evidence_gaps && appeal.evidence_gaps.length > 0 && (
          <div className="px-8 py-4 bg-amber-50 border-b border-amber-100">
            <p className="text-xs font-bold text-amber-700 mb-2 flex items-center gap-1.5"><AlertCircle size={13} /> Evidence Gaps (Physician addressed these):</p>
            <div className="flex flex-wrap gap-2">
              {appeal.evidence_gaps.map((g, i) => (
                <span key={i} className="text-[10px] bg-amber-100 text-amber-700 border border-amber-200 rounded-lg px-2 py-1 font-medium max-w-xs truncate">{g}</span>
              ))}
            </div>
          </div>
        )}

        {/* Letter Body */}
        <div className="flex-1 overflow-auto p-6">
          <div className="bg-slate-50 border border-slate-200 rounded-2xl p-6">
            <pre className="text-xs text-slate-700 whitespace-pre-wrap font-mono leading-relaxed">{appeal.appeal_letter}</pre>
          </div>
        </div>

        {/* Footer Actions */}
        <div className="px-8 py-5 border-t border-slate-100 flex items-center justify-between bg-white rounded-b-3xl">
          <div className="text-xs text-slate-400">
            {appeal.submitted_at ? `Submitted: ${new Date(appeal.submitted_at).toLocaleString()}` : `Generated: ${new Date(appeal.generated_at).toLocaleString()}`}
          </div>
          <div className="flex items-center gap-3">
            {submitted && !isDecided ? (
              <>
                <button onClick={() => handleDecision('Denied')} disabled={submitting}
                  className="flex items-center gap-2 px-6 py-2.5 bg-red-500 hover:bg-red-600 text-white rounded-xl text-sm font-bold transition-all shadow-lg shadow-red-200 disabled:opacity-50">
                  <ThumbsDown size={16} /> Uphold Denial
                </button>
                <button onClick={() => handleDecision('Approved')} disabled={submitting}
                  className="flex items-center gap-2 px-6 py-2.5 bg-emerald-500 hover:bg-emerald-600 text-white rounded-xl text-sm font-bold transition-all shadow-lg shadow-emerald-200 disabled:opacity-50">
                  <ThumbsUp size={16} /> Reverse & Approve
                </button>
              </>
            ) : !submitted ? (
              <div className="text-sm font-bold text-amber-600 flex items-center gap-2 px-4 py-2 bg-amber-50 rounded-xl">
                <Clock size={16} /> Physician has not yet submitted this appeal
              </div>
            ) : (
              <div className={`flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-bold
                ${decision === 'Approved' ? 'bg-emerald-50 border border-emerald-100 text-emerald-700' : 'bg-red-50 border border-red-100 text-red-700'}`}>
                {decision === 'Approved' ? <CheckCircle size={16} /> : <XCircle size={16} />}
                Appeal {decision}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

// ── Main Payer App ─────────────────────────────────────────────────────────────
export default function App() {
  const [queue,      setQueue]      = useState<QueueItem[]>([])
  const [stats,      setStats]      = useState<Stats>({ total:0, approved:0, denied:0, pending:0, appealed:0, approval_rate:0 })
  const [selected,   setSelected]   = useState<RequestDetail | null>(null)
  const [wsStatus,   setWsStatus]   = useState<'connecting'|'connected'|'disconnected'>('connecting')
  const [search,     setSearch]     = useState('')
  const [filterStatus, setFilterStatus] = useState('All')
  const [loading,    setLoading]    = useState(false)
  const [activeTab,  setActiveTab]  = useState<'queue'|'appeals'|'stats'>('queue')
  const [notifications, setNotifications] = useState<{id:string;msg:string;type:string}[]>([])
  const [fileViewing, setFileViewing] = useState<UploadedFile|null>(null)
  const [appealViewing, setAppealViewing] = useState<{appeal:AppealData;requestId:string}|null>(null)
  const [appealsList, setAppealsList] = useState<AppealData[]>([])

  const wsRef = useRef<WebSocket|null>(null)

  const addNotif = useCallback((msg: string, type = 'info') => {
    const id = Math.random().toString(36).slice(2)
    setNotifications(prev => [...prev.slice(-4), { id, msg, type }])
    setTimeout(() => setNotifications(prev => prev.filter(n => n.id !== id)), 5000)
  }, [])

  const fetchQueue = useCallback(async () => {
    try {
      const { data } = await axios.get(`${PAYER_API}/payer/queue`)
      setQueue(data.requests || [])
    } catch {}
  }, [])

  const fetchStats = useCallback(async () => {
    try {
      const { data } = await axios.get(`${PAYER_API}/payer/stats`)
      setStats(data)
    } catch {}
  }, [])

  const fetchAppeals = useCallback(async () => {
    try {
      const { data } = await axios.get(`${PAYER_API}/payer/appeals`)
      setAppealsList(data.appeals || [])
    } catch {}
  }, [])

  const fetchDetail = useCallback(async (reqId: string) => {
    setLoading(true)
    try {
      const { data } = await axios.get(`${PAYER_API}/payer/request/${reqId}`)
      setSelected(data)
    } catch (e) {
      addNotif('Failed to fetch request details', 'error')
    } finally {
      setLoading(false)
    }
  }, [addNotif])

  // WebSocket
  useEffect(() => {
    const ws = new WebSocket(`ws://localhost:8020/payer/ws`)
    wsRef.current = ws
    ws.onopen  = () => { setWsStatus('connected'); addNotif('Payer Gateway connected', 'success') }
    ws.onclose = () => setWsStatus('disconnected')
    ws.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data)
        if (msg.type === 'NEW_REQUEST') {
          addNotif(`📥 New request: ${msg.data.patient_name}`, 'info')
          fetchQueue(); fetchStats()
        } else if (msg.type === 'DECISION_MADE') {
          addNotif(`✅ Decision: ${msg.data.decision} — ${msg.data.patient_name}`, msg.data.decision === 'Approved' ? 'success' : 'warning')
          fetchQueue(); fetchStats()
          if (selected?.request_id === msg.data.request_id) fetchDetail(msg.data.request_id)
        } else if (msg.type === 'APPEAL_GENERATED') {
          addNotif(`📩 Appeal ready: ${msg.data.patient_name}`, 'warning')
          fetchAppeals()
          if (selected?.request_id === msg.data.request_id) fetchDetail(msg.data.request_id)
        } else if (msg.type === 'QUEUE_INIT') {
          setQueue(msg.data || [])
        }
      } catch {}
    }
    fetchQueue(); fetchStats(); fetchAppeals()
    const timer = setInterval(() => { fetchQueue(); fetchStats(); fetchAppeals() }, 8000)
    return () => { ws.close(); clearInterval(timer) }
  }, [])

  const handleDecide = async (reqId: string, decision: 'approve'|'deny') => {
    try {
      await axios.post(`${PAYER_API}/payer/${decision}/${reqId}`)
      addNotif(`${decision === 'approve' ? '✅ Approved' : '❌ Denied'}: ${reqId}`, decision === 'approve' ? 'success' : 'error')
      fetchQueue(); fetchStats()
      if (selected?.request_id === reqId) {
        // Wait briefly for appeal to generate
        setTimeout(() => fetchDetail(reqId), 2500)
      }
    } catch (e: any) {
      addNotif(`Decision failed: ${e?.message}`, 'error')
    }
  }

  const filteredQueue = queue.filter(q => {
    const pName = q.patient_name || ''
    const rId = q.request_id || ''
    const matchSearch = !search || pName.toLowerCase().includes(search.toLowerCase()) || rId.toLowerCase().includes(search.toLowerCase())
    const matchFilter = filterStatus === 'All' || q.status === filterStatus
    return matchSearch && matchFilter
  })

  const decisionColor = (d: string|null) => {
    if (d === 'Approved') return 'bg-emerald-50 text-emerald-700 border-emerald-100'
    if (d === 'Denied')   return 'bg-red-50 text-red-700 border-red-100'
    return 'bg-amber-50 text-amber-700 border-amber-100'
  }

  return (
    <div className="flex min-h-screen bg-slate-50 font-sans text-slate-900">

      {/* Overlays */}
      {fileViewing   && <FileViewer   file={fileViewing}                        onClose={() => setFileViewing(null)} />}
      {appealViewing && (
        <AppealViewer
          appeal={appealViewing.appeal}
          requestId={appealViewing.requestId}
          onClose={() => setAppealViewing(null)}
          onDecide={(d) => {
            fetchAppeals()
            fetchQueue()
            fetchStats()
            setAppealViewing(null)
            addNotif(`Appeal ${d} successfully!`, 'success')
          }}
        />
      )}

      {/* Notifications */}
      <div className="fixed top-5 right-5 z-50 space-y-2">
        {notifications.map(n => (
          <div key={n.id} className={`px-4 py-3 rounded-2xl shadow-xl text-sm font-semibold max-w-xs border
            ${n.type==='success'?'bg-emerald-50 text-emerald-800 border-emerald-100':
              n.type==='error'  ?'bg-red-50 text-red-800 border-red-100':
              n.type==='warning'?'bg-amber-50 text-amber-800 border-amber-100':
              'bg-blue-50 text-blue-800 border-blue-100'}`}>
            {n.msg}
          </div>
        ))}
      </div>

      {/* Sidebar */}
      <aside className="w-64 bg-white border-r border-slate-200 flex flex-col p-6 gap-6 shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 bg-indigo-600 rounded-xl flex items-center justify-center text-white shadow-lg shadow-indigo-200">
            <Shield size={22} />
          </div>
          <span className="text-lg font-extrabold">AutoAuth <span className="text-indigo-600">Payer</span></span>
        </div>

        <nav className="flex flex-col gap-2">
          {[
            { id:'queue',   label:'Authorization Queue', icon: Layers },
            { id:'appeals', label:`Appeals (${appealsList.length})`,   icon: Mail },
            { id:'stats',   label:'Analytics Dashboard', icon: BarChart2 },
          ].map(({ id, label, icon: Icon }) => (
            <button key={id} onClick={() => setActiveTab(id as any)}
              className={`flex items-center gap-3 px-4 py-3 rounded-xl transition-all text-sm font-semibold
                ${activeTab === id ? 'bg-indigo-50 text-indigo-700 border-l-4 border-indigo-600' : 'text-slate-500 hover:bg-slate-50'}`}>
              <Icon size={18} /> {label}
            </button>
          ))}
        </nav>

        {/* Stats summary */}
        <div className="mt-auto space-y-2">
          <div className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-2">Live Metrics</div>
          {[
            { label:'Pending',  value: stats.pending,  color:'amber' },
            { label:'Approved', value: stats.approved, color:'emerald' },
            { label:'Denied',   value: stats.denied,   color:'red' },
            { label:'Appeals',  value: stats.appealed, color:'purple' },
          ].map(({ label, value, color }) => (
            <div key={label} className={`flex justify-between items-center px-3 py-2 bg-${color}-50 rounded-xl`}>
              <span className={`text-xs font-bold text-${color}-700`}>{label}</span>
              <span className={`text-sm font-extrabold text-${color}-700`}>{value}</span>
            </div>
          ))}
        </div>

        <div className="flex items-center gap-2 text-xs">
          {wsStatus === 'connected' ? <Wifi size={14} className="text-emerald-500" /> : <WifiOff size={14} className="text-red-400" />}
          <span className={wsStatus === 'connected' ? 'text-emerald-600 font-semibold' : 'text-red-400'}>
            {wsStatus === 'connected' ? 'Live Connected' : 'Disconnected'}
          </span>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 overflow-y-auto">

        {/* Header */}
        <header className="sticky top-0 z-10 bg-white/90 backdrop-blur border-b border-slate-100 px-10 py-5 flex justify-between items-center">
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight">
              {activeTab==='queue'?'Authorization Review Queue':activeTab==='appeals'?'Automated Appeal Intelligence':'Analytics & Reporting'}
            </h1>
            <p className="text-slate-400 text-sm mt-0.5">
              {activeTab==='queue'?'Real-time payer decision engine with AI policy evaluation, document viewer & appeal management':
               activeTab==='appeals'?'Auto-generated denial appeals with evidence gap analysis and one-click payer submission':
               'Authorization performance metrics and payer intelligence dashboard'}
            </p>
          </div>
          <div className="flex items-center gap-3">
            <button onClick={() => { fetchQueue(); fetchStats(); fetchAppeals() }}
              className="p-2.5 bg-slate-100 rounded-xl hover:bg-slate-200 transition"><RefreshCw size={16} /></button>
            <div className="flex items-center gap-2 px-4 py-2 bg-emerald-50 text-emerald-700 rounded-full text-sm font-bold border border-emerald-100">
              <CheckCircle size={15} /> System Online
            </div>
          </div>
        </header>

        <div className="p-8">

          {/* ══ QUEUE TAB ══ */}
          {activeTab === 'queue' && (
            <div className="grid grid-cols-1 xl:grid-cols-5 gap-8">
              {/* Queue list */}
              <div className="xl:col-span-2 space-y-4">
                {/* Search + filter */}
                <div className="flex gap-3">
                  <div className="flex-1 flex items-center gap-2 bg-white border border-slate-200 rounded-2xl px-4 py-2.5">
                    <Search size={14} className="text-slate-400" />
                    <input value={search} onChange={e => setSearch(e.target.value)}
                      placeholder="Search patients…" className="flex-1 text-sm bg-transparent outline-none" />
                  </div>
                  <select value={filterStatus} onChange={e => setFilterStatus(e.target.value)}
                    className="px-3 py-2 bg-white border border-slate-200 rounded-2xl text-xs font-semibold outline-none">
                    {['All','Pending','Approved','Denied'].map(s => <option key={s}>{s}</option>)}
                  </select>
                </div>

                {filteredQueue.length === 0 ? (
                  <div className="bg-white rounded-3xl border border-slate-100 p-16 text-center">
                    <Clock size={40} className="mx-auto mb-3 text-slate-200" />
                    <p className="font-bold text-slate-500">No requests in queue</p>
                  </div>
                ) : (
                  filteredQueue.map(item => {
                    const reqId = item.request_id || `ID-MISSING-${Math.random().toString(36).slice(2, 6)}`
                    const pName = item.patient_name || 'Anonymous'
                    return (
                      <button key={reqId} onClick={() => fetchDetail(reqId)}
                        className={`w-full text-left bg-white rounded-2xl border p-5 hover:border-indigo-200 hover:shadow-md transition-all
                          ${selected?.request_id === reqId ? 'border-indigo-400 ring-2 ring-indigo-100' : 'border-slate-100'}`}>
                        <div className="flex items-start justify-between mb-3">
                          <div>
                            <div className="font-extrabold text-slate-900">{pName}</div>
                            <div className="text-xs text-slate-400 mt-0.5">{reqId}</div>
                          </div>
                          <span className={`px-2.5 py-1 rounded-full text-[10px] font-extrabold border uppercase ${decisionColor(item.status || 'Pending')}`}>
                            {item.status || 'Pending'}
                          </span>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="text-xs text-slate-500">AI:</span>
                          <span className={`text-xs font-bold ${item.ai_recommendation==='Approved'?'text-emerald-600':item.ai_recommendation==='Denied'?'text-red-600':'text-amber-600'}`}>
                            {item.ai_recommendation || 'Evaluating'}
                          </span>
                          <span className="ml-auto text-xs text-slate-400">
                            {item.submitted_at ? new Date(item.submitted_at).toLocaleTimeString() : 'Recently'}
                          </span>
                        </div>
                      </button>
                    )
                  })
                )}
              </div>

              {/* Detail panel */}
              <div className="xl:col-span-3">
                {!selected ? (
                  <div className="bg-white rounded-3xl border border-slate-100 p-20 text-center h-full flex flex-col items-center justify-center">
                    <ChevronRight size={48} className="text-slate-200 mb-4" />
                    <p className="font-bold text-slate-500 text-lg">Select a request to review</p>
                    <p className="text-slate-400 text-sm mt-1">Click any item in the queue to view the full authorization detail</p>
                  </div>
                ) : loading ? (
                  <div className="bg-white rounded-3xl border border-slate-100 p-20 text-center">
                    <RefreshCw size={32} className="animate-spin text-indigo-400 mx-auto" />
                  </div>
                ) : (
                  <div className="bg-white rounded-3xl border border-slate-100 shadow-xl overflow-hidden">
                    {/* Detail header */}
                    <div className="px-8 py-6 border-b border-slate-100 flex items-start justify-between">
                      <div>
                        <h2 className="font-extrabold text-xl text-slate-900">{selected?.patient_name || 'Anonymous Patient'}</h2>
                        <div className="text-sm text-slate-500 mt-1 flex items-center gap-3">
                          <span>ID: {selected?.patient_id || 'UNKNOWN'}</span>
                          <span>·</span>
                          <span>Age: {selected?.clinical_data?.age ?? selected?.fhir_payload?.age ?? '—'}</span>
                          <span>·</span>
                          <span>Gender: {selected?.clinical_data?.gender ?? selected?.fhir_payload?.gender ?? '—'}</span>
                        </div>
                        <div className="text-xs text-slate-400 mt-1">{selected?.request_id} · {selected?.payer_id || 'Payer'}</div>
                      </div>
                      <button onClick={() => setSelected(null)} className="p-2 hover:bg-slate-100 rounded-xl transition"><X size={18} /></button>
                    </div>

                    <div className="p-8 space-y-7 max-h-[75vh] overflow-y-auto">

                      {/* Final Decision Banner */}
                      {selected.final_decision && (
                        <section>
                          <div className={`rounded-2xl p-5 border ${selected.final_decision==='Approved'?'bg-emerald-50 border-emerald-100':'bg-red-50 border-red-100'}`}>
                            <div className={`text-2xl font-black ${selected.final_decision==='Approved'?'text-emerald-700':'text-red-700'}`}>
                              {selected.final_decision==='Approved'?'✅ APPROVED':'❌ DENIED'}
                            </div>
                            <div className="text-xs text-slate-500 mt-1">
                              By: {selected.reviewer} · {selected.decided_at ? new Date(selected.decided_at).toLocaleString() : ''}
                            </div>
                            {selected.denial_code && <div className="text-xs text-red-500 mt-1">Denial Code: <strong>{selected.denial_code}</strong></div>}
                            {selected.appeal_triggered && (
                              <div className="mt-3 pt-3 border-t border-red-100 flex items-center gap-2">
                                <Mail size={14} className="text-amber-600" />
                                <span className="text-xs text-amber-700 font-semibold">Appeal letter auto-generated</span>
                                <button onClick={() => {
                                  const appeal = selected.appeal || (appealsList.find(a => a.request_id === selected.request_id) as AppealData | undefined)
                                  if (appeal) setAppealViewing({ appeal, requestId: selected.request_id })
                                  else addNotif('Appeal still generating, please wait…', 'info')
                                }} className="ml-auto px-3 py-1.5 bg-amber-500 text-white rounded-xl text-xs font-bold hover:bg-amber-600 transition flex items-center gap-1.5">
                                  <Eye size={12} /> View Appeal Letter
                                </button>
                              </div>
                            )}
                          </div>
                        </section>
                      )}

                      {/* AI Recommendation */}
                      <section>
                        <h3 className="font-bold text-sm text-slate-500 uppercase tracking-widest mb-3">AI Policy Recommendation</h3>
                        <div className="grid grid-cols-3 gap-4">
                          <div className="bg-slate-50 rounded-2xl p-4 text-center">
                            <div className="text-xs font-bold text-slate-400 uppercase mb-1">AI Verdict</div>
                            <div className={`text-lg font-black ${selected.ai_recommendation==='Approved'?'text-emerald-600':selected.ai_recommendation==='Denied'?'text-red-600':'text-amber-600'}`}>
                              {selected.ai_recommendation}
                            </div>
                          </div>
                          <div className="bg-slate-50 rounded-2xl p-4 text-center">
                            <div className="text-xs font-bold text-slate-400 uppercase mb-1">Confidence</div>
                            <div className="text-lg font-black text-indigo-600">
                              {Math.round((selected.policy_evaluation?.confidence_score || 0) * 100)}%
                            </div>
                          </div>
                          <div className="bg-slate-50 rounded-2xl p-4 text-center">
                            <div className="text-xs font-bold text-slate-400 uppercase mb-1">Rules Passed</div>
                            <div className="text-lg font-black text-slate-800">
                              {selected.policy_evaluation?.passed_count ?? 0}/{(selected.policy_evaluation?.rules || []).length}
                            </div>
                          </div>
                        </div>
                      </section>

                      {/* Clinical Data */}
                      <section>
                        <h3 className="font-bold text-sm text-slate-500 uppercase tracking-widest mb-3">Clinical Information</h3>
                        <div className="grid grid-cols-2 gap-3">
                          {[
                            {label:'ICD-10 Codes', value:(selected.clinical_data?.icd_codes || selected.fhir_payload?.icd_codes || []).join(', ') || '—'},
                            {label:'CPT Procedure', value:(selected.clinical_data?.cpt_codes || selected.fhir_payload?.cpt_codes || []).join(', ') || '—'},
                            {label:'Care Priority', value:selected.clinical_data?.care_priority || '—'},
                            {label:'Necessity Score', value:`${Math.round((selected.clinical_data?.medical_necessity_score || 0)*100)}%`},
                          ].map(({ label, value }) => (
                            <div key={label} className="bg-slate-50 rounded-2xl p-4">
                              <div className="text-xs font-bold text-slate-400 uppercase mb-1">{label}</div>
                              <div className="text-sm font-bold text-slate-800">{value}</div>
                            </div>
                          ))}
                        </div>
                        {selected.clinical_data?.clinical_reasoning && (
                          <div className="mt-3 bg-blue-50 border border-blue-100 rounded-2xl p-4 text-xs text-blue-800 leading-relaxed">
                            <div className="font-bold text-blue-600 mb-1 text-[10px] uppercase tracking-wider">Clinical Reasoning</div>
                            {String(selected.clinical_data.clinical_reasoning).substring(0, 300)}
                            {String(selected.clinical_data.clinical_reasoning).length > 300 ? '…' : ''}
                          </div>
                        )}
                      </section>

                      {/* ── UPLOADED DOCUMENTS ── */}
                      {(selected?.uploaded_files && (selected?.uploaded_files as any[]).length > 0) ? (
                        <section>
                          <h3 className="font-bold text-sm text-slate-500 uppercase tracking-widest mb-3">
                            Clinical Documents ({(selected?.uploaded_files as any[]).length})
                          </h3>
                          <div className="space-y-2">
                            {(selected?.uploaded_files as any[]).map((f: any, i: number) => (
                              <div key={i} className="flex items-center gap-3 px-4 py-3 bg-slate-50 border border-slate-200 rounded-2xl hover:border-indigo-200 hover:bg-indigo-50/30 transition-all">
                                <FileIcon name={f?.name} size={18} />
                                <div className="flex-1 min-w-0">
                                  <div className="text-sm font-semibold text-slate-800 truncate">{f?.name || 'Unnamed File'}</div>
                                  <div className="text-xs text-slate-400">{( (f?.size || 0) / 1024).toFixed(1)} KB</div>
                                </div>
                                <div className="flex items-center gap-2">
                                  <button onClick={() => setFileViewing(f)}
                                    className="px-3 py-1.5 bg-white border border-slate-200 rounded-xl text-xs font-bold text-slate-600 hover:bg-indigo-600 hover:text-white hover:border-indigo-600 transition-all flex items-center gap-1.5">
                                    <Eye size={12} /> View
                                  </button>
                                  <a href={f?.url} download={f?.name || 'download'}
                                    className="px-3 py-1.5 bg-white border border-slate-200 rounded-xl text-xs font-bold text-slate-600 hover:bg-blue-600 hover:text-white hover:border-blue-600 transition-all flex items-center gap-1.5">
                                    <Download size={12} /> Download
                                  </a>
                                </div>
                              </div>
                            ))}
                          </div>
                        </section>
                      ) : (
                        <div className="bg-slate-50 border border-slate-200 rounded-2xl p-4 text-sm text-slate-400 text-center">
                          No clinical documents were uploaded with this request.
                        </div>
                      )}

                      {/* Policy Rules */}
                      <section>
                        <h3 className="font-bold text-sm text-slate-500 uppercase tracking-widest mb-3">Policy Rule Evaluation</h3>
                        <div className="space-y-2">
                          {(selected.policy_evaluation?.rules || []).map(rule => (
                            <div key={rule.rule_id} className={`flex items-start gap-3 px-4 py-3 rounded-2xl border
                              ${rule.status==='passed'?'bg-emerald-50 border-emerald-100':rule.status==='failed'?'bg-red-50 border-red-100':'bg-amber-50 border-amber-100'}`}>
                              {rule.status==='passed'?<CheckCircle size={15} className="text-emerald-600 mt-0.5 shrink-0"/>:
                               rule.status==='failed'?<XCircle size={15} className="text-red-600 mt-0.5 shrink-0"/>:
                               <AlertTriangle size={15} className="text-amber-500 mt-0.5 shrink-0"/>}
                              <div>
                                <div className="text-xs font-bold text-slate-800">{rule.rule_id}: {rule.description}</div>
                                <div className="text-xs text-slate-500 mt-0.5">{rule.detail}</div>
                              </div>
                            </div>
                          ))}
                        </div>
                      </section>

                      {/* Decision Buttons */}
                      {!selected.final_decision && (
                        <section>
                          <h3 className="font-bold text-sm text-slate-500 uppercase tracking-widest mb-3">Reviewer Action</h3>
                          <div className="flex gap-3">
                            <button onClick={() => handleDecide(selected.request_id, 'approve')}
                              className="flex-1 flex items-center justify-center gap-2 py-4 bg-emerald-500 hover:bg-emerald-600 text-white rounded-2xl font-extrabold text-sm transition-all shadow-lg shadow-emerald-200">
                              <ThumbsUp size={18} /> Approve Authorization
                            </button>
                            <button onClick={() => handleDecide(selected.request_id, 'deny')}
                              className="flex-1 flex items-center justify-center gap-2 py-4 bg-red-500 hover:bg-red-600 text-white rounded-2xl font-extrabold text-sm transition-all shadow-lg shadow-red-200">
                              <ThumbsDown size={18} /> Deny — Trigger Appeal
                            </button>
                          </div>
                          <p className="text-xs text-center text-slate-400 mt-2">Denial will auto-trigger the 5-stage AI Appeal pipeline</p>
                        </section>
                      )}

                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* ══ APPEALS TAB ══ */}
          {activeTab === 'appeals' && (
            <div className="space-y-6">
              {appealsList.length === 0 ? (
                <div className="bg-white rounded-3xl border border-slate-100 p-20 text-center shadow-xl">
                  <Mail size={48} className="mx-auto mb-4 text-slate-200" />
                  <p className="font-bold text-slate-700">No appeals generated yet</p>
                  <p className="text-sm text-slate-400">Deny a request from the queue to auto-trigger the appeal pipeline.</p>
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
                  {appealsList.map(ap => {
                    const isDecided = !!ap.appeal_decision
                    return (
                      <div key={ap.request_id} className={`bg-white rounded-3xl border p-6 shadow-xl shadow-amber-50 transition-all
                        ${isDecided ? (ap.appeal_decision === 'Approved' ? 'border-emerald-200' : 'border-red-200') : 'border-amber-100 hover:border-amber-300'}`}>
                        <div className="flex justify-between items-start mb-4">
                          <div className={`w-10 h-10 rounded-xl flex items-center justify-center
                            ${isDecided ? (ap.appeal_decision === 'Approved' ? 'bg-emerald-100 text-emerald-600' : 'bg-red-100 text-red-600') : 'bg-amber-100 text-amber-600'}`}>
                            <Mail size={20} />
                          </div>
                          <div className="text-right">
                            <span className={`text-[10px] font-black px-2 py-1 rounded-full uppercase
                              ${isDecided ? (ap.appeal_decision === 'Approved' ? 'bg-emerald-500 text-white' : 'bg-red-500 text-white') : (ap.submitted ? 'bg-blue-500 text-white' : 'bg-amber-600 text-white')}`}>
                              {isDecided ? `Appeal ${ap.appeal_decision}` : (ap.submitted ? 'Awaiting Review' : 'Pending Physician')}
                            </span>
                            {ap.estimated_reversal_probability && (
                              <div className="text-xs text-emerald-600 font-bold mt-1">
                                {(ap.estimated_reversal_probability * 100).toFixed(0)}% reversal odds
                              </div>
                            )}
                          </div>
                        </div>
                        <h3 className="font-bold text-slate-800 text-lg">{ap.patient_name || 'Unknown Patient'}</h3>
                        <p className="text-xs text-slate-400 mb-3">Req: {ap.request_id} · Denial: {ap.denial_code || 'N/A'}</p>

                        <div className="bg-slate-50 rounded-2xl p-3 text-xs text-slate-600 italic mb-4 line-clamp-3 font-mono">
                          {ap.appeal_letter.substring(0, 150)}…
                        </div>

                        <button onClick={() => setAppealViewing({ appeal: ap, requestId: ap.request_id })}
                          className={`w-full py-3 text-white rounded-2xl text-xs font-extrabold transition-all shadow-lg flex items-center justify-center gap-2
                            ${isDecided ? 'bg-slate-700 hover:bg-slate-800 shadow-slate-200' : (ap.submitted ? 'bg-indigo-600 hover:bg-indigo-700 shadow-indigo-200' : 'bg-amber-500 hover:bg-amber-600 shadow-amber-200')}`}>
                          <Eye size={14} /> {isDecided ? 'View Decision Details' : (ap.submitted ? 'Review & Decide Appeal' : 'View Generated Content')}
                        </button>
                      </div>
                    )
                  })}
                </div>
              )}
            </div>
          )}

          {/* ══ STATS TAB ══ */}
          {activeTab === 'stats' && (
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-6">
              {[
                { label:'Total Requests', value: stats.total,         icon: Layers,    color:'blue' },
                { label:'Approved',       value: stats.approved,      icon: CheckCircle, color:'emerald' },
                { label:'Denied',         value: stats.denied,        icon: XCircle,   color:'red' },
                { label:'Appeals Active', value: stats.appealed,      icon: Mail,      color:'amber' },
                { label:'Pending Review', value: stats.pending,       icon: Clock,     color:'indigo' },
                { label:'Approval Rate',  value:`${Math.round(stats.approval_rate*100)}%`, icon:TrendingUp, color:'purple' },
              ].map(({ label, value, icon: Icon, color }) => (
                <div key={label} className={`bg-white rounded-3xl border border-${color}-100 p-7 shadow-xl`}>
                  <div className={`w-12 h-12 bg-${color}-100 rounded-2xl flex items-center justify-center text-${color}-600 mb-4`}>
                    <Icon size={24} />
                  </div>
                  <div className={`text-3xl font-black text-${color}-700`}>{value}</div>
                  <div className="text-sm font-semibold text-slate-500 mt-1">{label}</div>
                </div>
              ))}
            </div>
          )}

        </div>
      </main>
    </div>
  )
}
