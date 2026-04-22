<template>
  <section class="mx-auto max-w-2xl space-y-6 rounded-lg bg-white p-6 shadow">
    <div class="flex items-center justify-between">
      <h2 class="text-2xl font-bold">Profile Center</h2>
      <div class="flex gap-2">
        <button
          @click="loadProfile"
          :disabled="loadingProfile || !queryUsername"
          class="rounded border border-gray-300 px-3 py-2 text-sm text-gray-700 hover:bg-gray-50 disabled:opacity-50"
        >
          {{ loadingProfile ? 'Loading...' : 'Refresh' }}
        </button>
        <button
          @click="logoutUser"
          :disabled="loggingOut"
          class="rounded border border-red-300 px-3 py-2 text-sm text-red-700 hover:bg-red-50 disabled:opacity-50"
        >
          {{ loggingOut ? 'Signing out...' : 'Logout' }}
        </button>
      </div>
    </div>

    <p class="text-sm text-gray-600">
      Enter your username to load profile and update your account information.
    </p>

    <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
      <input
        v-model.trim="queryUsername"
        type="text"
        placeholder="Username"
        class="rounded border border-gray-300 px-3 py-2"
      >
      <button
        @click="loadProfile"
        :disabled="loadingProfile || !queryUsername"
        class="rounded bg-blue-600 px-4 py-2 text-white hover:bg-blue-700 disabled:opacity-50"
      >
        {{ loadingProfile ? 'Loading...' : 'Load Profile' }}
      </button>
    </div>

    <p v-if="loadError" class="text-sm text-red-600">{{ loadError }}</p>

    <div v-if="profile" class="space-y-4 rounded border border-gray-200 p-4">
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <p class="text-sm"><span class="font-semibold">Username:</span> {{ profile.username }}</p>
        <p class="text-sm"><span class="font-semibold">Email:</span> {{ profile.email }}</p>
        <p class="text-sm"><span class="font-semibold">Joined:</span> {{ formatDate(profile.date_joined) }}</p>
        <p class="text-sm">
          <span class="font-semibold">Last Login:</span>
          {{ profile.last_login ? formatDate(profile.last_login) : 'Never' }}
        </p>
      </div>

      <div class="grid grid-cols-1 gap-3 sm:grid-cols-3 rounded bg-gray-50 p-3 text-sm">
        <p><span class="font-semibold">Orders:</span> {{ profile.stats.order_count }}</p>
        <p><span class="font-semibold">Paid Orders:</span> {{ profile.stats.paid_order_count }}</p>
        <p>
          <span class="font-semibold">Latest Order:</span>
          {{ profile.stats.latest_order_at ? formatDate(profile.stats.latest_order_at) : 'N/A' }}
        </p>
      </div>

      <form class="space-y-3" @submit.prevent="updateProfile">
        <h3 class="text-lg font-semibold">Update Profile</h3>
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <input
            v-model.trim="editForm.first_name"
            type="text"
            placeholder="First name"
            class="rounded border border-gray-300 px-3 py-2"
          >
          <input
            v-model.trim="editForm.last_name"
            type="text"
            placeholder="Last name"
            class="rounded border border-gray-300 px-3 py-2"
          >
        </div>
        <input
          v-model.trim="editForm.email"
          type="email"
          placeholder="Email"
          class="w-full rounded border border-gray-300 px-3 py-2"
        >
        <input
          v-model="editForm.current_password"
          type="password"
          placeholder="Current password (required)"
          class="w-full rounded border border-gray-300 px-3 py-2"
        >

        <p v-if="updateError" class="text-sm text-red-600">{{ updateError }}</p>
        <p v-if="updateSuccess" class="text-sm text-green-700">{{ updateSuccess }}</p>

        <button
          type="submit"
          :disabled="updatingProfile"
          class="w-full rounded bg-green-600 px-4 py-2 text-white hover:bg-green-700 disabled:opacity-50"
        >
          {{ updatingProfile ? 'Updating...' : 'Save Changes' }}
        </button>
      </form>
    </div>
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
    })
    profile.value = response.data.user
    updateEditForm(response.data.user)
  } catch (error: any) {
    profile.value = null
    loadError.value = error?.response?.data?.detail || 'Failed to load profile.'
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
