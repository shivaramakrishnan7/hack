import React, { useState, useRef, useEffect, useCallback } from 'react';
// @ts-ignore
import axios from 'axios';
// @ts-ignore
import {
  Activity, FileText, UploadCloud, History, CheckCircle,
  ChevronRight, User, PlusCircle, Clock, X, AlertTriangle,
  Shield, TrendingUp, Send, FileSearch, Cpu, ChevronDown,
  ChevronUp, Eye, Download, AlertCircle, FileImage, Mail,
  RefreshCw, ThumbsUp, ThumbsDown, Info, ExternalLink,
  Printer, Loader2
} from 'lucide-react';

const PAYER_API  = 'http://localhost:8020';
const ORCH_URL   = 'http://localhost:8011/orchestrator/run';

// ── Types ─────────────────────────────────────────────────────────────────────
interface AgentStep {
  agent:       string;
  status:      string;
  output:      Record<string, any>;
  duration_ms: number;
}

interface AppealStatus {
  appeal_exists:    boolean;
  appeal_letter:    string;
  submitted:        boolean;
  submitted_at:     string | null;
  appeal_decision:  string | null;   // "Approved" | "Denied" | null
  appeal_decided_at:string | null;
  denial_code:      string | null;
  evidence_gaps:    string[];
  reversal_probability: number | null;
  final_decision:   string | null;
}

interface PatientRecord {
  id:              string;
  name:            string;
  age:             number;
  dob:             string;
  gender:          string;
  requestId:       string;
  finalDecision:   string;
  payerDecision:   string;
  payerTrackingId: string;
  riskLevel:       string;
  confidenceScore: number;
  denialCode:      string | null;
  appealTriggered: boolean;
  processingTime:  number;
  pipelineTrace:   AgentStep[];
  documents:       string[];
  fileObjects:     File[];
  missingDocuments:string[];
  submittedAt:     string;
  extractedSummary:string;
  clinicalReasoning:string;
  appealLetter:    string | null;
  uploadedFileUrls:{ name: string; url: string; size: number; type: string }[];
  appealStatus:    AppealStatus | null;
}

interface FormState {
  patientName: string; age: string; dob: string; gender: string;
  patientId:   string; diagnosis: string; symptoms: string; files: File[];
}

// ── Pipeline Stages ───────────────────────────────────────────────────────────
const PIPELINE_STAGES = [
  { key: 'clinical',   label: 'Clinical Justification', icon: FileSearch,   color: 'blue',    desc: 'Multimodal OCR + NLP — ICD-10, CPT, entities, care priority' },
  { key: 'compliance', label: 'Compliance Validation',  icon: CheckCircle,  color: 'violet',  desc: 'FHIR R4 schema, field completeness, code format checks' },
  { key: 'policy',     label: 'Policy Interpretation',  icon: Shield,       color: 'indigo',  desc: 'Payer rule engine, step-therapy, CPT–ICD mapping' },
  { key: 'risk',       label: 'Risk Intelligence',      icon: TrendingUp,   color: 'amber',   desc: 'ML approval probability, feature engineering, emergency flags' },
  { key: 'debate',     label: 'Multi-Agent Debate',     icon: Cpu,          color: 'purple',  desc: 'Conflict detection, iterative reasoning, consensus' },
  { key: 'submission', label: 'Submission Agent',       icon: Send,         color: 'emerald', desc: 'FHIR transmittal, payer adjudication, tracking ID' },
  { key: 'appeal',     label: 'Auto Appeal Engine',     icon: AlertTriangle,color: 'rose',    desc: 'Denial parsing, evidence gap, AI letter generation' },
];

const colorMap: Record<string,string> = {
  blue:'bg-blue-100 text-blue-700', indigo:'bg-indigo-100 text-indigo-700',
  violet:'bg-violet-100 text-violet-700', amber:'bg-amber-100 text-amber-700',
  purple:'bg-purple-100 text-purple-700', emerald:'bg-emerald-100 text-emerald-700',
  rose:'bg-rose-100 text-rose-700',
};
const dotMap: Record<string,string> = {
  blue:'bg-blue-500', indigo:'bg-indigo-500', violet:'bg-violet-500',
  amber:'bg-amber-500', purple:'bg-purple-500', emerald:'bg-emerald-500', rose:'bg-rose-500',
};

// ── File Icon ─────────────────────────────────────────────────────────────────
const FileIcon: React.FC<{name:string;size?:number}> = ({name,size=14}) => {
  const ext = name.split('.').pop()?.toLowerCase();
  if (['jpg','jpeg','png','bmp','tiff'].includes(ext||'')) return <FileImage size={size} className="text-purple-500"/>;
  if (ext==='pdf') return <FileText size={size} className="text-red-500"/>;
  return <FileText size={size} className="text-blue-500"/>;
};

// ── Document Viewer Modal ─────────────────────────────────────────────────────
const DocViewer: React.FC<{file:File;onClose:()=>void}> = ({file,onClose}) => {
  const url = URL.createObjectURL(file);
  const ext = file.name.split('.').pop()?.toLowerCase();
  const isImage = ['jpg','jpeg','png','bmp','tiff','gif'].includes(ext||'');
  const isPdf   = ext==='pdf';
  return (
    <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-[100] flex items-center justify-center p-6" onClick={onClose}>
      <div className="bg-white rounded-3xl shadow-2xl w-full max-w-4xl max-h-[90vh] flex flex-col overflow-hidden" onClick={e=>e.stopPropagation()}>
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100">
          <div className="flex items-center gap-3">
            <FileIcon name={file.name} size={18}/>
            <span className="font-bold text-slate-800">{file.name}</span>
            <span className="text-xs text-slate-400">{(file.size/1024).toFixed(1)} KB</span>
          </div>
          <div className="flex items-center gap-2">
            <a href={url} download={file.name} className="px-3 py-1.5 bg-blue-50 text-blue-600 rounded-xl text-xs font-bold flex items-center gap-1.5 hover:bg-blue-100 transition">
              <Download size={13}/> Download
            </a>
            <button onClick={onClose} className="p-2 hover:bg-slate-100 rounded-xl transition"><X size={18}/></button>
          </div>
        </div>
        <div className="flex-1 overflow-auto bg-slate-100 flex items-center justify-center p-4">
          {isImage && <img src={url} alt={file.name} className="max-w-full max-h-full rounded-2xl shadow-lg object-contain"/>}
          {isPdf   && <iframe src={url} className="w-full h-full min-h-[60vh] rounded-2xl" title={file.name}/>}
          {!isImage && !isPdf && (
            <div className="text-center text-slate-500">
              <FileText size={64} className="mx-auto mb-4 text-slate-300"/>
              <p className="font-bold">Preview not available</p>
              <a href={url} download={file.name} className="mt-4 inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-xl text-sm font-bold hover:bg-blue-700">
                <Download size={15}/> Download File
              </a>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

// ── Appeal Letter Modal ────────────────────────────────────────────────────────
const AppealModal: React.FC<{
  record: PatientRecord;
  appealStatus: AppealStatus | null;
  onClose: ()=>void;
  onSubmit: ()=>Promise<void>;
  onRefresh: ()=>void;
  generatingPdf: string | null;
  setGeneratingPdf: (v: string | null) => void;
}> = ({record, appealStatus, onClose, onSubmit, onRefresh, generatingPdf, setGeneratingPdf}) => {
  const [submitting, setSubmitting] = useState(false);
  const [submitted,  setSubmitted]  = useState(appealStatus?.submitted || false);
  const letter = appealStatus?.appeal_letter || record.appealLetter || '';

  const decision    = appealStatus?.appeal_decision;
  const isDecided   = !!decision;
  const isApproved  = decision === 'Approved';

  const doSubmit = async () => {
    setSubmitting(true);
    try { await onSubmit(); setSubmitted(true); }
    catch { alert('Submission failed. Ensure backend is running.'); }
    finally { setSubmitting(false); }
  };

  const downloadLetter = () => {
    const blob = new Blob([letter], {type:'text/plain'});
    const a    = document.createElement('a');
    a.href     = URL.createObjectURL(blob);
    a.download = `Appeal_${record.requestId}.txt`;
    a.click();
  };

  return (
    <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-[200] flex items-center justify-center p-6" onClick={onClose}>
      <div className="bg-white rounded-3xl shadow-2xl w-full max-w-4xl max-h-[92vh] flex flex-col" onClick={e=>e.stopPropagation()}>

        {/* Header */}
        <div className={`px-8 py-5 rounded-t-3xl border-b flex items-center justify-between
          ${isDecided ? (isApproved?'bg-emerald-50 border-emerald-100':'bg-red-50 border-red-100') : 'bg-amber-50 border-amber-100'}`}>
          <div className="flex items-center gap-3">
            <div className={`w-10 h-10 rounded-xl flex items-center justify-center
              ${isDecided?(isApproved?'bg-emerald-100 text-emerald-600':'bg-red-100 text-red-600'):'bg-amber-100 text-amber-600'}`}>
              <Mail size={20}/>
            </div>
            <div>
              <p className="font-extrabold text-slate-800">Appeal Letter — {record.name}</p>
              <p className="text-xs text-slate-500">
                Denial: {record.denialCode || 'N/A'} ·
                {submitted ? (isDecided ? ` Payer Decision: ${decision}` : ' Awaiting payer decision…') : ' Pending physician review'}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {appealStatus?.reversal_probability && (
              <div className="px-3 py-1.5 bg-white border border-slate-200 rounded-xl text-xs font-bold text-emerald-700">
                {Math.round(appealStatus.reversal_probability*100)}% reversal odds
              </div>
            )}
            <button onClick={downloadLetter} className="px-3 py-1.5 bg-blue-50 text-blue-600 rounded-xl text-xs font-bold flex items-center gap-1.5 hover:bg-blue-100">
              <Download size={13}/> Download
            </button>
            <button 
              disabled={!!generatingPdf}
              onClick={async (e) => {
                e.stopPropagation();
                setGeneratingPdf(record.requestId);
                try {
                  const res = await fetch(`http://localhost:8020/payer/generate-prescription-pdf/${record.requestId}`, { method: 'POST' });
                  if (res.ok) {
                    const data = await res.json();
                    window.open(data.file_url, '_blank');
                  }
                } catch (e) {
                  console.error("PDF Gen failed", e);
                } finally {
                  setGeneratingPdf(null);
                }
              }}
              className="px-3 py-1.5 bg-emerald-50 text-emerald-600 rounded-xl text-[10px] font-black hover:bg-emerald-600 hover:text-white transition flex items-center gap-2"
            >
              {generatingPdf === record.requestId ? <Loader2 size={12} className="animate-spin" /> : <Printer size={12}/>}
              {generatingPdf === record.requestId ? 'GENERATING...' : 'PRESCRIPTION PDF'}
            </button>
            <button onClick={onRefresh} className="p-2 hover:bg-slate-100 rounded-xl transition" title="Refresh decision status">
              <RefreshCw size={15}/>
            </button>
            <button onClick={onClose} className="p-2 hover:bg-slate-100 rounded-xl transition"><X size={18}/></button>
          </div>
        </div>

        {/* Appeal Decision Banner */}
        {isDecided && (
          <div className={`px-8 py-4 border-b text-sm font-bold flex items-center gap-3
            ${isApproved?'bg-emerald-50 border-emerald-100 text-emerald-800':'bg-red-50 border-red-100 text-red-800'}`}>
            {isApproved ? <CheckCircle size={18}/> : <X size={18}/>}
            {isApproved
              ? '✅ APPEAL APPROVED — Payer has reversed the denial. Authorization is now active.'
              : '❌ APPEAL DENIED — Payer upheld the denial. Contact specialist for next steps.'}
          </div>
        )}

        {/* Evidence Gaps */}
        {(appealStatus?.evidence_gaps||[]).length>0 && (
          <div className="px-8 py-3 bg-amber-50 border-b border-amber-100">
            <p className="text-xs font-bold text-amber-700 mb-2 flex items-center gap-1.5">
              <AlertCircle size={12}/> Evidence gaps addressed in this letter:
            </p>
            <div className="flex flex-wrap gap-2">
              {(appealStatus?.evidence_gaps||[]).map((g,i)=>(
                <span key={i} className="text-[10px] bg-amber-100 text-amber-800 border border-amber-200 rounded-lg px-2 py-1 font-medium max-w-xs truncate">{g}</span>
              ))}
            </div>
          </div>
        )}

        {/* Letter Body */}
        <div className="flex-1 overflow-auto p-6">
          {letter ? (
            <div className="bg-slate-50 border border-slate-200 rounded-2xl p-6">
              <pre className="text-xs text-slate-700 whitespace-pre-wrap font-mono leading-relaxed">{letter}</pre>
            </div>
          ) : (
            <div className="flex items-center justify-center h-40">
              <RefreshCw size={24} className="animate-spin text-indigo-400 mr-3"/>
              <span className="text-slate-500">Generating appeal letter…</span>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-8 py-5 border-t border-slate-100 flex items-center justify-between bg-white rounded-b-3xl">
          <div className="text-xs text-slate-400">
            {submitted && appealStatus?.submitted_at && (
              <span>Submitted: {new Date(appealStatus.submitted_at).toLocaleString()}</span>
            )}
          </div>
          <div className="flex items-center gap-3">
            {!submitted && !isDecided && (
              <button onClick={doSubmit} disabled={submitting || !letter}
                className="flex items-center gap-2 px-6 py-3 bg-amber-500 hover:bg-amber-600 text-white rounded-2xl text-sm font-extrabold transition-all shadow-lg shadow-amber-200 disabled:opacity-50">
                <Send size={15}/> {submitting ? 'Submitting…' : 'Submit Appeal to Payer'}
              </button>
            )}
            {submitted && !isDecided && (
              <div className="flex items-center gap-2 px-5 py-3 bg-blue-50 border border-blue-100 rounded-2xl text-blue-700 text-sm font-bold">
                <Clock size={15}/> Submitted — Awaiting payer review
              </div>
            )}
            {isDecided && (
              <div className={`flex items-center gap-2 px-5 py-3 rounded-2xl text-sm font-bold
                ${isApproved?'bg-emerald-50 border border-emerald-100 text-emerald-700':'bg-red-50 border border-red-100 text-red-700'}`}>
                {isApproved ? <CheckCircle size={15}/> : <X size={15}/>}
                Payer Decision: {decision}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

// ── Main Dashboard ─────────────────────────────────────────────────────────────
const Dashboard: React.FC = () => {
  const [activeTab, setActiveTab]         = useState<'request'|'history'|'appeals'>('request');
  const [formData,  setFormData]          = useState<FormState>({patientName:'',age:'',dob:'',gender:'Male',patientId:'',diagnosis:'',symptoms:'',files:[]});
  const [isProcessing, setIsProcessing]   = useState(false);
  const [isPreGenerating, setIsPreGenerating] = useState(false);
  const [pipelineStage,setPipelineStage]  = useState(-1);
  const [missingWarnings,setMissingWarnings] = useState<string[]>([]);
  const [patients,  setPatients]          = useState<PatientRecord[]>([]);
  const [selected,  setSelected]          = useState<PatientRecord|null>(null);
  const [expandedAgent,setExpandedAgent]  = useState<number|null>(null);
  const [generatingPdf,setGeneratingPdf]  = useState<string|null>(null);
  const [viewingFile,  setViewingFile]    = useState<File|null>(null);
  const [appealModal,  setAppealModal]    = useState<PatientRecord|null>(null);
  const [appealStatusMap, setAppealStatusMap] = useState<Record<string, AppealStatus>>({});
  const [latestPipelineTrace, setLatestPipelineTrace] = useState<AgentStep[]>([]);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // ── Local Storage Persistence ──────────────────────────────────────────────
  // Load from localStorage on mount
  useEffect(() => {
    const savedPatients = localStorage.getItem('autoauth_patients');
    const savedAppeals  = localStorage.getItem('autoauth_appeals');
    if (savedPatients) {
      try { setPatients(JSON.parse(savedPatients)); } catch (e) { console.error(e); }
    }
    if (savedAppeals) {
      try { setAppealStatusMap(JSON.parse(savedAppeals)); } catch (e) { console.error(e); }
    }
  }, []);

  // Save to localStorage whenever state changes
  useEffect(() => {
    if (patients.length > 0) {
      localStorage.setItem('autoauth_patients', JSON.stringify(patients));
    }
  }, [patients]);

  useEffect(() => {
    if (Object.keys(appealStatusMap).length > 0) {
      localStorage.setItem('autoauth_appeals', JSON.stringify(appealStatusMap));
    }
  }, [appealStatusMap]);

  // ── Sync request data from Payer (includes main status + appeal) ───────────
  const syncPayerData = useCallback(async (requestId: string) => {
    try {
      // Get full request detail which includes appeal if it exists
      const { data } = await axios.get(`${PAYER_API}/payer/request/${requestId}`);
      
      const as: AppealStatus = data.appeal ? {
        appeal_exists:    true,
        appeal_letter:    data.appeal.appeal_letter,
        submitted:        data.appeal.submitted || false,
        submitted_at:     data.appeal.submitted_at || null,
        appeal_decision:  data.appeal.appeal_decision || null,
        appeal_decided_at:data.appeal.appeal_decided_at || null,
        denial_code:      data.appeal.denial_code,
        evidence_gaps:    data.appeal.evidence_gaps || [],
        reversal_probability: data.appeal.estimated_reversal_probability || null,
        final_decision:   data.final_decision,
      } : {
        appeal_exists:    false,
        appeal_letter:    '',
        submitted:        false,
        submitted_at:     null,
        appeal_decision:  null,
        appeal_decided_at:null,
        denial_code:      data.denial_code,
        evidence_gaps:    [],
        reversal_probability: null,
        final_decision:   data.final_decision,
      };

      setAppealStatusMap(prev => ({ ...prev, [requestId]: as }));
      setPatients(prev => prev.map(p =>
        p.requestId === requestId
          ? {
              ...p,
              payerDecision: data.final_decision || data.status || p.payerDecision,
              denialCode:    data.denial_code || p.denialCode,
              appealTriggered: !!data.appeal,
              appealStatus:  as,
              appealLetter:  as.appeal_letter || p.appealLetter,
              clinicalReasoning: data.clinical_data?.clinical_reasoning || p.clinicalReasoning
            }
          : p
      ));
      return { as, pData: data };
    } catch (err) {
      console.error("Sync error:", err);
      return null;
    }
  }, []);

  // ── Initial Hydration from Payer ──────────────────────────────────────────
  useEffect(() => {
    const fetchHistory = async () => {
      try {
        const { data } = await axios.get(`${PAYER_API}/payer/all-requests`);
        const pRecords: PatientRecord[] = data.map((d: any) => ({
          id:               d.patient_id,
          name:             d.clinical_data?.patientName || d.patient_name || 'Patient',
          age:              d.clinical_data?.age || 0,
          dob:              d.clinical_data?.dob || '',
          gender:           d.clinical_data?.gender || 'Unknown',
          requestId:        d.request_id,
          finalDecision:    d.final_decision,
          payerDecision:    d.final_decision || d.status || 'Pending',
          payerTrackingId:  d.payer_tracking_id || 'TBD',
          riskLevel:        d.risk_level || 'Medium',
          confidenceScore:  d.medical_necessity_score || 0.75,
          denialCode:       d.denial_code ?? null,
          appealTriggered:  !!d.appeal,
          processingTime:   2.5,
          pipelineTrace:    [], // History doesn't always have trace
          documents:        (d.uploaded_files || []).map((f: any) => f.name),
          fileObjects:      [],
          missingDocuments: [],
          submittedAt:      d.timestamp || new Date().toLocaleString(),
          extractedSummary: d.clinical_data?.clinical_reasoning || '',
          clinicalReasoning: d.clinical_data?.clinical_reasoning || '',
          appealLetter:     d.appeal?.appeal_letter || null,
          uploadedFileUrls: d.uploaded_files || [],
          appealStatus:     null, // Will be synced below
        }));
        setPatients(pRecords);
        // Refresh statuses for all loaded records
        pRecords.forEach(r => syncPayerData(r.requestId));
      } catch (err) {
        console.error("Failed to fetch initial history:", err);
      }
    };
    fetchHistory();
  }, []); // Run ONCE on mount

  // Auto-sync status every 7 seconds for current patients until final appeal decision
  useEffect(() => {
    const active = patients.filter(p => !appealStatusMap[p.requestId]?.appeal_decision);
    if (active.length === 0) return;
    const timer = setInterval(() => {
      active.forEach(p => syncPayerData(p.requestId));
    }, 7000);
    return () => clearInterval(timer);
  }, [patients, appealStatusMap, syncPayerData]);

  // ── Submit appeal from EHR ────────────────────────────────────────────────
  const submitAppeal = async (requestId: string) => {
    await axios.post(`${PAYER_API}/payer/submit-appeal/${requestId}`);
    await syncPayerData(requestId);
  };

  // ── Pipeline submit ───────────────────────────────────────────────────────
  const handleProceed = async () => {
    if (!formData.patientName.trim()) { alert('Please enter the patient name.'); return; }
    setIsProcessing(true); setPipelineStage(0); setMissingWarnings([]); setLatestPipelineTrace([]);

    const slowInterval = setInterval(() => {
      setPipelineStage(prev => {
        if (prev < PIPELINE_STAGES.length - 1) return prev + 1;
        return prev;
      });
    }, 1200);

    try {
      const fd = new FormData();
      const pid = formData.patientId || `P-${Math.floor(Math.random()*9000)+1000}`;
      fd.append('patient_id',   pid);
      fd.append('patient_name', formData.patientName);
      fd.append('age',          String(formData.age));
      fd.append('gender',       formData.gender);
      fd.append('payer_id',     'BLUE_CROSS');
      fd.append('notes',
        `Patient: ${formData.patientName}, Age: ${formData.age}, Gender: ${formData.gender}. `+
        (formData.diagnosis ? `Diagnosis: ${formData.diagnosis}. ` : '')+
        (formData.symptoms  ? `Symptoms: ${formData.symptoms}.`    : '')
      );
      formData.files.forEach(f => fd.append('files', f));

      const { data: result } = await axios.post(ORCH_URL, fd, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      clearInterval(slowInterval);
      setPipelineStage(PIPELINE_STAGES.length);
      setLatestPipelineTrace(result.pipeline_trace || []);

      const missing: string[] = result.missing_documents ?? [];
      setMissingWarnings(missing);

      // Fetch initial appeal status if denied
      let initialAppealStatus: AppealStatus | null = null;
      if (result.appeal_triggered && result.request_id) {
        try {
          const { data: as } = await axios.get(`${PAYER_API}/payer/appeal-status/${result.request_id}`);
          initialAppealStatus = as;
          setAppealStatusMap(prev => ({ ...prev, [result.request_id]: as }));
        } catch {}
      }

      const record: PatientRecord = {
        id:               pid,
        name:             formData.patientName,
        age:              Number(formData.age),
        dob:              formData.dob,
        gender:           formData.gender,
        requestId:        result.request_id,
        finalDecision:    result.final_decision,
        payerDecision:    result.payer_decision || 'Pending',
        payerTrackingId:  result.payer_tracking_id || 'TBD',
        riskLevel:        result.risk_level,
        confidenceScore:  result.confidence_score,
        denialCode:       result.denial_code ?? null,
        appealTriggered:  result.appeal_triggered,
        processingTime:   parseFloat((result.processing_time_seconds||0).toFixed(2)),
        pipelineTrace:    result.pipeline_trace ?? [],
        documents:        formData.files.map(f=>f.name),
        fileObjects:      [...formData.files],
        missingDocuments: missing,
        submittedAt:      new Date().toLocaleString(),
        extractedSummary: result.pipeline_trace?.[0]?.output?.extracted_text_summary ?? '',
        clinicalReasoning: result.pipeline_trace?.[0]?.output?.extracted_text_summary ?? '',
        appealLetter:     initialAppealStatus?.appeal_letter || null,
        uploadedFileUrls: result.uploaded_file_urls ?? [],
        appealStatus:     initialAppealStatus,
      };

      setPatients(prev => [record, ...prev]);
      setFormData({patientName:'',age:'',dob:'',gender:'Male',patientId:'',diagnosis:'',symptoms:'',files:[]});

      // If denied → go to appeals tab automatically
      if (result.appeal_triggered) setActiveTab('appeals');
      else if (missing.length===0)  setActiveTab('history');

    } catch (err: any) {
      clearInterval(slowInterval);
      alert(`❌ Pipeline Error: ${err?.response?.data?.detail||err?.message||'Network error'}\n\nEnsure all backend services are running (ports 8000–8011).`);
    } finally {
      setIsProcessing(false); setPipelineStage(-1);
    }
  };

  const handlePreGeneratePrescription = async () => {
    if (!formData.patientName || !formData.age) {
      alert("Please enter at least Patient Name and Age to generate a prescription.");
      return;
    }
    setIsPreGenerating(true);
    try {
      const res = await axios.post(`http://localhost:8011/orchestrator/pre-generate-prescription`, {
        patient_name: formData.patientName,
        age: formData.age,
        gender: formData.gender,
        diagnosis: formData.diagnosis,
        symptoms: formData.symptoms
      }, { responseType: 'blob' });
      
      const file = new File([res.data], `Prescription_${formData.patientName.replace(/\s/g,'_')}.pdf`, { type: 'application/pdf' });
      setFormData(prev => ({ ...prev, files: [...prev.files, file] }));
    } catch (err) {
      console.error("Pre-gen failed", err);
      alert("Failed to generate prescription PDF. Ensure Orchestrator is running.");
    } finally {
      setIsPreGenerating(false);
    }
  };

  // ── Helpers ───────────────────────────────────────────────────────────────
  const decisonBadge = (d: string) => {
    if (d==='Approved'||d==='Approved (via Appeal)') return 'bg-emerald-100 text-emerald-700 border-emerald-200';
    if (d==='Denied')   return 'bg-red-100 text-red-700 border-red-200';
    return 'bg-amber-100 text-amber-700 border-amber-200';
  };

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <div className="flex min-h-screen bg-slate-50 font-sans text-slate-900">

      {viewingFile && <DocViewer file={viewingFile} onClose={()=>setViewingFile(null)}/>}

      {appealModal && (
        <AppealModal
          record={appealModal}
          appealStatus={appealStatusMap[appealModal.requestId] || appealModal.appealStatus}
          onClose={()=>setAppealModal(null)}
          onSubmit={()=>submitAppeal(appealModal.requestId)}
          onRefresh={()=>syncPayerData(appealModal.requestId)}
          generatingPdf={generatingPdf}
          setGeneratingPdf={setGeneratingPdf}
        />
      )}

      {/* ── Sidebar ── */}
      <aside className="w-64 bg-white border-r border-slate-200 flex flex-col p-6 gap-6 shrink-0 sticky top-0 h-screen">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 bg-blue-600 rounded-xl flex items-center justify-center text-white shadow-lg shadow-blue-200">
            <Activity size={22}/>
          </div>
          <span className="text-lg font-extrabold">AutoAuth <span className="text-blue-600">EHR</span></span>
        </div>

        <nav className="flex flex-col gap-2">
          {[
            { id:'request', label:'New Authorization', icon:PlusCircle },
            { id:'history', label:`Patient Records (${patients.length})`, icon:History },
            { id:'appeals', label:`Appeals (${patients.filter(p=>p.appealTriggered).length})`, icon:Mail },
          ].map(({id,label,icon:Icon})=>(
            <button key={id} onClick={()=>setActiveTab(id as any)}
              className={`flex items-center gap-3 px-4 py-3 rounded-xl transition-all text-sm font-semibold
                ${activeTab===id?'bg-blue-50 text-blue-700 border-l-4 border-blue-600':'text-slate-500 hover:bg-slate-50'}`}>
              <Icon size={18}/> {label}
            </button>
          ))}
        </nav>

        <div className="mt-auto space-y-2">
          <div className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">Quick Stats</div>
          {[
            {label:'Total',    value:patients.length,                                          color:'blue'},
            {label:'Approved', value:patients.filter(p=>p.payerDecision==='Approved').length,  color:'emerald'},
            {label:'Denied',   value:patients.filter(p=>p.payerDecision==='Denied').length,    color:'red'},
            {label:'Appeals',  value:patients.filter(p=>p.appealTriggered).length,             color:'amber'},
          ].map(({label,value,color})=>(
            <div key={label} className={`flex justify-between items-center px-3 py-2 bg-${color}-50 rounded-xl`}>
              <span className={`text-xs font-bold text-${color}-700`}>{label}</span>
              <span className={`text-sm font-extrabold text-${color}-700`}>{value}</span>
            </div>
          ))}
        </div>
        <div className="flex items-center gap-2 text-xs text-emerald-600 font-semibold">
          <span className="w-2 h-2 bg-emerald-400 rounded-full animate-pulse inline-block"/>
          System Online
        </div>
      </aside>

      <main className="flex-1 overflow-y-auto">
        {/* Header */}
        <header className="sticky top-0 z-10 bg-white/90 backdrop-blur border-b border-slate-100 px-10 py-5">
          <h1 className="text-2xl font-extrabold tracking-tight">
            {activeTab==='request'?'New Prior Authorization':activeTab==='history'?'Patient Records':'Appeals Management'}
          </h1>
          <p className="text-slate-400 text-sm mt-0.5">
            {activeTab==='request'?'Submit clinical data through the 7-stage AI pipeline for autonomous payer adjudication':
             activeTab==='history'?'All submitted authorization requests with AI pipeline trace and outcomes':
             'Payer-denied requests — review AI-generated appeal letters and submit to payer from here'}
          </p>
        </header>

        <div className="p-8">

          {/* ══ REQUEST TAB ══ */}
          {activeTab==='request' && (
            <div className="max-w-4xl mx-auto space-y-8">

              {/* Missing Documents Warning Banner */}
              {missingWarnings.length>0 && (
                <div className="bg-red-50 border-2 border-red-200 rounded-3xl p-6">
                  <div className="flex items-center gap-3 mb-4">
                    <div className="w-10 h-10 bg-red-100 rounded-xl flex items-center justify-center text-red-600">
                      <AlertTriangle size={20}/>
                    </div>
                    <div>
                      <p className="font-extrabold text-red-800 text-lg">Missing Clinical Documents Detected</p>
                      <p className="text-red-600 text-sm">The following are recommended to strengthen the authorization and avoid denial:</p>
                    </div>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {missingWarnings.map((w,i)=>(
                      <div key={i} className="flex items-start gap-3 bg-white border border-red-100 rounded-2xl px-4 py-3">
                        <AlertCircle size={15} className="text-red-500 mt-0.5 shrink-0"/>
                        <span className="text-sm text-red-800 font-medium">{w}</span>
                      </div>
                    ))}
                  </div>
                  <p className="mt-4 text-xs text-red-500 font-semibold">
                    💡 Tip: Upload these documents before resubmitting to increase approval probability.
                  </p>
                </div>
              )}

              {/* Form */}
              <div className="bg-white rounded-3xl border border-slate-100 shadow-xl p-8">
                <div className="flex items-center gap-3 mb-7">
                  <div className="w-10 h-10 bg-blue-100 rounded-xl flex items-center justify-center text-blue-600"><User size={20}/></div>
                  <div>
                    <h2 className="font-extrabold text-slate-800 text-lg">Patient & Clinical Information</h2>
                    <p className="text-slate-400 text-sm">All fields + documents are processed through the AI pipeline</p>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-5 mb-6">
                  {[
                    {label:'FULL NAME',       key:'patientName', placeholder:'e.g. Rahul Sharma',   col:1},
                    {label:'PATIENT ID',      key:'patientId',   placeholder:'Auto-generated if empty', col:1},
                    {label:'AGE (YEARS)',     key:'age',         placeholder:'e.g. 45',              col:1},
                    {label:'DATE OF BIRTH',  key:'dob',         placeholder:'YYYY-MM-DD',           col:1},
                  ].map(({label,key,placeholder})=>(
                    <div key={key}>
                      <label className="text-[10px] font-extrabold text-slate-500 uppercase tracking-widest block mb-2">{label}</label>
                      <input
                        value={(formData as any)[key]}
                        onChange={e=>setFormData(p=>({...p,[key]:e.target.value}))}
                        placeholder={placeholder}
                        className="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-2xl text-sm font-medium focus:outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-50 transition"
                      />
                    </div>
                  ))}
                </div>

                {/* Gender */}
                <div className="mb-6">
                  <label className="text-[10px] font-extrabold text-slate-500 uppercase tracking-widest block mb-2">GENDER</label>
                  <div className="flex gap-3">
                    {['Male','Female','Other'].map(g=>(
                      <button key={g} onClick={()=>setFormData(p=>({...p,gender:g}))}
                        className={`flex-1 py-3 rounded-2xl text-sm font-bold border-2 transition-all
                          ${formData.gender===g?'bg-blue-600 text-white border-blue-600 shadow-lg shadow-blue-200':'bg-slate-50 border-slate-200 text-slate-600 hover:border-blue-300'}`}>
                        {g}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Diagnosis + Symptoms */}
                {[
                  {label:'PRIMARY DIAGNOSIS / CONDITION', key:'diagnosis', placeholder:'e.g. L4-L5 disc herniation with radiculopathy, 6 months duration'},
                  {label:'SYMPTOMS / CLINICAL NOTES',     key:'symptoms',  placeholder:'e.g. Severe lower back pain radiating to left leg, failed conservative therapy…'},
                ].map(({label,key,placeholder})=>(
                  <div key={key} className="mb-5">
                    <label className="text-[10px] font-extrabold text-slate-500 uppercase tracking-widest block mb-2">{label}</label>
                    <textarea
                      rows={3}
                      value={(formData as any)[key]}
                      onChange={e=>setFormData(p=>({...p,[key]:e.target.value}))}
                      placeholder={placeholder}
                      className="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-2xl text-sm font-medium focus:outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-50 transition resize-none"
                    />
                  </div>
                ))}

                  {/* File Upload / Pre-gen */}
                  <div className="mb-7">
                    <div className="flex justify-between items-end mb-3">
                      <label className="text-[10px] font-extrabold text-slate-500 uppercase tracking-widest block">
                        CLINICAL DOCUMENTS <span className="text-slate-400 font-normal normal-case">(PDF, scanned reports, prescriptions, images)</span>
                      </label>
                      <button 
                        type="button"
                        disabled={isPreGenerating}
                        onClick={handlePreGeneratePrescription}
                        className="px-3 py-1.5 bg-emerald-50 text-emerald-600 rounded-xl text-[10px] font-black hover:bg-emerald-600 hover:text-white transition flex items-center gap-2 border border-emerald-100"
                      >
                        {isPreGenerating ? <RefreshCw size={12} className="animate-spin" /> : <Printer size={12}/>}
                        {isPreGenerating ? 'GENERATING...' : 'GENERATE & ATTACH PRESCRIPTION PDF'}
                      </button>
                    </div>
                    
                    <div
                      onClick={()=>fileInputRef.current?.click()}
                      onDragOver={e=>e.preventDefault()}
                      onDrop={e=>{e.preventDefault();const files=Array.from(e.dataTransfer.files);setFormData(p=>({...p,files:[...p.files,...files]}));}}
                      className="border-2 border-dashed border-slate-300 rounded-2xl p-8 text-center cursor-pointer hover:border-blue-400 hover:bg-blue-50/20 transition-all">
                      <UploadCloud size={32} className="mx-auto mb-3 text-slate-400"/>
                      <p className="font-bold text-slate-600 text-sm">Drag & drop or click to upload</p>
                      <p className="text-xs text-slate-400 mt-1">Supports: PDF, JPG, PNG, TIFF, BMP, DICOM scans</p>
                      <input ref={fileInputRef} type="file" multiple accept=".pdf,.jpg,.jpeg,.png,.tiff,.bmp,.gif"
                        className="hidden" onChange={e=>{if(e.target.files)setFormData(p=>({...p,files:[...p.files,...Array.from(e.target.files!)]}));}}/>
                    </div>
                  {formData.files.length>0 && (
                    <div className="mt-3 space-y-2">
                      {formData.files.map((f,i)=>(
                        <div key={i} className="flex items-center gap-3 px-4 py-2 bg-blue-50 border border-blue-100 rounded-2xl">
                          <FileIcon name={f.name} size={15}/>
                          <span className="text-sm font-medium text-slate-700 flex-1 truncate">{f.name}</span>
                          <span className="text-xs text-slate-400">{(f.size/1024).toFixed(0)} KB</span>
                          <button onClick={()=>setFormData(p=>({...p,files:p.files.filter((_,j)=>j!==i)}))}
                            className="p-1 hover:bg-red-50 rounded-lg transition"><X size={13} className="text-red-400"/></button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <button onClick={handleProceed} disabled={isProcessing||!formData.patientName}
                  className="w-full py-4 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white rounded-2xl font-extrabold text-base transition-all shadow-2xl shadow-blue-300 flex items-center justify-center gap-3">
                  {isProcessing ? <><RefreshCw size={18} className="animate-spin"/> Processing {PIPELINE_STAGES[Math.min(pipelineStage,PIPELINE_STAGES.length-1)]?.label}…</>
                    : <><Send size={18}/> Proceed to AutoAuth AI Pipeline</>}
                </button>
              </div>

              {/* Pipeline Grid */}
              <div>
                <h3 className="font-extrabold text-slate-700 text-base mb-4">7-Stage AI Pipeline</h3>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  {PIPELINE_STAGES.map((s,i)=>{
                    const traceStep = latestPipelineTrace.find(t => t.agent.toLowerCase().includes(s.key.toLowerCase()));
                    const state = pipelineStage<0?'idle':i<pipelineStage?'done':i===pipelineStage?'active':'idle';
                    
                    // Normalize statuses from Orchestrator (Success, Error, Failed, Simulated)
                    const sNorm = traceStep?.status?.toLowerCase() || '';
                    const hasFailed = sNorm === 'failed' || sNorm === 'error';
                    const hasSucceeded = sNorm === 'success' || sNorm === 'simulated';

                    return (
                      <div key={s.key} className={`rounded-2xl p-4 border transition-all duration-500
                        ${hasFailed ? 'bg-red-50 border-red-300' : 
                          hasSucceeded ? 'bg-emerald-50 border-emerald-300' :
                          state==='active' ? 'bg-blue-50 border-blue-300 ring-2 ring-blue-100' : 'bg-white border-slate-100'}`}>
                        <div className="flex items-center justify-between mb-2">
                          <div className="flex items-center gap-2">
                             <span className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-extrabold 
                               ${hasFailed ? 'bg-red-500 text-white' : 
                                 hasSucceeded ? 'bg-emerald-500 text-white' : 
                                 colorMap[s.color]}`}>
                              {hasFailed ? '✗' : hasSucceeded ? '✓' : state==='active' ? <RefreshCw size={10} className="animate-spin"/> : i+1}
                            </span>
                            <span className={`w-2 h-2 rounded-full ${hasFailed ? 'bg-red-500' : hasSucceeded ? 'bg-emerald-500' : state!=='idle' ? dotMap[s.color] : 'bg-slate-300'}`}/>
                          </div>
                          {traceStep && <span className="text-[9px] font-bold text-slate-400">{traceStep.duration_ms}ms</span>}
                        </div>
                        <div className={`text-xs font-extrabold mb-1 
                          ${hasFailed ? 'text-red-700' : hasSucceeded ? 'text-emerald-700' : state==='active' ? 'text-blue-700' : 'text-slate-700'}`}>
                          {s.label}
                        </div>
                        <div className="text-[10px] text-slate-400 leading-snug">{s.desc}</div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          {/* ══ HISTORY TAB ══ */}
          {activeTab==='history' && (
            <div>
              {patients.length===0 ? (
                <div className="bg-white rounded-3xl border border-slate-100 p-20 text-center shadow-xl">
                  <History size={48} className="mx-auto mb-4 text-slate-200"/>
                  <p className="font-bold text-slate-700 text-lg">No patient records yet</p>
                  <button onClick={()=>setActiveTab('request')} className="mt-4 px-6 py-3 bg-blue-600 text-white rounded-2xl font-bold text-sm hover:bg-blue-700 transition">
                    Submit First Request
                  </button>
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
                  {patients.map(p=>{
                    const as = appealStatusMap[p.requestId] || p.appealStatus;
                    const appealDecision = as?.appeal_decision;
                    const effectiveDecision = appealDecision ? `${appealDecision} (via Appeal)` : p.payerDecision;
                    return (
                      <div key={p.requestId}
                        onClick={()=>setSelected(p)}
                        className="bg-white rounded-3xl border border-slate-100 p-6 shadow-xl hover:border-blue-200 hover:shadow-2xl transition-all cursor-pointer">
                        <div className="flex justify-between items-start mb-4">
                          <div className="w-12 h-12 bg-blue-100 rounded-2xl flex items-center justify-center text-blue-600 font-extrabold text-lg">
                            {p.name.charAt(0)}
                          </div>
                          <div className="flex flex-col items-end gap-1">
                            <span className={`text-[10px] font-extrabold px-2.5 py-1 rounded-full border uppercase ${decisonBadge(effectiveDecision)}`}>
                              {effectiveDecision}
                            </span>
                            {p.appealTriggered && !appealDecision && (
                              <span className="text-[10px] font-bold px-2 py-0.5 bg-amber-100 text-amber-700 border border-amber-200 rounded-full">
                                Appeal {as?.submitted ? 'Pending Payer' : 'Ready'}
                              </span>
                            )}
                          </div>
                        </div>
                        <h3 className="font-extrabold text-slate-800 text-lg">{p.name}</h3>
                        <p className="text-xs text-slate-400 mb-3">{p.id} · Age {p.age} · {p.gender}</p>
                        {/* Missing docs indicator */}
                        {p.missingDocuments.length>0 && (
                          <div className="mb-3 flex items-center gap-2 px-3 py-2 bg-red-50 border border-red-100 rounded-xl">
                            <AlertTriangle size={12} className="text-red-500 shrink-0"/>
                            <span className="text-xs text-red-700 font-semibold">{p.missingDocuments.length} missing document{p.missingDocuments.length>1?'s':''}</span>
                          </div>
                        )}
                        <div className="text-xs text-slate-400">{p.submittedAt}</div>
                      </div>
                    );
                  })}
                </div>
              )}

              {/* Detail Modal */}
              {selected && (
                <div className="fixed inset-0 bg-black/50 backdrop-blur-sm z-50 flex items-center justify-center p-6" onClick={()=>setSelected(null)}>
                  <div className="bg-white rounded-3xl shadow-2xl w-full max-w-3xl max-h-[92vh] flex flex-col" onClick={e=>e.stopPropagation()}>
                    <div className="px-8 py-5 border-b border-slate-100 flex justify-between items-start">
                      <div>
                        <h2 className="font-extrabold text-xl">{selected.name}</h2>
                        <p className="text-sm text-slate-400 mt-1">
                          {selected.id} · Age {selected.age} · {selected.gender} · {selected.submittedAt}
                        </p>
                      </div>
                      <button onClick={()=>setSelected(null)} className="p-2 hover:bg-slate-100 rounded-xl"><X size={18}/></button>
                    </div>
                    <div className="overflow-auto p-8 space-y-6">

                      {/* Decision */}
                      <div>
                        {(() => {
                          const as = appealStatusMap[selected.requestId] || selected.appealStatus;
                          const ad = as?.appeal_decision;
                          const fd = ad ? `${ad} (via Appeal)` : selected.payerDecision;
                          return (
                            <div className={`rounded-2xl p-5 border ${fd.includes('Approved')?'bg-emerald-50 border-emerald-100':fd==='Denied'?'bg-red-50 border-red-100':'bg-amber-50 border-amber-100'}`}>
                              <div className={`text-2xl font-black ${fd.includes('Approved')?'text-emerald-700':'text-red-700'}`}>
                                {fd.includes('Approved')?'✅':fd==='Denied'?'❌':'⏳'} {fd.toUpperCase()}
                              </div>
                              {selected.denialCode && <div className="text-xs text-red-500 mt-1">Denial Code: <strong>{selected.denialCode}</strong></div>}
                              {selected.appealTriggered && (
                                <button onClick={()=>{setSelected(null); setAppealModal(selected);}}
                                  className="mt-3 w-full py-2.5 bg-amber-500 text-white rounded-xl text-xs font-extrabold hover:bg-amber-600 transition flex items-center justify-center gap-2">
                                  <Mail size={13}/>{ad?`View Appeal — ${ad}`
                                    : as?.submitted ? 'View Appeal — Awaiting Payer Decision'
                                    : 'Review & Submit Appeal Letter'}
                                </button>
                              )}
                            </div>
                          );
                        })()}
                      </div>

                      {/* Missing Documents */}
                      {selected.missingDocuments.length>0 && (
                        <div>
                          <h3 className="font-bold text-sm text-slate-500 uppercase tracking-widest mb-3">Missing Documents (Recommendations)</h3>
                          <div className="space-y-2">
                            {selected.missingDocuments.map((d,i)=>(
                              <div key={i} className="flex items-center gap-3 px-4 py-3 bg-red-50 border border-red-100 rounded-2xl">
                                <AlertCircle size={14} className="text-red-500 shrink-0"/>
                                <span className="text-sm text-red-800 font-medium">{d}</span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Uploaded files (Local Objects OR Remote URLs) */}
                      {(selected.fileObjects.length > 0 || selected.uploadedFileUrls.length > 0) && (
                        <div>
                          <h3 className="font-bold text-sm text-slate-500 uppercase tracking-widest mb-3">Uploaded Clinical Documents</h3>
                          <div className="space-y-2">
                            {/* Priority 1: Local File Objects (Unsubmitted yet) */}
                            {selected.fileObjects.map((f, i) => (
                              <div key={`local-${i}`} className="flex items-center gap-3 px-4 py-3 bg-slate-50 border border-slate-200 rounded-2xl">
                                <FileIcon name={f.name} size={16}/>
                                <span className="text-sm font-medium flex-1 truncate">{f.name}</span>
                                <span className="text-xs text-slate-400">{(f.size / 1024).toFixed(1)} KB</span>
                                <button onClick={() => setViewingFile(f)} className="px-3 py-1.5 bg-white border border-slate-200 rounded-xl text-xs font-bold hover:bg-blue-600 hover:text-white hover:border-blue-600 transition flex items-center gap-1.5">
                                  <Eye size={12}/> View
                                </button>
                              </div>
                            ))}
                            {/* Priority 2: Remote File URLs (Submitted/Historic) */}
                            {selected.fileObjects.length === 0 && selected.uploadedFileUrls.map((f, i) => (
                              <div key={`remote-${i}`} className="flex items-center gap-3 px-4 py-3 bg-slate-50 border border-slate-200 rounded-2xl">
                                <FileIcon name={f.name} size={16}/>
                                <span className="text-sm font-medium flex-1 truncate">{f.name}</span>
                                <span className="text-xs text-slate-400">{(f.size / 1024).toFixed(1)} KB</span>
                                <a href={f.url} target="_blank" rel="noreferrer" className="px-3 py-1.5 bg-white border border-slate-200 rounded-xl text-xs font-bold hover:bg-emerald-600 hover:text-white hover:border-emerald-600 transition flex items-center gap-1.5">
                                  <ExternalLink size={12}/> Open
                                </a>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Clinical Reasoning / Export */}
                      <div className="bg-slate-50 border border-slate-200 rounded-2xl p-6">
                        <div className="flex justify-between items-center mb-4">
                          <h3 className="font-bold text-sm text-slate-500 uppercase tracking-widest">Clinical Justification</h3>
                          <button 
                            disabled={!!generatingPdf}
                            onClick={async (e) => {
                              e.stopPropagation();
                              if (!selected) return;
                              setGeneratingPdf(selected.requestId);
                              try {
                                const res = await fetch(`http://localhost:8020/payer/generate-prescription-pdf/${selected.requestId}`, { method: 'POST' });
                                if (res.ok) {
                                  const data = await res.json();
                                  window.open(data.file_url, '_blank');
                                  // Refresh data to show new file in list
                                  syncPayerData(selected.requestId);
                                }
                              } catch (e) {
                                console.error("PDF Gen failed", e);
                              } finally {
                                setGeneratingPdf(null);
                              }
                            }}
                            className="px-3 py-1.5 bg-blue-50 text-blue-600 rounded-xl text-[10px] font-black hover:bg-blue-600 hover:text-white transition flex items-center gap-2"
                          >
                            {generatingPdf === selected.requestId ? <Loader2 size={12} className="animate-spin" /> : <Printer size={12}/>}
                            {generatingPdf === selected.requestId ? 'GENERATING...' : 'EXPORT PRESCRIPTION PDF'}
                          </button>
                        </div>
                        <p className="text-sm text-slate-600 leading-relaxed italic border-l-4 border-blue-200 pl-4 py-1">
                          "{selected.clinicalReasoning || 'Extracting final clinical summary...'}"
                        </p>
                      </div>

                      {/* Pipeline Trace */}
                      <div>
                        <h3 className="font-bold text-sm text-slate-500 uppercase tracking-widest mb-3">AI Pipeline Trace</h3>
                        <div className="space-y-2">
                          {selected.pipelineTrace.map((step,i)=>(
                            <div key={i} className="bg-slate-50 border border-slate-200 rounded-2xl overflow-hidden">
                              <button onClick={()=>setExpandedAgent(expandedAgent===i?null:i)}
                                className="w-full flex items-center justify-between px-4 py-3 hover:bg-slate-100 transition">
                                <div className="flex items-center gap-2">
                                  <span className={`w-5 h-5 rounded-full flex items-center justify-center text-[9px] font-black ${step.status.toLowerCase()==='success'||step.status.toLowerCase()==='simulated'?'bg-emerald-100 text-emerald-700':'bg-red-100 text-red-700'}`}>
                                    {step.status.toLowerCase()==='success'||step.status.toLowerCase()==='simulated'?'✓':'✗'}
                                  </span>
                                  <span className="text-xs font-bold text-slate-700">{step.agent}</span>
                                </div>
                                <span className="text-xs text-slate-400">{step.duration_ms}ms {expandedAgent===i?<ChevronUp size={12}/>:<ChevronDown size={12}/>}</span>
                              </button>
                              {expandedAgent===i && (
                                <div className="px-4 pb-3 border-t border-slate-200">
                                  <pre className="text-[10px] text-slate-600 whitespace-pre-wrap mt-2 max-h-32 overflow-auto">{JSON.stringify(step.output,null,2)}</pre>
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* ══ APPEALS TAB ══ */}
          {activeTab==='appeals' && (
            <div>
              {patients.filter(p=>p.appealTriggered).length===0 ? (
                <div className="bg-white rounded-3xl border border-slate-100 p-20 text-center shadow-xl">
                  <Mail size={48} className="mx-auto mb-4 text-slate-200"/>
                  <p className="font-bold text-slate-700 text-lg">No appeals generated yet</p>
                  <p className="text-sm text-slate-400 mt-1">Appeals are auto-generated when the payer denies a request.</p>
                </div>
              ) : (
                <div className="space-y-6">
                  <div className="bg-blue-50 border border-blue-100 rounded-2xl px-6 py-4 flex items-center gap-3">
                    <Info size={18} className="text-blue-600 shrink-0"/>
                    <p className="text-sm text-blue-800">
                      <strong>Workflow:</strong> Review the AI-generated appeal letter below → click <em>Submit Appeal to Payer</em> → wait for payer decision → outcome appears here and on the patient record.
                    </p>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
                    {patients.filter(p=>p.appealTriggered).map(p=>{
                      const as   = appealStatusMap[p.requestId] || p.appealStatus;
                      const ad   = as?.appeal_decision;
                      const subm = as?.submitted || false;
                      return (
                        <div key={p.requestId} className={`bg-white rounded-3xl border p-6 shadow-xl transition-all
                          ${ad==='Approved'?'border-emerald-200':ad==='Denied'?'border-red-200':'border-amber-100'}`}>
                          <div className="flex justify-between items-start mb-4">
                            <div className="w-10 h-10 bg-amber-100 rounded-xl flex items-center justify-center text-amber-600"><Mail size={20}/></div>
                            <div className="text-right space-y-1">
                              {!ad && !subm && <span className="text-[10px] font-black bg-amber-600 text-white px-2 py-0.5 rounded-full uppercase block">Needs Review</span>}
                              {!ad &&  subm && <span className="text-[10px] font-black bg-blue-500 text-white px-2 py-0.5 rounded-full uppercase block">Awaiting Payer</span>}
                              {ad==='Approved' && <span className="text-[10px] font-black bg-emerald-500 text-white px-2 py-0.5 rounded-full uppercase block">Appeal Approved ✅</span>}
                              {ad==='Denied'   && <span className="text-[10px] font-black bg-red-500 text-white px-2 py-0.5 rounded-full uppercase block">Appeal Denied ❌</span>}
                              {as?.reversal_probability && (
                                <span className="text-[10px] text-emerald-600 font-bold block">{Math.round(as.reversal_probability*100)}% reversal odds</span>
                              )}
                            </div>
                          </div>

                          <h3 className="font-bold text-slate-800 text-lg">{p.name}</h3>
                          <p className="text-xs text-slate-400 mb-1">Req: {p.requestId}</p>
                          <p className="text-xs text-red-500 font-semibold mb-3">Denial: {p.denialCode || 'N/A'}</p>

                          {/* Missing docs for this patient */}
                          {p.missingDocuments.length>0 && (
                            <div className="mb-3 space-y-1">
                              <p className="text-[10px] font-bold text-red-600 uppercase tracking-wider">Missing Records:</p>
                              {p.missingDocuments.slice(0,3).map((d,i)=>(
                                <div key={i} className="text-[10px] bg-red-50 border border-red-100 rounded-lg px-2 py-1 text-red-700 truncate">{d}</div>
                              ))}
                            </div>
                          )}

                          {/* Evidence gaps */}
                          {(as?.evidence_gaps||[]).length>0 && (
                            <div className="mb-3 space-y-1">
                              <p className="text-[10px] font-bold text-amber-600 uppercase tracking-wider">Evidence Gaps in Letter:</p>
                              {(as?.evidence_gaps||[]).slice(0,2).map((g,i)=>(
                                <div key={i} className="text-[10px] bg-amber-50 border border-amber-100 rounded-lg px-2 py-1 text-amber-700 truncate">{g}</div>
                              ))}
                            </div>
                          )}

                          {/* Letter preview */}
                          {(as?.appeal_letter||p.appealLetter) && (
                            <div className="bg-slate-50 rounded-2xl p-3 text-[10px] italic text-slate-600 mb-4 line-clamp-3 font-mono">
                              {(as?.appeal_letter||p.appealLetter||'').substring(0,200)}…
                            </div>
                          )}

                          <div className="space-y-2">
                            <button onClick={()=>setAppealModal(p)}
                              className="w-full py-3 bg-amber-500 text-white rounded-2xl text-xs font-extrabold hover:bg-amber-600 transition-all shadow-lg shadow-amber-200 flex items-center justify-center gap-2">
                              <Eye size={14}/>
                              {ad ? `View Appeal — Decision: ${ad}` : subm ? 'View Appeal — Awaiting Payer' : 'Review & Submit Appeal'}
                            </button>
                            <button onClick={()=>syncPayerData(p.requestId)}
                              className="w-full py-2 bg-slate-100 text-slate-600 rounded-xl text-xs font-semibold hover:bg-slate-200 transition flex items-center justify-center gap-1.5">
                              <RefreshCw size={11}/> Refresh Status
                            </button>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          )}

        </div>
      </main>
    </div>
  );
};

export default Dashboard;
