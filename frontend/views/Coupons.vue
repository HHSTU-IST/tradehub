<template>
  <section class="page mx-auto max-w-5xl">
    <div class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <h2 class="page-title">Coupon Management</h2>
        <p class="page-subtitle mt-1">Create and track discount coupons for your storefront.</p>
      </div>
      <button type="button" class="btn-secondary btn-sm" :disabled="loading" @click="reloadPageData">
        <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4" :class="{ 'animate-spin': loading }">
          <path d="M20 11a8 8 0 1 0-1.6 5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
          <path d="M20 5v6h-6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
        {{ loading ? 'Loading...' : 'Refresh' }}
      </button>
    </div>

    <div class="alert" :class="adminAuthenticated ? 'border-status-success-line bg-status-success-tint text-status-success-fg' : 'border-status-info-line bg-status-info-tint text-status-info-fg'">
      <span v-if="adminAuthenticated">You are signed in as admin — you can create and update coupons.</span>
      <span v-else>
        You are viewing in read-only mode. <router-link to="/admin-login" class="link">Sign in as admin</router-link> to
        manage coupons.
      </span>
    </div>

    <p v-if="errorMessage" class="alert-error">{{ errorMessage }}</p>
    <p v-if="successMessage" class="alert-success">{{ successMessage }}</p>

    <!-- Create -->
    <form v-if="adminAuthenticated" class="card" @submit.prevent="createCoupon">
      <div class="card-body">
        <h3 class="mb-4 text-lg font-semibold text-content-strong">Create Coupon</h3>
        <div class="space-y-4">
          <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label class="label">Coupon code</label>
              <input v-model.trim="createForm.code" required maxlength="32" type="text" placeholder="SAVE20"
                class="input uppercase">
            </div>
            <div>
              <label class="label">Discount type</label>
              <select v-model="createForm.discount_type" class="input">
                <option value="percent">Percent</option>
                <option value="fixed">Fixed Amount</option>
              </select>
            </div>
          </div>

          <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label class="label">Discount value</label>
              <input v-model.number="createForm.discount_value" required type="number" min="0.01" step="0.01"
                placeholder="10" class="input">
            </div>
            <div>
              <label class="label">Min order amount</label>
              <input v-model.number="createForm.min_order_amount" required type="number" min="0" step="0.01"
                placeholder="0" class="input">
            </div>
            <div>
              <label class="label">Usage limit</label>
              <input v-model.number="createForm.usage_limit" type="number" min="1" step="1" placeholder="Unlimited"
                class="input">
            </div>
          </div>

          <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label class="label">Valid from</label>
              <input v-model="createForm.valid_from" type="datetime-local" class="input">
            </div>
            <div>
              <label class="label">Valid to</label>
              <input v-model="createForm.valid_to" type="datetime-local" class="input">
            </div>
          </div>

          <label class="checkbox-row cursor-pointer">
            <input v-model="createForm.active" type="checkbox">
            Active coupon
          </label>

          <button type="submit" :disabled="creating" class="btn-primary btn-block">
            {{ creating ? 'Creating...' : 'Create Coupon' }}
          </button>
        </div>
      </div>
    </form>

    <!-- Empty -->
    <div v-if="coupons.length === 0" class="empty-state">
      <div class="flex h-14 w-14 items-center justify-center rounded-full bg-surface-muted text-content-subtle">
        <svg viewBox="0 0 24 24" fill="none" class="h-7 w-7">
          <path d="M3 9V6.5A1.5 1.5 0 0 1 4.5 5h15A1.5 1.5 0 0 1 21 6.5V9a3 3 0 0 0 0 6v2.5a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5V15a3 3 0 0 0 0-6Z"
            stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" />
        </svg>
      </div>
      <p class="empty-title">No coupons found</p>
      <p class="empty-text">Create your first coupon to start offering discounts.</p>
    </div>

    <!-- List -->
    <div v-else class="space-y-4">
      <article v-for="coupon in coupons" :key="coupon.id" class="card overflow-hidden">
        <div class="flex flex-wrap items-start justify-between gap-4 p-5">
          <div class="flex items-start gap-4">
            <span class="flex h-12 w-12 shrink-0 items-center justify-center rounded-control"
              :class="coupon.active ? 'bg-selected-bg text-selected-fg' : 'bg-surface-muted text-content-subtle'">
              <svg viewBox="0 0 24 24" fill="none" class="h-6 w-6">
                <path d="M3 9V6.5A1.5 1.5 0 0 1 4.5 5h15A1.5 1.5 0 0 1 21 6.5V9a3 3 0 0 0 0 6v2.5a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5V15a3 3 0 0 0 0-6Z"
                  stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" />
                <path d="M12 8v8" stroke="currentColor" stroke-width="1.6" stroke-dasharray="2 2" />
              </svg>
            </span>
            <div>
              <div class="flex flex-wrap items-center gap-2">
                <p class="font-mono text-lg font-bold tracking-tight text-content-strong">{{ coupon.code }}</p>
                <span :class="coupon.active ? 'badge-success' : 'badge-neutral'">
                  {{ coupon.active ? 'Active' : 'Inactive' }}
                </span>
              </div>
              <p class="mt-1 text-sm text-content-muted">
                <span class="font-semibold text-content-default">{{ formatDiscount(coupon.discount_type, coupon.discount_value) }}</span>
                off · Min order ${{ formatMoney(coupon.min_order_amount) }}
              </p>
            </div>
          </div>

          <button v-if="adminAuthenticated" type="button" class="btn-amber btn-sm" @click="startEdit(coupon)">
            <svg viewBox="0 0 24 24" fill="none" class="h-3.5 w-3.5">
              <path d="M4 20h4l10-10-4-4L4 16v4Z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" />
              <path d="M13.5 6.5l4 4" stroke="currentColor" stroke-width="1.8" />
            </svg>
            Edit
          </button>
        </div>

        <dl class="grid grid-cols-2 gap-x-4 gap-y-2 border-t border-line-subtle px-5 py-3 text-xs sm:grid-cols-4">
          <div>
            <dt class="text-content-muted">Usage</dt>
            <dd class="mt-0.5 font-semibold text-content-default">{{ coupon.used_count }} / {{ coupon.usage_limit ?? '∞' }}</dd>
          </div>
          <div>
            <dt class="text-content-muted">Valid from</dt>
            <dd class="mt-0.5 font-medium text-content-default">{{ formatDate(coupon.valid_from) }}</dd>
          </div>
          <div>
            <dt class="text-content-muted">Valid to</dt>
            <dd class="mt-0.5 font-medium text-content-default">{{ formatDate(coupon.valid_to) }}</dd>
          </div>
          <div>
            <dt class="text-content-muted">Updated</dt>
            <dd class="mt-0.5 font-medium text-content-default">{{ formatDate(coupon.updated) }}</dd>
          </div>
        </dl>

        <form v-if="editingId === coupon.id" class="space-y-4 border-t border-line-default bg-surface-page p-5"
          @submit.prevent="updateCoupon(coupon.id)">
          <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label class="label">Coupon code</label>
              <input v-model.trim="editForm.code" required maxlength="32" type="text" class="input uppercase">
            </div>
            <div>
              <label class="label">Discount type</label>
              <select v-model="editForm.discount_type" class="input">
                <option value="percent">Percent</option>
                <option value="fixed">Fixed Amount</option>
              </select>
            </div>
          </div>

          <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label class="label">Discount value</label>
              <input v-model.number="editForm.discount_value" required type="number" min="0.01" step="0.01" class="input">
            </div>
            <div>
              <label class="label">Min order amount</label>
              <input v-model.number="editForm.min_order_amount" required type="number" min="0" step="0.01" class="input">
            </div>
            <div>
              <label class="label">Usage limit</label>
              <input v-model.number="editForm.usage_limit" type="number" min="1" step="1" placeholder="Unlimited"
                class="input">
            </div>
          </div>

          <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label class="label">Valid from</label>
              <input v-model="editForm.valid_from" type="datetime-local" class="input">
            </div>
            <div>
              <label class="label">Valid to</label>
              <input v-model="editForm.valid_to" type="datetime-local" class="input">
            </div>
          </div>

          <label class="checkbox-row cursor-pointer">
            <input v-model="editForm.active" type="checkbox">
            Active coupon
          </label>

          <div class="flex gap-2">
            <button type="submit" :disabled="updatingId === coupon.id" class="btn-primary btn-sm">
              {{ updatingId === coupon.id ? 'Saving...' : 'Save changes' }}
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
  return `$${toNumber(discountValue).toFixed(2)}`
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
