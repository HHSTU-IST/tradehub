<template>
  <section class="page mx-auto max-w-4xl">
    <div class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <h2 class="page-title">Shipping Addresses</h2>
        <p class="page-subtitle mt-1">Manage where your orders are delivered.</p>
      </div>
      <button type="button" class="btn-secondary btn-sm" :disabled="loading || !username || !currentPassword" @click="loadAddresses">
        <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4" :class="{ 'animate-spin': loading }">
          <path d="M20 11a8 8 0 1 0-1.6 5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
          <path d="M20 5v6h-6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
        {{ loading ? 'Loading...' : 'Refresh' }}
      </button>
    </div>

    <!-- Auth gate -->
    <div class="card">
      <div class="card-body">
        <h3 class="mb-1 text-base font-semibold text-content-strong">Account verification</h3>
        <p class="mb-4 text-sm text-content-muted">
          Enter your username and current password. The password is required to view your saved addresses and for any create, update or delete action.
        </p>
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label class="label">Username</label>
            <input v-model.trim="username" type="text" placeholder="Your username" class="input">
          </div>
          <div>
            <label class="label">Current password</label>
            <input v-model="currentPassword" type="password" placeholder="••••••••" class="input">
          </div>
        </div>
      </div>
    </div>

    <p v-if="loadError" class="alert-error">{{ loadError }}</p>
    <p v-if="successMessage" class="alert-success">{{ successMessage }}</p>

    <!-- Create -->
    <form class="card" @submit.prevent="createAddress">
      <div class="card-body">
        <h3 class="mb-4 text-lg font-semibold text-content-strong">Add New Address</h3>
        <div class="space-y-4">
          <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label class="label">Recipient name</label>
              <input v-model.trim="createForm.recipient_name" type="text" placeholder="Jane Doe" class="input" required>
            </div>
            <div>
              <label class="label">Phone number</label>
              <input v-model.trim="createForm.phone" type="text" placeholder="+1 555 0100" class="input" required>
            </div>
          </div>

          <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label class="label">Province</label>
              <input v-model.trim="createForm.province" type="text" placeholder="Province" class="input" required>
            </div>
            <div>
              <label class="label">City</label>
              <input v-model.trim="createForm.city" type="text" placeholder="City" class="input" required>
            </div>
            <div>
              <label class="label">District</label>
              <input v-model.trim="createForm.district" type="text" placeholder="Optional" class="input">
            </div>
          </div>

          <div>
            <label class="label">Address line</label>
            <input v-model.trim="createForm.address_line" type="text" placeholder="123 Main St, Apt 4B" class="input" required>
          </div>

          <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label class="label">Postal code</label>
              <input v-model.trim="createForm.postal_code" type="text" placeholder="Optional" class="input">
            </div>
            <label class="checkbox-row mt-6 cursor-pointer sm:mt-[1.875rem]">
              <input v-model="createForm.is_default" type="checkbox">
              Set as default address
            </label>
          </div>

          <button type="submit" :disabled="creating || !username || !currentPassword" class="btn-primary btn-block">
            {{ creating ? 'Creating...' : 'Create Address' }}
          </button>
        </div>
      </div>
    </form>

    <!-- Empty -->
    <div v-if="addresses.length === 0" class="empty-state">
      <div class="flex h-14 w-14 items-center justify-center rounded-full bg-surface-muted text-content-subtle">
        <svg viewBox="0 0 24 24" fill="none" class="h-7 w-7">
          <path d="M12 21s7-5.5 7-11a7 7 0 1 0-14 0c0 5.5 7 11 7 11Z" stroke="currentColor" stroke-width="1.7"
            stroke-linejoin="round" />
          <circle cx="12" cy="10" r="2.5" stroke="currentColor" stroke-width="1.7" />
        </svg>
      </div>
      <p class="empty-title">No shipping addresses</p>
      <p class="empty-text">Add your first address above to speed up future checkouts.</p>
    </div>

    <!-- List -->
    <div v-else class="space-y-4">
      <article v-for="address in addresses" :key="address.id" class="card overflow-hidden">
        <div class="flex flex-wrap items-start justify-between gap-3 p-5">
          <div class="flex items-start gap-3">
            <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-control"
              :class="address.is_default ? 'bg-selected-bg text-selected-fg' : 'bg-surface-muted text-content-subtle'">
              <svg viewBox="0 0 24 24" fill="none" class="h-5 w-5">
                <path d="M12 21s7-5.5 7-11a7 7 0 1 0-14 0c0 5.5 7 11 7 11Z" stroke="currentColor" stroke-width="1.7"
                  stroke-linejoin="round" />
                <circle cx="12" cy="10" r="2.5" stroke="currentColor" stroke-width="1.7" />
              </svg>
            </span>
            <div>
              <div class="flex flex-wrap items-center gap-2">
                <h4 class="font-semibold text-content-strong">{{ address.recipient_name }}</h4>
                <span :class="address.is_default ? 'badge-brand' : 'badge-neutral'">
                  {{ address.is_default ? 'Default' : 'Normal' }}
                </span>
              </div>
              <p class="mt-0.5 text-sm text-content-muted">{{ address.phone }}</p>
              <p class="mt-1.5 text-sm text-content-default">{{ address.full_address }}</p>
              <p v-if="address.postal_code" class="mt-0.5 text-xs text-content-muted">Postal code: {{ address.postal_code }}</p>
            </div>
          </div>

          <div class="flex flex-wrap gap-2">
            <button v-if="!address.is_default" type="button" class="btn-success btn-sm"
              :disabled="updatingDefaultId === address.id || !username || !currentPassword"
              @click="setDefaultAddress(address.id)">
              {{ updatingDefaultId === address.id ? 'Updating...' : 'Set Default' }}
            </button>
            <button type="button" class="btn-amber btn-sm" @click="startEdit(address)">Edit</button>
            <button type="button" class="btn-danger btn-sm"
              :disabled="deletingId === address.id || !username || !currentPassword" @click="deleteAddress(address.id)">
              {{ deletingId === address.id ? 'Deleting...' : 'Delete' }}
            </button>
          </div>
        </div>

        <form v-if="editingId === address.id" class="space-y-4 border-t border-line-default bg-surface-page p-5"
          @submit.prevent="updateAddress(address.id)">
          <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label class="label">Recipient name</label>
              <input v-model.trim="editForm.recipient_name" type="text" class="input" required>
            </div>
            <div>
              <label class="label">Phone number</label>
              <input v-model.trim="editForm.phone" type="text" class="input" required>
            </div>
          </div>

          <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label class="label">Province</label>
              <input v-model.trim="editForm.province" type="text" class="input" required>
            </div>
            <div>
              <label class="label">City</label>
              <input v-model.trim="editForm.city" type="text" class="input" required>
            </div>
            <div>
              <label class="label">District</label>
              <input v-model.trim="editForm.district" type="text" class="input">
            </div>
          </div>

          <div>
            <label class="label">Address line</label>
            <input v-model.trim="editForm.address_line" type="text" class="input" required>
          </div>

          <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label class="label">Postal code</label>
              <input v-model.trim="editForm.postal_code" type="text" class="input">
            </div>
            <label class="checkbox-row mt-6 cursor-pointer sm:mt-[1.875rem]">
              <input v-model="editForm.is_default" type="checkbox">
              Set as default
            </label>
          </div>

          <div class="flex gap-2">
            <button type="submit" :disabled="updatingId === address.id || !username || !currentPassword" class="btn-primary btn-sm">
              {{ updatingId === address.id ? 'Saving...' : 'Save changes' }}
            </button>
            <button type="button" class="btn-secondary btn-sm" @click="cancelEdit">Cancel</button>
          </div>
        </form>
      </article>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import api from '@/api'

interface ShippingAddress {
  id: number
  recipient_name: string
  phone: string
  province: string
  city: string
  district: string
  address_line: string
  postal_code: string
  is_default: boolean
  full_address: string
}

const username = ref('')
const currentPassword = ref('')
const loading = ref(false)
const creating = ref(false)
const updatingId = ref<number | null>(null)
const updatingDefaultId = ref<number | null>(null)
const deletingId = ref<number | null>(null)
const editingId = ref<number | null>(null)
const loadError = ref('')
const successMessage = ref('')

const addresses = ref<ShippingAddress[]>([])

const createForm = reactive({
  recipient_name: '',
  phone: '',
  province: '',
  city: '',
  district: '',
  address_line: '',
  postal_code: '',
  is_default: false,
})

const editForm = reactive({
  recipient_name: '',
  phone: '',
  province: '',
  city: '',
  district: '',
  address_line: '',
  postal_code: '',
  is_default: false,
})

const resetCreateForm = () => {
  createForm.recipient_name = ''
  createForm.phone = ''
  createForm.province = ''
  createForm.city = ''
  createForm.district = ''
  createForm.address_line = ''
  createForm.postal_code = ''
  createForm.is_default = false
}

const mapServerError = (error: any) => {
  const data = error?.response?.data || {}
  return (
    data.detail ||
    data.current_password?.[0] ||
    data.username?.[0] ||
    'Request failed.'
  )
}

const loadAddresses = async () => {
  if (!username.value || !currentPassword.value) {
    return
  }

  loading.value = true
  loadError.value = ''
  successMessage.value = ''
  try {
    const response = await api.post('/auth/addresses/list/', {
      username: username.value,
      current_password: currentPassword.value,
    })
    addresses.value = response.data.addresses || []
  } catch (error: any) {
    addresses.value = []
    loadError.value = mapServerError(error)
  } finally {
    loading.value = false
  }
}

const createAddress = async () => {
  creating.value = true
  loadError.value = ''
  successMessage.value = ''
  try {
    await api.post('/auth/addresses/', {
      username: username.value,
      current_password: currentPassword.value,
      ...createForm,
    })
    successMessage.value = 'Address created successfully.'
    resetCreateForm()
    await loadAddresses()
  } catch (error: any) {
    loadError.value = mapServerError(error)
  } finally {
    creating.value = false
  }
}

const startEdit = (address: ShippingAddress) => {
  editingId.value = address.id
  editForm.recipient_name = address.recipient_name
  editForm.phone = address.phone
  editForm.province = address.province
  editForm.city = address.city
  editForm.district = address.district || ''
  editForm.address_line = address.address_line
  editForm.postal_code = address.postal_code || ''
  editForm.is_default = address.is_default
}

const cancelEdit = () => {
  editingId.value = null
}

const updateAddress = async (addressId: number) => {
  updatingId.value = addressId
  loadError.value = ''
  successMessage.value = ''
  try {
    await api.post(`/auth/addresses/${addressId}/update/`, {
      username: username.value,
      current_password: currentPassword.value,
      ...editForm,
    })
    successMessage.value = 'Address updated successfully.'
    editingId.value = null
    await loadAddresses()
  } catch (error: any) {
    loadError.value = mapServerError(error)
  } finally {
    updatingId.value = null
  }
}

const setDefaultAddress = async (addressId: number) => {
  updatingDefaultId.value = addressId
  loadError.value = ''
  successMessage.value = ''
  try {
    await api.post(`/auth/addresses/${addressId}/default/`, {
      username: username.value,
      current_password: currentPassword.value,
    })
    successMessage.value = 'Default address updated successfully.'
    await loadAddresses()
  } catch (error: any) {
    loadError.value = mapServerError(error)
  } finally {
    updatingDefaultId.value = null
  }
}

const deleteAddress = async (addressId: number) => {
  deletingId.value = addressId
  loadError.value = ''
  successMessage.value = ''
  try {
    await api.post(`/auth/addresses/${addressId}/delete/`, {
      username: username.value,
      current_password: currentPassword.value,
    })
    successMessage.value = 'Address deleted successfully.'
    if (editingId.value === addressId) {
      editingId.value = null
    }
    await loadAddresses()
  } catch (error: any) {
    loadError.value = mapServerError(error)
  } finally {
    deletingId.value = null
  }
}

onMounted(() => {
  const storedUser = localStorage.getItem('tradehub_user')
  if (!storedUser) {
    return
  }

  try {
    const parsed = JSON.parse(storedUser)
    if (parsed?.username) {
      username.value = parsed.username
      loadAddresses()
    }
  } catch {
    localStorage.removeItem('tradehub_user')
  }
})
</script>
