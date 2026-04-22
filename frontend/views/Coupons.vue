<template>
  <section class="mx-auto max-w-5xl space-y-6 rounded-lg bg-white p-6 shadow">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h2 class="text-2xl font-bold">Coupon Management</h2>
      <button :disabled="loading"
        class="rounded border border-gray-300 px-3 py-2 text-sm text-gray-700 hover:bg-gray-50 disabled:opacity-50"
        @click="reloadPageData">
        {{ loading ? 'Loading...' : 'Refresh' }}
      </button>
    </div>

    <p class="text-sm text-gray-600">
      <span v-if="adminAuthenticated">
        You are signed in as admin. You can create and update coupons.
      </span>
      <span v-else>
        You are not signed in as admin. You can only view active coupons. Sign in at Admin page to manage coupons.
      </span>
    </p>

    <p v-if="errorMessage" class="text-sm text-red-600">{{ errorMessage }}</p>
    <p v-if="successMessage" class="text-sm text-green-700">{{ successMessage }}</p>

    <form v-if="adminAuthenticated" class="space-y-3 rounded border border-gray-200 p-4" @submit.prevent="createCoupon">
      <h3 class="text-lg font-semibold">Create Coupon</h3>
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <input v-model.trim="createForm.code" required maxlength="32" type="text"
          placeholder="Coupon code (e.g. SAVE20)" class="rounded border border-gray-300 px-3 py-2">
        <select v-model="createForm.discount_type" class="rounded border border-gray-300 px-3 py-2">
          <option value="percent">Percent</option>
          <option value="fixed">Fixed Amount</option>
        </select>
      </div>
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <input v-model.number="createForm.discount_value" required type="number" min="0.01" step="0.01"
          placeholder="Discount value" class="rounded border border-gray-300 px-3 py-2">
        <input v-model.number="createForm.min_order_amount" required type="number" min="0" step="0.01"
          placeholder="Min order amount" class="rounded border border-gray-300 px-3 py-2">
        <input v-model.number="createForm.usage_limit" type="number" min="1" step="1"
          placeholder="Usage limit (optional)" class="rounded border border-gray-300 px-3 py-2">
      </div>
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <input v-model="createForm.valid_from" type="datetime-local" class="rounded border border-gray-300 px-3 py-2">
        <input v-model="createForm.valid_to" type="datetime-local" class="rounded border border-gray-300 px-3 py-2">
      </div>
      <label class="flex items-center gap-2 rounded border border-gray-300 px-3 py-2 text-sm text-gray-700">
        <input v-model="createForm.active" type="checkbox">
        Active coupon
      </label>
      <button type="submit" :disabled="creating"
        class="w-full rounded bg-blue-600 px-4 py-2 text-white hover:bg-blue-700 disabled:opacity-50">
        {{ creating ? 'Creating...' : 'Create Coupon' }}
      </button>
    </form>

    <div v-if="coupons.length === 0" class="rounded border border-dashed border-gray-300 p-6 text-center text-gray-600">
      No coupons found.
    </div>

    <div v-else class="space-y-4">
      <article v-for="coupon in coupons" :key="coupon.id" class="rounded border border-gray-200 p-4">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p class="text-lg font-semibold">{{ coupon.code }}</p>
            <p class="text-sm text-gray-600">
              {{ coupon.discount_type === 'percent' ? 'Percent' : 'Fixed Amount' }}
              · {{ formatDiscount(coupon.discount_type, coupon.discount_value) }}
              · Min order {{ formatMoney(coupon.min_order_amount) }}
            </p>
          </div>
          <span class="inline-flex items-center rounded-full px-2 py-1 text-xs font-medium"
            :class="coupon.active ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-700'">
            {{ coupon.active ? 'Active' : 'Inactive' }}
          </span>
        </div>

        <div class="mt-2 grid grid-cols-1 gap-1 text-xs text-gray-600 sm:grid-cols-2">
          <p>Used: {{ coupon.used_count }} / {{ coupon.usage_limit ?? 'Unlimited' }}</p>
          <p>Valid from: {{ formatDate(coupon.valid_from) }}</p>
          <p>Valid to: {{ formatDate(coupon.valid_to) }}</p>
          <p>Updated: {{ formatDate(coupon.updated) }}</p>
        </div>

        <div v-if="adminAuthenticated" class="mt-3 flex flex-wrap gap-2">
          <button class="rounded bg-amber-500 px-3 py-2 text-xs text-white hover:bg-amber-600"
            @click="startEdit(coupon)">
            Edit
          </button>
        </div>

        <form v-if="editingId === coupon.id" class="mt-4 space-y-3 rounded bg-gray-50 p-3"
          @submit.prevent="updateCoupon(coupon.id)">
          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <input v-model.trim="editForm.code" required maxlength="32" type="text" placeholder="Coupon code"
              class="rounded border border-gray-300 px-3 py-2">
            <select v-model="editForm.discount_type" class="rounded border border-gray-300 px-3 py-2">
              <option value="percent">Percent</option>
              <option value="fixed">Fixed Amount</option>
            </select>
          </div>
          <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <input v-model.number="editForm.discount_value" required type="number" min="0.01" step="0.01"
              placeholder="Discount value" class="rounded border border-gray-300 px-3 py-2">
            <input v-model.number="editForm.min_order_amount" required type="number" min="0" step="0.01"
              placeholder="Min order amount" class="rounded border border-gray-300 px-3 py-2">
            <input v-model.number="editForm.usage_limit" type="number" min="1" step="1"
              placeholder="Usage limit (optional)" class="rounded border border-gray-300 px-3 py-2">
          </div>
          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <input v-model="editForm.valid_from" type="datetime-local" class="rounded border border-gray-300 px-3 py-2">
            <input v-model="editForm.valid_to" type="datetime-local" class="rounded border border-gray-300 px-3 py-2">
          </div>
          <label class="flex items-center gap-2 rounded border border-gray-300 px-3 py-2 text-sm text-gray-700">
            <input v-model="editForm.active" type="checkbox">
            Active coupon
          </label>
          <div class="flex gap-2">
            <button type="submit" :disabled="updatingId === coupon.id"
              class="rounded bg-blue-600 px-3 py-2 text-xs text-white hover:bg-blue-700 disabled:opacity-50">
              {{ updatingId === coupon.id ? 'Saving...' : 'Save' }}
            </button>
            <button type="button" class="rounded border border-gray-300 px-3 py-2 text-xs text-gray-700 hover:bg-white"
              @click="cancelEdit">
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

interface Coupon {
  id: number
  code: string
  discount_type: 'percent' | 'fixed'
  discount_value: string | number
  min_order_amount: string | number
  active: boolean
  valid_from: string | null
  valid_to: string | null
  usage_limit: number | null
  used_count: number
  created: string
  updated: string
}

interface CouponForm {
  code: string
  discount_type: 'percent' | 'fixed'
  discount_value: number
  min_order_amount: number
  active: boolean
  valid_from: string
  valid_to: string
  usage_limit: number | null
}

const loading = ref(false)
const creating = ref(false)
const updatingId = ref<number | null>(null)
const adminAuthenticated = ref(false)
const coupons = ref<Coupon[]>([])
const editingId = ref<number | null>(null)
const errorMessage = ref('')
const successMessage = ref('')

const createForm = reactive<CouponForm>({
  code: '',
  discount_type: 'percent',
  discount_value: 10,
  min_order_amount: 0,
  active: true,
  valid_from: '',
  valid_to: '',
  usage_limit: null,
})

const editForm = reactive<CouponForm>({
  code: '',
  discount_type: 'percent',
  discount_value: 10,
  min_order_amount: 0,
  active: true,
  valid_from: '',
  valid_to: '',
  usage_limit: null,
})

const clearMessages = () => {
  errorMessage.value = ''
  successMessage.value = ''
}

const mapServerError = (error: any) => {
  const data = error?.response?.data || {}
  return (
    data.detail ||
    data.code?.[0] ||
    data.discount_value?.[0] ||
    data.valid_to?.[0] ||
    'Request failed.'
  )
}

const toLocalDatetimeInput = (value: string | null) => {
  if (!value) {
    return ''
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return ''
  }
  const pad = (num: number) => String(num).padStart(2, '0')
  const year = date.getFullYear()
  const month = pad(date.getMonth() + 1)
  const day = pad(date.getDate())
  const hours = pad(date.getHours())
  const minutes = pad(date.getMinutes())
  return `${year}-${month}-${day}T${hours}:${minutes}`
}

const toServerDatetime = (value: string) => (value ? value : null)

const toNumber = (value: string | number | null) => {
  if (value === null) {
    return 0
  }
  return Number(value)
}

const formatMoney = (value: string | number | null) => toNumber(value).toFixed(2)

const formatDiscount = (
  discountType: 'percent' | 'fixed',
  discountValue: string | number,
) => {
  if (discountType === 'percent') {
    return `${toNumber(discountValue).toFixed(2)}%`
  }
  return `¥${toNumber(discountValue).toFixed(2)}`
}

const formatDate = (value: string | null) => {
  if (!value) {
    return 'N/A'
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return value
  }
  return date.toLocaleString()
}

const resetCreateForm = () => {
  createForm.code = ''
  createForm.discount_type = 'percent'
  createForm.discount_value = 10
  createForm.min_order_amount = 0
  createForm.active = true
  createForm.valid_from = ''
  createForm.valid_to = ''
  createForm.usage_limit = null
}

const toPayload = (form: CouponForm) => ({
  code: form.code.trim().toUpperCase(),
  discount_type: form.discount_type,
  discount_value: Number(form.discount_value),
  min_order_amount: Number(form.min_order_amount),
  active: form.active,
  valid_from: toServerDatetime(form.valid_from),
  valid_to: toServerDatetime(form.valid_to),
  usage_limit:
    form.usage_limit === null || form.usage_limit === undefined || Number(form.usage_limit) <= 0
      ? null
      : Number(form.usage_limit),
})

const loadAdminStatus = async () => {
  try {
    const response = await api.get('/auth/admin/status/')
    adminAuthenticated.value = Boolean(response.data?.authenticated)
  } catch {
    adminAuthenticated.value = false
  }
}

const loadCoupons = async () => {
  loading.value = true
  clearMessages()
  try {
    const response = await api.get('/orders/coupons/')
    coupons.value = response.data || []
  } catch (error: any) {
    coupons.value = []
    errorMessage.value = mapServerError(error)
  } finally {
    loading.value = false
  }
}

const reloadPageData = async () => {
  await loadAdminStatus()
  await loadCoupons()
}

const createCoupon = async () => {
  if (!adminAuthenticated.value) {
    errorMessage.value = 'Admin login required.'
    return
  }

  creating.value = true
  clearMessages()
  try {
    await api.post('/orders/coupons/create/', toPayload(createForm))
    successMessage.value = 'Coupon created successfully.'
    resetCreateForm()
    await loadCoupons()
  } catch (error: any) {
    errorMessage.value = mapServerError(error)
  } finally {
    creating.value = false
  }
}

const startEdit = (coupon: Coupon) => {
  editingId.value = coupon.id
  editForm.code = coupon.code
  editForm.discount_type = coupon.discount_type
  editForm.discount_value = toNumber(coupon.discount_value)
  editForm.min_order_amount = toNumber(coupon.min_order_amount)
  editForm.active = coupon.active
  editForm.valid_from = toLocalDatetimeInput(coupon.valid_from)
  editForm.valid_to = toLocalDatetimeInput(coupon.valid_to)
  editForm.usage_limit = coupon.usage_limit
  clearMessages()
}

const cancelEdit = () => {
  editingId.value = null
}

const updateCoupon = async (couponId: number) => {
  if (!adminAuthenticated.value) {
    errorMessage.value = 'Admin login required.'
    return
  }

  updatingId.value = couponId
  clearMessages()
  try {
    await api.post(`/orders/coupons/${couponId}/update/`, toPayload(editForm))
    successMessage.value = 'Coupon updated successfully.'
    editingId.value = null
    await loadCoupons()
  } catch (error: any) {
    errorMessage.value = mapServerError(error)
  } finally {
    updatingId.value = null
  }
}

onMounted(() => {
  void reloadPageData()
})
</script>
