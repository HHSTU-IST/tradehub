<template>
  <section class="mx-auto max-w-4xl space-y-6 rounded-lg bg-white p-6 shadow">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h2 class="text-2xl font-bold">Shipping Addresses</h2>
      <button
        @click="loadAddresses"
        :disabled="loading || !username"
        class="rounded border border-gray-300 px-3 py-2 text-sm text-gray-700 hover:bg-gray-50 disabled:opacity-50"
      >
        {{ loading ? 'Loading...' : 'Refresh' }}
      </button>
    </div>

    <p class="text-sm text-gray-600">
      Manage your shipping addresses. For create/update/delete operations, enter your current password.
    </p>

    <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
      <input
        v-model.trim="username"
        type="text"
        placeholder="Username"
        class="rounded border border-gray-300 px-3 py-2"
      >
      <input
        v-model="currentPassword"
        type="password"
        placeholder="Current password"
        class="rounded border border-gray-300 px-3 py-2"
      >
    </div>

    <p v-if="loadError" class="text-sm text-red-600">{{ loadError }}</p>
    <p v-if="successMessage" class="text-sm text-green-700">{{ successMessage }}</p>

    <form class="space-y-3 rounded border border-gray-200 p-4" @submit.prevent="createAddress">
      <h3 class="text-lg font-semibold">Add New Address</h3>
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <input v-model.trim="createForm.recipient_name" type="text" placeholder="Recipient name" class="rounded border border-gray-300 px-3 py-2" required>
        <input v-model.trim="createForm.phone" type="text" placeholder="Phone number" class="rounded border border-gray-300 px-3 py-2" required>
      </div>
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <input v-model.trim="createForm.province" type="text" placeholder="Province" class="rounded border border-gray-300 px-3 py-2" required>
        <input v-model.trim="createForm.city" type="text" placeholder="City" class="rounded border border-gray-300 px-3 py-2" required>
        <input v-model.trim="createForm.district" type="text" placeholder="District" class="rounded border border-gray-300 px-3 py-2">
      </div>
      <input v-model.trim="createForm.address_line" type="text" placeholder="Address line" class="w-full rounded border border-gray-300 px-3 py-2" required>
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <input v-model.trim="createForm.postal_code" type="text" placeholder="Postal code (optional)" class="rounded border border-gray-300 px-3 py-2">
        <label class="flex items-center gap-2 rounded border border-gray-300 px-3 py-2 text-sm text-gray-700">
          <input v-model="createForm.is_default" type="checkbox">
          Set as default address
        </label>
      </div>
      <button
        type="submit"
        :disabled="creating || !username || !currentPassword"
        class="w-full rounded bg-blue-600 px-4 py-2 text-white hover:bg-blue-700 disabled:opacity-50"
      >
        {{ creating ? 'Creating...' : 'Create Address' }}
      </button>
    </form>

    <div v-if="addresses.length === 0" class="rounded border border-dashed border-gray-300 p-6 text-center text-gray-600">
      No shipping addresses found.
    </div>

    <div v-else class="space-y-4">
      <article v-for="address in addresses" :key="address.id" class="rounded border border-gray-200 p-4">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h4 class="font-semibold">
            {{ address.recipient_name }} · {{ address.phone }}
          </h4>
          <span
            class="inline-flex items-center rounded-full px-2 py-1 text-xs font-medium"
            :class="address.is_default ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-700'"
          >
            {{ address.is_default ? 'Default' : 'Normal' }}
          </span>
        </div>

        <p class="mt-2 text-sm text-gray-700">{{ address.full_address }}</p>
        <p v-if="address.postal_code" class="mt-1 text-xs text-gray-500">Postal code: {{ address.postal_code }}</p>

        <div class="mt-3 flex flex-wrap gap-2">
          <button
            v-if="!address.is_default"
            @click="setDefaultAddress(address.id)"
            :disabled="updatingDefaultId === address.id || !username || !currentPassword"
            class="rounded bg-green-600 px-3 py-2 text-xs text-white hover:bg-green-700 disabled:opacity-50"
          >
            {{ updatingDefaultId === address.id ? 'Updating...' : 'Set Default' }}
          </button>
          <button
            @click="startEdit(address)"
            class="rounded bg-amber-500 px-3 py-2 text-xs text-white hover:bg-amber-600"
          >
            Edit
          </button>
          <button
            @click="deleteAddress(address.id)"
            :disabled="deletingId === address.id || !username || !currentPassword"
            class="rounded bg-red-600 px-3 py-2 text-xs text-white hover:bg-red-700 disabled:opacity-50"
          >
            {{ deletingId === address.id ? 'Deleting...' : 'Delete' }}
          </button>
        </div>

        <form
          v-if="editingId === address.id"
          class="mt-4 space-y-3 rounded bg-gray-50 p-3"
          @submit.prevent="updateAddress(address.id)"
        >
          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <input v-model.trim="editForm.recipient_name" type="text" placeholder="Recipient name" class="rounded border border-gray-300 px-3 py-2" required>
            <input v-model.trim="editForm.phone" type="text" placeholder="Phone number" class="rounded border border-gray-300 px-3 py-2" required>
          </div>
          <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <input v-model.trim="editForm.province" type="text" placeholder="Province" class="rounded border border-gray-300 px-3 py-2" required>
            <input v-model.trim="editForm.city" type="text" placeholder="City" class="rounded border border-gray-300 px-3 py-2" required>
            <input v-model.trim="editForm.district" type="text" placeholder="District" class="rounded border border-gray-300 px-3 py-2">
          </div>
          <input v-model.trim="editForm.address_line" type="text" placeholder="Address line" class="w-full rounded border border-gray-300 px-3 py-2" required>
          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <input v-model.trim="editForm.postal_code" type="text" placeholder="Postal code" class="rounded border border-gray-300 px-3 py-2">
            <label class="flex items-center gap-2 rounded border border-gray-300 px-3 py-2 text-sm text-gray-700">
              <input v-model="editForm.is_default" type="checkbox">
              Set as default
            </label>
          </div>
          <div class="flex gap-2">
            <button
              type="submit"
              :disabled="updatingId === address.id || !username || !currentPassword"
              class="rounded bg-blue-600 px-3 py-2 text-xs text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {{ updatingId === address.id ? 'Saving...' : 'Save' }}
            </button>
            <button
              type="button"
              @click="cancelEdit"
              class="rounded border border-gray-300 px-3 py-2 text-xs text-gray-700 hover:bg-white"
            >
              Cancel
            </button>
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
  if (!username.value) {
    return
  }

  loading.value = true
  loadError.value = ''
  successMessage.value = ''
  try {
    const response = await api.get('/auth/addresses/', {
      params: { username: username.value },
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
