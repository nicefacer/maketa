import React, { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { grantsAPI } from '../services/api'
import {
  ArrowLeft, Search, Loader, CheckCircle, XCircle, ExternalLink, RefreshCw,
  ChevronDown, ChevronRight,
} from 'lucide-react'

const STATUS_LABELS = {
  pending_human_review: 'Pending',
  approved_for_application: 'Approved',
  rejected_by_human: 'Rejected',
  next_round_watch: 'Watch',
  discovered: 'Discovered',
}

export default function Grants() {
  const navigate = useNavigate()
  const [focus, setFocus] = useState('private grants for women entrepreneurs and single-mother founders in the US')
  const [opps, setOpps] = useState([])
  const [lastRun, setLastRun] = useState(null)
  const [analysis, setAnalysis] = useState(null)
  const [searching, setSearching] = useState(false)
  const [filter, setFilter] = useState('pending_human_review')
  const [loading, setLoading] = useState(true)
  const [expandedId, setExpandedId] = useState(null)
  const [details, setDetails] = useState({})       // id -> detail object
  const [detailLoading, setDetailLoading] = useState({})  // id -> bool
  const pollRef = useRef(null)

  useEffect(() => { load(); return () => clearInterval(pollRef.current) }, [filter])

  const load = async () => {
    try {
      const [oppRes, runRes] = await Promise.all([
        grantsAPI.list(filter === 'all' ? {} : { status: filter }).catch(() => ({ data: [] })),
        grantsAPI.latestSearch().catch(() => ({ data: null })),
      ])
      setOpps(oppRes.data || [])
      setLastRun(runRes.data && runRes.data.id ? runRes.data : null)
    } finally {
      setLoading(false)
    }
  }

  const handleSearch = async () => {
    setSearching(true)
    setAnalysis(null)
    try {
      const res = await grantsAPI.search({ request: focus })
      setAnalysis(res.data?.analysis || null)
      pollRef.current = setInterval(async () => {
        const run = (await grantsAPI.latestSearch().catch(() => ({ data: null }))).data
        setLastRun(run && run.id ? run : null)
        await load()
        if (!run || run.status !== 'running') { clearInterval(pollRef.current); setSearching(false) }
      }, 4000)
    } catch (e) {
      setSearching(false)
      alert(e.response?.data?.detail || 'Search failed to start')
    }
  }

  const toggle = async (o) => {
    const id = o.opportunity_id
    if (expandedId === id) { setExpandedId(null); return }
    setExpandedId(id)
    if (!details[id]) {
      setDetailLoading(s => ({ ...s, [id]: true }))
      try {
        const res = await grantsAPI.detail(id)
        setDetails(s => ({ ...s, [id]: res.data }))
      } catch {
        setDetails(s => ({ ...s, [id]: { about: 'Could not analyze this opportunity.', analyzed_with: 'error' } }))
      } finally {
        setDetailLoading(s => ({ ...s, [id]: false }))
      }
    }
  }

  const setStatus = async (id, status) => {
    await grantsAPI.update(id, { status })
    setOpps(opps.filter(o => o.opportunity_id !== id))
  }

  const eligBadge = (v) =>
    v === true ? <span className="text-xs text-green-700 bg-green-100 px-1.5 py-0.5 rounded">for-profit ok</span>
    : v === false ? <span className="text-xs text-red-700 bg-red-100 px-1.5 py-0.5 rounded">nonprofit only</span>
    : <span className="text-xs text-yellow-700 bg-yellow-100 px-1.5 py-0.5 rounded">check eligibility</span>

  if (loading) return <div className="flex items-center justify-center h-screen">Loading...</div>

  return (
    <div className="container mx-auto px-4 py-8 max-w-5xl">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-4">
          <button onClick={() => navigate('/')} className="flex items-center gap-2 text-gray-600 hover:text-blue-600">
            <ArrowLeft size={20} /> Back
          </button>
          <h1 className="text-3xl font-bold">Funding Opportunities</h1>
        </div>
      </div>

      {/* Search bar */}
      <div className="bg-white rounded-lg shadow p-4 mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-1">
          Describe what you're looking to fund — in plain language
        </label>
        <div className="flex gap-3">
          <input value={focus} onChange={(e) => setFocus(e.target.value)}
            className="flex-1 border rounded-lg px-3 py-2"
            placeholder="e.g. private grants for women entrepreneurs and motherless homes" />
          <button onClick={handleSearch} disabled={searching}
            className="flex items-center gap-2 bg-blue-600 text-white px-5 py-2 rounded-lg hover:bg-blue-700 disabled:opacity-60">
            {searching ? <Loader className="animate-spin" size={18} /> : <Search size={18} />}
            {searching ? 'Searching…' : 'Search for funding opportunities'}
          </button>
        </div>
        {analysis && (
          <div className="mt-3 text-xs bg-blue-50 border border-blue-100 rounded p-2">
            <span className="text-gray-500">Understood as</span>{' '}
            <span className="text-gray-400">({analysis.analyzed_with})</span>:{' '}
            {(analysis.focus_areas || []).map((f, i) => <span key={i} className="inline-block bg-white border px-1.5 py-0.5 rounded mr-1 mb-1">{f}</span>)}
            {(analysis.eligibility_signals || []).map((s, i) => <span key={i} className="inline-block bg-green-100 text-green-700 px-1.5 py-0.5 rounded mr-1 mb-1">{s}</span>)}
          </div>
        )}
        {lastRun && (
          <div className="mt-3 text-sm text-gray-500 flex items-center gap-3">
            <span>Last run: <span className={`font-medium ${lastRun.status === 'running' ? 'text-blue-600' : 'text-gray-700'}`}>{lastRun.status}</span></span>
            <span>· found {lastRun.found}</span>
            <span>· eligible {lastRun.eligible}</span>
            <span>· queued {lastRun.queued}</span>
            <button onClick={load} className="ml-auto flex items-center gap-1 text-gray-500 hover:text-blue-600"><RefreshCw size={14} /> Refresh</button>
          </div>
        )}
      </div>

      {/* Filter tabs */}
      <div className="flex gap-2 mb-4">
        {['pending_human_review', 'approved_for_application', 'rejected_by_human', 'all'].map(f => (
          <button key={f} onClick={() => setFilter(f)}
            className={`px-3 py-1.5 rounded-lg text-sm font-medium ${filter === f ? 'bg-blue-600 text-white' : 'bg-white text-gray-600 hover:bg-gray-100'}`}>
            {f === 'all' ? 'All' : STATUS_LABELS[f]}
          </button>
        ))}
      </div>

      {/* Opportunity list — collapsible cards */}
      <div className="space-y-3">
        {opps.map(o => {
          const id = o.opportunity_id
          const open = expandedId === id
          const detail = details[id]
          return (
            <div key={id} className="bg-white rounded-lg shadow">
              {/* Card header (click to expand) */}
              <div className="p-4 flex items-start justify-between gap-4 cursor-pointer hover:bg-gray-50 rounded-t-lg"
                onClick={() => toggle(o)}>
                <div className="min-w-0 flex items-start gap-2">
                  {open ? <ChevronDown size={18} className="mt-0.5 text-gray-400 flex-shrink-0" />
                        : <ChevronRight size={18} className="mt-0.5 text-gray-400 flex-shrink-0" />}
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-xs font-mono bg-blue-50 text-blue-700 px-1.5 py-0.5 rounded">{Number(o.match_score).toFixed(2)}</span>
                      <span className="font-medium text-gray-900">{o.title}</span>
                    </div>
                    <div className="flex items-center gap-2 mt-1 text-xs text-gray-500 flex-wrap">
                      <span className="bg-gray-100 px-1.5 py-0.5 rounded">{o.source}</span>
                      {o.funder && <span>{o.funder}</span>}
                      {eligBadge(o.eligible_for_for_profit)}
                      {o.close_date && <span>closes {o.close_date}</span>}
                      {(Array.isArray(o.tags) ? o.tags : []).slice(0, 3).map((t, i) => <span key={i} className="text-gray-400">#{t}</span>)}
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-2 flex-shrink-0" onClick={(e) => e.stopPropagation()}>
                  {o.status !== 'approved_for_application' && (
                    <button onClick={() => setStatus(id, 'approved_for_application')}
                      className="flex items-center gap-1 text-xs bg-green-600 text-white px-2 py-1 rounded hover:bg-green-700">
                      <CheckCircle size={13} /> Approve
                    </button>
                  )}
                  {o.status !== 'rejected_by_human' && (
                    <button onClick={() => setStatus(id, 'rejected_by_human')}
                      className="flex items-center gap-1 text-xs border border-gray-300 text-gray-600 px-2 py-1 rounded hover:bg-gray-50">
                      <XCircle size={13} /> Reject
                    </button>
                  )}
                </div>
              </div>

              {/* Expanded detail */}
              {open && (
                <div className="border-t px-4 py-4">
                  {detailLoading[id] && (
                    <div className="flex items-center gap-2 text-gray-500 text-sm"><Loader className="animate-spin" size={16} /> Analyzing opportunity…</div>
                  )}
                  {detail && <DetailView detail={detail} url={o.url} />}
                </div>
              )}
            </div>
          )
        })}
        {opps.length === 0 && (
          <div className="bg-white rounded-lg shadow p-12 text-center text-gray-500">
            No opportunities in this view. Click <strong>Search for funding opportunities</strong> to run discovery.
          </div>
        )}
      </div>
    </div>
  )
}

function Section({ title, children }) {
  if (!children) return null
  return (
    <div className="mb-3">
      <h4 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">{title}</h4>
      <div className="text-sm text-gray-800">{children}</div>
    </div>
  )
}

function DetailView({ detail, url }) {
  const [showPage, setShowPage] = useState(false)
  const reqs = Array.isArray(detail.requirements) ? detail.requirements : (detail.requirements ? [detail.requirements] : [])
  return (
    <div>
      {detail.analyzed_with === 'heuristic' && (
        <div className="mb-3 text-xs text-yellow-800 bg-yellow-50 border border-yellow-200 rounded p-2">
          Basic analysis (no LLM key set). Add ANTHROPIC_API_KEY or OPENAI_API_KEY for the full "how we qualify / what the grantor wants" assessment.
        </div>
      )}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-x-8">
        <div>
          <Section title="About">{detail.about}</Section>
          <Section title="What the grantor wants">{detail.grantor_wants}</Section>
          <Section title="How we qualify">{detail.how_we_qualify}</Section>
          <Section title="How to win">{detail.win_strategy && detail.win_strategy !== 'not stated' ? detail.win_strategy : null}</Section>
        </div>
        <div>
          <div className="grid grid-cols-2 gap-3 mb-3">
            <div className="bg-gray-50 rounded p-2">
              <div className="text-xs text-gray-500">Deadline</div>
              <div className="text-sm font-medium">{detail.deadline || 'not stated'}</div>
            </div>
            <div className="bg-gray-50 rounded p-2">
              <div className="text-xs text-gray-500">Award</div>
              <div className="text-sm font-medium">{detail.award_amount || 'not stated'}</div>
            </div>
          </div>
          <Section title="Eligibility">{detail.eligibility}</Section>
          <Section title="Requirements">
            {reqs.length > 0 ? <ul className="list-disc ml-4 space-y-0.5">{reqs.map((r, i) => <li key={i}>{r}</li>)}</ul> : null}
          </Section>
          <Section title="How to apply">{detail.application_process}</Section>
        </div>
      </div>

      <div className="mt-2 flex items-center gap-4 text-sm">
        {url && (
          <a href={url} target="_blank" rel="noreferrer" className="text-blue-600 hover:underline flex items-center gap-1">
            Open opportunity site <ExternalLink size={13} />
          </a>
        )}
        {detail.page_excerpt && (
          <button onClick={() => setShowPage(v => !v)} className="text-gray-500 hover:text-blue-600">
            {showPage ? 'Hide' : 'Show'} full page text
          </button>
        )}
      </div>
      {showPage && detail.page_excerpt && (
        <pre className="mt-2 text-xs bg-gray-50 border rounded p-3 max-h-72 overflow-auto whitespace-pre-wrap">{detail.page_excerpt}</pre>
      )}
    </div>
  )
}
