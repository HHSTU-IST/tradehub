<template>
  <section class="panel mx-auto">
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h2 class="page-title">Profile Center</h2>
        <p class="page-subtitle mt-1">Load your account and keep your details up to date.</p>
      </div>
      <div class="flex gap-2">
        <button type="button" class="btn-secondary btn-sm" :disabled="loadingProfile || !queryUsername" @click="loadProfile">
          {{ loadingProfile ? 'Loading...' : 'Refresh' }}
        </button>
        <button type="button" class="btn-secondary btn-sm !border-status-danger-line !text-status-danger-fg hover:!bg-status-danger-tint"
          :disabled="loggingOut" @click="logoutUser">
          {{ loggingOut ? 'Signing out...' : 'Logout' }}
        </button>
      </div>
    </div>

    <div class="surface-muted space-y-3 p-4">
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div>
          <label class="label" for="profile-username">Username</label>
          <input id="profile-username" v-model.trim="queryUsername" type="text" placeholder="Enter your username"
            class="input" @keyup.enter="loadProfile">
        </div>
        <div>
          <label class="label" for="profile-query-password">Current password</label>
          <input id="profile-query-password" v-model="queryPassword" type="password" placeholder="••••••••" class="input"
            autocomplete="current-password" @keyup.enter="loadProfile">
          <p class="field-hint">Skip if you are already signed in; otherwise confirm your password to view the profile.</p>
        </div>
      </div>
      <button type="button" class="btn-primary w-full sm:w-auto" :disabled="loadingProfile || !queryUsername" @click="loadProfile">
        {{ loadingProfile ? 'Loading...' : 'Load Profile' }}
      </button>
    </div>

    <p v-if="loadError" class="alert-error">{{ loadError }}</p>

    <template v-if="profile">
      <!-- Identity card -->
      <div class="flex items-center gap-4 rounded-card border border-line-default bg-gradient-to-br from-brand-50 to-white p-5">
        <span class="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-brand-600 text-xl font-bold text-white">
          {{ profile.username.charAt(0).toUpperCase() }}
        </span>
        <div class="min-w-0">
          <p class="truncate text-lg font-bold text-content-strong">{{ profile.username }}</p>
          <p class="truncate text-sm text-content-muted">{{ profile.email }}</p>
        </div>
      </div>

      <!-- Stats -->
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div class="rounded-card border border-line-default bg-surface-raised p-4">
          <p class="text-xs font-medium uppercase tracking-wide text-content-muted">Total orders</p>
          <p class="mt-1 text-2xl font-bold tabular-nums text-content-strong">{{ profile.stats.order_count }}</p>
        </div>
        <div class="rounded-card border border-line-default bg-surface-raised p-4">
          <p class="text-xs font-medium uppercase tracking-wide text-content-muted">Paid orders</p>
          <p class="mt-1 text-2xl font-bold tabular-nums text-emerald-600">{{ profile.stats.paid_order_count }}</p>
        </div>
        <div class="rounded-card border border-line-default bg-surface-raised p-4">
          <p class="text-xs font-medium uppercase tracking-wide text-content-muted">Latest order</p>
          <p class="mt-1 text-sm font-semibold text-content-default">
            {{ profile.stats.latest_order_at ? formatDate(profile.stats.latest_order_at) : 'N/A' }}
          </p>
        </div>
      </div>

      <!-- Meta -->
      <dl class="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div class="flex items-center justify-between rounded-control border border-line-default px-4 py-3 text-sm">
          <dt class="text-content-muted">Joined</dt>
          <dd class="font-medium text-content-default">{{ formatDate(profile.date_joined) }}</dd>
        </div>
        <div class="flex items-center justify-between rounded-control border border-line-default px-4 py-3 text-sm">
          <dt class="text-content-muted">Last login</dt>
          <dd class="font-medium text-content-default">{{ profile.last_login ? formatDate(profile.last_login) : 'Never' }}</dd>
        </div>
      </dl>

      <!-- Update form -->
      <form class="space-y-4 border-t border-line-default pt-6" @submit.prevent="updateProfile">
        <h3 class="text-lg font-semibold text-content-strong">Update Profile</h3>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label class="label">First name</label>
            <input v-model.trim="editForm.first_name" type="text" placeholder="Jane" class="input">
          </div>
          <div>
            <label class="label">Last name</label>
            <input v-model.trim="editForm.last_name" type="text" placeholder="Doe" class="input">
          </div>
        </div>

        <div>
          <label class="label">Email</label>
          <input v-model.trim="editForm.email" type="email" placeholder="jane@example.com" class="input">
        </div>

        <div>
          <label class="label">Current password</label>
          <input v-model="editForm.current_password" type="password" placeholder="Required to save changes" class="input">
          <p class="field-hint">For security we need your current password to apply changes.</p>
        </div>

        <p v-if="updateError" class="alert-error">{{ updateError }}</p>
        <p v-if="updateSuccess" class="alert-success">{{ updateSuccess }}</p>

        <button type="submit" :disabled="updatingProfile" class="btn-success btn-block">
          {{ updatingProfile ? 'Updating...' : 'Save Changes' }}
        </button>
      </form>
    </template>
  </section>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import api from '@/api'

interface UserStats {
  order_count: number
  paid_order_count: number
  latest_order_at: string | null
}

interface UserProfile {
  id: number
  username: string
  email: string
  first_name: string
  last_name: string
  date_joined: string
  last_login: string | null
  stats: UserStats
}

const queryUsername = ref('')
const queryPassword = ref('')
const profile = ref<UserProfile | null>(null)
const loadingProfile = ref(false)
const updatingProfile = ref(false)
const loggingOut = ref(false)
const loadError = ref('')
const updateError = ref('')
const updateSuccess = ref('')

const editForm = reactive({
  first_name: '',
  last_name: '',
  email: '',
  current_password: '',
})

const updateEditForm = (value: UserProfile) => {
  editForm.first_name = value.first_name || ''
  editForm.last_name = value.last_name || ''
  editForm.email = value.email || ''
  editForm.current_password = ''
}

const resetEditForm = () => {
  editForm.first_name = ''
  editForm.last_name = ''
  editForm.email = ''
  editForm.current_password = ''
}

const loadProfile = async () => {
  if (!queryUsername.value) {
    return
  }
  loadingProfile.value = true
  loadError.value = ''
  updateSuccess.value = ''
  try {
    const response = await api.post('/auth/profile/', {
      username: queryUsername.value,
      current_password: queryPassword.value,
    })
    profile.value = response.data.user
    updateEditForm(response.data.user)
  } catch (error: any) {
    profile.value = null
    const status = error?.response?.status
    const data = error?.response?.data || {}
    if (status === 401 || status === 403) {
      loadError.value = 'Enter your current password, or sign in, to view this profile.'
    } else {
      loadError.value =
        data.current_password?.[0] ||
        data.detail ||
        'Failed to load profile.'
    }
  } finally {
    loadingProfile.value = false
  }
}

const updateProfile = async () => {
  if (!profile.value) {
    return
  }
  updatingProfile.value = true
  updateError.value = ''
  updateSuccess.value = ''
  try {
    const response = await api.post('/auth/profile/update/', {
      username: profile.value.username,
      current_password: editForm.current_password,
      first_name: editForm.first_name,
      last_name: editForm.last_name,
      email: editForm.email,
    })
    profile.value = response.data.user
    updateEditForm(response.data.user)
    localStorage.setItem(
      'tradehub_user',
      JSON.stringify({
        id: response.data.user.id,
        username: response.data.user.username,
        email: response.data.user.email,
        first_name: response.data.user.first_name,
        last_name: response.data.user.last_name,
      })
    )
    updateSuccess.value = response.data.message || 'Profile updated successfully.'
  } catch (error: any) {
    const data = error?.response?.data || {}
    updateError.value =
      data.current_password?.[0] ||
      data.email?.[0] ||
      data.detail ||
      'Failed to update profile.'
  } finally {
    updatingProfile.value = false
  }
}

const logoutUser = async () => {
  loggingOut.value = true
  loadError.value = ''
  updateError.value = ''
  updateSuccess.value = ''
  try {
    const response = await api.post('/auth/logout/', {})
    localStorage.removeItem('tradehub_user')
    queryUsername.value = ''
    queryPassword.value = ''
    profile.value = null
    resetEditForm()
    updateSuccess.value = response.data?.message || 'Logout successful.'
  } catch (error: any) {
    loadError.value = error?.response?.data?.detail || 'Logout failed.'
  } finally {
    loggingOut.value = false
  }
}

const formatDate = (value: string) => new Date(value).toLocaleString()

onMounted(() => {
  const storedUser = localStorage.getItem('tradehub_user')
  if (!storedUser) {
    return
  }
  try {
    const parsed = JSON.parse(storedUser)
    if (parsed?.username) {
      queryUsername.value = parsed.username
      loadProfile()
    }
  } catch {
    localStorage.removeItem('tradehub_user')
  }
})
</script>
