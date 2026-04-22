<template>
  <section class="mx-auto max-w-xl space-y-6 rounded-lg bg-white p-6 shadow">
    <div class="flex items-center justify-between">
      <h2 class="text-2xl font-bold">Admin Login</h2>
      <a
        :href="adminConsoleUrl"
        target="_blank"
        rel="noopener noreferrer"
        class="rounded border border-gray-300 px-3 py-2 text-sm text-gray-700 hover:bg-gray-50"
      >
        Open Admin
      </a>
    </div>

    <p class="text-sm text-gray-600">
      Sign in with a staff or superuser account to access Django admin.
    </p>

    <div v-if="authenticated && adminUser" class="rounded border border-green-200 bg-green-50 p-4 text-sm text-green-800">
      <p class="font-semibold">Logged in as {{ adminUser.username }}</p>
      <p>Email: {{ adminUser.email || 'N/A' }}</p>
      <p>Staff: {{ adminUser.is_staff ? 'Yes' : 'No' }} · Superuser: {{ adminUser.is_superuser ? 'Yes' : 'No' }}</p>
    </div>

    <form class="space-y-4" @submit.prevent="submitLogin">
      <div>
        <label class="mb-1 block text-sm font-medium text-gray-700">Username</label>
        <input
          v-model.trim="form.username"
          type="text"
          required
          autocomplete="username"
          class="w-full rounded border border-gray-300 px-3 py-2"
        >
      </div>

      <div>
        <label class="mb-1 block text-sm font-medium text-gray-700">Password</label>
        <input
          v-model="form.password"
          type="password"
          required
          autocomplete="current-password"
          class="w-full rounded border border-gray-300 px-3 py-2"
        >
      </div>

      <p v-if="errorMessage" class="text-sm text-red-600">{{ errorMessage }}</p>
      <p v-if="successMessage" class="text-sm text-green-700">{{ successMessage }}</p>

      <div class="flex gap-2">
        <button
          type="submit"
          :disabled="submitting"
          class="flex-1 rounded bg-blue-600 py-2 text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {{ submitting ? 'Signing in...' : 'Admin Sign In' }}
        </button>
        <button
          type="button"
          :disabled="loggingOut || !authenticated"
          @click="submitLogout"
          class="flex-1 rounded border border-gray-300 py-2 text-gray-700 hover:bg-gray-50 disabled:opacity-50"
        >
          {{ loggingOut ? 'Signing out...' : 'Sign Out' }}
        </button>
      </div>
    </form>
  </section>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import api from '@/api'

interface AdminUser {
  id: number
  username: string
  email: string
  first_name: string
  last_name: string
  is_staff: boolean
  is_superuser: boolean
}

const form = reactive({
  username: '',
  password: '',
})

const adminConsoleUrl = `${window.location.protocol}//${window.location.hostname}:8000/admin/`
const submitting = ref(false)
const loggingOut = ref(false)
const authenticated = ref(false)
const adminUser = ref<AdminUser | null>(null)
const errorMessage = ref('')
const successMessage = ref('')

const clearMessages = () => {
  errorMessage.value = ''
  successMessage.value = ''
}

const loadAdminStatus = async () => {
  try {
    const response = await api.get('/auth/admin/status/')
    authenticated.value = Boolean(response.data?.authenticated)
    adminUser.value = authenticated.value ? (response.data.admin as AdminUser) : null
    if (adminUser.value) {
      localStorage.setItem('tradehub_admin_user', JSON.stringify(adminUser.value))
    } else {
      localStorage.removeItem('tradehub_admin_user')
    }
  } catch {
    authenticated.value = false
    adminUser.value = null
  }
}

const submitLogin = async () => {
  clearMessages()
  submitting.value = true
  try {
    const response = await api.post('/auth/admin/login/', {
      username: form.username,
      password: form.password,
    })
    authenticated.value = true
    adminUser.value = response.data.admin as AdminUser
    localStorage.setItem('tradehub_admin_user', JSON.stringify(adminUser.value))
    successMessage.value = response.data.message || 'Admin login successful.'
    form.password = ''
  } catch (error: any) {
    const data = error?.response?.data || {}
    errorMessage.value = data.detail || 'Admin login failed.'
  } finally {
    submitting.value = false
  }
}

const submitLogout = async () => {
  clearMessages()
  loggingOut.value = true
  try {
    const response = await api.post('/auth/admin/logout/', {})
    authenticated.value = false
    adminUser.value = null
    localStorage.removeItem('tradehub_admin_user')
    successMessage.value = response.data?.message || 'Admin logout successful.'
  } catch (error: any) {
    const data = error?.response?.data || {}
    errorMessage.value = data.detail || 'Admin logout failed.'
  } finally {
    loggingOut.value = false
  }
}

onMounted(() => {
  const cached = localStorage.getItem('tradehub_admin_user')
  if (cached) {
    try {
      adminUser.value = JSON.parse(cached) as AdminUser
      authenticated.value = true
      form.username = adminUser.value.username
    } catch {
      localStorage.removeItem('tradehub_admin_user')
    }
  }
  void loadAdminStatus()
})
</script>
