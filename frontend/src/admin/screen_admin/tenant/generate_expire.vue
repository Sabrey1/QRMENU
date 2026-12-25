<script setup>
import { computed, inject, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, ApiError } from '../../../services/api-services'
import { adminToken, adminUser } from '../../../services/admin-session'

const { t } = useI18n()
const { tenants, signOut } = inject('adminContext')
const selectedTenantId = ref('')
const months = ref(1)
const expiryMode = ref('duration')
const customExpiryDate = ref('')
const busy = ref(false)
const message = ref('')
const error = ref('')
const renewableTenants = computed(() => tenants.value.filter(tenant => !tenant.never_expires))
const selectedTenant = computed(() => renewableTenants.value.find(tenant => String(tenant.id) === selectedTenantId.value))
const accessStatus = computed(() => selectedTenant.value?.access_status || 'expired')
const isPermanent = computed(() => Boolean(selectedTenant.value?.never_expires))
function parseUtc(value) {
  return new Date(value && !value.endsWith('Z') ? `${value}Z` : value)
}
function dateInputValue(date) {
  if (!date || Number.isNaN(date.getTime())) return ''
  const pad = value => String(value).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}
const accessUntil = computed(() => selectedTenant.value
  && !selectedTenant.value.never_expires
  ? new Date(Math.max(parseUtc(selectedTenant.value.trial_ends_at).getTime(), parseUtc(selectedTenant.value.paid_until).getTime()))
  : null)
const minExpiryDate = computed(() => {
  const today = new Date()
  return dateInputValue(accessUntil.value && accessUntil.value > today ? accessUntil.value : today)
})

watch(renewableTenants, values => {
  if (!values.some(tenant => String(tenant.id) === selectedTenantId.value)) {
    selectedTenantId.value = values.length ? String(values[0].id) : ''
  }
}, { immediate: true })
watch(selectedTenantId, () => {
  expiryMode.value = 'duration'
  customExpiryDate.value = ''
  message.value = ''
  error.value = ''
})

async function generateExpiry() {
  if (busy.value || !selectedTenant.value || adminUser.value?.role !== 'developer') return
  message.value = ''
  error.value = ''
  if (expiryMode.value === 'custom' && !customExpiryDate.value) {
    error.value = t('customExpiryHelp')
    return
  }
  const request = expiryMode.value === 'forever'
    ? { forever: true }
    : expiryMode.value === 'custom'
      ? { expires_at: new Date(`${customExpiryDate.value}T23:59:59`).toISOString() }
      : { months: months.value }
  const prompt = expiryMode.value === 'forever'
    ? t('generateExpireForeverPrompt', { name: selectedTenant.value.name })
    : expiryMode.value === 'custom'
      ? t('generateExpireCustomPrompt', { name: selectedTenant.value.name, date: customExpiryDate.value })
      : t('generateExpirePrompt', { name: selectedTenant.value.name, months: months.value })
  if (!window.confirm(prompt)) return
  busy.value = true
  try {
    const updated = await api.generateTenantExpiry(selectedTenant.value.id, request, adminToken.value)
    tenants.value = tenants.value.map(tenant => tenant.id === updated.id ? updated : tenant)
    message.value = expiryMode.value === 'forever'
      ? t('generateExpireForeverSuccess')
      : t('generateExpireSuccess', { date: parseUtc(updated.paid_until).toLocaleDateString() })
  } catch (cause) {
    if (cause instanceof ApiError && cause.status === 401) signOut()
    else if (cause instanceof ApiError && cause.status === 403) error.value = t('adminNoPermission')
    else if (cause instanceof ApiError && cause.status === 422 && expiryMode.value === 'custom') error.value = t('expiryDateMustExtend')
    else error.value = t('adminWriteError')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="expiry-page">
    <div v-if="adminUser?.role !== 'developer'" class="notice error" role="alert">{{ $t('adminNoPermission') }}</div>
    <form v-else class="expiry-card" @submit.prevent="generateExpiry">
      <div class="form-heading">
        <span class="form-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2M17 3v4h4"/></svg>
        </span>
        <div><h2>{{ $t('generateExpireTitle') }}</h2><p>{{ $t('generateExpirePaymentNote') }}</p></div>
      </div>

      <label v-if="renewableTenants.length" class="field">
        <span>{{ $t('adminShops') }}</span>
        <select v-model="selectedTenantId" required :disabled="busy">
          <option v-for="tenant in renewableTenants" :key="tenant.id" :value="String(tenant.id)">{{ tenant.name }} · {{ tenant.slug }} — {{ $t({ trial: 'planTrial', monthly: 'planMonthly', forever: 'planForever' }[tenant.plan] || 'planTrial') }}</option>
        </select>
      </label>
      <p v-else class="notice">{{ $t('noRenewableShops') }}</p>

      <div v-if="selectedTenant" class="current-access">
        <span>{{ $t('currentAccessUntil') }}</span>
        <strong>{{ isPermanent ? $t('neverExpires') : accessUntil?.toLocaleString() }}</strong>
        <span class="status-pill" :class="{ expired: accessStatus === 'expired' }">{{ $t(accessStatus === 'active' ? 'adminActive' : 'adminExpired') }}</span>
        <span class="status-pill" :class="'plan-' + selectedTenant.plan">{{ $t({ trial: 'planTrial', monthly: 'planMonthly', forever: 'planForever' }[selectedTenant.plan] || 'planTrial') }}</span>
      </div>

      <label v-if="!isPermanent" class="field">
        <span>{{ $t('renewDuration') }}</span>
        <select v-model="expiryMode" :disabled="busy">
          <option value="duration">{{ $t('presetDuration') }}</option>
          <option value="custom">{{ $t('customExpiryDate') }}</option>
          <option value="forever">{{ $t('forever') }}</option>
        </select>
      </label>

      <label v-if="!isPermanent && expiryMode === 'duration'" class="field">
        <span>{{ $t('presetDuration') }}</span>
        <select v-model.number="months" :disabled="busy">
          <option :value="1">{{ $t('oneMonth') }}</option>
          <option :value="3">{{ $t('monthsCount', { count: 3 }) }}</option>
          <option :value="6">{{ $t('monthsCount', { count: 6 }) }}</option>
          <option :value="12">{{ $t('monthsCount', { count: 12 }) }}</option>
        </select>
      </label>

      <label v-else-if="!isPermanent && expiryMode === 'custom'" class="field">
        <span>{{ $t('customExpiryDate') }}</span>
        <input v-model="customExpiryDate" type="date" :min="minExpiryDate" required :disabled="busy">
        <small>{{ $t('customExpiryHelp') }}</small>
      </label>

      <p v-if="expiryMode === 'forever' || isPermanent" class="forever-note">{{ $t(isPermanent ? 'foreverAlreadyActive' : 'foreverWarning') }}</p>

      <p v-if="error" class="notice error" role="alert">{{ error }}</p>
      <p v-if="message" class="notice success" role="status">{{ message }}</p>
      <button class="generate-button" type="submit" :disabled="busy || !selectedTenant || isPermanent">
        {{ $t(busy ? 'pleaseWait' : 'generateExpiryAction') }}
      </button>
    </form>
  </section>
</template>

<style scoped>
.expiry-page { max-width: 620px; margin: 0 auto; }
.page-heading { margin-bottom: 26px; }
.eyebrow { margin: 0 0 6px; color: #688977; font-size: .75rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }
h1 { margin: 0; color: #20382a; font-size: clamp(1.65rem, 3vw, 2rem); letter-spacing: -.03em; }
.description { max-width: 620px; margin: 8px 0 0; color: #718178; line-height: 1.5; }
.expiry-card { width: 100%; padding: clamp(22px, 4vw, 34px); border: 1px solid #e0e9e1; border-radius: 16px; background: #fff; box-shadow: 0 12px 36px rgb(37 72 47 / 6%); }
.form-heading { display: flex; align-items: center; gap: 14px; margin-bottom: 28px; }
.form-heading h2 { margin: 0; color: #263b2e; font-size: 1.1rem; }
.form-heading p { margin: 5px 0 0; color: #718178; font-size: .875rem; line-height: 1.5; }
.form-icon { width: 46px; height: 46px; flex: none; display: grid; place-items: center; border-radius: 13px; color: #2e6945; background: #eaf3ec; }
.form-icon svg { width: 23px; height: 23px; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
.field { display: grid; gap: 8px; margin-top: 18px; color: #36483c; font-size: .875rem; font-weight: 650; }
.field select { width: 100%; min-height: 46px; padding: 0 13px; border: 1px solid #d9e1da; border-radius: 9px; color: #1f2923; background: #fff; font: inherit; font-weight: 400; }
.field input[type="date"] { width: 100%; min-height: 46px; padding: 0 13px; border: 1px solid #d9e1da; border-radius: 9px; color: #1f2923; background: #fff; font: inherit; font-weight: 400; }
.field small { color: #718178; font-size: .8rem; font-weight: 400; line-height: 1.45; }
.forever-note { margin: 18px 0 0; padding: 13px 14px; border: 1px solid #f0dfb9; border-radius: 9px; color: #76551b; background: #fff8e9; font-size: .85rem; line-height: 1.5; }
.field select:focus-visible { outline: 3px solid rgb(63 125 79 / 17%); border-color: #598466; }
.current-access { display: flex; flex-wrap: wrap; align-items: center; gap: 9px 14px; margin-top: 18px; padding: 13px 14px; border: 1px solid #e8eee8; border-radius: 10px; background: #f8faf8; color: #718178; font-size: .825rem; }
.current-access strong { color: #263b2e; font-weight: 650; }
.status-pill { padding: 4px 8px; border-radius: 999px; color: #27623b; background: #eaf5ec; font-size: .75rem; font-weight: 700; }
.status-pill.expired { color: #767d77; background: #f0f2f0; }.status-pill.plan-trial { color: #76551b; background: #fff4dd; }.status-pill.plan-monthly { color: #1d4f7a; background: #e8f2fb; }.status-pill.plan-forever { color: #27623b; background: #dff3e4; }
.notice { margin: 16px 0 0; font-size: .875rem; line-height: 1.5; }
.notice.error { color: #a72f2f; }
.notice.success { color: #285e3f; }
.generate-button { width: 100%; min-height: 48px; margin-top: 24px; border: 0; border-radius: 9px; color: white; background: linear-gradient(135deg, #2c7046, #245b39); box-shadow: 0 8px 18px rgb(35 93 56 / 17%); font: inherit; font-weight: 700; cursor: pointer; }
.generate-button:disabled { cursor: wait; opacity: .6; }
@media (max-width: 560px) { .form-heading { align-items: flex-start; } .current-access { align-items: flex-start; flex-direction: column; } }
</style>
