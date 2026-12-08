'use client'

import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Loader2, Search } from 'lucide-react'
import { CatalogEntry, catalogApi } from '@/lib/api'
import { ScoringSummary, TagSummary, inputClass } from './ui'

/** The text typed into a search box, a moment after the last key stroke. */
export function useDebounced(value: string, delay = 250): string {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay)
    return () => clearTimeout(timer)
  }, [value, delay])
  return debounced
}

export function TopicChips({
  topics,
  value,
  onChange,
}: {
  topics: string[]
  value: string
  onChange: (topic: string) => void
}) {
  return (
    <div className="flex flex-wrap gap-1.5" role="group" aria-label="Topic">
      {['', ...topics].map((topic) => (
        <button
          key={topic || 'all'}
          type="button"
          aria-pressed={value === topic}
          onClick={() => onChange(topic)}
          className={`px-2.5 py-1 rounded-full border text-xs capitalize transition ${
            value === topic
              ? 'border-blue-400 bg-blue-500/20 text-white'
              : 'border-gray-600 text-gray-300 hover:border-gray-400'
          }`}
        >
          {topic || 'All topics'}
        </button>
      ))}
    </div>
  )
}

/**
 * Search the built-in catalog by topic and free text. The search runs in the
 * API, which also knows German keywords such as "bibliothek" or "haltestelle".
 */
export default function CatalogBrowser({
  search,
  topic,
  onSearch,
  onTopic,
  actions,
  compact = false,
}: {
  search: string
  topic: string
  onSearch?: (text: string) => void
  onTopic?: (topic: string) => void
  actions: (entry: CatalogEntry) => React.ReactNode
  compact?: boolean
}) {
  const query = useDebounced(search.trim())
  const { data, isLoading, isError } = useQuery({
    queryKey: ['catalog', query, topic],
    queryFn: () => catalogApi.search(query, topic),
    placeholderData: (previous) => previous,
  })

  return (
    <div>
      {(onSearch || onTopic) && (
        <div className="space-y-3 mb-4">
          {onSearch && (
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
              <input
                value={search}
                onChange={(e) => onSearch(e.target.value)}
                maxLength={100}
                placeholder="Search the catalog: library, bibliothek, transit, lärm …"
                aria-label="Search the catalog"
                className={`${inputClass} pl-9`}
              />
            </div>
          )}
          {onTopic && <TopicChips topics={data?.topics ?? []} value={topic} onChange={onTopic} />}
        </div>
      )}

      {isLoading ? (
        <div className="flex justify-center py-6">
          <Loader2 className="w-5 h-5 text-blue-400 animate-spin" />
        </div>
      ) : isError ? (
        <p className="text-sm text-red-300">The catalog could not be loaded.</p>
      ) : data && data.entries.length > 0 ? (
        <div
          className={`grid gap-3 ${
            compact ? 'grid-cols-1 md:grid-cols-2' : 'grid-cols-1 md:grid-cols-2 xl:grid-cols-3'
          }`}
        >
          {data.entries.map((entry) => (
            <div
              key={entry.id}
              className="flex flex-col gap-2 p-3 rounded-lg bg-gray-900/60 border border-gray-700"
            >
              <div className="flex items-start justify-between gap-2">
                <h3 className="text-sm font-medium text-white leading-snug">{entry.label}</h3>
                <span className="flex-shrink-0 text-[11px] uppercase tracking-wide text-gray-400">
                  {entry.topic}
                </span>
              </div>
              <TagSummary tags={entry.tags} />
              <ScoringSummary definition={{ ...entry, weight: 1 }} />
              <div className="flex flex-wrap gap-2 mt-auto pt-1">{actions(entry)}</div>
            </div>
          ))}
        </div>
      ) : (
        <p className="text-sm text-gray-400 py-2">
          Nothing in the catalog matches{search.trim() ? ` “${search.trim()}”` : ''}. Try another
          word, or build the layer from scratch with your own tags.
        </p>
      )}
    </div>
  )
}
