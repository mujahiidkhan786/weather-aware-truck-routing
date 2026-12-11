import { Component } from 'react'

/** Last line of defence: a render error (or a lazy chunk that failed to load) shows a retry card instead of a blank page. */
export default class ErrorBoundary extends Component {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  componentDidCatch(error) {
    console.error(error)
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <div role="alert" className="mx-auto mt-16 max-w-md px-4 text-center">
        <div className="card p-6">
          <h1 className="text-lg font-semibold text-ink">Something went wrong</h1>
          <p className="mt-1 text-sm text-slate-600">The page hit an unexpected error. Reloading usually fixes it.</p>
          <button type="button" onClick={() => window.location.reload()} className="mt-4 rounded-xl bg-navy-900 px-4 py-2.5 text-sm font-semibold text-on-brand hover:bg-navy-800">Reload</button>
        </div>
      </div>
    )
  }
}
