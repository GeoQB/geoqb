'use client'

import { useRef } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import Link from 'next/link'
import { usePathname, useRouter } from 'next/navigation'
import { GraduationCap, Loader2 } from 'lucide-react'
import { Example, ExampleSetup, errorMessage, exampleApi } from '@/lib/api'
import { Notice, buttonSecondary } from '@/components/layers/ui'

/** The examples the API offers, each with the account's copy if there is one. */
export function useExamples() {
  return useQuery({ queryKey: ['examples'], queryFn: exampleApi.list })
}

/**
 * Which stacks are the account's copies of an example, and whether the dashboard
 * offers the example: it offers the first one the API lists while the account has
 * no copy of it.
 */
export function useExampleCopies() {
  const { data: examples } = useExamples()
  const copies = new Set((examples ?? []).map((e) => e.workspace_id).filter(Boolean))
  return {
    isCopy: (workspaceId: string) => copies.has(workspaceId),
    offer: examples !== undefined && examples.length > 0 && !examples[0].workspace_id,
  }
}

/**
 * The mark on a stack that is the account's copy of an example. The space before it
 * keeps it apart from the stack's name in the heading's text, as screen readers read it.
 */
export function ExampleBadge() {
  return (
    <>
      {' '}
      <span className="ml-1 align-middle px-2 py-0.5 rounded-full text-xs font-medium text-sky-200 bg-sky-500/15">
        Example
      </span>
    </>
  )
}

/**
 * Sets up an example in the account, or asks for it again, and opens its stack.
 * Asking again creates nothing but builds the copy's failed and stopped layers
 * again. A second click while a request runs is ignored, so a double click sends
 * one request.
 */
export function useSetUpExample() {
  const queryClient = useQueryClient()
  const router = useRouter()
  const pathname = usePathname()
  const running = useRef(false)
  const mutation = useMutation({
    mutationFn: (id: string) => exampleApi.setUp(id),
    onSuccess: (setup: ExampleSetup) => {
      // The stack page finds its example in this list; update it before going there.
      queryClient.setQueryData<Example[]>(['examples'], (examples) =>
        examples?.map((e) => (e.id === setup.example.id ? setup.example : e))
      )
      queryClient.invalidateQueries({ queryKey: ['workspaces'] })
      queryClient.invalidateQueries({ queryKey: ['workspace', setup.workspace.id] })
      queryClient.invalidateQueries({ queryKey: ['layers', setup.workspace.id] })
      const stackPage = `/dashboard/workspaces/${setup.workspace.id}`
      if (pathname !== stackPage) router.push(stackPage)
    },
    onSettled: () => {
      running.current = false
    },
  })
  const setUp = (id: string, options?: { onError?: (error: unknown) => void }) => {
    if (running.current) return
    running.current = true
    mutation.mutate(id, options)
  }
  return { setUp, isPending: mutation.isPending, error: mutation.error }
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
  const { setUp, isPending, error } = useSetUpExample()
  const example = examples?.[0]
  if (!example || example.workspace_id) return null
  return (
    <div className="flex flex-col items-stretch gap-2">
      <button
        type="button"
        onClick={() => {
          onError?.(null)
          setUp(example.id, { onError: (e) => onError?.(errorMessage(e)) })
        }}
        disabled={isPending}
        title={`${example.name}: a ready-made stack that builds itself from OpenStreetMap`}
        className={className}
      >
        {isPending ? (
          <Loader2 className="w-4 h-4 animate-spin" />
        ) : (
          <GraduationCap className="w-4 h-4" />
        )}
        {isPending ? 'Setting up the example …' : 'Set up the example'}
      </button>
      {error && !onError && <Notice tone="error">{errorMessage(error)}</Notice>}
    </div>
  )
}

/**
 * The example as a quick action on the overview: set it up, or open the account's
 * copy. It is the last card, and from lg to xl, where the others share a row, it has a
 * row of its own. A failure appears in a row of its own below the quick actions, so the
 * cards keep their height.
 */
export function ExampleQuickAction() {
  const { data: examples } = useExamples()
  const { setUp, isPending, error } = useSetUpExample()
  const example = examples?.[0]
  if (!example) return null

  const card =
    'group w-full text-left bg-gradient-to-br from-sky-600 to-sky-700 rounded-xl p-8 hover:from-sky-700 hover:to-sky-800 transition disabled:opacity-70 lg:col-span-2 xl:col-span-1'
  // Spans, not headings: the card is a button or a link, which may hold only phrasing content
  const body = (title: string, text: string, busy = false) => (
    <span className="flex items-center justify-between gap-4">
      <span>
        <span className="block text-xl font-bold text-white mb-2">{title}</span>
        <span className="block text-sky-100">{text}</span>
      </span>
      {busy ? (
        <Loader2 className="w-8 h-8 text-white animate-spin flex-shrink-0" />
      ) : (
        <GraduationCap className="w-8 h-8 text-white group-hover:scale-110 transition-transform flex-shrink-0" />
      )}
    </span>
  )

  if (example.workspace_id) {
    return (
      <Link href={`/dashboard/workspaces/${example.workspace_id}`} className={card}>
        {body('Open the example', `${example.name}: what its layers show and what to ask next`)}
      </Link>
    )
  }
  return (
    <>
      <button
        type="button"
        onClick={() => setUp(example.id)}
        disabled={isPending}
        className={card}
      >
        {body(
          isPending ? 'Setting up the example …' : 'Set up the example',
          `${example.name}: a ready-made stack with questions to ask`,
          isPending
        )}
      </button>
      {error && (
        <div className="lg:col-span-2 xl:col-span-3 lg:order-last">
          <Notice tone="error">{errorMessage(error)}</Notice>
        </div>
      )}
    </>
  )
}
