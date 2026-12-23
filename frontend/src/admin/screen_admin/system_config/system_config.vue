<script setup>
import { inject, ref, watch } from 'vue'
import { api, ApiError } from '../../../services/api-services'
import { adminToken } from '../../../services/admin-session'

const { selectedTenantId, loadingTenants, tenantError, signOut } = inject('adminContext')
const config = ref(null)
const showBanner = ref(false)
const showAppBar = ref(true)
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const saved = ref(false)

watch(selectedTenantId, async (tenantId, _previous, onCleanup) => {
  let active = true
  onCleanup(() => { active = false })
  config.value = null
  error.value = ''
  saved.value = false
  if (!tenantId) { loading.value = false; return }
  loading.value = true
  try {
    const result = await api.getSystemConfig(tenantId, adminToken.value)
    if (active) {
      config.value = result
      showBanner.value = result.show_hide_banner
      showAppBar.value = result.show_hide_appbar
    }
  } catch (cause) {
    if (!active) return
    if (cause instanceof ApiError && cause.status === 401) { signOut(); return }
    error.value = cause instanceof ApiError && cause.status === 403 ? 'adminNoPermission' : 'adminLoadError'
  } finally {
    if (active) loading.value = false
  }
}, { immediate: true })

watch(showBanner, () => { saved.value = false })

async function save() {
  if (!selectedTenantId.value || !config.value || saving.value) return
  const tenantId = selectedTenantId.value
  saving.value = true
  error.value = ''
  saved.value = false
  try {
    const result = await api.updateSystemConfig(tenantId, { show_hide_banner: showBanner.value, show_hide_appbar: showAppBar.value }, adminToken.value)
    if (String(selectedTenantId.value) === String(tenantId)) {
      config.value = result
      showBanner.value = result.show_hide_banner
      showAppBar.value = result.show_hide_appbar
      saved.value = true
    }
  } catch (cause) {
    if (cause instanceof ApiError && cause.status === 401) { signOut(); return }
    error.value = cause instanceof ApiError && cause.status === 403 ? 'adminNoPermission' : 'adminWriteError'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <section class="config-page">
    <p v-if="loadingTenants || loading" class="state" role="status">{{ $t('adminLoading') }}</p>
    <p v-else-if="tenantError" class="state error" role="alert">{{ $t(tenantError) }}</p>
    <p v-else-if="!selectedTenantId" class="state">{{ $t('adminNoShops') }}</p>
    <div v-else class="config-card">
      <header class="config-heading">
        <h1>{{ $t('adminSystemConfig') }}</h1>
      </header>
      <p v-if="error" class="error-message" role="alert">{{ $t(error) }}</p>
      <template v-if="config">
        <label class="setting-row">
          <span class="setting-copy">
            <span class="setting-title">{{ $t('adminShowBanners') }}</span>
            <span class="setting-help">{{ $t('adminShowBannersHelp') }}</span>
          </span>
          <input v-model="showBanner" class="setting-toggle" type="checkbox" role="switch" :aria-label="$t('adminShowBanners')" :disabled="saving" />
        </label>
        <label class="setting-row">
          <span class="setting-copy">
            <span class="setting-title">{{ $t('adminShowAppBar') }}</span>
            <span class="setting-help">{{ $t('adminShowAppBarHelp') }}</span>
          </span>
          <input v-model="showAppBar" class="setting-toggle" type="checkbox" role="switch" :aria-label="$t('adminShowAppBar')" :disabled="saving" />
        </label>
        <footer class="card-footer">
          <span v-if="saved" class="saved-message" role="status">{{ $t('adminConfigSaved') }}</span>
          <button type="button" :disabled="saving || (showBanner === config.show_hide_banner && showAppBar === config.show_hide_appbar)" @click="save">
            {{ $t(saving ? 'pleaseWait' : 'adminSave') }}
          </button>
        </footer>
      </template>
    </div>
  </section>
</template>

<style scoped>
.config-page { max-width: 820px; margin: 0 auto; }
.config-heading { padding: 20px 24px; border-bottom: 1px solid #e8eee9; }
h1 { margin: 0; color: #20372a; font-size: 1.35rem; }
.config-card { overflow: hidden; border: 1px solid #dce6dd; border-radius: 14px; background: #fff; box-shadow: 0 8px 24px rgb(31 60 41 / 5%); }
.setting-row { display: flex; align-items: center; justify-content: space-between; gap: 24px; padding: 22px 24px; cursor: pointer; }
.setting-copy { display: grid; gap: 6px; }
.setting-title { color: #263b2e; font-weight: 700; }
.setting-help, .state { color: #718075; line-height: 1.5; }
.setting-toggle { width: 46px; height: 26px; flex: 0 0 auto; margin: 0; appearance: none; border: 1px solid #aab9ac; border-radius: 999px; background: #dce4dd; cursor: pointer; transition: background .16s, border-color .16s; }
.setting-toggle::before { content: ''; display: block; width: 20px; height: 20px; margin: 2px; border-radius: 50%; background: #fff; box-shadow: 0 1px 3px rgb(0 0 0 / 20%); transition: transform .16s; }
.setting-toggle:checked { border-color: #36734a; background: #36734a; }
.setting-toggle:checked::before { transform: translateX(20px); }
.setting-toggle:focus-visible { outline: 3px solid #9ac6a3; outline-offset: 3px; }
.setting-toggle:disabled { cursor: wait; opacity: .65; }
.card-footer { min-height: 70px; display: flex; align-items: center; justify-content: flex-end; gap: 16px; padding: 12px 24px; border-top: 1px solid #e8eee9; }
.card-footer button { min-width: 108px; padding: 11px 16px; border: 0; border-radius: 8px; background: #285e3f; color: #fff; font: inherit; font-weight: 700; cursor: pointer; }
.card-footer button:disabled { cursor: default; opacity: .5; }
.saved-message { color: #287241; font-size: .9rem; }
.error-message, .state.error { color: #a72f2f; }
.error-message { margin: 0; padding: 12px 24px; background: #fff1f0; }
.state { margin: 0; padding: 22px 24px; border: 1px solid #dce6dd; border-radius: 12px; background: #fff; }
:global(html[data-theme='dark']) h1, :global(html[data-theme='dark']) .setting-title { color: #e7f0e8; }
:global(html[data-theme='dark']) .setting-help, :global(html[data-theme='dark']) .state { color: #b2c2b5; }
:global(html[data-theme='dark']) .config-card, :global(html[data-theme='dark']) .state { background: #17231b; border-color: #35483a; }
:global(html[data-theme='dark']) .card-footer, :global(html[data-theme='dark']) .config-heading { border-color: #35483a; }
:global(html[data-theme='dark']) .saved-message { color: #a8dcb2; }
:global(html[data-theme='dark']) .error-message { color: #ffb9b3; background: #422723; }
@media (max-width: 600px) {
  .config-heading { padding: 18px; }
  .setting-row { align-items: flex-start; padding: 18px; }
  .card-footer { padding: 12px 18px; }
}
@media (prefers-reduced-motion: reduce) { .setting-toggle, .setting-toggle::before { transition: none; } }
</style>
