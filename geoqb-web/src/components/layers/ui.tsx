'use client'

import { AlertCircle, CheckCircle2, Clock, Loader2, Minus, Plus } from 'lucide-react'
import type { LayerDefinition, LayerStatus } from '@/lib/api'
import { LIMITS, formatMeters } from '@/lib/layerDefinition'

export const inputClass =
  'w-full px-3 py-2 bg-gray-900 border border-gray-600 rounded-lg text-sm text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent'

export const buttonPrimary =
  'inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-blue-600 hover:bg-blue-500 text-white transition disabled:bg-gray-700 disabled:text-gray-400 disabled:cursor-not-allowed'

export const buttonSecondary =
  'inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-gray-700 hover:bg-gray-600 text-gray-100 transition disabled:opacity-50 disabled:cursor-not-allowed'

export const buttonQuiet =
  'inline-flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-md text-sm text-gray-300 hover:text-white hover:bg-gray-700 transition disabled:opacity-50 disabled:cursor-not-allowed'

export function Card({
  children,
  className = '',
  id,
}: {
  children: React.ReactNode
  className?: string
  /** An anchor to link to. */
  id?: string
}) {
  return (
    <div id={id} className={`bg-gray-800 border border-gray-700 rounded-xl ${className}`}>
      {children}
    </div>
  )
}

export function Section({
  step,
  title,
  subtitle,
  children,
}: {
  step?: number
  title: string
  subtitle?: string
  children: React.ReactNode
}) {
  return (
    <Card className="p-5">
      <div className="flex items-baseline gap-3 mb-4">
        {step !== undefined && (
          <span className="flex-shrink-0 w-6 h-6 rounded-full bg-gray-700 text-gray-200 text-xs font-semibold flex items-center justify-center translate-y-[-1px]">
            {step}
          </span>
        )}
        <div className="min-w-0">
          <h2 className="text-base font-semibold text-white">{title}</h2>
          {subtitle && <p className="text-sm text-gray-400 mt-0.5">{subtitle}</p>}
        </div>
      </div>
      {children}
    </Card>
  )
}

export function Field({
  label,
  help,
  error,
  children,
}: {
  label: string
  help?: React.ReactNode
  error?: string | null
  children: React.ReactNode
}) {
  return (
    <div>
      <label className="block text-sm font-medium text-gray-200 mb-1">{label}</label>
      {help && <p className="text-sm text-gray-400 mb-2 leading-snug">{help}</p>}
      {children}
      {error && <Problem text={error} />}
    </div>
  )
}

export function Problem({ text }: { text: string }) {
  return (
    <p role="alert" className="flex items-start gap-1.5 text-sm text-red-300 mt-1.5">
      <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
      <span>{text}</span>
    </p>
  )
}

export function Notice({
  tone = 'info',
  children,
}: {
  tone?: 'info' | 'warning' | 'error' | 'success'
  children: React.ReactNode
}) {
  const tones = {
    info: 'bg-blue-500/10 border-blue-500/40 text-blue-100',
    warning: 'bg-amber-500/10 border-amber-500/40 text-amber-100',
    error: 'bg-red-500/10 border-red-500/40 text-red-100',
    success: 'bg-green-500/10 border-green-500/40 text-green-100',
  }
  return (
    <div className={`border rounded-lg px-3 py-2.5 text-sm leading-snug ${tones[tone]}`}>
      {children}
    </div>
  )
}

const STATUS: Record<LayerStatus, { label: string; className: string }> = {
  pending: { label: 'Waiting to build', className: 'text-gray-300 bg-gray-600/40' },
  processing: { label: 'Building', className: 'text-blue-300 bg-blue-500/15' },
  completed: { label: 'Built', className: 'text-green-300 bg-green-500/15' },
  failed: { label: 'Build failed', className: 'text-red-300 bg-red-500/15' },
}

const STOPPED = { label: 'Build stopped', className: 'text-amber-200 bg-amber-500/15' }

export function StatusBadge({
  status,
  stopped = false,
}: {
  status: LayerStatus
  /** The layer waits for a build that stopped with the API process (build_stopped). */
  stopped?: boolean
}) {
  const { label, className } = stopped ? STOPPED : (STATUS[status] ?? STATUS.pending)
  const Icon = stopped
    ? AlertCircle
    : status === 'completed'
      ? CheckCircle2
      : status === 'processing'
        ? Loader2
        : status === 'failed'
          ? AlertCircle
          : Clock
  const spin = status === 'processing' && !stopped
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-xs font-medium whitespace-nowrap ${className}`}
    >
      <Icon className={`w-3.5 h-3.5 ${spin ? 'animate-spin' : ''}`} />
      {label}
    </span>
  )
}

/** The OSM tags of a definition as compact chips: key = value | value. */
export function TagSummary({ tags }: { tags: Record<string, string> }) {
  const entries = Object.entries(tags)
  if (entries.length === 0) {
    return <span className="text-xs text-gray-500">uploaded data, no OSM tags</span>
  }
  return (
    <div className="flex flex-wrap gap-1.5">
      {entries.map(([key, value]) => (
        <span
          key={key}
          className="inline-block max-w-full px-2 py-0.5 rounded bg-gray-900 border border-gray-700 font-mono text-xs text-gray-300 break-words"
        >
          <span className="text-sky-300">{key}</span>
          <span className="text-gray-500"> = </span>
          {value === '*' ? 'any' : value.split('|').join(' | ')}
        </span>
      ))}
    </div>
  )
}

/** How a definition counts in a score, in a few words. */
export function ScoringSummary({
  definition,
}: {
  definition: Pick<LayerDefinition, 'polarity' | 'weight' | 'reach_m' | 'max_count'>
}) {
  const negative = definition.polarity === 'negative'
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-gray-400">
      <span
        className={`inline-flex items-center gap-1 font-medium ${
          negative ? 'text-rose-300' : 'text-emerald-300'
        }`}
      >
        {negative ? <Minus className="w-3 h-3" /> : <Plus className="w-3 h-3" />}
        {negative ? 'lowers score' : 'raises score'}
      </span>
      <span>
        {definition.reach_m == null
          ? `reach from the query (default ${formatMeters(LIMITS.defaultReach)})`
          : `reach ${formatMeters(definition.reach_m)}`}
      </span>
      <span>
        nearest {definition.max_count} {definition.max_count === 1 ? 'counts' : 'count'}
      </span>
      <span>weight {definition.weight}</span>
    </div>
  )
}

export function formatCount(value: number): string {
  return value.toLocaleString('en')
}

export function formatPercent(share: number): string {
  const percent = share * 100
  return `${percent.toLocaleString('en', { maximumFractionDigits: percent < 10 ? 1 : 0 })} %`
}
