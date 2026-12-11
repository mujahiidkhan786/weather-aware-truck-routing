import { MapPinOff } from 'lucide-react'

export default function MapUnavailable() {
  return (
    <div className="flex h-full min-h-72 flex-col items-center justify-center gap-2 bg-slate-50 p-6 text-center">
      <MapPinOff aria-hidden className="h-8 w-8 text-slate-400" />
      <p className="font-semibold text-slate-700">Map unavailable</p>
      <p className="max-w-sm text-sm text-slate-500">
        Set <code className="rounded bg-slate-200 px-1">VITE_GEOAPIFY_API_KEY</code> in the project-root <code className="rounded bg-slate-200 px-1">.env</code> (a Geoapify key restricted to your site URL) and restart the dev server.
      </p>
    </div>
  )
}
