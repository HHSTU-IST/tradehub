<template>
  <section class="mx-auto max-w-lg space-y-6 rounded-lg bg-white p-6 shadow">
    <h2 class="text-2xl font-bold">WeChat Scan Confirmation</h2>

    <p class="text-sm text-gray-600 break-all">
      Session: {{ sessionId }}
    </p>

    <p class="text-sm">
      <span class="font-semibold">Status:</span>
      <span class="ml-1 capitalize">{{ status }}</span>
    </p>

    <form class="space-y-3" @submit.prevent="confirmScanLogin">
      <input v-model.trim="form.username" type="text" required placeholder="Username" autocomplete="username"
        class="w-full rounded border border-gray-300 px-3 py-2">
      <input v-model="form.password" type="password" required placeholder="Password" autocomplete="current-password"
        class="w-full rounded border border-gray-300 px-3 py-2">

      <p v-if="errorMessage" class="text-sm text-red-600">{{ errorMessage }}</p>
      <p v-if="successMessage" class="text-sm text-green-700">{{ successMessage }}</p>

      <div class="flex gap-2">
        <button type="submit" :disabled="submitting || status !== 'pending'"
          class="flex-1 rounded bg-blue-600 px-4 py-2 text-white hover:bg-blue-700 disabled:opacity-50">
          {{ submitting ? 'Confirming...' : 'Confirm WeChat Login' }}
        </button>
        <button type="button" @click="loadStatus" :disabled="submitting"
          class="flex-1 rounded border border-gray-300 px-4 py-2 text-gray-700 hover:bg-gray-50 disabled:opacity-50">
          Refresh Status
        </button>
      </div>
    </form>
  </section>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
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
