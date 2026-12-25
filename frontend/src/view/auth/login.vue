<script setup>
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '../../services/api-services'
import { setAdminSession, safeAdminRedirect } from '../../services/admin-session'
import { isLocal, shopHostSlug, shopAdminUrl } from '../../services/hosts'
import { setLocale } from '../../i18n'
import '../../settings'

const { locale } = useI18n({ useScope: 'global' })
const route = useRoute()
const router = useRouter()
const plan = computed(() => ['free', 'monthly', 'lifetime'].includes(route.query.plan) ? route.query.plan : 'free')
const email = ref('')
const password = ref('')
const name = ref('')
const registered = ref(false)
const isRegister = computed(() => route.path === '/register')
const showPassword = ref(false)
const busy = ref(false)
const error = ref(route.query.sessionError ? 'templateRequestFailed' : '')
const status = ref('')
watch(isRegister, () => { error.value = ''; status.value = ''; password.value = ''; registered.value = false })
const menuUrl = route.query.shop ? `/?shop=${encodeURIComponent(route.query.shop)}` : '/'
const requestedShop = ref(shopHostSlug || (typeof route.query.shop === 'string' ? route.query.shop : ''))
const shopChoices = ref([])
const selectingShop = ref(false)

function chooseShop(tenant) {
  const target = safeAdminRedirect(route.query.redirect)
  if (isLocal) {
    shopChoices.value = []
    router.replace(target)
    return
  }
  selectingShop.value = true
  window.location.assign(shopAdminUrl(tenant.slug, target))
}
function cancelShopSelection() {
  shopChoices.value = []
  selectingShop.value = false
  setAdminSession('')
}

async function signIn() {
  if (busy.value) return
  error.value = ''
  status.value = ''
  const isLocal = ['localhost', '127.0.0.1', '[::1]'].includes(window.location.hostname)
  if (!window.isSecureContext && !isLocal) {
    error.value = 'templateHttpsRequired'
    return
  }

  busy.value = true
  try {
    if (isRegister.value && !registered.value) {
      const created = await api.register({ name: name.value.trim(), email: email.value.trim(), password: password.value, currency_code: 'KHR', plan: plan.value })
      requestedShop.value = created.tenant.slug
      registered.value = true
      password.value = ''
      status.value = 'registerPendingApproval'
      return
    }
    const result = await api.login(email.value.trim(), password.value, requestedShop.value)
    const token = result.access_token
    password.value = ''
    setAdminSession(token)
    if (shopHostSlug) {
      await router.replace(safeAdminRedirect(route.query.redirect))
      return
    }
    const tenants = await api.listTenants(token)
    if (!tenants.length) {
      setAdminSession('')
      error.value = 'noShopAccess'
      return
    }
    if (tenants.length === 1) {
      chooseShop(tenants[0])
      return
    }
    shopChoices.value = tenants
  } catch (cause) {
    if (cause instanceof ApiError && cause.status === 409) error.value = 'registerConflict'
    else if (cause instanceof ApiError && cause.status === 422) error.value = 'registerInvalid'
    else if (cause instanceof ApiError && cause.status === 401) error.value = 'templateLoginFailed'
    else if (cause instanceof ApiError && cause.status === 403 && cause.detail === 'Account approval is pending') error.value = 'loginPendingApproval'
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
      <div class="auth-frame">
        <div class="auth-art" aria-hidden="true">
          <div class="art-brand"><span class="art-mark">S</span><span>Sabrey Menu</span></div>
          <div class="art-preview">
            <div class="preview-heading"><span></span><span></span></div>
            <div class="preview-cover"></div>
            <div class="preview-lines"><i></i><i></i><i></i></div>
            <div class="preview-qr"></div>
          </div>
          <div class="art-orbit orbit-one"></div><div class="art-orbit orbit-two"></div>
          <div class="art-caption">{{ $t('authTagline') }}</div>
        </div>
        <div class="login-card">
        <h1 id="login-title">{{ $t(isRegister ? 'registerTitle' : 'loginWelcome') }}</h1>
        <p class="intro">{{ $t(isRegister ? 'registerIntro' : 'loginIntro') }}</p>

        <form class="login-form" @submit.prevent="signIn">
          <p v-if="error" class="error" role="alert">{{ $t(error) }}</p>
          <p v-if="status" class="success" role="status">{{ $t(status) }}</p>
          <div v-if="isRegister && !registered" class="field">
            <label for="register-name">{{ $t('registerName') }}</label>
            <input id="register-name" v-model="name" maxlength="100" required :disabled="busy || registered" />
          </div>
          <div v-if="!registered" class="field">
            <label for="login-email">{{ $t('email') }}</label>
            <input id="login-email" v-model="email" type="email" autocomplete="username" :placeholder="$t('loginEmailPlaceholder')" required :disabled="busy" />
          </div>
          <div v-if="!registered" class="field">
            <label for="login-password">{{ $t('password') }}</label>
            <div class="password-input">
              <input id="login-password" v-model="password" :type="showPassword ? 'text' : 'password'" :autocomplete="isRegister ? 'new-password' : 'current-password'" :minlength="isRegister ? 8 : undefined" :maxlength="isRegister ? 128 : undefined" :placeholder="$t('loginPasswordPlaceholder')" required :disabled="busy" />
              <button type="button" class="password-toggle" :aria-label="$t(showPassword ? 'hidePassword' : 'showPassword')" :aria-pressed="showPassword" @click="showPassword = !showPassword">
                <svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12Z"/><circle cx="12" cy="12" r="2.5"/><path v-if="showPassword" d="M4 4l16 16"/></svg>
              </button>
            </div>
          </div>
          <button v-if="!registered" class="submit-button" type="submit" :disabled="busy">{{ $t(busy ? 'pleaseWait' : isRegister ? 'registerTitle' : 'signIn') }}</button>
        </form>
        <RouterLink class="back-link" :to="{ path: isRegister ? '/login' : '/register', query: route.query }">{{ $t(isRegister ? 'signIn' : 'registerTitle') }}</RouterLink>
        <a class="back-link" :href="menuUrl">{{ $t('backToMenu') }}</a>
        </div>
      </div>
    </section>
    <div v-if="shopChoices.length" class="shop-modal-backdrop" @click.self="cancelShopSelection">
      <div class="shop-modal" role="dialog" aria-modal="true" aria-labelledby="choose-shop-title">
        <h2 id="choose-shop-title">{{ $t('chooseShopTitle') }}</h2>
        <p>{{ $t('chooseShopHelp') }}</p>
        <div class="shop-choices">
          <button v-for="tenant in shopChoices" :key="tenant.id" type="button" class="shop-choice" :disabled="selectingShop" @click="chooseShop(tenant)">
            <strong>{{ tenant.name }}</strong><span>{{ tenant.slug }}.sabrey.xyz</span>
          </button>
        </div>
        <button type="button" class="shop-cancel" :disabled="selectingShop" @click="cancelShopSelection">{{ $t('adminCancel') }}</button>
      </div>
    </div>
  </main>
</template>

<style scoped>
.login-page { min-height: 100vh; min-height: 100dvh; background: #f7f8f6; color: #1f2923; }
.login-header { height: 76px; max-width: 1200px; margin: auto; padding: 0 28px; display: flex; align-items: center; justify-content: space-between; }
.brand { color: #234b36; font-weight: 800; font-size: 1.2rem; letter-spacing: -.04em; text-decoration: none; }
.brand span { color: #6b776f; font-weight: 500; }
.language { display: flex; align-items: center; gap: 6px; color: #5d6b61; }
.language svg { width: 19px; height: 19px; stroke: currentColor; stroke-width: 1.6; }
.language select { max-width: 150px; border: 0; padding: 8px 4px; color: inherit; background: transparent; cursor: pointer; }
.login-content { min-height: 0; display: grid; place-items: center; padding: 16px 20px; }
.login-card { width: min(100%, 430px); max-height: 100%; overflow-y: auto; padding: clamp(20px, 4vh, 40px); background: #fff; border: 1px solid #e6ebe6; border-radius: 18px; box-shadow: 0 16px 45px rgba(33, 59, 43, .06); }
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
.shop-modal-backdrop { position: fixed; inset: 0; z-index: 50; display: grid; place-items: center; padding: 20px; background: rgb(12 29 22 / 55%); backdrop-filter: blur(3px); }
.shop-modal { width: min(100%, 420px); max-height: calc(100dvh - 40px); overflow-y: auto; padding: 26px; border-radius: 18px; background: #fff; color: #1f2923; box-shadow: 0 24px 70px rgb(16 43 36 / 28%); }
.shop-modal h2 { margin: 0 0 8px; font-size: 1.35rem; letter-spacing: -.03em; }
.shop-modal > p { margin: 0 0 18px; color: #728077; line-height: 1.55; }
.shop-choices { display: grid; gap: 10px; }
.shop-choice { display: grid; gap: 4px; width: 100%; padding: 14px 16px; border: 1px solid #d9e1da; border-radius: 10px; background: #f8faf8; color: #234b36; text-align: left; cursor: pointer; }
.shop-choice:hover:not(:disabled) { border-color: #598466; background: #edf5ee; }
.shop-choice strong { font-size: .95rem; }
.shop-choice span { color: #728077; font-size: .8rem; }
.shop-choice:disabled, .shop-cancel:disabled { opacity: .6; cursor: wait; }
.shop-cancel { width: 100%; min-height: 44px; margin-top: 16px; border: 1px solid #e8a8ae; border-radius: 9px; background: #fff1f2; color: #a51e2b; font: inherit; font-weight: 600; cursor: pointer; }
:global(html[data-theme='dark']) .shop-modal { background: #121b15; color: #edf3ee; }
:global(html[data-theme='dark']) .shop-modal > p, :global(html[data-theme='dark']) .shop-choice span { color: #a8b8ac; }
:global(html[data-theme='dark']) .shop-choice { border-color: #2b3c30; background: #19261d; color: #dce9df; }
:global(html[data-theme='dark']) .login-page { background: #000; color: #edf3ee; }
:global(html[data-theme='dark']) .language, :global(html[data-theme='dark']) .intro, :global(html[data-theme='dark']) .success p { color: #a8b8ac; }
:global(html[data-theme='dark']) .login-card { background: #121b15; border-color: #2b3c30; }
:global(html[data-theme='dark']) .card-icon { color: #b0d7b7; background: #21392a; }
:global(html[data-theme='dark']) .field label { color: #dce9df; }
:global(html[data-theme='dark']) .field input { background: #19261d; color: #edf3ee; border-color: #405648; }
:global(html[data-theme='dark']) .back-link, :global(html[data-theme='dark']) .success { color: #b0d7b7; }
:global(html[data-theme='dark']) .error { color: #ffb9b3; background: #422723; }
@media (max-width: 480px) {
  .login-page { grid-template-rows: 68px minmax(0, 1fr); }
  .login-header { height: 68px; padding: 0 20px; }
  .login-content { padding: 12px 16px; }
  .login-card { padding: 28px 24px; }
}

/* Auth page refresh: full-screen layout with a compact, responsive form. */
.login-page {
  height: 100vh;
  height: 100dvh;
  min-height: 0;
  display: grid;
  grid-template-rows: 76px minmax(0, 1fr);
  overflow: hidden;
  background: radial-gradient(ellipse at 18% 22%, #e4f0e6 0, transparent 35%), #f5f7f4;
}
.login-header { width: min(1160px, 100%); height: 76px; justify-content: flex-end; }
.login-content { min-height: 0; padding: 18px 28px; }
.auth-frame {
  width: min(100%, 1040px);
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(390px, 460px);
  align-items: stretch;
  filter: drop-shadow(0 24px 54px rgb(31 60 41 / 10%));
}
.auth-art {
  position: relative;
  min-height: 640px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 38px;
  border: 1px solid #315e43;
  border-radius: 24px 0 0 24px;
  color: #f1f7f1;
  background: linear-gradient(145deg, #19432d, #2b6845 65%, #397450);
}
.art-brand { z-index: 1; display: flex; align-items: center; gap: 11px; font-size: 1.05rem; font-weight: 750; letter-spacing: -.02em; }
.art-mark { width: 38px; height: 38px; display: grid; place-items: center; border: 1px solid rgb(255 255 255 / 30%); border-radius: 12px; background: rgb(255 255 255 / 12%); }
.art-caption { z-index: 1; font-size: 1rem; font-weight: 600; letter-spacing: .01em; }
.art-preview {
  position: absolute;
  z-index: 1;
  inset: 50% auto auto 50%;
  width: min(70%, 290px);
  min-height: 340px;
  padding: 22px;
  transform: translate(-50%, -50%) rotate(-4deg);
  border: 1px solid rgb(255 255 255 / 55%);
  border-radius: 20px;
  background: #fff;
  box-shadow: 0 24px 55px rgb(9 35 20 / 24%);
}
.preview-heading { display: flex; justify-content: space-between; margin-bottom: 16px; }
.preview-heading span:first-child { width: 42%; height: 9px; border-radius: 9px; background: #245c3b; }
.preview-heading span:last-child { width: 20px; height: 20px; margin-top: -5px; border-radius: 50%; background: #e8f0e9; }
.preview-cover { height: 126px; border-radius: 13px; background: linear-gradient(135deg, #e6d6b4, #c48d57 52%, #697d53); }
.preview-lines { display: grid; gap: 9px; margin-top: 18px; }
.preview-lines i { height: 8px; border-radius: 8px; background: #e7ece7; }
.preview-lines i:first-child { width: 72%; background: #b8c9ba; }
.preview-lines i:last-child { width: 54%; }
.preview-qr { position: absolute; right: 22px; bottom: 19px; width: 48px; height: 48px; border: 5px solid white; outline: 1px solid #dfe7df; background: repeating-conic-gradient(#274f35 0 25%, #fff 0 50%) 0 / 9px 9px; }
.art-orbit { position: absolute; border: 1px solid rgb(255 255 255 / 13%); border-radius: 50%; }
.orbit-one { width: 520px; height: 520px; top: 12%; left: 13%; }
.orbit-two { width: 680px; height: 680px; top: -2%; left: -2%; }
.login-card {
  width: 100%;
  max-height: min(100%, 760px);
  overflow-y: auto;
  align-self: center;
  padding: clamp(28px, 4vh, 42px);
  border: 1px solid #e4eae4;
  border-left: 0;
  border-radius: 0 24px 24px 0;
  box-shadow: none;
}
.card-icon { border-radius: 14px; }
.intro { margin-bottom: 22px; }
.login-form { gap: 15px; }
.field { gap: 6px; }
.field select, .field input { height: 46px; border-color: #d9e2da; background: #fbfcfb; transition: border-color .16s ease, box-shadow .16s ease, background .16s ease; }
.field input:focus, .field select:focus { outline: none; border-color: #5b936b; background: white; box-shadow: 0 0 0 3px rgb(63 125 79 / 13%); }
.submit-button { min-height: 46px; margin-top: 2px; background: linear-gradient(135deg, #2c7046, #245b39); box-shadow: 0 8px 18px rgb(35 93 56 / 17%); transition: transform .16s ease, box-shadow .16s ease; }
.submit-button:hover:not(:disabled) { transform: translateY(-1px); box-shadow: 0 11px 22px rgb(35 93 56 / 23%); }
.back-link { margin-top: 16px; }
@media (max-width: 760px) {
  .login-page { grid-template-rows: 64px minmax(0, 1fr); }
  .login-header { height: 64px; padding: 0 20px; }
  .login-content { padding: 10px 18px 16px; }
  .auth-frame { width: min(100%, 460px); display: block; filter: none; }
  .auth-art { display: none; }
  .login-card { max-height: 100%; padding: 28px clamp(22px, 7vw, 34px); border: 1px solid #e4eae4; border-radius: 22px; box-shadow: 0 18px 48px rgb(31 60 41 / 9%); }
}
@media (max-height: 760px) {
  .auth-frame { width: min(100%, 460px); grid-template-columns: 1fr; }
  .auth-art { display: none; }
  .login-card { border: 1px solid #e4eae4; border-radius: 22px; box-shadow: 0 18px 48px rgb(31 60 41 / 9%); }
  .login-card { padding-top: 22px; padding-bottom: 22px; }
  .card-icon { width: 40px; height: 40px; }
  h1 { margin-top: 14px; font-size: 1.55rem; }
  .intro { margin-bottom: 14px; }
  .login-form { gap: 10px; }
  .field select, .field input { height: 42px; }
  .submit-button { min-height: 42px; }
  .back-link { margin-top: 10px; }
}
@media (max-height: 620px) {
  .login-card { padding-top: 14px; padding-bottom: 14px; }
  .card-icon { display: none; }
  h1 { margin: 0 0 5px; }
  .intro { margin-bottom: 10px; }
  .login-form { gap: 8px; }
  .field select, .field input { height: 38px; }
  .submit-button { min-height: 38px; }
  .back-link { margin-top: 7px; }
}
</style>
