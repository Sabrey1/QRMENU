<script setup>
import { onMounted, ref } from 'vue'
import { api, ApiError } from '../../../services/api-services'
import { adminToken } from '../../../services/admin-session'
import { inject } from 'vue'

const { signOut } = inject('adminContext')
const users = ref([])
const loading = ref(true)
const error = ref('')
const approvingId = ref(null)
const message = ref('')

async function loadUsers() {
  loading.value = true
  error.value = ''
  message.value = ''
  try {
    users.value = await api.listPendingUsers(adminToken.value)
  } catch (cause) {
    if (cause instanceof ApiError && cause.status === 401) { signOut(); return }
    error.value = cause instanceof ApiError && cause.status === 403 ? 'adminNoPermission' : 'adminLoadError'
  } finally {
    loading.value = false
  }
}

async function approve(user) {
  if (approvingId.value !== null) return
  approvingId.value = user.id
  error.value = ''
  message.value = ''
  try {
    await api.approveUser(user.id, adminToken.value)
    users.value = users.value.filter(candidate => candidate.id !== user.id)
    message.value = 'userApprovalSuccess'
  } catch (cause) {
    if (cause instanceof ApiError && cause.status === 401) { signOut(); return }
    error.value = cause instanceof ApiError && cause.status === 403 ? 'adminNoPermission' : 'adminWriteError'
  } finally {
    approvingId.value = null
  }
}

onMounted(loadUsers)
</script>

<template>
  <section class="pending-page">
    <header class="page-heading">
      <h1>{{ $t('pendingUsers') }}</h1>
      <button type="button" class="refresh-button" :disabled="loading" :aria-label="$t('refresh')" :title="$t('refresh')" @click="loadUsers">
        <svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M20 12a8 8 0 1 1-2.34-5.66M20 4v4h-4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
      </button>
    </header>
    <p v-if="message" class="success" role="status">{{ $t(message) }}</p>
    <p v-if="error" class="error" role="alert">{{ $t(error) }}</p>
    <div class="list-card">
      <p v-if="loading" class="state" role="status">{{ $t('adminLoading') }}</p>
      <p v-else-if="error" class="state">{{ $t('adminLoadError') }}</p>
      <p v-else-if="!users.length" class="state">{{ $t('noPendingUsers') }}</p>
      <div v-else class="table-wrap">
        <table>
          <thead><tr><th scope="col">{{ $t('adminName') }}</th><th scope="col">{{ $t('email') }}</th><th scope="col">{{ $t('adminJoined') }}</th><th scope="col"></th></tr></thead>
          <tbody>
            <tr v-for="user in users" :key="user.id">
              <td>{{ user.name }}</td>
              <td>{{ user.email }}</td>
              <td>{{ user.created_at ? new Date(user.created_at).toLocaleDateString() : '—' }}</td>
              <td class="approve-cell"><button type="button" :disabled="approvingId !== null" @click="approve(user)">{{ $t(approvingId === user.id ? 'pleaseWait' : 'approveUser') }}</button></td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>
</template>

<style scoped>
.pending-page { max-width: 1100px; margin: 0 auto; }
.page-heading { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-bottom: 24px; }
h1 { margin: 0; color: #20382a; font-size: clamp(1.65rem, 3vw, 2rem); }
.page-heading button, .approve-cell button { padding: 9px 14px; border: 1px solid #285a42; border-radius: 8px; color: #fff; background: #285a42; font: inherit; font-weight: 650; cursor: pointer; }
.page-heading button:disabled, .approve-cell button:disabled { cursor: wait; opacity: .6; }
.page-heading .refresh-button { display: grid; place-items: center; width: 42px; height: 42px; padding: 0; }
.refresh-button svg { width: 20px; height: 20px; }
.list-card { overflow: hidden; border: 1px solid #e0e9e1; border-radius: 13px; background: #fff; box-shadow: 0 4px 18px rgb(37 72 47 / 3%); }
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; text-align: left; font-size: .9rem; }
th { padding: 14px 20px; color: #718178; background: #fafcf9; font-size: .78rem; font-weight: 650; }
td { padding: 15px 20px; border-top: 1px solid #edf1ed; color: #374b3e; }
.approve-cell { width: 1%; text-align: right; white-space: nowrap; }
.state { margin: 0; padding: 44px 24px; color: #77867b; text-align: center; }
.success, .error { margin: 0 0 14px; }
.success { color: #287241; }
.error { color: #a72f2f; }
:global(html[data-theme='dark']) h1, :global(html[data-theme='dark']) td { color: #e7f0e8; }
:global(html[data-theme='dark']) .list-card { background: #17231b; border-color: #35483a; }
:global(html[data-theme='dark']) th { color: #b2c2b5; background: #202d24; }
:global(html[data-theme='dark']) td { border-color: #35483a; }
:global(html[data-theme='dark']) .state { color: #b2c2b5; }
:global(html[data-theme='dark']) .success { color: #a8dcb2; }
@media (max-width: 600px) { th, td { padding: 12px; } }
</style>
