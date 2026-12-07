'use client'

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { GraduationCap, Loader2 } from 'lucide-react'
import { Example, errorMessage, exampleApi } from '@/lib/api'
import { Notice, buttonSecondary } from '@/components/layers/ui'

/** The examples the API offers, each with the account's copy if there is one. */
export function useExamples() {
  return useQuery({ queryKey: ['examples'], queryFn: exampleApi.list })
}

/** Sets up an example in the account and opens its stack. */
export function useSetUpExample() {
  const queryClient = useQueryClient()
  const router = useRouter()
  return useMutation({
    mutationFn: (id: string) => exampleApi.setUp(id),
    onSuccess: (setup) => {
      // The stack page finds its example in this list; update it before going there.
      queryClient.setQueryData<Example[]>(['examples'], (examples) =>
        examples?.map((e) => (e.id === setup.example.id ? setup.example : e))
      )
      queryClient.invalidateQueries({ queryKey: ['workspaces'] })
      router.push(`/dashboard/workspaces/${setup.workspace.id}`)
    },
  })
}

/**
 * "Set up the example", shown only while the account has no copy of it. The
 * dashboard offers the first example the API lists.
 */
export function SetUpExampleButton({
  className = buttonSecondary,
  onError,
}: {
  className?: string
  /** Where the page shows a failure; without it the message appears under the button. */
  onError?: (message: string | null) => void
}) {
  const { data: examples } = useExamples()
  const setUp = useSetUpExample()
  const example = examples?.[0]
  if (!example || example.workspace_id) return null
  return (
    <div className="flex flex-col items-stretch gap-2">
      <button
        type="button"
        onClick={() => {
          onError?.(null)
          setUp.mutate(example.id, { onError: (e) => onError?.(errorMessage(e)) })
        }}
        disabled={setUp.isPending}
        title={`${example.name}: a ready-made stack that builds itself from OpenStreetMap`}
        className={className}
      >
        {setUp.isPending ? (
          <Loader2 className="w-4 h-4 animate-spin" />
        ) : (
          <GraduationCap className="w-4 h-4" />
        )}
        {setUp.isPending ? 'Setting up the example …' : 'Set up the example'}
      </button>
      {setUp.isError && !onError && <Notice tone="error">{errorMessage(setUp.error)}</Notice>}
    </div>
  )
}

/**
 * The example as a quick action on the overview: set it up, or open the account's
 * copy.
 */
export function ExampleQuickAction() {
  const { data: examples } = useExamples()
  const setUp = useSetUpExample()
  const example = examples?.[0]
  if (!example) return null

  const card =
    'group w-full text-left bg-gradient-to-br from-sky-600 to-sky-700 rounded-xl p-8 hover:from-sky-700 hover:to-sky-800 transition disabled:opacity-70'
  const body = (title: string, text: string, busy = false) => (
    <div className="flex items-center justify-between gap-4">
      <div>
        <h3 className="text-xl font-bold text-white mb-2">{title}</h3>
        <p className="text-sky-100">{text}</p>
      </div>
      {busy ? (
        <Loader2 className="w-8 h-8 text-white animate-spin flex-shrink-0" />
      ) : (
        <GraduationCap className="w-8 h-8 text-white group-hover:scale-110 transition-transform flex-shrink-0" />
      )}
    </div>
  )

  if (example.workspace_id) {
    return (
      <Link href={`/dashboard/workspaces/${example.workspace_id}`} className={card}>
        {body('Open the example', `${example.name}: what its layers show and what to ask next`)}
      </Link>
    )
  }
  return (
    <div>
      <button
        type="button"
        onClick={() => setUp.mutate(example.id)}
        disabled={setUp.isPending}
        className={card}
      >
        {body(
          setUp.isPending ? 'Setting up the example …' : 'Set up the example',
          `${example.name}: a ready-made stack that loads its data from OpenStreetMap and shows which questions it answers`,
          setUp.isPending
        )}
      </button>
      {setUp.isError && (
        <div className="mt-3">
          <Notice tone="error">{errorMessage(setUp.error)}</Notice>
        </div>
      )}
    </div>
  )
}
