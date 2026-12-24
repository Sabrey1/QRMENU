const hostname = typeof window !== 'undefined' ? window.location.hostname.toLowerCase() : ''
const params = typeof window !== 'undefined' ? new URLSearchParams(window.location.search) : new URLSearchParams()

export const isLocal = ['localhost', '127.0.0.1', '[::1]'].includes(hostname)
export const isLandingHost = hostname === 'emenu.sabrey.xyz' || (isLocal && params.has('landing'))
export const shopHostSlug = !isLandingHost ? (hostname.match(/^([a-z0-9-]+)\.sabrey\.xyz$/)?.[1] || '') : ''

export function shopAdminUrl(slug, path = '/admin/banner') {
  if (isLocal) return path
  return `https://${slug}.sabrey.xyz${path}`
}
