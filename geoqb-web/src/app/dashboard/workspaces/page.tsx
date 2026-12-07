'use client'

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Plus, Search, Trash2, Layers as LayersIcon } from 'lucide-react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { workspaceApi } from '@/lib/api'
import CreateStackModal from '@/components/stacks/CreateStackModal'
import { Notice } from '@/components/layers/ui'
import { SetUpExampleButton, useExamples } from '@/components/examples/SetUpExample'

export default function WorkspacesPage() {
  const queryClient = useQueryClient()
  const [searchTerm, setSearchTerm] = useState('')
  const [showCreateModal, setShowCreateModal] = useState(false)
  const [exampleError, setExampleError] = useState<string | null>(null)
  const router = useRouter()

  const { data: workspaces, isLoading } = useQuery({
    queryKey: ['workspaces'],
    queryFn: workspaceApi.list,
  })

  const deleteMutation = useMutation({
    mutationFn: workspaceApi.delete,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['workspaces'] })
      // A deleted example can be set up again
      queryClient.invalidateQueries({ queryKey: ['examples'] })
    },
  })

  // The account's copy of an example is marked; without one, the example is offered
  const { data: examples } = useExamples()
  const exampleIds = new Set((examples ?? []).map((e) => e.workspace_id).filter(Boolean))
  const offerExample = examples !== undefined && examples.length > 0 && !examples[0].workspace_id

  const filteredWorkspaces = workspaces?.filter((ws) =>
    ws.name.toLowerCase().includes(searchTerm.toLowerCase())
  )

  return (
    <div className="max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between mb-8">
        <div>
          <h1 className="text-3xl font-bold text-white mb-2">Stacks</h1>
          <p className="text-gray-400">
            A stack is a set of layers for one area, the basis of every score and analysis
          </p>
        </div>
        <div className="mt-4 sm:mt-0 flex flex-wrap items-start gap-3">
          {workspaces && workspaces.length > 0 && (
            <SetUpExampleButton
              onError={setExampleError}
              className="inline-flex items-center gap-2 bg-gray-700 hover:bg-gray-600 text-white px-5 py-3 rounded-lg transition font-medium disabled:opacity-50"
            />
          )}
          <button
            onClick={() => setShowCreateModal(true)}
            className="inline-flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white px-6 py-3 rounded-lg transition font-medium"
          >
            <Plus className="w-5 h-5" />
            New stack
          </button>
        </div>
      </div>

      {exampleError && (
        <div className="mb-6">
          <Notice tone="error">{exampleError}</Notice>
        </div>
      )}

      {/* Search */}
      <div className="mb-6">
        <div className="relative">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
          <input
            type="text"
            placeholder="Search stacks..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-12 pr-4 py-3 bg-gray-800/50 border border-gray-700 rounded-lg text-white placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
          />
        </div>
      </div>

      {/* Workspaces Grid */}
      {isLoading ? (
        <div className="flex items-center justify-center py-12">
          <div className="animate-spin rounded-full h-8 w-8 border-t-2 border-b-2 border-blue-500"></div>
        </div>
      ) : filteredWorkspaces && filteredWorkspaces.length > 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {filteredWorkspaces.map((workspace) => (
            <div
              key={workspace.id}
              className="bg-gray-800/50 backdrop-blur-sm border border-gray-700 rounded-xl p-6 hover:border-blue-500/50 transition group"
            >
              <div className="flex items-start justify-between mb-4">
                <Link
                  href={`/dashboard/workspaces/${workspace.id}`}
                  className="flex-1"
                >
                  <h3 className="text-xl font-semibold text-white group-hover:text-blue-400 transition mb-2">
                    {workspace.name}
                    {exampleIds.has(workspace.id) && (
                      <span className="ml-2 align-middle px-2 py-0.5 rounded-full text-xs font-medium text-sky-200 bg-sky-500/15">
                        Example
                      </span>
                    )}
                  </h3>
                  {workspace.description && (
                    <p className="text-sm text-gray-400 line-clamp-2">
                      {workspace.description}
                    </p>
                  )}
                </Link>
                <button
                  onClick={() => {
                    const question = exampleIds.has(workspace.id)
                      ? 'Delete the example stack and its layers? You can set it up again at any time.'
                      : 'Are you sure you want to delete this stack and all its layers?'
                    if (confirm(question)) {
                      deleteMutation.mutate(workspace.id)
                    }
                  }}
                  className="text-gray-400 hover:text-red-400 transition"
                >
                  <Trash2 className="w-5 h-5" />
                </button>
              </div>

              <div className="flex items-center justify-between pt-4 border-t border-gray-700">
                <div className="flex items-center gap-2 text-sm text-gray-400">
                  <LayersIcon className="w-4 h-4" />
                  <span>
                    {workspace.layer_count} layers
                    {workspace.radius_km != null ? ` · ${workspace.radius_km} km radius` : ' · no area'}
                  </span>
                </div>
                <Link
                  href={`/dashboard/workspaces/${workspace.id}`}
                  className="text-blue-400 hover:text-blue-300 text-sm font-medium"
                >
                  Open →
                </Link>
              </div>

              <p className="text-xs text-gray-500 mt-3">
                Updated {new Date(workspace.updated_at).toLocaleDateString()}
              </p>
            </div>
          ))}
        </div>
      ) : (
        <div className="text-center py-16 bg-gray-800/50 backdrop-blur-sm border border-gray-700 rounded-xl">
          <LayersIcon className="w-16 h-16 text-gray-600 mx-auto mb-4" />
          <h3 className="text-lg font-semibold text-gray-400 mb-2">
            {searchTerm ? 'No stacks found' : 'No stacks yet'}
          </h3>
          <p className="text-gray-500 mb-6">
            {searchTerm
              ? 'Try a different search term'
              : 'Create your first stack: choose an area, then add layers from the library.'}
            {!searchTerm && offerExample && ' Or set up the example to start from a ready-made one.'}
          </p>
          {!searchTerm && (
            <div className="flex flex-wrap items-start justify-center gap-3">
              <button
                onClick={() => setShowCreateModal(true)}
                className="inline-flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white px-6 py-3 rounded-lg transition font-medium"
              >
                <Plus className="w-5 h-5" />
                Create stack
              </button>
              <SetUpExampleButton className="inline-flex items-center gap-2 bg-gray-700 hover:bg-gray-600 text-white px-6 py-3 rounded-lg transition font-medium disabled:opacity-50" />
            </div>
          )}
        </div>
      )}

      {showCreateModal && (
        <CreateStackModal
          onClose={() => setShowCreateModal(false)}
          onCreated={(stack) => router.push(`/dashboard/workspaces/${stack.id}`)}
        />
      )}
    </div>
  )
}
