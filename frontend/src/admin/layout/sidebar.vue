<script setup>
import { computed, nextTick, onMounted, onUnmounted, provide, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { api, ApiError } from '../../services/api-services'
import { adminToken, adminUser, setAdminSession } from '../../services/admin-session'
import { isLocal, shopHostSlug, shopAdminUrl } from '../../services/hosts'
import { setLocale } from '../../i18n'
import '../../settings'

const router = useRouter()
const { t, locale } = useI18n({ useScope: 'global' })
const mobileLayout = window.matchMedia('(max-width: 760px)')
const sidebarOpen = ref(!mobileLayout.matches)
const isMobile = ref(mobileLayout.matches)
const menuButton = ref(null)
const closeButton = ref(null)
async function toggleSidebar() {
  sidebarOpen.value = !sidebarOpen.value
  if (isMobile.value && sidebarOpen.value) {
    await nextTick()
    closeButton.value?.focus()
  }
}
function resetSidebar(event) {
  isMobile.value = event.matches
  sidebarOpen.value = !event.matches
}
async function closeMobileSidebar() {
  if (!isMobile.value || !sidebarOpen.value) return
  sidebarOpen.value = false
  await nextTick()
  menuButton.value?.focus()
}
onMounted(() => mobileLayout.addEventListener('change', resetSidebar))
onUnmounted(() => mobileLayout.removeEventListener('change', resetSidebar))
const tenants = ref([])
const selectedTenantId = ref('')
const loadingTenants = ref(true)
const tenantError = ref('')
const selectedTenant = computed(() => tenants.value.find((tenant) => String(tenant.id) === String(selectedTenantId.value)))
const DAY_MS = 24 * 60 * 60 * 1000
function parseUtc(value) {
  return new Date(value && !value.endsWith('Z') ? `${value}Z` : value)
}
const expiryWarning = computed(() => {
  const tenant = selectedTenant.value
  if (!tenant || tenant.never_expires || !['trial', 'monthly'].includes(tenant.plan)) return null
  const expiry = new Date(Math.max(parseUtc(tenant.trial_ends_at).getTime(), parseUtc(tenant.paid_until).getTime()))
  const remaining = expiry.getTime() - Date.now()
  const plan = t(tenant.plan === 'monthly' ? 'planMonthly' : 'planTrial')
  const date = expiry.toLocaleDateString()
  if (remaining <= 0) {
    return { key: 'planExpiredWarning', params: { plan, date }, expired: true }
  }
  if (remaining > 7 * DAY_MS) return null
  const days = Math.max(1, Math.ceil(remaining / DAY_MS))
  return {
    key: days === 1 ? 'planExpiryWarningOne' : 'planExpiryWarningMany',
    params: { plan, days, date },
  }
})
const baseLinks = [
  { to: '/admin/banner', label: 'adminBanners', icon: 'M4 5h16v14H4z M4 16l5-5 4 4 2-2 5 5 M15 9h.01' },
  { to: '/admin/category', label: 'adminCategories', icon: 'M4 4h6v6H4z M14 4h6v6h-6z M4 14h6v6H4z M14 14h6v6h-6z' },
  { to: '/admin/menu-items', label: 'adminItems', icon: 'M5 6h14 M5 12h14 M5 18h14' },
  { to: '/admin/tenant', label: 'adminShops', icon: 'M3 10l2-6h14l2 6 M4 10v10h16V10 M9 20v-6h6v6' },
  { to: '/admin/tenant-member', label: 'adminMembers', icon: 'M16 20v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M10 10a3 3 0 1 0 0-6 3 3 0 0 0 0 6 M17 8a3 3 0 0 1 0 6 M20 20v-2a4 4 0 0 0-2-3.5' },
  { to: '/admin/system-config', label: 'adminSystemConfig', icon: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8 M4 12h2m12 0h2M12 4v2m0 12v2M6.3 6.3l1.4 1.4m8.6 8.6 1.4 1.4m0-11.4-1.4 1.4m-8.6 8.6-1.4 1.4' },
]
const links = computed(() => adminUser.value?.role === 'developer'
  ? [...baseLinks, { to: '/admin/pending-users', label: 'pendingUsers', icon: 'M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2m4-11a4 4 0 1 0 0-8 4 4 0 0 0 0 8m9 1v6m-3-3h6' }, { to: '/admin/generate-expire', label: 'generateExpireTitle', icon: 'M12 7v5l3 2m5-2a8 8 0 1 1-2.3-5.7M17 3v4h4' }]
  : baseLinks)
function signOut() {
  setAdminSession('')
  router.replace('/login')
}
function switchShop(id) {
  const tenant = tenants.value.find((item) => String(item.id) === String(id))
  if (!tenant) return
  if (!isLocal && shopHostSlug) {
    window.location.assign(shopAdminUrl(tenant.slug, window.location.pathname + window.location.search))
    return
  }
  selectedTenantId.value = String(id)
}
async function loadTenants() {
  loadingTenants.value = true
  tenantError.value = ''
  try {
    tenants.value = await api.listTenants(adminToken.value)
    if (shopHostSlug) {
      const hostTenant = tenants.value.find((tenant) => tenant.slug === shopHostSlug)
      if (!hostTenant) {
        tenantError.value = 'adminNoPermission'
        return
      }
      selectedTenantId.value = String(hostTenant.id)
    } else if (!tenants.value.some((tenant) => String(tenant.id) === String(selectedTenantId.value))) {
      selectedTenantId.value = tenants.value[0] ? String(tenants.value[0].id) : ''
    }
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) { signOut(); return }
    tenantError.value = 'adminLoadError'
  } finally { loadingTenants.value = false }
}
provide('adminContext', { tenants, selectedTenantId, selectedTenant, loadingTenants, tenantError, loadTenants, signOut })
onMounted(loadTenants)
</script>

<template>
  <div class="admin-shell" @keydown.esc="closeMobileSidebar">
    <div v-if="isMobile && sidebarOpen" class="drawer-backdrop" aria-hidden="true" @click="closeMobileSidebar"></div>
    <aside v-show="sidebarOpen" id="admin-sidebar" class="sidebar" :role="isMobile ? 'dialog' : undefined" :aria-modal="isMobile && sidebarOpen || undefined" :aria-label="$t('adminNavigation')">
      <button v-if="isMobile" ref="closeButton" type="button" class="drawer-close" :aria-label="$t('hideSidebar')" @click="closeMobileSidebar">×</button>
      <RouterLink to="/admin/banner" class="brand" @click="closeMobileSidebar"><span class="brand-mark">{{ (selectedTenant?.name || adminUser?.name || "?").charAt(0).toUpperCase() }}</span><span>{{ selectedTenant?.name || adminUser?.name }} <small>{{ $t('adminPanel') }}</small></span></RouterLink>
      <nav class="navigation">
        <RouterLink v-for="link in links" :key="link.to" :to="link.to" class="nav-link" @click="closeMobileSidebar"><svg class="nav-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path :d="link.icon" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" /></svg>{{ $t(link.label) }}</RouterLink>
      </nav>
      <div class="sidebar-bottom">
        <div class="sidebar-divider" aria-hidden="true"></div>
        <RouterLink to="/admin/user" class="nav-link" @click="closeMobileSidebar"><svg class="nav-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M4 20a8 8 0 0 1 16 0" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" /></svg>{{ $t('adminAccount') }}</RouterLink>
        <button class="sign-out" type="button" @click="signOut">
          <svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M10 5H5v14h5M14 8l4 4-4 4m4-4H9" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" /></svg>
          <span>{{ $t('signOut') }}</span>
        </button>
      </div>
    </aside>
    <div class="admin-main" :inert="isMobile && sidebarOpen">
      <header class="topbar">
        <div class="shop-picker">
          <button ref="menuButton" class="sidebar-toggle" type="button" aria-controls="admin-sidebar" :aria-expanded="sidebarOpen" :aria-label="$t(sidebarOpen ? 'hideSidebar' : 'showSidebar')" @click="toggleSidebar">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M3 6h18M3 12h18M3 18h18" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
          </button>
          <span class="shop-label">{{ $t('adminCurrentShop') }}</span>
          <select v-if="tenants.length > 1" :value="selectedTenantId" class="shop-name shop-select" :aria-label="$t('adminCurrentShop')" @change="switchShop($event.target.value)">
            <option v-for="tenant in tenants" :key="tenant.id" :value="String(tenant.id)">{{ tenant.name }}</option>
          </select>
          <span v-else class="shop-name">{{ loadingTenants ? $t('adminLoading') : selectedTenant?.name || $t('adminNoShops') }}</span>
        </div>
        <div class="topbar-actions">
          <label class="language-picker">
            <span class="sr-only">{{ $t('language') }}</span>
            <select :value="locale" :aria-label="$t('language')" @change="setLocale($event.target.value)">
              <option value="en">English</option>
              <option value="km">ភាសាខ្មែរ</option>
            </select>
          </label>
          <div class="account"><span class="account-avatar">{{ (adminUser?.name || '?').charAt(0).toUpperCase() }}</span><span class="account-name">{{ adminUser?.name }}</span></div>
        </div>
      </header>
      <main class="content">
        <div v-if="expiryWarning" class="expiry-warning" :class="{ expired: expiryWarning.expired }" role="alert">
          <svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 9v4m0 4h.01M10.3 4.9 2.8 18a2 2 0 0 0 1.7 3h15a2 2 0 0 0 1.7-3L13.7 4.9a2 2 0 0 0-3.4 0Z" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" /></svg>
          <p>{{ $t(expiryWarning.key, expiryWarning.params) }}</p>
        </div>
        <RouterView />
      </main>
    </div>
  </div>
</template>

<style scoped>
.admin-shell { min-height: 100dvh; display: flex; background: #f5f7f4; color: #22312a; }
.sidebar { position: sticky; top: 0; width: 246px; height: 100dvh; flex-shrink: 0; display: flex; flex-direction: column; padding: 28px 16px 20px; background: #193b2b; color: #e8f2ea; }
.brand { display: flex; align-items: center; gap: 11px; padding: 0 8px; color: white; font-size: 1.12rem; font-weight: 750; text-decoration: none; }
.brand small { display: block; color: #a7c2af; font-size: .7rem; font-weight: 500; }
.brand-mark { width: 38px; height: 38px; display: grid; place-items: center; border-radius: 12px; background: #c9e6cd; color: #22513a; font-size: 1.15rem; }
.navigation { margin-top: 24px; display: grid; gap: 4px; }
.nav-link { display: flex; align-items: center; gap: 12px; padding: 11px 12px; border-radius: 8px; color: #c7d9cc; font-size: .9rem; text-decoration: none; white-space: nowrap; }
.nav-link:hover, .nav-link.router-link-active { color: #fff; background: #315944; }
.nav-icon { width: 20px; height: 20px; flex-shrink: 0; }
.sidebar-bottom { display: grid; gap: 7px; margin-top: auto; }
.sidebar-divider { height: 1px; margin: 2px 4px; background: rgb(255 255 255 / 14%); }
.sign-out { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border: 0; border-radius: 7px; color: #ff9999; background: transparent; font: inherit; font-size: .875rem; text-align: left; text-decoration: none; cursor: pointer; }
.sign-out svg { width: 19px; height: 19px; flex: 0 0 auto; }
.sign-out:hover, .sign-out:focus-visible { background: #512c30; }
.admin-main { flex: 1; min-width: 0; }
.topbar { position: sticky; top: 0; z-index: 20; min-height: 76px; display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 14px 32px; border-bottom: 1px solid #e1e9e2; background: #fff; }
.shop-picker { display: flex; align-items: center; gap: 12px; min-width: 0; }
.sidebar-toggle { display:grid; place-items:center; flex:none; width:44px; height:44px; border:1px solid #bdcec2; border-radius:9px; background:#eff6f0; color:#244e34; cursor:pointer; }
.sidebar-toggle:hover { background:#dfede2; }
.sidebar-toggle:focus-visible { outline:3px solid #55966b; outline-offset:2px; }
.shop-label { color: #697970; font-size: .8rem; white-space: nowrap; }
.shop-name { color: #263b2e; font-size: .875rem; font-weight: 600; }
.shop-select { min-width:0; max-width:220px; padding:8px; border:1px solid #bdcec2; border-radius:8px; background:transparent; font-family:inherit; }
.topbar-actions { display: flex; align-items: center; gap: 14px; flex: none; }
.language-picker { display: flex; align-items: center; gap: 6px; color: #5d6b61; font-size: .875rem; }
.language-picker select { max-width: 140px; padding: 7px 8px; border: 1px solid #bdcec2; border-radius: 8px; background: #fff; color: #263b2e; font: inherit; cursor: pointer; }
.language-picker select:focus-visible { outline: 3px solid #55966b; outline-offset: 2px; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }
.account { display: flex; align-items: center; gap: 9px; font-size: .875rem; font-weight: 600; }
.account-avatar { width: 34px; height: 34px; display: grid; place-items: center; border-radius: 50%; color: #315d40; background: #e5f2e7; }
.content { max-width: 1500px; margin: 0 auto; padding: 36px 32px 64px; }
.expiry-warning { display: flex; align-items: flex-start; gap: 10px; margin-bottom: 22px; padding: 13px 16px; border: 1px solid #f0dfb9; border-radius: 10px; color: #76551b; background: #fff8e9; font-size: .875rem; line-height: 1.5; }
.expiry-warning.expired { border-color: #f0c2c2; color: #8f2727; background: #fff2f2; }
.expiry-warning svg { width: 20px; height: 20px; flex: none; margin-top: 1px; }
.expiry-warning p { margin: 0; }
@media (max-width: 760px) {
  .drawer-backdrop { position:fixed; inset:0; z-index:40; background:rgb(9 25 17 / 48%); touch-action:none; }
  .sidebar { position:fixed; inset:0 auto 0 0; z-index:41; width:min(290px, 85vw); overflow-y:auto; overscroll-behavior:contain; box-shadow:6px 0 24px #10221933; }
  .brand { padding-right:42px; overflow-wrap:anywhere; }
  .drawer-close { position:absolute; top:16px; right:10px; width:44px; height:44px; color:white; background:transparent; border:0; font-size:1.6rem; cursor:pointer; }
  .topbar { padding:12px 16px; }
  .topbar-actions { gap:8px; }
  .language-picker { gap:4px; }
  .language-picker select { max-width:112px; padding:6px; font-size:.8rem; }
  .content { padding:26px 16px 48px; }
  .account-name { display:none; }
}
</style>
