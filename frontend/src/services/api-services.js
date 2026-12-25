const API_ORIGIN = (import.meta.env?.VITE_API_ORIGIN || '').replace(/\/$/, '')
const API_BASE = `${API_ORIGIN}/v1/api`

export class ApiError extends Error {
  constructor(status, retryAfter = null) {
    super(`API request failed (${status})`)
    this.name = 'ApiError'
    this.status = status
    this.retryAfter = retryAfter
  }
}

// An optional API origin supports a frontend hosted separately from FastAPI.
export async function apiRequest(path, { method = 'GET', token, body, responseType = 'json', signal } = {}) {
  if (!path.startsWith('/') || path.startsWith('//')) throw new TypeError('API path must start with a single slash')
  const headers = { Accept: responseType === 'blob' ? 'image/svg+xml' : 'application/json' }
  if (token) headers.Authorization = `Bearer ${token}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'

  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
    ...(signal ? { signal } : {}),
  })
  if (!response.ok) {
    const error = new ApiError(response.status, response.headers.get('Retry-After'))
    error.detail = (await response.json().catch(() => ({}))).detail
    throw error
  }
  if (response.status === 204) return null
  return responseType === 'blob' ? response.blob() : response.json()
}

export async function uploadImage(tenantId, kind, file, token) {
  const url = API_BASE + '/tenants/' + encodeURIComponent(tenantId) + '/uploads/' + encodeURIComponent(kind) + '/image'
  const headers = { Authorization: 'Bearer ' + token, 'Content-Type': file.type, Accept: 'application/json' }
  const response = await fetch(url, { method: 'POST', headers, body: file })
  if (!response.ok) {
    const error = new ApiError(response.status)
    error.detail = (await response.json().catch(() => ({}))).detail
    throw error
  }
  return response.json()
}

export async function transferExcel(tenantId, kind, action, token, file) {
  const mime = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
  const url = API_BASE + '/tenants/' + encodeURIComponent(tenantId) + '/excel/' + kind
  const headers = { Authorization: 'Bearer ' + token }
  if (file) headers['Content-Type'] = mime
  const response = await fetch(url + (action === 'template' ? '?template=true' : ''), {
    method: file ? 'POST' : 'GET', headers, body: file,
  })
  if (!response.ok) {
    const error = new ApiError(response.status)
    error.detail = (await response.json().catch(() => ({}))).detail
    throw error
  }
  return file ? response.json() : response.blob()
}

export const api = {
  getMenu(slug) {
    return apiRequest(slug ? `/public/menus/${encodeURIComponent(slug)}` : '/public/menu')
  },
  register(data, token) {
    return apiRequest('/auth/register', { method: 'POST', body: data, token })
  },
  login(email, password, shopSlug) {
    return apiRequest('/auth/login', { method: 'POST', body: { email, password, ...(shopSlug ? { shop_slug: shopSlug } : {}) } })
  },
  listTenants(token) {
    return apiRequest('/tenants', { token })
  },
  getSystemConfig(tenantId, token) {
    return apiRequest(`/tenants/${encodeURIComponent(tenantId)}/system-config`, { token })
  },
  updateSystemConfig(tenantId, data, token) {
    return apiRequest(`/tenants/${encodeURIComponent(tenantId)}/system-config`, {
      method: 'PATCH', token, body: data,
    })
  },
  getCurrentUser(token) {
    return apiRequest('/auth/me', { token })
  },
  listPendingUsers(token) {
    return apiRequest('/admin/users/pending', { token })
  },
  approveUser(userId, token) {
    return apiRequest(`/admin/users/${encodeURIComponent(userId)}/approve`, { method: 'POST', token })
  },
  listBanners(tenantId, token) {
    return apiRequest(`/tenants/${encodeURIComponent(tenantId)}/banners`, { token })
  },
  listCategories(tenantId, token) {
    return apiRequest(`/tenants/${encodeURIComponent(tenantId)}/categories`, { token })
  },
  listMenuItems(tenantId, token) {
    return apiRequest(`/tenants/${encodeURIComponent(tenantId)}/menu-items`, { token })
  },
  listMembers(tenantId, token) {
    return apiRequest(`/tenants/${encodeURIComponent(tenantId)}/members`, { token })
  },
  createMemberAccount(tenantId, data, token) {
    return apiRequest(`/tenants/${encodeURIComponent(tenantId)}/members/accounts`, { method: 'POST', body: data, token })
  },
  updateTemplate(tenantId, displayTemplate, token) {
    return apiRequest(`/tenants/${encodeURIComponent(tenantId)}`, {
      method: 'PATCH', token, body: { display_template: displayTemplate },
    })
  },
  generateTenantExpiry(tenantId, expiry, token) {
    return apiRequest(`/tenants/${encodeURIComponent(tenantId)}/generate-expire`, {
      method: 'POST', token, body: typeof expiry === 'number' ? { months: expiry } : expiry,
    })
  },
  getQrCode(tenantId, token) {
    return apiRequest(`/tenants/${encodeURIComponent(tenantId)}/qr-code`, { token, responseType: 'blob' })
  },
}
