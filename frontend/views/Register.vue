<template>
  <section class="panel mx-auto">
    <div class="text-center">
      <span class="mx-auto flex h-12 w-12 items-center justify-center rounded-card bg-gradient-to-br from-brand-gradient-from to-brand-gradient-to text-white shadow-sm">
        <svg viewBox="0 0 24 24" fill="none" class="h-6 w-6">
          <path d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z" stroke="currentColor" stroke-width="1.8" />
          <path d="M4.5 20a7.5 7.5 0 0 1 15 0" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
        </svg>
      </span>
      <h2 class="page-title mt-4">Create Account</h2>
      <p class="page-subtitle mt-1">Join Trade Hub and start shopping in seconds.</p>
    </div>

    <form class="space-y-4" @submit.prevent="submitRegistration">
      <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div>
          <label class="label" for="reg-first">First name</label>
          <input id="reg-first" v-model="form.first_name" type="text" placeholder="Jane" class="input"
            autocomplete="given-name">
        </div>
        <div>
          <label class="label" for="reg-last">Last name</label>
          <input id="reg-last" v-model="form.last_name" type="text" placeholder="Doe" class="input"
            autocomplete="family-name">
        </div>
      </div>

      <div>
        <label class="label" for="reg-username">Username</label>
        <input id="reg-username" v-model="form.username" type="text" required class="input" placeholder="janedoe"
          autocomplete="username" :class="{ 'border-rose-400': errors.username }">
        <p v-if="errors.username" class="field-error">{{ errors.username }}</p>
      </div>

      <div>
        <label class="label" for="reg-email">Email</label>
        <input id="reg-email" v-model="form.email" type="email" required class="input" placeholder="jane@example.com"
          autocomplete="email" :class="{ 'border-rose-400': errors.email }">
        <p v-if="errors.email" class="field-error">{{ errors.email }}</p>
      </div>

      <div>
        <label class="label" for="reg-password">Password</label>
        <input id="reg-password" v-model="form.password" type="password" required minlength="8" class="input"
          placeholder="At least 8 characters" autocomplete="new-password"
          :class="{ 'border-rose-400': errors.password }">
        <p v-if="errors.password" class="field-error">{{ errors.password }}</p>
        <p v-else class="field-hint">Use at least 8 characters.</p>
      </div>

      <div>
        <label class="label" for="reg-confirm">Confirm password</label>
        <input id="reg-confirm" v-model="confirmPassword" type="password" required minlength="8" class="input"
          placeholder="Repeat your password" autocomplete="new-password">
      </div>

      <p v-if="formError" class="alert-error">{{ formError }}</p>
      <p v-if="successMessage" class="alert-success">{{ successMessage }}</p>

      <button type="submit" :disabled="submitting" class="btn-primary btn-block btn-lg">
        {{ submitting ? 'Registering...' : 'Create account' }}
      </button>
    </form>

    <p class="border-t border-line-default pt-4 text-center text-sm text-content-muted">
      Already have an account?
      <router-link to="/scan-login" class="link">Sign in with WeChat</router-link>
    </p>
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
    const response = await api.post('/auth/register/', { ...form })
    if (response.data?.user) {
      localStorage.setItem('tradehub_user', JSON.stringify(response.data.user))
    }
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
