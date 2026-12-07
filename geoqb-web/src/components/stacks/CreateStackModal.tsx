'use client'

import { useState } from 'react'
import dynamic from 'next/dynamic'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Loader2 } from 'lucide-react'
import { Workspace, errorMessage, workspaceApi } from '@/lib/api'
import { LIMITS } from '@/lib/layerDefinition'
import { Field, Notice, buttonPrimary, buttonSecondary, inputClass } from '@/components/layers/ui'

const MapView = dynamic(() => import('@/components/MapView'), { ssr: false })

// Width of one hexagon (twice its edge), to make the resolution tangible. The uses are
// those of docs/CONCEPTS.md; the API accepts 7 to 10.
const RESOLUTIONS = [
  { value: 8, label: '8 · regions and small towns, cells ~920 m' },
  { value: 9, label: '9 · cities, cells ~350 m (default)' },
  { value: 10, label: '10 · neighborhoods, cells ~130 m' },
]

export default function CreateStackModal({
  onClose,
  onCreated,
}: {
  onClose: () => void
  onCreated: (stack: Workspace) => void
}) {
  const queryClient = useQueryClient()
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [lat, setLat] = useState('')
  const [lon, setLon] = useState('')
  const [radius, setRadius] = useState('5')
  const [resolution, setResolution] = useState(9)
  const [submitted, setSubmitted] = useState(false)

  const latNumber = Number(lat)
  const lonNumber = Number(lon)
  const radiusNumber = Number(radius)
  const centerOk =
    lat.trim() !== '' &&
    lon.trim() !== '' &&
    Number.isFinite(latNumber) &&
    Number.isFinite(lonNumber) &&
    Math.abs(latNumber) <= 90 &&
    Math.abs(lonNumber) <= 180
  const centerError =
    !centerOk && (submitted || lat.trim() !== '' || lon.trim() !== '')
      ? lat.trim() === '' && lon.trim() === ''
        ? 'Click the map to set the center, or type latitude and longitude.'
        : 'Latitude must be between -90 and 90, longitude between -180 and 180.'
      : null
  const radiusError =
    !radius.trim() || !Number.isFinite(radiusNumber) || radiusNumber <= 0
      ? 'Give a radius in kilometers.'
      : radiusNumber > LIMITS.radiusKmMax
        ? `The largest radius is ${LIMITS.radiusKmMax} km. Larger areas are too much for the public OpenStreetMap servers; use several stacks instead.`
        : null
  const nameError = submitted && !name.trim() ? 'Give the stack a name.' : null

  const create = useMutation({
    mutationFn: () =>
      workspaceApi.create({
        name: name.trim(),
        description: description.trim() || undefined,
        center_lat: latNumber,
        center_lon: lonNumber,
        radius_km: radiusNumber,
        resolution,
      }),
    onSuccess: (stack) => {
      queryClient.invalidateQueries({ queryKey: ['workspaces'] })
      onCreated(stack)
    },
  })

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    setSubmitted(true)
    if (!name.trim() || !centerOk || radiusError) return
    create.mutate()
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4">
      <div
        role="dialog"
        aria-label="New stack"
        className="bg-gray-800 border border-gray-700 rounded-xl p-6 max-w-2xl w-full max-h-[92vh] overflow-y-auto"
      >
        <h2 className="text-xl font-bold text-white">New stack</h2>
        <p className="text-sm text-gray-400 mt-1 mb-5">
          A stack is a set of layers for one area. The area and the grid are fixed here, so that all
          its layers cover the same ground and can be combined.
        </p>

        <form onSubmit={submit} className="space-y-4" noValidate>
          <Field label="Name" error={nameError}>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Learning places Erfurt"
              aria-label="Stack name"
              className={inputClass}
            />
          </Field>
          <Field label="Description (optional)">
            <input
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Which question is this stack for?"
              aria-label="Stack description"
              className={inputClass}
            />
          </Field>

          <Field
            label="Area"
            help="Click the map to set the center, then choose the radius. Layers load the square around it, at least 2 km beyond the circle, so that scores at the edge are not too low."
            error={centerError}
          >
            <MapView
              area={centerOk && !radiusError ? { lat: latNumber, lon: lonNumber, radiusKm: radiusNumber } : null}
              onPick={(pickedLat, pickedLon) => {
                setLat(pickedLat.toFixed(4))
                setLon(pickedLon.toFixed(4))
              }}
              className="h-64"
            />
            <div className="grid grid-cols-2 gap-3 mt-3">
              <input
                value={lat}
                onChange={(e) => setLat(e.target.value)}
                inputMode="decimal"
                placeholder="Latitude, e.g. 50.9787"
                aria-label="Latitude"
                className={inputClass}
              />
              <input
                value={lon}
                onChange={(e) => setLon(e.target.value)}
                inputMode="decimal"
                placeholder="Longitude, e.g. 11.0328"
                aria-label="Longitude"
                className={inputClass}
              />
            </div>
          </Field>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Field label={`Radius in km (at most ${LIMITS.radiusKmMax})`} error={radiusError}>
              <div className="flex items-center gap-2">
                <input
                  type="number"
                  min={0.5}
                  step={0.5}
                  value={radius}
                  onChange={(e) => setRadius(e.target.value)}
                  aria-label="Radius in kilometers"
                  className={`${inputClass} w-24`}
                />
                <span className="text-sm text-gray-400">km</span>
              </div>
            </Field>
            <Field label="Grid (H3 resolution)">
              <select
                value={resolution}
                onChange={(e) => setResolution(Number(e.target.value))}
                aria-label="H3 resolution"
                className={inputClass}
              >
                {RESOLUTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </Field>
          </div>
          <p className="text-xs text-gray-400">
            Area and grid cannot be changed later, because every layer is built for them.
          </p>

          {create.isError && <Notice tone="error">{errorMessage(create.error)}</Notice>}

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={onClose} className={buttonSecondary}>
              Cancel
            </button>
            <button type="submit" disabled={create.isPending} className={buttonPrimary}>
              {create.isPending && <Loader2 className="w-4 h-4 animate-spin" />}
              Create stack
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
