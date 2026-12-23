import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, errorText } from './api'
import { useAuth } from './auth'

const base = '/forensics/investigations'
const get = (url: string) => async () => (await api.get(url)).data
const show = (v: unknown) => v === null || v === undefined || v === '' ? '—' : typeof v === 'object' ? JSON.stringify(v) : String(v)

function Table({ rows, cols }: { rows: any[]; cols: string[] }) {
  if (!rows.length) return <p className="text-sm">No records.</p>
  return <table className="w-full"><thead><tr>{cols.map(c => <th key={c}>{c.replace(/_/g, ' ')}</th>)}</tr></thead>
    <tbody>{rows.map((r, i) => <tr key={i}>{cols.map(c => <td key={c} className="break-all">{show(r[c])}</td>)}</tr>)}</tbody></table>
}

export function Investigations() {
  const canWrite = useAuth().user!.roles.includes('investigator')
  const go = useNavigate()
  const [search, setSearch] = useState('')
  const list = useQuery({ queryKey: ['investigations'], queryFn: get(`${base}?limit=200`) })
  const upload = useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData()
      form.append('file', file)
      return (await api.post(base, form)).data
    },
    onSuccess: d => go(`/investigations/${d.investigation_id}`),
  })
  const rows = (list.data ?? []).filter((r: any) => JSON.stringify(r).toLowerCase().includes(search.toLowerCase()))
  return <div className="space-y-4">
    {canWrite && <label className="card block">Upload suspected leak (PDF, PNG, JPEG, TIFF)
      <input type="file" className="mt-2 block" accept=".pdf,.png,.jpg,.jpeg,.tif,.tiff" disabled={upload.isPending}
        onChange={e => e.target.files?.[0] && upload.mutate(e.target.files[0])} /></label>}
    {upload.error && <p role="alert" className="text-red-700">{errorText(upload.error)}</p>}
    <div className="card space-y-2">
      <input className="input" placeholder="Search investigations" value={search} onChange={e => setSearch(e.target.value)} />
      {list.isPending ? <p>Loading…</p> : list.error ? <p role="alert">{errorText(list.error)}</p> : <>
        <Table rows={rows} cols={['created_at', 'original_filename', 'analysis_status', 'outcome', 'confidence_score']} />
        {rows.map((r: any) => <Link key={r.investigation_id} className="mr-3 text-sm underline" to={`/investigations/${r.investigation_id}`}>Open {r.original_filename}</Link>)}
      </>}
    </div>
  </div>
}

export function Investigation() {
  const { id } = useParams()
  const canWrite = useAuth().user!.roles.includes('investigator')
  const cache = useQueryClient()
  const status = useQuery({ queryKey: ['investigations', id, 'status'], queryFn: get(`${base}/${id}/status`),
    refetchInterval: q => q.state.data?.analysis_status === 'ANALYZING' ? 3000 : false })
  const done = status.data?.analysis_status === 'COMPLETED'
  const findings = useQuery({ queryKey: ['investigations', id, 'findings'], queryFn: get(`${base}/${id}/findings`), enabled: done })
  const analyse = useMutation({ mutationFn: () => api.post(`${base}/${id}/analyse`, null, { timeout: 0 }),
    onSettled: () => cache.invalidateQueries({ queryKey: ['investigations'] }) })
  const report = useMutation({ mutationFn: async () => {
    const { data: rec } = await api.post(`${base}/${id}/reports`)
    const { data } = await api.get(`/forensics/reports/${rec.report_id}`, { responseType: 'blob' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(data)
    a.download = `report-${rec.report_id}.pdf`
    a.click()
    URL.revokeObjectURL(a.href)
  } })
  const error = status.error || findings.error || analyse.error || report.error
  const f = findings.data
  if (status.isPending) return <p>Loading…</p>
  return <div className="space-y-4">
    {error && <p role="alert" className="card text-red-700">{errorText(error)}</p>}
    {status.data && <div className="card space-y-2">
      <p>Status: <b>{analyse.isPending ? 'ANALYZING' : status.data.analysis_status}</b></p>
      {canWrite && <>
        <button className="btn mr-2" disabled={analyse.isPending || status.data.analysis_status === 'ANALYZING'} onClick={() => analyse.mutate()}>Start analysis</button>
        <button className="btn" disabled={!done || report.isPending} onClick={() => confirm('Generate and download a confidential report?') && report.mutate()}>Generate report</button>
      </>}
    </div>}
    {f && <>
      <div className={`card ${f.assessment.outcome.includes('match') && !f.assessment.outcome.startsWith('No') ? '' : 'border-amber-500 bg-amber-50'}`}>
        <h2 className="text-lg font-semibold">{f.assessment.outcome}</h2>
        <p>Evidence score {f.assessment.score}/100 (not a probability)</p>
        {f.assessment.reasons.map((r: string) => <p key={r}>{r}</p>)}
        <p className="mt-2 text-sm">A match does not prove who leaked the paper.</p>
      </div>
      <section className="card"><h3 className="font-semibold">Fingerprint matches (paper and centre)</h3>
        <Table rows={f.matches} cols={['fingerprint_id', 'paper_id', 'centre_id', 'method', 'quality']} /></section>
      <section className="card"><h3 className="font-semibold">Document integrity</h3>
        <Table rows={f.checks} cols={['name', 'performed', 'detail', 'flag']} /></section>
      <section className="card"><h3 className="font-semibold">Blockchain verification</h3>
        <Table rows={f.blockchain} cols={['record_type', 'status', 'tx_hash', 'block_number', 'confirmations']} /></section>
      <section className="card"><h3 className="font-semibold">Limitations</h3>
        <ul className="list-disc pl-5 text-sm">{f.limitations.map((l: string) => <li key={l}>{l}</li>)}</ul></section>
    </>}
  </div>
}
