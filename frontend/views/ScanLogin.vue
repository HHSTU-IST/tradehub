<template>
  <section class="panel mx-auto max-w-3xl">
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h2 class="page-title">WeChat Scan Login</h2>
        <p class="page-subtitle mt-1">Scan the QR code with WeChat on your phone to sign in.</p>
      </div>
      <button type="button" class="btn-secondary btn-sm" :disabled="creatingSession" @click="startNewSession">
        <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4" :class="{ 'animate-spin': creatingSession }">
          <path d="M20 11a8 8 0 1 0-1.6 5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
          <path d="M20 5v6h-6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
        {{ creatingSession ? 'Creating...' : 'Refresh QR' }}
      </button>
    </div>

    <div v-if="errorMessage" class="alert-error">{{ errorMessage }}</div>

    <div v-if="sessionId" class="grid grid-cols-1 items-start gap-6 md:grid-cols-[auto,1fr]">
      <!-- QR -->
      <div class="mx-auto space-y-3">
        <!-- Literal white mat: QR scanners need a light quiet zone around the
             code, so this intentionally does NOT follow the theme. -->
        <div class="rounded-card border-4 border-white bg-white p-1 shadow-card">
          <img :src="qrImageUrl" alt="WeChat scan login QR code" class="h-56 w-56 rounded-[0.5rem]">
        </div>
        <p class="max-w-[14rem] break-all text-center text-[0.6875rem] leading-relaxed text-content-subtle">{{ confirmUrl }}</p>
      </div>

      <!-- Status -->
      <div class="space-y-4">
        <!-- Status pill -->
        <div class="flex items-center gap-2 rounded-control border border-line-default bg-surface-raised px-4 py-3">
          <span class="relative flex h-2.5 w-2.5">
            <span class="absolute inline-flex h-full w-full animate-ping rounded-full opacity-60"
              :class="statusDotColor"></span>
            <span class="relative inline-flex h-2.5 w-2.5 rounded-full" :class="statusDotColor"></span>
          </span>
          <span class="text-sm font-semibold capitalize text-content-default">{{ status }}</span>
        </div>

        <dl class="space-y-2 text-sm">
          <div class="flex items-center justify-between gap-4 border-b border-line-subtle pb-2">
            <dt class="text-content-muted">Session</dt>
            <dd class="truncate font-mono text-xs text-content-default">{{ sessionId }}</dd>
          </div>
          <div class="flex items-center justify-between gap-4 border-b border-line-subtle pb-2">
            <dt class="text-content-muted">Expires in</dt>
            <dd class="font-semibold tabular-nums" :class="expiresIn <= 15 ? 'text-rose-600' : 'text-content-default'">
              {{ expiresIn }}s
            </dd>
          </div>
          <div v-if="username" class="flex items-center justify-between gap-4">
            <dt class="text-content-muted">Confirmed by</dt>
            <dd class="font-medium text-content-default">{{ username }}</dd>
          </div>
        </dl>

        <p v-if="loginSuccessMessage" class="alert-success">{{ loginSuccessMessage }}</p>

        <ol class="space-y-1.5 text-xs text-content-muted">
          <li>1. Open WeChat and tap the scan icon.</li>
          <li>2. Scan the QR code on the left.</li>
          <li>3. Confirm the login on your phone.</li>
        </ol>
      </div>
    </div>

    <div v-else-if="creatingSession" class="flex flex-col items-center gap-3 py-10">
      <div class="skeleton h-56 w-56"></div>
      <div class="skeleton h-4 w-40"></div>
    </div>

    <!-- Signed-in user -->
    <div v-if="loggedInUser"
      class="flex flex-wrap items-center justify-between gap-3 rounded-card border border-status-success-line bg-status-success-tint px-4 py-3">
      <div class="flex items-center gap-3">
        <span class="flex h-9 w-9 items-center justify-center rounded-full bg-emerald-600 text-sm font-bold text-white">
          {{ loggedInUser.username.charAt(0).toUpperCase() }}
        </span>
        <div class="text-sm text-emerald-800">
          <p class="font-semibold">{{ loggedInUser.username }}</p>
          <p class="text-emerald-700">{{ loggedInUser.email }}</p>
        </div>
      </div>
      <button type="button" class="btn-secondary btn-sm !border-status-success-line !text-status-success-fg hover:!bg-status-success-tint"
        :disabled="loggingOut" @click="logoutCurrentUser">
        {{ loggingOut ? 'Signing out...' : 'Logout' }}
      </button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

import api from '@/api'

interface LoggedInUser {
  id: number
  username: string
  email: string
  first_name: string
  last_name: string
}

const creatingSession = ref(false)
const sessionId = ref('')
const status = ref('pending')
const expiresIn = ref(0)
const username = ref('')
const loginTicket = ref('')
const pollToken = ref('')
const errorMessage = ref('')
const loginSuccessMessage = ref('')
const loggedInUser = ref<LoggedInUser | null>(null)
const loggingOut = ref(false)
const completing = ref(false)
const pollingId = ref<number | null>(null)
const WECHAT_PROVIDER = 'wechat'

const confirmUrl = computed(() => {
  if (!sessionId.value) {
    return ''
  }
  return `${window.location.origin}/scan-login/confirm/${sessionId.value}?provider=${WECHAT_PROVIDER}`
})

const qrImageUrl = computed(() => {
  if (!confirmUrl.value) {
    return ''
  }
  return `https://api.qrserver.com/v1/create-qr-code/?size=240x240&data=${encodeURIComponent(confirmUrl.value)}`
})

const statusDotColor = computed(() => {
  switch (status.value) {
    case 'confirmed':
    case 'consumed':
      return 'bg-emerald-500'
    case 'expired':
      return 'bg-rose-500'
    default:
      return 'bg-amber-500'
  }
})

const stopPolling = () => {
  if (pollingId.value !== null) {
    window.clearInterval(pollingId.value)
    pollingId.value = null
  }
}

const completeLogin = async (ticket: string) => {
  if (!sessionId.value || completing.value) {
    return
  }
  completing.value = true
  try {
    const response = await api.post('/auth/scan-login/complete/', {
      session_id: sessionId.value,
      provider: WECHAT_PROVIDER,
      login_ticket: ticket,
    })
    loggedInUser.value = response.data.user
    if (response.data?.user) {
      localStorage.setItem('tradehub_user', JSON.stringify(response.data.user))
    }
    loginSuccessMessage.value = 'WeChat scan login successful.'
    status.value = response.data.status
    stopPolling()
  } catch (error: any) {
    errorMessage.value = error?.response?.data?.detail || 'Failed to complete scan login.'
  } finally {
    completing.value = false
  }
}

const pollStatus = async () => {
  if (!sessionId.value) {
    return
  }
  try {
    const response = await api.get(`/auth/scan-login/status/${sessionId.value}/`, {
      params: { poll_token: pollToken.value },
    })
    if (response.data?.provider && response.data.provider !== WECHAT_PROVIDER) {
      errorMessage.value = 'Only WeChat scan login is supported.'
      stopPolling()
      return
    }
    status.value = response.data.status
    expiresIn.value = response.data.expires_in
    username.value = response.data.username || ''
    loginTicket.value = response.data.login_ticket || ''

    if (status.value === 'confirmed' && loginTicket.value) {
      await completeLogin(loginTicket.value)
    }

    if (status.value === 'expired' || status.value === 'consumed') {
      stopPolling()
    }
  } catch (error: any) {
    errorMessage.value = error?.response?.data?.detail || 'Failed to check scan status.'
    stopPolling()
  }
}

const startPolling = () => {
  stopPolling()
  pollingId.value = window.setInterval(() => {
    pollStatus()
  }, 2000)
}

const startNewSession = async () => {
  stopPolling()
  creatingSession.value = true
  errorMessage.value = ''
  loginSuccessMessage.value = ''
  loggedInUser.value = null
  username.value = ''
  loginTicket.value = ''
  pollToken.value = ''

  try {
    const response = await api.post('/auth/scan-login/session/', {
      provider: WECHAT_PROVIDER,
    })
    sessionId.value = response.data.session_id
    pollToken.value = response.data.poll_token || ''
    status.value = response.data.status
    expiresIn.value = response.data.expires_in
    await pollStatus()
    startPolling()
  } catch (error: any) {
    errorMessage.value = error?.response?.data?.detail || 'Failed to create scan login session.'
  } finally {
    creatingSession.value = false
  }
}

const logoutCurrentUser = async () => {
  loggingOut.value = true
  errorMessage.value = ''
  try {
    const response = await api.post('/auth/logout/', {})
    localStorage.removeItem('tradehub_user')
    loggedInUser.value = null
    loginSuccessMessage.value = response.data?.message || 'Logout successful.'
  } catch (error: any) {
    errorMessage.value = error?.response?.data?.detail || 'Logout failed.'
  } finally {
    loggingOut.value = false
  }
}

onMounted(() => {
  startNewSession()
})

onBeforeUnmount(() => {
  stopPolling()
})
</script>
