<template>
  <section class="panel mx-auto">
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h2 class="page-title">Admin Login</h2>
        <p class="page-subtitle mt-1">Sign in with a staff or superuser account.</p>
      </div>
      <a :href="adminConsoleUrl" target="_blank" rel="noopener noreferrer" class="btn-secondary btn-sm">
        Open Admin
        <svg viewBox="0 0 24 24" fill="none" class="h-3.5 w-3.5">
          <path d="M14 5h5v5M19 5l-8 8" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
            stroke-linejoin="round" />
        </svg>
      </a>
    </div>

    <!-- Signed-in panel -->
    <div v-if="authenticated && adminUser" class="flex items-start gap-3 rounded-card border border-status-success-line bg-status-success-tint p-4">
      <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-emerald-600 text-white">
        <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4">
          <path d="M20 6L9 17l-5-5" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
      </span>
      <div class="text-sm text-emerald-800">
        <p class="font-semibold">Signed in as {{ adminUser.username }}</p>
        <p class="mt-0.5 text-emerald-700">{{ adminUser.email || 'No email on file' }}</p>
        <div class="mt-2 flex flex-wrap gap-1.5">
          <span class="badge" :class="adminUser.is_staff ? 'bg-emerald-600 text-white' : 'bg-status-success-tint text-status-success-fg'">
            {{ adminUser.is_staff ? 'Staff' : 'Not staff' }}
          </span>
          <span class="badge" :class="adminUser.is_superuser ? 'bg-emerald-600 text-white' : 'bg-status-success-tint text-status-success-fg'">
            {{ adminUser.is_superuser ? 'Superuser' : 'Not superuser' }}
          </span>
        </div>
      </div>
    </div>

    <form class="space-y-4" @submit.prevent="submitLogin">
      <div>
        <label class="label" for="admin-username">Username</label>
        <input id="admin-username" v-model.trim="form.username" type="text" required autocomplete="username"
          placeholder="admin" class="input">
      </div>

      <div>
        <label class="label" for="admin-password">Password</label>
        <input id="admin-password" v-model="form.password" type="password" required autocomplete="current-password"
          placeholder="••••••••" class="input">
      </div>

      <p v-if="errorMessage" class="alert-error">{{ errorMessage }}</p>
      <p v-if="successMessage" class="alert-success">{{ successMessage }}</p>

      <div class="flex gap-2">
        <button type="submit" :disabled="submitting" class="btn-primary flex-1">
          {{ submitting ? 'Signing in...' : 'Admin Sign In' }}
        </button>
        <button type="button" :disabled="loggingOut || !authenticated" class="btn-secondary flex-1" @click="submitLogout">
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
