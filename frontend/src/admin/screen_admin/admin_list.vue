<script setup>
import { computed, inject, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, apiRequest, ApiError, transferExcel, uploadImage } from '../../services/api-services'
import { adminToken, adminUser } from '../../services/admin-session'
import categoryTemplate from '../../assets/templates/categories-template.xlsx?url'
import menuItemTemplate from '../../assets/templates/menu-items-template.xlsx?url'

const props = defineProps({ kind: { type: String, required: true } })
const openActions = ref(null)
const actionsPosition = ref({})
const actionTrigger = ref(null)
function toggleActions(row, event) {
  actionTrigger.value = event.currentTarget
  const rect = event.currentTarget.getBoundingClientRect()
  actionsPosition.value = {
    left: Math.max(8, Math.min(rect.right - 144, window.innerWidth - 152)) + 'px',
    top: Math.max(8, rect.bottom + 120 > window.innerHeight ? rect.top - 116 : rect.bottom + 6) + 'px',
  }
  openActions.value = openActions.value === row.id ? null : row.id
}
function closeActions() { openActions.value = null }
function closeOutsideActions(event) {
  if (!event.target.closest('.row-actions, .mobile-action-popup')) openActions.value = null
}
onMounted(() => {
  document.addEventListener('click', closeOutsideActions)
  window.addEventListener('scroll', closeActions, true)
  window.addEventListener('resize', closeActions)
})
onUnmounted(() => {
  document.removeEventListener('click', closeOutsideActions)
  window.removeEventListener('scroll', closeActions, true)
  window.removeEventListener('resize', closeActions)
})
const { t } = useI18n()
const { tenants, selectedTenantId, loadingTenants, tenantError, loadTenants, signOut } = inject('adminContext')
const selectedTenant = computed(() => tenants.value.find(tenant => String(tenant.id) === String(selectedTenantId.value)))
const definitions = {
  banners: { title: 'adminBanners', description: 'adminBannersHelp', fetch: api.listBanners, columns: [['image_url', 'adminImage', 'image'], ['alt_text', 'adminDescription'], ['sort_order', 'adminOrder'], ['is_active', 'adminStatus', 'status']] },
  categories: { title: 'adminCategories', description: 'adminCategoriesHelp', fetch: api.listCategories, columns: [['name', 'adminName'], ['description', 'adminDescription'], ['sort_order', 'adminOrder'], ['is_active', 'adminStatus', 'status']] },
  items: { title: 'adminItems', description: 'adminItemsHelp', fetch: api.listMenuItems, columns: [['image_url', 'adminImage', 'image'], ['name', 'adminName'], ['category_id', 'itemCategory'], ['price', 'adminPrice', 'currencyPrice'], ['is_available', 'adminAvailable', 'status'], ['is_active', 'adminStatus', 'status']] },
  shops: { title: 'adminShops', description: 'adminShopsHelp', columns: [['name', 'adminName'], ['slug', 'adminSlug'], ['currency_code', 'adminCurrency'], ['display_template', 'displayTemplate'], ['plan', 'adminPlan', 'plan'], ['access_status', 'adminAccessStatus', 'accessStatus'], ['is_published', 'adminPublished', 'status']] },
  members: { title: 'adminMembers', description: 'adminMembersHelp', fetch: api.listMembers, columns: [['name', 'adminName'], ['email', 'email'], ['role', 'adminRole'], ['created_at', 'adminJoined', 'date']] },
  account: { title: 'adminAccount', description: 'adminAccountHelp', columns: [['name', 'adminName'], ['email', 'email'], ['is_active', 'adminStatus', 'status'], ['created_at', 'adminJoined', 'date']] },
}
const definition = computed(() => definitions[props.kind])
const rows = ref([])
const categories = ref([])
const loading = ref(false)
const error = ref('')
const attempt = ref(0)
const displayRows = computed(() => props.kind === 'shops' ? tenants.value : props.kind === 'account' ? (adminUser.value ? [adminUser.value] : []) : rows.value)
const currentMemberRole = computed(() => props.kind === 'members'
  ? rows.value.find(member => member.user_id === adminUser.value?.id)?.role
  : null)
const canDeleteRows = computed(() => props.kind !== 'members' || adminUser.value?.role === 'developer' || currentMemberRole.value === 'owner')
const categoryNames = computed(() => new Map(categories.value.map(category => [String(category.id), category.name])))
const query = ref('')
const searchable = computed(() => ['members', 'shops', 'items', 'categories'].includes(props.kind))
const filteredRows = computed(() => {
  const term = query.value.trim().normalize().toLowerCase()
  if (!term || !searchable.value) return displayRows.value
  return displayRows.value.filter(row => {
    const values = definition.value.columns
      .filter(([, , type]) => type !== 'image')
      .map(([key, , type]) => format(row[key], type, key, row))
    if (props.kind === 'items') values.push(row.description)
    return values.some(value => String(value ?? '').normalize().toLowerCase().includes(term))
  })
})
watch([() => props.kind, selectedTenantId], () => { query.value = ''; openActions.value = null })
watch(query, () => { openActions.value = null })
const displayLoading = computed(() => props.kind === 'shops' ? loadingTenants.value : loading.value)
const displayError = computed(() => props.kind === 'shops' ? tenantError.value : error.value)
function retry() { if (props.kind === 'shops' || tenantError.value) loadTenants(); else attempt.value++ }
watch([() => props.kind, selectedTenantId, attempt], async ([kind, tenantId], _old, onCleanup) => {
  let active = true
  onCleanup(() => { active = false })
  rows.value = []
  categories.value = []
  error.value = ''
  const fetchRows = definitions[kind].fetch
  if (!fetchRows || !tenantId) { loading.value = false; return }
  loading.value = true
  try {
    const [result, categoryResult] = await Promise.all([
      fetchRows(tenantId, adminToken.value),
      kind === 'items' ? api.listCategories(tenantId, adminToken.value) : Promise.resolve([])
    ])
    if (active) {
      rows.value = kind === 'members' ? result.map(member =>
        member.name == null && member.user_id === adminUser.value?.id
          ? { ...member, name: adminUser.value.name }
          : member
      ) : result
      categories.value = categoryResult
    }
  } catch (cause) {
    if (!active) return
    if (cause instanceof ApiError && cause.status === 401) { signOut(); return }
    error.value = cause instanceof ApiError && cause.status === 403 ? 'adminNoPermission' : 'adminLoadError'
  } finally { if (active) loading.value = false }
}, { immediate: true })
const dialog = ref(null)
const fileInput = ref(null)
const transferring = ref(false)
const excelMessage = ref('')
async function excel(action, file) {
  if (transferring.value || (action === 'import' && !file)) return
  transferring.value = true
  excelMessage.value = ''
  const kind = props.kind === 'items' ? 'menu-items' : 'categories'
  try {
    if (action === 'export') {
      const tenantId = selectedTenantId.value
      const token = adminToken.value
      const { exportCategories, exportMenuItems } = await import('../../services/excel-export')
      if (kind === 'menu-items') {
        const [items, categories] = await Promise.all([
          api.listMenuItems(tenantId, token),
          api.listCategories(tenantId, token),
        ])
        await exportMenuItems(items, categories)
      } else {
        await exportCategories(await api.listCategories(tenantId, token))
      }
    } else if (file) {
      const result = await transferExcel(selectedTenantId.value, kind, action, adminToken.value, file)
      excelMessage.value = t('excelImported', { count: result.count })
      retry()
    }
  } catch (cause) {
    if (cause.status === 401) signOut()
    else excelMessage.value = typeof cause.detail === 'string' ? cause.detail : t('adminLoadError')
  } finally {
    transferring.value = false
    if (fileInput.value) fileInput.value.value = ''
  }
}
const editor = ref(null)
const categoryHint = ref('chooseCategory')
const editingId = ref(null)
const saving = ref(false)
const message = ref('')
const expiryMessage = ref('')
const expiryBusy = ref(false)
const imageMode = ref('upload')
const imageUploading = ref(false)
const imageError = ref('')
const editable = computed(() => props.kind !== 'account')
const memberLimitReached = computed(() => props.kind === 'members' && !selectedTenant.value?.never_expires && !['monthly', 'forever'].includes(selectedTenant.value?.plan) && displayRows.value.length >= 3)
const addLabel = computed(() => ({
  banners: 'adminAddBanner',
  categories: 'adminAddCategory',
  items: 'adminAddItem',
  shops: 'adminAddShop',
  members: 'adminAddMember',
}[props.kind] || 'adminAdd'))
const fields = computed(() => {
  if (props.kind === 'members') {
    return [['name', 'adminName'], ['email', 'email'], ['password', 'password'], ['role', 'adminRole']]
  }
  const columns = definition.value.columns.filter(([key]) => !['created_at', 'access_status', 'plan'].includes(key))
  return props.kind === 'items' ? [...columns, ['currency', 'adminCurrency'], ['currency_symbol', 'adminCurrencySymbol'], ['description', 'adminDescription'], ['sort_order', 'adminOrder']] : columns
})
async function startEdit(row = {}) {
  openActions.value = null
  message.value = ''
  imageError.value = ''
  imageUploading.value = false
  imageMode.value = ['banners', 'items'].includes(props.kind) && row.image_url ? 'url' : 'upload'
  editingId.value = row.id || null
  const itemCurrency = selectedTenant.value?.currency_code || 'KHR'
  const defaults = { currency_code: 'KHR', currency: itemCurrency, currency_symbol: { KHR: '\u17db', USD: '$' }[itemCurrency] || itemCurrency, display_template: 'default_template', role: 'member', sort_order: 0 }
  editor.value = Object.fromEntries(fields.value.map(([key,,type]) => [key, row[key] ?? defaults[key] ?? (type === 'status' ? true : '')]))
  await nextTick()
  dialog.value.showModal()
  if (props.kind !== 'items') return
  const form = editor.value
  categories.value = []
  categoryHint.value = 'adminLoading'
  try {
    const result = await api.listCategories(selectedTenantId.value, adminToken.value)
    if (editor.value !== form) return
    categories.value = result
    categoryHint.value = result.length ? 'chooseCategory' : 'createCategoryFirst'
  } catch (cause) {
    if (editor.value !== form) return
    if (cause.status === 401) signOut()
    else categoryHint.value = 'adminLoadError'
  }
}
function updateItemCurrency(currency) {
  if (editor.value) editor.value.currency_symbol = { KHR: '\u17db', USD: '$' }[currency] || currency
}
async function uploadEditorImage(event) {
  const file = event.target.files?.[0]
  if (!file || imageUploading.value) return
  imageError.value = ''
  if (!['image/jpeg', 'image/png', 'image/webp', 'image/gif'].includes(file.type)) {
    imageError.value = 'uploadImageError'
    event.target.value = ''
    return
  }
  imageUploading.value = true
  const form = editor.value
  try {
    const result = await uploadImage(selectedTenantId.value, props.kind, file, adminToken.value)
    if (editor.value === form) form.image_url = result.url
  } catch (cause) {
    if (editor.value !== form) return
    if (cause.status === 401) signOut()
    else imageError.value = 'uploadImageError'
  } finally {
    imageUploading.value = false
    event.target.value = ''
  }
}
async function mutate(rowToDelete) {
  openActions.value = null
  if (saving.value) return
  const kind = props.kind
  if (rowToDelete && !window.confirm(t(kind === 'shops' ? 'deleteShopPrompt' : 'deletePrompt') + ' ' + (rowToDelete.name || '#' + rowToDelete.id))) return
  saving.value = true
  message.value = ''
  try {
    const id = rowToDelete?.id || editingId.value
    const resource = kind === 'items' ? 'menu-items' : kind
    const base = kind === 'shops' ? '/tenants' : '/tenants/' + selectedTenantId.value + '/' + resource
    const body = rowToDelete ? undefined : { ...editor.value }
    if (body && !id && ['categories', 'items', 'members'].includes(kind)) body.tenant_id = Number(selectedTenantId.value)
    if (body && kind === 'shops' && !body.slug) delete body.slug
    if (body && kind === 'members' && id && body.password === '') delete body.password
    if (kind === 'members' && !id) {
      await api.createMemberAccount(selectedTenantId.value, body, adminToken.value)
    } else {
      await apiRequest(base + (id ? '/' + id : ''), { method: rowToDelete ? 'DELETE' : id ? 'PATCH' : 'POST', token: adminToken.value, body })
    }
    dialog.value.close()
    editingId.value = null
    retry()
  } catch (cause) {
    const detail = typeof cause.detail === 'string' ? cause.detail : ''
    if (cause.status === 401) signOut()
    else if (detail.startsWith('Shop limit reached')) message.value = t('shopLimitReached', { count: 2 })
    else if (detail.startsWith('Shop member limit reached')) message.value = t('memberLimitReached', { count: 3 })
    else if (detail === 'Email is already registered') message.value = t('emailAlreadyRegistered')
    else message.value = t(cause.status === 403 ? 'adminNoPermission' : 'adminWriteError')
  } finally { saving.value = false }
}
async function generateExpiry(row) {
  closeActions()
  expiryMessage.value = ''
  if (expiryBusy.value || !window.confirm(t('generateExpirePrompt', { name: row.name, months: 1 }))) return
  expiryBusy.value = true
  try {
    const updated = await api.generateTenantExpiry(row.id, 1, adminToken.value)
    tenants.value = tenants.value.map(tenant => tenant.id === updated.id ? updated : tenant)
    expiryMessage.value = t('generateExpireSuccess', { date: new Date(updated.paid_until).toLocaleDateString() })
  } catch (cause) {
    if (cause.status === 401) signOut()
    else expiryMessage.value = t(cause.status === 403 ? 'adminNoPermission' : 'adminWriteError')
  } finally {
    expiryBusy.value = false
  }
}
function format(value, type, key, row) {
  if (props.kind === 'items' && key === 'category_id') {
    return categoryNames.value.get(String(value)) || '—'
  }
  if (type === 'status') return t(value ? 'adminYes' : 'adminNo')
  if (type === 'accessStatus') return t(value === 'active' ? 'adminActive' : 'adminExpired')
  if (type === 'plan') return t({ trial: 'planTrial', monthly: 'planMonthly', forever: 'planForever' }[value] || 'planTrial')
  if (type === 'currencyPrice') return `${row?.currency_symbol || row?.currency || ''} ${value}`.trim()
  if (type === 'date' && value) return new Date(value).toLocaleDateString()
  return value === null || value === undefined || value === '' ? '—' : value
}
</script>

<template>
  <section class="list-page">
    <p v-if="message && !editor" role="alert">{{ message }}</p>
    <dialog ref="dialog" aria-labelledby="editor-heading" @cancel="saving && $event.preventDefault()" @close="editor = null; message = ''; imageError = ''; imageUploading = false">
      <header class="editor-head"><h2 id="editor-heading">{{ $t(editingId ? 'adminEdit' : 'adminAdd') }} · {{ $t(definition.title) }}</h2></header>
      <p v-if="message" role="alert">{{ message }}</p>
    <form v-if="editor" class="editor" @submit.prevent="mutate()">
      <template v-for="[key,label,type] in fields" :key="key">
        <div v-if="['banners', 'items'].includes(kind) && key === 'image_url'" class="wide image-field">
          <span class="field-label">{{ $t(label) }}</span>
          <p v-if="kind === 'banners'" class="image-hint">Recommended size: 1200 × 400 px (wide landscape image).</p>
          <div class="image-mode" role="group" :aria-label="$t('adminImageSource')">
            <button type="button" :class="{ active: imageMode === 'upload' }" :aria-pressed="imageMode === 'upload'" @click="imageMode = 'upload'">{{ $t('uploadImage') }}</button>
            <button type="button" :class="{ active: imageMode === 'url' }" :aria-pressed="imageMode === 'url'" @click="imageMode = 'url'">{{ $t('imageUrl') }}</button>
          </div>
          <input v-if="imageMode === 'upload'" type="file" accept="image/jpeg,image/png,image/webp,image/gif" :disabled="imageUploading" @change="uploadEditorImage">
          <input v-else v-model="editor.image_url" type="url" placeholder="https://example.com/banner.jpg" required>
          <p v-if="imageUploading" role="status">{{ $t('uploadingImage') }}</p>
          <p v-if="imageError" class="image-error" role="alert">{{ $t(imageError) }}</p>
          <img v-if="editor.image_url" class="image-preview" :src="editor.image_url" :alt="$t('adminImage')">
        </div>
        <label v-else :class="{ wide: ['name', 'description', 'image_url', 'alt_text'].includes(key), toggle: type === 'status' }">{{ $t(key === 'category_id' ? 'itemCategory' : label) }}
          <input v-if="type === 'status'" v-model="editor[key]" type="checkbox">
          <select v-else-if="key === 'category_id'" v-model="editor.category_id" required :disabled="!categories.length">
            <option disabled value="">{{ $t(categoryHint) }}</option>
            <option v-for="category in categories" :key="category.id" :value="category.id">{{ category.name }}</option>
          </select>
          <textarea v-else-if="key === 'description'" v-model="editor[key]" rows="3" maxlength="500"></textarea>
          <select v-else-if="key === 'role'" v-model="editor[key]"><option>admin</option><option>member</option></select>
          <select v-else-if="key === 'currency'" v-model="editor.currency" @change="updateItemCurrency(editor.currency)"><option value="KHR">KHR</option><option value="USD">USD</option></select>
          <select v-else-if="key === 'display_template'" v-model="editor.display_template" required>
            <option value="default_template">{{ $t('defaultTemplate') }}</option>
            <option value="cosmetic_template">{{ $t('cosmeticTemplate') }}</option>
            <option value="cambodia_template">{{ $t('cambodiaTemplate') }}</option>
          </select>
          <input v-else v-model="editor[key]" :type="key === 'password' ? 'password' : ['sort_order','user_id','category_id','price'].includes(key) ? 'number' : key === 'image_url' ? 'url' : 'text'" :autocomplete="key === 'password' ? 'new-password' : undefined" :minlength="key === 'password' ? 8 : undefined" :step="key === 'price' ? '0.01' : '1'" :placeholder="key === 'password' && editingId ? $t('keepPasswordPlaceholder') : undefined" :required="['name','email','user_id','price','category_id','currency_code','currency','currency_symbol','display_template'].includes(key) || (key === 'password' && !editingId) || (kind === 'banners' && key === 'image_url')">
        </label>
      </template>
      <footer class="editor-actions">
        <button type="button" :disabled="saving" @click="dialog.close()">{{ $t('adminCancel') }}</button>
        <button class="save" :disabled="saving || imageUploading || (kind === 'items' && !categories.length) || (kind === 'banners' && !editor.image_url)">{{ $t(saving ? 'pleaseWait' : 'adminSave') }}</button>
      </footer>
    </form>
    </dialog>
    <div v-if="['categories','items'].includes(kind) && selectedTenantId" class="excel-tools">
      <button type="button" class="excel-action import" :disabled="transferring" @click="fileInput.click()">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5"/></svg>
        {{ $t('excelImport') }}
      </button>
      <button type="button" class="excel-action" :disabled="transferring" @click="excel('export')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v13m-5-5 5 5 5-5M4 15v5h16v-5"/></svg>
        {{ $t('excelExport') }}
      </button>
      <a class="excel-action template" :href="kind === 'items' ? menuItemTemplate : categoryTemplate" :download="kind === 'items' ? 'menu-items-template.xlsx' : 'categories-template.xlsx'" @click="excelMessage = ''">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3h10l4 4v14H5zM14 3v5h5M8 12h8m-8 4h8m-4-4v7"/></svg>
        {{ $t('excelTemplate') }}
      </a>
      <input ref="fileInput" type="file" accept=".xlsx" hidden @change="excel('import', $event.target.files[0])">
      <span role="status">{{ transferring ? $t('pleaseWait') : excelMessage }}</span>
    </div>
    <div class="list-card">
      <div class="list-heading"><h1>{{ $t(definition.title) }}</h1><span v-if="!displayLoading && !displayError" class="count">{{ filteredRows.length }}</span><button v-if="editable && !displayError && !memberLimitReached && (kind === 'shops' || selectedTenantId)" @click="startEdit()">{{ $t(addLabel) }}</button></div>
      <p v-if="kind === 'banners'" class="image-size-note">Recommended size: 1200 × 400 px (wide landscape image).</p>
      <p v-if="kind === 'shops' && expiryMessage" class="expiry-message" role="status">{{ expiryMessage }}</p>
      <div v-if="searchable && (kind === 'shops' || selectedTenantId)" class="list-search">
        <input v-model="query" type="search" :aria-label="$t('adminSearchList', { list: $t(definition.title) })" :placeholder="$t('adminSearchList', { list: $t(definition.title) })">
      </div>
      <div v-if="displayLoading || (definition.fetch && loadingTenants)" class="state" role="status">{{ $t('adminLoading') }}</div>
      <div v-else-if="displayError || (definition.fetch && tenantError)" class="state" role="alert"><p>{{ $t(displayError || tenantError) }}</p><button type="button" @click="retry">{{ $t('tryAgain') }}</button></div>
      <div v-else-if="definition.fetch && !selectedTenantId" class="state">{{ $t('adminNoShops') }}</div>
      <div v-else-if="!displayRows.length" class="state">{{ $t('adminEmpty') }}</div>
      <div v-else-if="!filteredRows.length" class="state" role="status">{{ $t('noResults', { query: query.trim() }) }}</div>
      <div v-else class="table-wrap"><table><thead><tr><th v-for="column in definition.columns" :key="column[0]" :class="{ 'category-mobile-hidden': kind === 'categories' && ['description', 'sort_order'].includes(column[0]) }" scope="col">{{ $t(column[1]) }}</th><th v-if="editable"></th></tr></thead><tbody><tr v-for="row in filteredRows" :key="row.id"><td v-for="column in definition.columns" :key="column[0]" :class="{ 'category-mobile-hidden': kind === 'categories' && ['description', 'sort_order'].includes(column[0]) }">
        <img v-if="column[2] === 'image' && row[column[0]]" class="thumbnail" :src="row[column[0]]" :alt="row.alt_text || row.name || ''" loading="lazy" />
        <span v-else-if="column[2] === 'accessStatus'" class="badge" :class="{ muted: row[column[0]] === 'expired' }">{{ format(row[column[0]], column[2]) }}</span>
        <span v-else-if="column[2] === 'plan'" class="badge" :class="'plan-' + row[column[0]]">{{ format(row[column[0]], column[2]) }}</span>
        <span v-else-if="column[2] === 'status'" class="badge" :class="{ muted: !row[column[0]] }">{{ format(row[column[0]], column[2]) }}</span>
        <span v-else>{{ format(row[column[0]], column[2], column[0], row) }}</span>
      </td><td v-if="editable" class="action-cell">
        <div v-if="row.role !== 'owner'" class="row-actions" @keydown.esc="openActions = null; $event.currentTarget.querySelector('.actions-toggle').focus()">
          <button type="button" class="actions-toggle" :aria-label="$t('adminRowActions', { name: row.name || row.alt_text || row.id })" :aria-expanded="openActions === row.id" @click="toggleActions(row, $event)">
            <svg width="20" height="20" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><circle cx="10" cy="4" r="1.75"/><circle cx="10" cy="10" r="1.75"/><circle cx="10" cy="16" r="1.75"/></svg>
          </button>
          <div class="action-options">
            <button :disabled="saving" @click="startEdit(row)">{{ $t('adminEdit') }}</button>
            <button v-if="kind === 'shops' && adminUser?.role === 'developer' && !row.never_expires" :disabled="expiryBusy" @click="generateExpiry(row)">{{ $t('generateExpire') }}</button>
            <button v-if="canDeleteRows" class="delete-button" :disabled="saving" @click="mutate(row)">{{ $t('adminDelete') }}</button>
          </div>
          <Teleport to="body">
            <div v-if="openActions === row.id" class="mobile-action-popup" :style="actionsPosition" @keydown.esc="closeActions(); actionTrigger?.focus()">
              <button type="button" :disabled="saving" @click="startEdit(row)">
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 5 4 4M4 20l4-1L20 7l-4-4L4 15z"/></svg>
                {{ $t('adminEdit') }}
              </button>
              <button v-if="kind === 'shops' && adminUser?.role === 'developer' && !row.never_expires" type="button" :disabled="expiryBusy" @click="generateExpiry(row)">
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 7v5l3 2m5-2a8 8 0 1 1-2.3-5.7M17 3v4h4"/></svg>
                {{ $t('generateExpire') }}
              </button>
              <button v-if="canDeleteRows" type="button" class="popup-delete" :disabled="saving" @click="mutate(row)">
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7"/></svg>
                {{ $t('adminDelete') }}
              </button>
            </div>
          </Teleport>
        </div>
      </td></tr></tbody></table></div>
    </div>
  </section>
</template>

<style scoped>
.actions-toggle { display:none; }
.action-options { display:flex; gap:4px; }
.mobile-action-popup { display:none; }
@media (max-width:760px) {
  .table-wrap table:has(.thumbnail) { min-width:620px; }
  .table-wrap td { overflow-wrap:normal; }
  .table-wrap table:has(.thumbnail) td:nth-child(2) { min-width:140px; }
  .mobile-action-popup { display:grid; position:fixed; z-index:100; width:144px; padding:5px; border:1px solid #dce6df; border-radius:12px; background:white; box-shadow:0 8px 28px #183a2929; }
  .mobile-action-popup button { display:flex; align-items:center; gap:10px; min-height:44px; padding:10px; border:0; border-radius:7px; background:transparent; color:#244e34; font:inherit; font-size:.875rem; text-align:left; cursor:pointer; }
  .mobile-action-popup button:hover { background:#edf5ef; }
  .mobile-action-popup .popup-delete { color:#b12c38; }
  .mobile-action-popup .popup-delete:hover { background:#fff1f2; }
.expiry-message { margin: 14px 22px; color: #285a42; font-size: .875rem; }
  .mobile-action-popup svg { width:18px; height:18px; fill:none; stroke:currentColor; stroke-width:1.7; stroke-linecap:round; stroke-linejoin:round; }
  :global(:root[data-theme='dark']) .mobile-action-popup { background:#18211b; border-color:#425449; }
  :global(:root[data-theme='dark']) .mobile-action-popup button { color:#d9e9dd; }
  .category-mobile-hidden { display:none; }
  .action-cell { position:sticky; right:0; background:inherit; padding:6px 8px; }
  tbody tr { background:var(--action-row-bg, white); }
  :global(:root[data-theme='dark']) .action-cell { background:#18211b; }
  .row-actions { display:grid; justify-items:end; gap:4px; }
  .row-actions .actions-toggle { display:grid; place-items:center; width:44px; height:44px; padding:0; background:transparent; border-color:transparent; color:inherit; }
  .actions-toggle[aria-expanded="true"] { outline:1px solid #86a791; }
  .action-options { display:none; }
  .action-options.expanded { display:grid; position:fixed; z-index:30; width:144px; padding:6px; gap:4px; border:1px solid #d6e2d9; border-radius:12px; background:white; box-shadow:0 8px 28px #183a2933; }
  .action-options button { min-height:44px; text-align:left; padding:10px 12px; }
  :global(:root[data-theme='dark']) .action-options.expanded { background:#18211b; border-color:#425449; }
}
.list-search { padding:12px 22px; }
.list-search input { width:min(100%, 24rem); padding:10px 14px; border:1px solid #bacbbf; border-radius:8px; background:transparent; color:inherit; font:inherit; }
.list-search input:focus-visible { outline:2px solid #55966b; outline-offset:2px; }
.excel-tools { display:flex; flex-wrap:wrap; align-items:center; gap:8px; margin-bottom:14px; }
.excel-tools .excel-action {
  display:inline-flex; align-items:center; justify-content:center; gap:8px;
  min-height:44px; padding:8px 15px; border:1px solid #b5caba; border-radius:9px;
  background:#fff; color:#244e34; font:inherit; font-size:.875rem; font-weight:600;
  text-decoration:none; cursor:pointer;
}
.excel-tools .import { background:#285a42; border-color:#285a42; color:white; }
.excel-tools .template { background:#edf5ef; border-color:transparent; }
.excel-action svg { width:18px; height:18px; flex:none; fill:none; stroke:currentColor; stroke-width:1.7; stroke-linecap:round; stroke-linejoin:round; }
.excel-tools .excel-action:hover:not(:disabled) { background:#e0ede3; border-color:#86a791; }
.excel-tools .import:hover:not(:disabled) { background:#1d4531; }
.excel-action:focus-visible { outline:3px solid #55966b; outline-offset:3px; }
.excel-tools .excel-action:disabled { opacity:.55; cursor:wait; }
.excel-tools [role="status"]:not(:empty) { flex-basis:100%; font-size:.875rem; }
@media (max-width:480px) {
  .excel-tools .excel-action { flex:1 1 8rem; }
  .excel-tools .template { flex-basis:100%; }
}
dialog { width:min(580px,calc(100% - 28px)); max-height:90dvh; margin:auto; padding:0; border:0; border-radius:20px; background:#fff; color:#20382a; box-shadow:0 24px 90px #102b2455; }
dialog::backdrop { background:rgb(12 29 22 / 55%); backdrop-filter:blur(3px); }
.editor-head { padding:24px 28px; background:#193b2b; color:#fff; }
.editor-head h2 { margin:0; font-size:1.4rem; font-weight:650; }
dialog > p { margin:16px 28px 0; color:#913e30; }
.editor { display:grid; gap:16px; grid-template-columns:repeat(2,minmax(0,1fr)); padding:24px 28px 0; }
.editor label, .editor .image-field { display:grid; align-content:start; gap:7px; color:#395344; font-size:.875rem; font-weight:600; }
.editor .wide,.editor-actions { grid-column:1/-1; }
.editor .image-mode { display:flex; gap:4px; width:fit-content; padding:3px; border:1px solid #bacbbf; border-radius:9px; background:#f1f6f1; }
.editor .image-mode button { padding:7px 14px; border:0; border-radius:6px; background:transparent; color:#395344; font-weight:600; }
.editor .image-mode button.active { background:#285a42; color:#fff; }
.editor .image-mode button:disabled { opacity:.6; cursor:wait; }
.editor .image-preview { display:block; max-width:100%; max-height:180px; object-fit:contain; border:1px solid #dee7df; border-radius:9px; background:#f8faf8; }
.editor .image-hint { margin:0; color:#718178; font-size:.8rem; font-weight:400; line-height:1.45; }
.editor .image-error { margin:0; color:#a51e2b; font-weight:500; }
.editor p[role="status"] { margin:0; color:#54745e; font-weight:500; }
.editor input,.editor select,.editor textarea { box-sizing:border-box; width:100%; min-width:0; padding:10px 12px; border:1px solid #bacbbf; border-radius:9px; background:white; color:#20382a; font:inherit; font-weight:400; }
.editor textarea { resize:vertical; }
.editor :focus-visible { outline:3px solid #86bc99; outline-offset:2px; }
.editor .toggle { display:flex; align-items:center; justify-content:space-between; padding:12px; background:#f1f6f1; border-radius:9px; }
.editor .toggle input { width:18px; height:18px; accent-color:#285a42; }
.list-page button { border:1px solid #bccfc0; border-radius:6px; padding:8px; font:inherit; color:#244e34; background:#eff6f0; cursor:pointer; }
.editor-actions { display:flex; justify-content:flex-end; gap:10px; padding:16px 28px; margin:6px -28px 0; border-top:1px solid #dee7df; background:#f8faf8; }
.editor-actions button { padding:10px 20px; border-radius:9px; background:white; }
.editor-actions button[type="button"] { color:#a51e2b; background:#fff1f2; border-color:#e8a8ae; }
.editor-actions button[type="button"]:hover:not(:disabled) { color:#fff; background:#a51e2b; border-color:#a51e2b; }
.editor-actions .save { background:#285a42; color:white; border-color:#285a42; }
.editor-actions button:disabled { opacity:.6; }
@media(max-width:480px) { .editor { grid-template-columns:minmax(0,1fr); padding:20px 18px 0; } .editor-head { padding:18px; } .editor-actions { margin-inline:-18px; padding-inline:18px; } }
.list-page .delete-button { color: #a51e2b; background: #fff1f2; border-color: #e8a8ae; }
.list-page .delete-button:hover:not(:disabled), .list-page .delete-button:focus-visible { background: #a51e2b; border-color: #a51e2b; color: #fff; }
.list-heading button { margin-left:auto; }
.page-heading { margin-bottom: 28px; }.eyebrow { margin: 0 0 6px; color: #688977; font-size: .75rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }
h1 { margin: 0; color: #20382a; font-size: clamp(1.65rem, 3vw, 2rem); letter-spacing: -.03em; }.description { margin: 8px 0 0; color: #718178; line-height: 1.5; }
.list-card { overflow: hidden; border: 1px solid #e0e9e1; border-radius: 13px; background: #fff; box-shadow: 0 4px 18px rgb(37 72 47 / 3%); }
.list-heading { display: flex; align-items: center; gap: 10px; padding: 21px 22px; border-bottom: 1px solid #e9efea; }
.image-size-note { margin: 0; padding: 11px 22px; border-bottom: 1px solid #e9efea; color: #718178; background: #fafcf9; font-size: .82rem; line-height: 1.5; }.list-heading h1 { margin: 0; font-size: 1rem; }.count { padding: 3px 8px; border-radius: 999px; color: #54745e; background: #eef5ef; font-size: .75rem; }
.table-wrap { overflow-x: auto; } table { width: 100%; border-collapse: collapse; text-align: left; font-size: .875rem; } th { padding: 13px 22px; color: #718178; background: #fafcf9; font-size: .75rem; font-weight: 650; white-space: nowrap; } td { max-width: 300px; padding: 15px 22px; border-top: 1px solid #edf1ed; color: #374b3e; overflow-wrap: anywhere; } .thumbnail { display: block; width: 64px; height: 48px; object-fit: contain; border-radius: 6px; background: #f2f5f1; }
.badge { display: inline-block; padding: 4px 9px; border-radius: 999px; color: #27623b; background: #eaf5ec; font-size: .75rem; font-weight: 600; }.badge.muted { color: #767d77; background: #f0f2f0; }.badge.plan-trial { color: #76551b; background: #fff4dd; }.badge.plan-monthly { color: #1d4f7a; background: #e8f2fb; }.badge.plan-forever { color: #27623b; background: #dff3e4; }
.state { padding: 44px 24px; color: #77867b; text-align: center; }.state p { margin: 0 0 12px; }.state button { padding: 8px 14px; border: 1px solid #c5d7c9; border-radius: 6px; color: #285a42; background: #fff; cursor: pointer; }
</style>
