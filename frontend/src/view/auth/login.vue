<script setup>
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '../../services/api-services'
import { setAdminSession, safeAdminRedirect } from '../../services/admin-session'
import { setLocale } from '../../i18n'
import '../../settings'

const { locale } = useI18n({ useScope: 'global' })
const route = useRoute()
const router = useRouter()
const email = ref('')
const password = ref('')
const name = ref('')
const currency = ref('KHR')
const registered = ref(false)
const isRegister = computed(() => route.path === '/register')
const showPassword = ref(false)
const busy = ref(false)
const error = ref(route.query.sessionError ? 'templateRequestFailed' : '')
watch(isRegister, () => { error.value = ''; password.value = ''; registered.value = false })
const menuUrl = route.query.shop ? `/?shop=${encodeURIComponent(route.query.shop)}` : '/'
const hostnameShop = window.location.hostname.toLowerCase().match(/^([a-z0-9-]+)\.sabrey\.xyz$/)?.[1]
const requestedShop = ref(hostnameShop || (typeof route.query.shop === 'string' ? route.query.shop : ''))

async function signIn() {
  if (busy.value) return
  error.value = ''
  const isLocal = ['localhost', '127.0.0.1', '[::1]'].includes(window.location.hostname)
  if (!window.isSecureContext && !isLocal) {
    error.value = 'templateHttpsRequired'
    return
  }

  busy.value = true
  try {
    if (isRegister.value && !registered.value) {
      const created = await api.register({ name: name.value.trim(), email: email.value.trim(), password: password.value, currency_code: currency.value })
      requestedShop.value = created.tenant.slug
      registered.value = true
    }
    if (!requestedShop.value) {
      error.value = 'templateNoAccess'
      return
    }
    const result = await api.login(email.value.trim(), password.value, requestedShop.value)
    setAdminSession(result.access_token)
    password.value = ''
    await router.replace(safeAdminRedirect(route.query.redirect))
  } catch (cause) {
    if (registered.value) error.value = 'registerCreated'
    else if (cause instanceof ApiError && cause.status === 409) error.value = 'registerConflict'
    else if (cause instanceof ApiError && cause.status === 422) error.value = 'registerInvalid'
    else if (cause instanceof ApiError && cause.status === 401) error.value = 'templateLoginFailed'
    else if (cause instanceof ApiError && cause.status === 403) error.value = 'templateNoAccess'
    else if (cause instanceof ApiError && cause.status === 402) error.value = 'trialExpired'
    else if (cause instanceof ApiError && cause.status === 429) error.value = 'templateRateLimited'
    else error.value = 'templateRequestFailed'
  } finally {
    busy.value = false
  }
}

</script>

<template>
  <main class="login-page">
    <header class="login-header">
      <label class="language">
        <span class="sr-only">{{ $t('language') }}</span>
        <svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.5 3.5 5.5 3.5 9s-1 6.5-3.5 9c-2.5-2.5-3.5-5.5-3.5-9S9.5 5.5 12 3Z"/></svg>
        <select :value="locale" @change="setLocale($event.target.value)">
          <option value="en">English</option>
          <option value="km">ភាសាខ្មែរ</option>
        </select>
      </label>
    </header>

    <section class="login-content" aria-labelledby="login-title">
      <div class="auth-frame"><div class="auth-art" aria-hidden="true"><span>Sabrey Menu</span></div><div class="login-card">
        <div class="card-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none"><rect x="5" y="10" width="14" height="10" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 4v2"/></svg>
        </div>
        <h1 id="login-title">{{ $t(isRegister ? 'registerTitle' : 'loginWelcome') }}</h1>
        <p class="intro">{{ $t(isRegister ? 'registerIntro' : 'loginIntro') }}</p>

        <form class="login-form" @submit.prevent="signIn">
          <p v-if="error" class="error" role="alert">{{ $t(error) }}</p>
          <div v-if="isRegister" class="field">
            <label for="register-name">{{ $t('registerName') }}</label>
            <input id="register-name" v-model="name" maxlength="100" required :disabled="busy || registered" />
          </div>
          <div v-if="isRegister" class="field">
            <label for="register-currency">{{ $t('registerCurrency') }}</label>
            <select id="register-currency" v-model="currency" :disabled="busy || registered"><option value="KHR">KHR</option><option value="USD">USD</option></select>
          </div>
          <div class="field">
            <label for="login-email">{{ $t('email') }}</label>
            <input id="login-email" v-model="email" type="email" autocomplete="username" :placeholder="$t('loginEmailPlaceholder')" required :disabled="busy" />
          </div>
          <div class="field">
            <label for="login-password">{{ $t('password') }}</label>
            <div class="password-input">
              <input id="login-password" v-model="password" :type="showPassword ? 'text' : 'password'" :autocomplete="isRegister ? 'new-password' : 'current-password'" :minlength="isRegister ? 8 : undefined" :maxlength="isRegister ? 128 : undefined" :placeholder="$t('loginPasswordPlaceholder')" required :disabled="busy" />
              <button type="button" class="password-toggle" :aria-label="$t(showPassword ? 'hidePassword' : 'showPassword')" :aria-pressed="showPassword" @click="showPassword = !showPassword">
                <svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12Z"/><circle cx="12" cy="12" r="2.5"/><path v-if="showPassword" d="M4 4l16 16"/></svg>
              </button>
            </div>
          </div>
          <button class="submit-button" type="submit" :disabled="busy">{{ $t(busy ? 'pleaseWait' : isRegister && !registered ? 'registerTitle' : 'signIn') }}</button>
        </form>
        <RouterLink class="back-link" :to="{ path: isRegister ? '/login' : '/register', query: route.query }">{{ $t(isRegister ? 'signIn' : 'registerTitle') }}</RouterLink>
        <a class="back-link" :href="menuUrl">{{ $t('backToMenu') }}</a>
      </div>
      </div>
    </section>
  </main>
</template>

<style scoped>
.login-page { min-height: 100vh; min-height: 100dvh; background: #f7f8f6; color: #1f2923; }
.login-header { height: 76px; max-width: 1200px; margin: auto; padding: 0 28px; display: flex; align-items: center; justify-content: flex-end; }
.language { display: flex; align-items: center; gap: 6px; color: #5d6b61; }
.language svg { width: 19px; height: 19px; stroke: currentColor; stroke-width: 1.6; }
.language select { max-width: 150px; border: 0; padding: 8px 4px; color: inherit; background: transparent; cursor: pointer; }
.login-content { min-height: calc(100dvh - 76px); display: grid; place-items: center; padding: 24px 20px 100px; }
.login-card { width: min(100%, 430px); padding: 40px; background: #fff; border: 1px solid #e6ebe6; border-radius: 18px; box-shadow: 0 16px 45px rgba(33, 59, 43, .06); }
.card-icon { width: 48px; height: 48px; display: grid; place-items: center; color: #386849; background: #edf5ee; border-radius: 14px; }
.card-icon svg { width: 24px; height: 24px; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
h1 { margin: 24px 0 8px; font-size: 1.75rem; line-height: 1.25; letter-spacing: -.04em; }
.intro { margin: 0 0 30px; color: #728077; line-height: 1.55; }
.login-form { display: grid; gap: 20px; }
.field { display: grid; gap: 8px; }
.field label { color: #36483c; font-size: .875rem; font-weight: 650; }
.field select, .field input { display: block; width: 100%; min-width: 0; height: 48px; padding: 0 14px; border: 1px solid #d9e1da; border-radius: 9px; background: #fff; color: #1f2923; }
.field input::placeholder { color: #9ba79d; }
.field input:focus { border-color: #598466; }
.password-input { position: relative; }
.password-input input { padding-right: 50px; }
.password-toggle { position: absolute; inset: 0 4px 0 auto; display: grid; place-items: center; width: 42px; border: 0; border-radius: 8px; background: transparent; color: #77877a; cursor: pointer; }
.password-toggle svg { width: 20px; height: 20px; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
.submit-button { width: 100%; min-height: 48px; margin-top: 4px; border: 0; border-radius: 9px; background: #285e3f; color: #fff; font-weight: 700; cursor: pointer; }
.submit-button:hover:not(:disabled) { background: #204d33; }
.submit-button:disabled { cursor: wait; opacity: .65; }
.error { margin: 0; padding: 12px; border-radius: 8px; background: #fff1f0; color: #a72f2f; font-size: .875rem; }
.success { color: #285e3f; }
.success p { color: #728077; line-height: 1.5; }
.back-link { display: block; margin-top: 24px; text-align: center; color: #56705d; font-size: .875rem; text-decoration: none; }
.back-link:hover { text-decoration: underline; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }
:global(html[data-theme='dark']) .login-page { background: #000; color: #edf3ee; }
:global(html[data-theme='dark']) .language, :global(html[data-theme='dark']) .intro, :global(html[data-theme='dark']) .success p { color: #a8b8ac; }
:global(html[data-theme='dark']) .login-card { background: #121b15; border-color: #2b3c30; }
:global(html[data-theme='dark']) .card-icon { color: #b0d7b7; background: #21392a; }
:global(html[data-theme='dark']) .field label { color: #dce9df; }
:global(html[data-theme='dark']) .field input { background: #19261d; color: #edf3ee; border-color: #405648; }
:global(html[data-theme='dark']) .back-link, :global(html[data-theme='dark']) .success { color: #b0d7b7; }
:global(html[data-theme='dark']) .error { color: #ffb9b3; background: #422723; }
@media (max-width: 480px) {
  .login-header { height: 68px; padding: 0 20px; }
  .login-content { min-height: calc(100dvh - 68px); padding: 16px 16px 70px; }
  .login-card { padding: 28px 24px; }
}
.login-page { background: #f5f3ed; }
.login-header { height: 68px; border-bottom: 1px solid #b9c3b950; }
.login-content { min-height: calc(100dvh - 68px); padding: 32px 20px; }
.auth-frame { width: min(100%, 980px); display: grid; grid-template-columns: minmax(0, .95fr) minmax(0, 1fr); border-radius: 22px; overflow: hidden; box-shadow: 0 18px 65px #24392417; }
.auth-art { display: flex; align-items: flex-end; padding: 36px; background: linear-gradient(0deg, #102d29e8, transparent 70%), url('../../assets/angkor-wat-sunset.png') center / cover; }
.auth-art span { color: #fff8e9; font-size: clamp(34px, 4vw, 58px); line-height: 1.1; }
.login-card { width: 100%; padding: clamp(28px, 4vw, 54px); border: 0; border-radius: 0; box-shadow: none; }
.card-icon { display: none; }
h1 { margin-top: 0; font-size: clamp(30px, 4vw, 42px); font-weight: 500; }
.login-form { gap: 16px; }
.field select { color: inherit; }
:global(html[data-theme='dark']) .field select { background: #19261d; color: #edf3ee; border-color: #405648; }
.submit-button { border-radius: 10px; }
.back-link { margin-top: 16px; }
@media (max-width: 680px) {
  .auth-frame { grid-template-columns: 1fr; max-width: 450px; }
  .auth-art { min-height: 105px; background-position: center 52%; padding: 18px 24px; }
  .auth-art span { font-size: 28px; }
  .login-content { padding: 18px 14px; }
  .login-card { padding: 26px 24px; }
}
</style>
