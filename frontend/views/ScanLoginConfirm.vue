<template>
  <section class="panel mx-auto max-w-lg">
    <div class="text-center">
      <span class="mx-auto flex h-12 w-12 items-center justify-center rounded-card bg-gradient-to-br from-emerald-500 to-emerald-700 text-white shadow-sm">
        <svg viewBox="0 0 24 24" fill="none" class="h-6 w-6">
          <path d="M4 8V6a2 2 0 0 1 2-2h2M16 4h2a2 2 0 0 1 2 2v2M20 16v2a2 2 0 0 1-2 2h-2M8 20H6a2 2 0 0 1-2-2v-2"
            stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
          <path d="M8 12h8" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
        </svg>
      </span>
      <h2 class="page-title mt-4">WeChat Scan Confirmation</h2>
      <p class="page-subtitle mt-1">Confirm your identity to finish signing in on the desktop.</p>
    </div>

    <div class="surface-muted p-3">
      <div class="flex items-center justify-between gap-3 text-sm">
        <span class="text-content-muted">Session</span>
        <span class="truncate font-mono text-xs text-content-default">{{ sessionId }}</span>
      </div>
      <div class="mt-2 flex items-center justify-between gap-3 text-sm">
        <span class="text-content-muted">Status</span>
        <span class="badge" :class="statusBadgeClass">{{ status }}</span>
      </div>
    </div>

    <form class="space-y-4" @submit.prevent="confirmScanLogin">
      <div>
        <label class="label" for="scan-username">Username</label>
        <input id="scan-username" v-model.trim="form.username" type="text" required placeholder="Your username" class="input"
          autocomplete="username">
      </div>
      <div>
        <label class="label" for="scan-password">Password</label>
        <input id="scan-password" v-model="form.password" type="password" required placeholder="••••••••" class="input"
          autocomplete="current-password">
      </div>

      <p v-if="errorMessage" class="alert-error">{{ errorMessage }}</p>
      <p v-if="successMessage" class="alert-success">{{ successMessage }}</p>

      <div class="flex flex-col gap-2 sm:flex-row">
        <button type="submit" :disabled="submitting || status !== 'pending'" class="btn-primary flex-1">
          {{ submitting ? 'Confirming...' : 'Confirm WeChat Login' }}
        </button>
        <button type="button" :disabled="submitting" class="btn-secondary flex-1" @click="loadStatus">
          Refresh Status
        </button>
      </div>
    </form>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'

import api from '@/api'

const route = useRoute()
const sessionId = String(route.params.sessionId || '')
const WECHAT_PROVIDER = 'wechat'
const provider = String(route.query.provider || WECHAT_PROVIDER).toLowerCase()

const form = reactive({
  username: '',
  password: '',
})

const status = ref('pending')
const submitting = ref(false)
const errorMessage = ref('')
const successMessage = ref('')

const statusBadgeClass = computed(() => {
  switch (status.value) {
    case 'confirmed':
    case 'consumed':
      return 'badge-success'
    case 'expired':
    case 'invalid':
      return 'badge-danger'
    default:
      return 'badge-warn'
  }
})

const loadStatus = async () => {
  if (!sessionId) {
    status.value = 'invalid'
    errorMessage.value = 'Invalid session id.'
    return
  }
  if (provider !== WECHAT_PROVIDER) {
    status.value = 'invalid'
    errorMessage.value = 'Only WeChat scan login is supported.'
    return
  }
  try {
    const response = await api.get(`/auth/scan-login/status/${sessionId}/`)
    if (response.data?.provider && response.data.provider !== WECHAT_PROVIDER) {
      status.value = 'invalid'
      errorMessage.value = 'Only WeChat scan login is supported.'
      return
    }
    status.value = response.data.status
  } catch (error: any) {
    errorMessage.value = error?.response?.data?.detail || 'Failed to load session status.'
  }
}

const confirmScanLogin = async () => {
  submitting.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    const response = await api.post('/auth/scan-login/confirm/', {
      session_id: sessionId,
      provider: WECHAT_PROVIDER,
      username: form.username,
      password: form.password,
    })
    status.value = response.data.status
    successMessage.value = 'WeChat scan confirmed. Return to desktop to complete login.'
    form.password = ''
  } catch (error: any) {
    errorMessage.value = error?.response?.data?.detail || 'Scan confirmation failed.'
  } finally {
    submitting.value = false
  }
}

onMounted(() => {
  loadStatus()
})
</script>
