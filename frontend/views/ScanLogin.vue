<template>
  <section class="mx-auto max-w-2xl space-y-6 rounded-lg bg-white p-6 shadow">
    <div class="flex items-center justify-between">
      <h2 class="text-2xl font-bold">WeChat Scan Login</h2>
      <button @click="startNewSession" :disabled="creatingSession"
        class="rounded border border-gray-300 px-3 py-2 text-sm text-gray-700 hover:bg-gray-50 disabled:opacity-50">
        {{ creatingSession ? 'Creating...' : 'Refresh QR' }}
      </button>
    </div>

    <p class="text-sm text-gray-600">
      Use WeChat on your mobile device to scan and confirm login.
    </p>

    <div v-if="errorMessage" class="rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
      {{ errorMessage }}
    </div>

    <div v-if="sessionId" class="grid grid-cols-1 gap-6 md:grid-cols-2">
      <div class="space-y-3">
        <img :src="qrImageUrl" alt="WeChat scan login QR code" class="h-56 w-56 rounded border border-gray-200">
        <p class="text-xs text-gray-500 break-all">
          {{ confirmUrl }}
        </p>
      </div>

      <div class="space-y-3">
        <p>
          <span class="font-semibold">Status:</span>
          <span class="ml-1 capitalize">{{ status }}</span>
        </p>
        <p><span class="font-semibold">Session:</span> {{ sessionId }}</p>
        <p><span class="font-semibold">Expires In:</span> {{ expiresIn }}s</p>
        <p v-if="username"><span class="font-semibold">Confirmed By:</span> {{ username }}</p>
        <p v-if="loginSuccessMessage" class="text-sm text-green-700">{{ loginSuccessMessage }}</p>
      </div>
    </div>

    <div v-if="loggedInUser"
      class="space-y-3 rounded border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800">
      <p>Logged in as {{ loggedInUser.username }} ({{ loggedInUser.email }})</p>
      <button @click="logoutCurrentUser" :disabled="loggingOut"
        class="rounded border border-red-300 px-3 py-2 text-xs text-red-700 hover:bg-red-50 disabled:opacity-50">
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
    const response = await api.get(`/auth/scan-login/status/${sessionId.value}/`)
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

  try {
    const response = await api.post('/auth/scan-login/session/', {
      provider: WECHAT_PROVIDER,
    })
    sessionId.value = response.data.session_id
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
