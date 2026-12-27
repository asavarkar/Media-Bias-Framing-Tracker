import axios from 'axios'

const LIVE_URL = import.meta.env.VITE_API_URL || ''
// The free API server can take about a minute to wake up.
const api = axios.create({ baseURL: LIVE_URL, timeout: 90_000 })

// Saved results from the last pipeline run, published next to the site.
let snapshotRequest
function getSnapshot() {
  snapshotRequest ??= axios
    .get(`${import.meta.env.BASE_URL}snapshot.json`)
    // Vite's dev server answers a missing file with index.html, which is a string.
    .then(r => (typeof r.data === 'object' ? r.data : null))
    .catch(() => null)
  return snapshotRequest
}

/**
 * Shows saved results right away, then replaces them with live ones.
 * Returns a function that stops any further updates.
 */
function load({ path, params, fromSnapshot }, onData, onError = console.error) {
  let live = false
  let shown = false
  let cancelled = false

  const saved = getSnapshot().then(snapshot => {
    const data = snapshot && fromSnapshot(snapshot)
    if (data && !live && !cancelled) {
      shown = true
      onData(data)
    }
  })

  // On the published site with no API configured, the snapshot is all there is.
  const hasApi = LIVE_URL || import.meta.env.DEV
  const request = hasApi ? api.get(path, { params }) : Promise.reject(new Error('No API configured'))
  request
    .then(r => {
      live = true
      if (!cancelled) onData(r.data)
    })
    .catch(async error => {
      await saved
      if (!shown && !cancelled) onError(error)
    })

  return () => { cancelled = true }
}

export const loadSummary = (onData, onError) =>
  load({ path: '/api/summary', fromSnapshot: s => s.summary }, onData, onError)

export const loadTopics = (onData, onError) =>
  load({ path: '/api/topics', fromSnapshot: s => s.topics }, onData, onError)

export const loadFraming = (clusterId, onData, onError) =>
  load({
    path: '/api/framing',
    params: clusterId ? { cluster_id: clusterId } : {},
    fromSnapshot: s => s.framing[clusterId || 'all'],
  }, onData, onError)

export const loadStories = (onData, onError) =>
  load({
    path: '/api/stories',
    params: { min_divergence: 0 },
    fromSnapshot: s => s.stories,
  }, onData, onError)

export const loadOutlets = (onData, onError) =>
  load({ path: '/api/outlets', fromSnapshot: s => s.outlets }, onData, onError)

export const loadOutletArticles = (outletName, onData, onError) =>
  load({
    path: `/api/outlets/${encodeURIComponent(outletName)}/articles`,
    fromSnapshot: s => s.outlet_articles[outletName],
  }, onData, onError)
