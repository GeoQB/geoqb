'use client'

import { useState } from 'react'
import { ExternalLink, Plus, Trash2, X } from 'lucide-react'
import { COMMON_KEYS, TagRow, newRow, valueProblem } from '@/lib/layerDefinition'
import { Problem, buttonQuiet, inputClass } from './ui'

/** "Community Centre" -> "community_centre", or null when that does not help. */
function repaired(value: string): string | null {
  const candidate = value
    .trim()
    .toLowerCase()
    .replace(/ä/g, 'ae')
    .replace(/ö/g, 'oe')
    .replace(/ü/g, 'ue')
    .replace(/ß/g, 'ss')
    .replace(/\s+/g, '_')
    .replace(/[^a-z0-9_:\-]/g, '')
  return candidate && candidate !== value && !valueProblem(candidate) ? candidate : null
}

function ValueInput({
  row,
  onChange,
}: {
  row: TagRow
  onChange: (row: TagRow) => void
}) {
  const [text, setText] = useState('')

  const commit = (raw: string) => {
    // Pasting "a|b" or "a, b" adds both
    const parts = raw
      .split(/[|,]/)
      .map((part) => part.trim())
      .filter((part) => part && !row.values.includes(part))
    if (parts.length > 0) onChange({ ...row, values: [...row.values, ...parts] })
    setText('')
  }

  const replace = (index: number, value: string) => {
    const values = row.values.filter((existing, i) => i === index || existing !== value)
    onChange({ ...row, values: values.map((existing, i) => (i === index ? value : existing)) })
  }

  return (
    <div
      className={`flex flex-wrap items-center gap-1.5 min-h-[38px] px-2 py-1.5 bg-gray-900 border border-gray-600 rounded-lg focus-within:ring-2 focus-within:ring-blue-500 ${
        row.anyValue ? 'opacity-50' : ''
      }`}
    >
      {row.values.map((value, index) => {
        const bad = valueProblem(value) !== null
        const fix = bad ? repaired(value) : null
        return (
          <span
            key={value}
            className={`inline-flex items-center gap-1 pl-2 pr-1 py-0.5 rounded font-mono text-xs ${
              bad
                ? 'bg-red-500/20 text-red-200 border border-red-500/60'
                : 'bg-gray-700 text-gray-100'
            }`}
          >
            {value}
            {fix && (
              <button
                type="button"
                onClick={() => replace(index, fix)}
                className="font-sans underline text-red-100 hover:text-white ml-1"
                title={`Replace by ${fix}`}
              >
                use {fix}
              </button>
            )}
            <button
              type="button"
              aria-label={`Remove ${value}`}
              onClick={() => onChange({ ...row, values: row.values.filter((v) => v !== value) })}
              className="p-0.5 rounded hover:bg-black/30"
            >
              <X className="w-3 h-3" />
            </button>
          </span>
        )
      })}
      <input
        value={row.anyValue ? '' : text}
        disabled={row.anyValue}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ',' || e.key === '|') {
            e.preventDefault()
            commit(text)
          } else if (e.key === 'Backspace' && !text && row.values.length > 0) {
            onChange({ ...row, values: row.values.slice(0, -1) })
          }
        }}
        onBlur={() => commit(text)}
        onPaste={(e) => {
          const pasted = e.clipboardData.getData('text')
          if (/[|,]/.test(pasted)) {
            e.preventDefault()
            commit(text + pasted)
          }
        }}
        aria-label={`Values for ${row.key || 'this tag'}`}
        placeholder={
          row.anyValue ? 'every value counts' : row.values.length ? 'add value' : 'value, then Enter'
        }
        className="flex-1 min-w-[7rem] bg-transparent text-sm font-mono text-white placeholder-gray-500 placeholder:font-sans focus:outline-none"
      />
    </div>
  )
}

export default function TagEditor({
  rows,
  problems,
  onChange,
}: {
  rows: TagRow[]
  problems: Record<number, string[]>
  onChange: (rows: TagRow[]) => void
}) {
  const update = (row: TagRow) => onChange(rows.map((r) => (r.id === row.id ? row : r)))

  return (
    <div>
      <datalist id="osm-keys">
        {Object.entries(COMMON_KEYS).map(([key, info]) => (
          <option key={key} value={key}>
            {info.hint}
          </option>
        ))}
      </datalist>

      <div className="space-y-3">
        {rows.map((row, index) => {
          const key = row.key.trim()
          const known = COMMON_KEYS[key]
          const suggestions = (known?.values ?? []).filter((v) => !row.values.includes(v))
          return (
            <div key={row.id}>
              {index > 0 && (
                <div className="flex items-center gap-2 mb-3 text-xs font-semibold text-gray-400">
                  <span className="h-px flex-1 bg-gray-700" />
                  OR
                  <span className="h-px flex-1 bg-gray-700" />
                </div>
              )}
              <div className="grid grid-cols-1 sm:grid-cols-[11rem_1fr_auto] gap-2 items-start">
                <input
                  list="osm-keys"
                  value={row.key}
                  onChange={(e) => update({ ...row, key: e.target.value })}
                  aria-label="Tag key"
                  placeholder="key, e.g. amenity"
                  className={`${inputClass} font-mono placeholder:font-sans`}
                />
                <ValueInput row={row} onChange={update} />
                <div className="flex items-center gap-1 sm:pt-1">
                  <label className="inline-flex items-center gap-1.5 text-sm text-gray-300 whitespace-nowrap px-1">
                    <input
                      type="checkbox"
                      checked={row.anyValue}
                      onChange={(e) => update({ ...row, anyValue: e.target.checked })}
                      className="rounded border-gray-500 bg-gray-900"
                    />
                    any value
                  </label>
                  <button
                    type="button"
                    aria-label="Remove tag"
                    title="Remove this tag"
                    onClick={() =>
                      onChange(rows.length > 1 ? rows.filter((r) => r.id !== row.id) : [newRow()])
                    }
                    className={buttonQuiet}
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>

              {(problems[row.id] ?? []).map((text) => (
                <Problem key={text} text={text} />
              ))}

              {known && !row.anyValue && suggestions.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5 mt-2">
                  <span className="text-xs text-gray-500">Common:</span>
                  {suggestions.slice(0, 12).map((value) => (
                    <button
                      key={value}
                      type="button"
                      onClick={() => update({ ...row, values: [...row.values, value] })}
                      className="px-1.5 py-0.5 rounded border border-gray-600 font-mono text-xs text-gray-300 hover:border-blue-400 hover:text-white transition"
                    >
                      {value}
                    </button>
                  ))}
                </div>
              )}
              {key && !problems[row.id] && (
                <a
                  href={`https://taginfo.openstreetmap.org/keys/${encodeURIComponent(key)}#values`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 mt-2 text-xs text-blue-300 hover:text-blue-200"
                >
                  All values of “{key}” in OpenStreetMap
                  <ExternalLink className="w-3 h-3" />
                </a>
              )}
              {row.anyValue && key && (
                <p className="text-xs text-amber-200 mt-2">
                  Every object that has a “{key}” tag is loaded, whatever its value. For keys such
                  as building or highway that can be tens of thousands of objects; preview first.
                </p>
              )}
            </div>
          )
        })}
      </div>

      {(problems[0] ?? []).map((text) => (
        <Problem key={text} text={text} />
      ))}

      <button
        type="button"
        onClick={() => onChange([...rows, newRow()])}
        className={`${buttonQuiet} mt-3 -ml-2`}
      >
        <Plus className="w-4 h-4" />
        Add another tag
      </button>
    </div>
  )
}
