<template>
  <section class="max-w-xl mx-auto bg-white rounded-lg shadow p-6">
    <h2 class="text-2xl font-bold mb-2">Create Account</h2>
    <p class="text-gray-600 mb-6">Register a new user for Trade Hub.</p>

    <form class="space-y-4" @submit.prevent="submitRegistration">
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label class="block text-sm font-medium text-gray-700 mb-1">First Name</label>
          <input
            v-model="form.first_name"
            type="text"
            class="w-full border rounded px-3 py-2"
            autocomplete="given-name"
          />
        </div>
        <div>
          <label class="block text-sm font-medium text-gray-700 mb-1">Last Name</label>
          <input
            v-model="form.last_name"
            type="text"
            class="w-full border rounded px-3 py-2"
            autocomplete="family-name"
          />
        </div>
      </div>

      <div>
        <label class="block text-sm font-medium text-gray-700 mb-1">Username</label>
        <input
          v-model="form.username"
          type="text"
          required
          class="w-full border rounded px-3 py-2"
          autocomplete="username"
        />
        <p v-if="errors.username" class="text-red-600 text-sm mt-1">{{ errors.username }}</p>
      </div>

      <div>
        <label class="block text-sm font-medium text-gray-700 mb-1">Email</label>
        <input
          v-model="form.email"
          type="email"
          required
          class="w-full border rounded px-3 py-2"
          autocomplete="email"
        />
        <p v-if="errors.email" class="text-red-600 text-sm mt-1">{{ errors.email }}</p>
      </div>

      <div>
        <label class="block text-sm font-medium text-gray-700 mb-1">Password</label>
        <input
          v-model="form.password"
          type="password"
          required
          minlength="8"
          class="w-full border rounded px-3 py-2"
          autocomplete="new-password"
        />
        <p v-if="errors.password" class="text-red-600 text-sm mt-1">{{ errors.password }}</p>
      </div>

      <div>
        <label class="block text-sm font-medium text-gray-700 mb-1">Confirm Password</label>
        <input
          v-model="confirmPassword"
          type="password"
          required
          minlength="8"
          class="w-full border rounded px-3 py-2"
          autocomplete="new-password"
        />
      </div>

      <p v-if="formError" class="text-red-600 text-sm">{{ formError }}</p>
      <p v-if="successMessage" class="text-green-700 text-sm">{{ successMessage }}</p>

      <button
        type="submit"
        :disabled="submitting"
        class="w-full bg-blue-600 text-white rounded py-2 hover:bg-blue-700 disabled:opacity-50"
      >
        {{ submitting ? 'Registering...' : 'Register' }}
      </button>
    </form>
  </section>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import api from '@/api'

interface RegistrationForm {
  username: string
  email: string
  password: string
  first_name: string
  last_name: string
}

const form = reactive<RegistrationForm>({
  username: '',
  email: '',
  password: '',
  first_name: '',
  last_name: '',
})

const confirmPassword = ref('')
const submitting = ref(false)
const formError = ref('')
const successMessage = ref('')
const errors = reactive<Record<string, string>>({
  username: '',
  email: '',
  password: '',
})

const clearMessages = () => {
  formError.value = ''
  successMessage.value = ''
  errors.username = ''
  errors.email = ''
  errors.password = ''
}

const submitRegistration = async () => {
  clearMessages()

  if (form.password !== confirmPassword.value) {
    formError.value = 'Passwords do not match.'
    return
  }

  submitting.value = true
  try {
    await api.post('/auth/register/', { ...form })
    successMessage.value = 'Registration successful. You can now use this account.'
    form.username = ''
    form.email = ''
    form.password = ''
    form.first_name = ''
    form.last_name = ''
    confirmPassword.value = ''
  } catch (error: any) {
    const data = error?.response?.data ?? {}
    errors.username = Array.isArray(data.username) ? data.username[0] : ''
    errors.email = Array.isArray(data.email) ? data.email[0] : ''
    errors.password = Array.isArray(data.password) ? data.password[0] : ''
    formError.value = data.detail || 'Registration failed. Please check your input.'
  } finally {
    submitting.value = false
  }
}
</script>
