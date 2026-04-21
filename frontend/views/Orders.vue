<template>
  <section class="space-y-6">
    <div class="flex items-center justify-between">
      <h2 class="text-2xl font-bold">Orders</h2>
      <form class="flex gap-2" @submit.prevent="loadOrders">
        <input v-model="emailFilter" type="email" placeholder="Filter by email" class="border rounded px-3 py-2">
        <button class="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700">
          Search
        </button>
      </form>
    </div>

    <div v-if="loading" class="text-center py-8">Loading orders...</div>
    <div v-else-if="orders.length === 0" class="text-center py-8 text-gray-600">
      No orders found.
    </div>
    <div v-else class="space-y-4">
      <article v-for="order in orders" :key="order.id" class="bg-white rounded-lg shadow p-4">
        <div class="flex items-center justify-between">
          <div>
            <h3 class="font-semibold">Order #{{ order.id }}</h3>
            <p class="text-sm text-gray-600">
              {{ formatDate(order.created) }} · {{ order.email }}
            </p>
          </div>
          <div class="text-right">
            <p class="font-semibold">${{ order.total_cost }}</p>
            <p class="mt-1 inline-flex items-center rounded-full px-2 py-1 text-xs font-medium" :class="statusBadgeClass(order.status)">
              {{ order.status_display }}
            </p>
          </div>
        </div>

        <button class="mt-3 text-blue-600 hover:text-blue-800 text-sm" @click="toggleOrderDetail(order.id)">
          {{ selectedOrderId === order.id ? 'Hide tracking' : 'View tracking' }}
        </button>

        <div v-if="selectedOrderId === order.id" class="mt-3 border-t pt-3 space-y-4">
          <div>
            <p class="text-sm font-semibold">Status Timeline</p>
            <ol class="mt-2 space-y-2">
              <li v-for="event in order.status_history" :key="event.id" class="rounded border border-gray-200 p-2">
                <div class="flex items-center justify-between">
                  <span class="text-sm font-medium">{{ event.status_display }}</span>
                  <span class="text-xs text-gray-500">{{ formatDate(event.created) }}</span>
                </div>
                <p v-if="event.note" class="mt-1 text-xs text-gray-600">{{ event.note }}</p>
              </li>
            </ol>
          </div>

          <div v-if="order.available_next_statuses.length > 0" class="space-y-2 rounded border border-gray-200 p-3">
            <p class="text-sm font-semibold">Update Order Status</p>
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
              <select v-model="selectedStatuses[order.id]" class="border rounded px-3 py-2 text-sm">
                <option v-for="option in order.available_next_statuses" :key="option.value" :value="option.value">
                  {{ option.label }}
                </option>
              </select>
              <input v-model="statusNotes[order.id]" type="text" placeholder="Status note (optional)"
                class="border rounded px-3 py-2 text-sm sm:col-span-2">
            </div>
            <button @click="updateOrderStatus(order.id)"
              :disabled="updatingOrderStatusId === order.id || !selectedStatuses[order.id]"
              class="bg-blue-600 text-white px-3 py-2 rounded hover:bg-blue-700 disabled:opacity-50 text-sm">
              {{ updatingOrderStatusId === order.id ? 'Updating...' : 'Update Status' }}
            </button>
          </div>

          <p v-if="orderStatusErrors[order.id]" class="text-sm text-red-600">{{ orderStatusErrors[order.id] }}</p>

          <div class="space-y-2 rounded border border-gray-200 p-3">
            <p class="text-sm font-semibold">Return Management</p>
            <form v-if="canRequestReturn(order)" class="space-y-2" @submit.prevent="submitReturnRequest(order.id)">
              <input v-model="returnReasons[order.id]" type="text" required maxlength="255"
                placeholder="Return reason (required)"
                class="w-full border rounded px-3 py-2 text-sm">
              <textarea v-model="returnDetails[order.id]" rows="3" maxlength="2000"
                placeholder="Return details (optional)"
                class="w-full border rounded px-3 py-2 text-sm"></textarea>
              <button
                :disabled="submittingReturnOrderId === order.id"
                class="bg-blue-600 text-white px-3 py-2 rounded hover:bg-blue-700 disabled:opacity-50 text-sm"
              >
                {{ submittingReturnOrderId === order.id ? 'Submitting...' : 'Request Return' }}
              </button>
            </form>
            <p v-else-if="order.status !== 'delivered'" class="text-xs text-gray-600">
              Returns can only be requested after the order is delivered.
            </p>
            <p v-else class="text-xs text-gray-600">
              There is an active return request for this order.
            </p>
            <p v-if="returnCreateErrors[order.id]" class="text-sm text-red-600">{{ returnCreateErrors[order.id] }}</p>
          </div>

          <div v-if="order.return_requests.length > 0" class="space-y-3">
            <p class="text-sm font-semibold">Return Requests</p>
            <article v-for="request in order.return_requests" :key="request.id" class="rounded border border-gray-200 p-3 space-y-2">
              <div class="flex items-center justify-between">
                <p class="font-medium">Return #{{ request.id }}</p>
                <p class="inline-flex items-center rounded-full px-2 py-1 text-xs font-medium" :class="returnStatusBadgeClass(request.status)">
                  {{ request.status_display }}
                </p>
              </div>
              <p class="text-sm"><span class="font-medium">Reason:</span> {{ request.reason }}</p>
              <p v-if="request.details" class="text-sm text-gray-700">{{ request.details }}</p>
              <p class="text-xs text-gray-500">Requested: {{ formatDate(request.requested_at) }}</p>

              <ol class="space-y-1">
                <li v-for="event in request.status_history" :key="event.id" class="text-xs text-gray-700">
                  {{ formatDate(event.created) }} · {{ event.status_display }}<span v-if="event.note"> · {{ event.note }}</span>
                </li>
              </ol>

              <div v-if="request.available_next_statuses.length > 0" class="grid grid-cols-1 sm:grid-cols-3 gap-2">
                <select v-model="selectedReturnStatuses[request.id]" class="border rounded px-3 py-2 text-sm">
                  <option v-for="option in request.available_next_statuses" :key="option.value" :value="option.value">
                    {{ option.label }}
                  </option>
                </select>
                <input v-model="returnStatusNotes[request.id]" type="text" placeholder="Return note (optional)"
                  class="border rounded px-3 py-2 text-sm sm:col-span-2">
                <button
                  @click="updateReturnStatus(order.id, request.id)"
                  :disabled="updatingReturnRequestId === request.id || !selectedReturnStatuses[request.id]"
                  class="bg-blue-600 text-white px-3 py-2 rounded hover:bg-blue-700 disabled:opacity-50 text-sm sm:col-span-3"
                >
                  {{ updatingReturnRequestId === request.id ? 'Updating...' : 'Update Return Status' }}
                </button>
              </div>

              <p v-if="returnStatusErrors[request.id]" class="text-sm text-red-600">{{ returnStatusErrors[request.id] }}</p>
            </article>
          </div>

          <div v-for="item in order.items" :key="item.id" class="flex justify-between text-sm">
            <span>{{ item.product_name }} x {{ item.quantity }}</span>
            <span>${{ item.total_price }}</span>
          </div>
        </div>
      </article>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import api from '@/api'

interface OrderItem {
  id: number
  product_name: string
  quantity: number
  total_price: number
}

interface StatusHistory {
  id: number
  status: string
  status_display: string
  note: string
  created: string
}

interface StatusOption {
  value: string
  label: string
}

interface ReturnRequest {
  id: number
  order_id: number
  reason: string
  details: string
  status: string
  status_display: string
  status_note: string
  requested_at: string
  updated: string
  available_next_statuses: StatusOption[]
  status_history: StatusHistory[]
}

interface Order {
  id: number
  email: string
  paid: boolean
  status: string
  status_display: string
  status_note: string
  available_next_statuses: StatusOption[]
  created: string
  total_cost: number
  items: OrderItem[]
  status_history: StatusHistory[]
  return_requests: ReturnRequest[]
}

const ACTIVE_RETURN_STATUSES = ['requested', 'approved', 'received']

const loading = ref(false)
const orders = ref<Order[]>([])
const emailFilter = ref('')
const selectedOrderId = ref<number | null>(null)

const selectedStatuses = ref<Record<number, string>>({})
const statusNotes = ref<Record<number, string>>({})
const orderStatusErrors = ref<Record<number, string>>({})
const updatingOrderStatusId = ref<number | null>(null)

const returnReasons = ref<Record<number, string>>({})
const returnDetails = ref<Record<number, string>>({})
const returnCreateErrors = ref<Record<number, string>>({})
const submittingReturnOrderId = ref<number | null>(null)

const selectedReturnStatuses = ref<Record<number, string>>({})
const returnStatusNotes = ref<Record<number, string>>({})
const returnStatusErrors = ref<Record<number, string>>({})
const updatingReturnRequestId = ref<number | null>(null)

const statusBadgeClass = (status: string) => {
  switch (status) {
    case 'pending':
      return 'bg-yellow-100 text-yellow-800'
    case 'paid':
      return 'bg-blue-100 text-blue-700'
    case 'processing':
      return 'bg-indigo-100 text-indigo-700'
    case 'shipped':
      return 'bg-purple-100 text-purple-700'
    case 'delivered':
      return 'bg-green-100 text-green-700'
    case 'cancelled':
      return 'bg-red-100 text-red-700'
    default:
      return 'bg-gray-100 text-gray-700'
  }
}

const returnStatusBadgeClass = (status: string) => {
  switch (status) {
    case 'requested':
      return 'bg-yellow-100 text-yellow-800'
    case 'approved':
      return 'bg-blue-100 text-blue-700'
    case 'received':
      return 'bg-purple-100 text-purple-700'
    case 'completed':
      return 'bg-green-100 text-green-700'
    case 'rejected':
      return 'bg-red-100 text-red-700'
    case 'cancelled':
      return 'bg-gray-100 text-gray-700'
    default:
      return 'bg-gray-100 text-gray-700'
  }
}

const initializeControls = (order: Order) => {
  if (!(order.id in selectedStatuses.value)) {
    selectedStatuses.value[order.id] = order.available_next_statuses[0]?.value || ''
  }
  if (!(order.id in statusNotes.value)) {
    statusNotes.value[order.id] = order.status_note || ''
  }
  if (!(order.id in returnReasons.value)) {
    returnReasons.value[order.id] = ''
  }
  if (!(order.id in returnDetails.value)) {
    returnDetails.value[order.id] = ''
  }
  order.return_requests.forEach((request) => {
    if (!(request.id in selectedReturnStatuses.value)) {
      selectedReturnStatuses.value[request.id] = request.available_next_statuses[0]?.value || ''
    }
    if (!(request.id in returnStatusNotes.value)) {
      returnStatusNotes.value[request.id] = request.status_note || ''
    }
  })
}

const canRequestReturn = (order: Order) => {
  if (order.status !== 'delivered') {
    return false
  }
  return !order.return_requests.some((request) => ACTIVE_RETURN_STATUSES.includes(request.status))
}

const loadOrders = async () => {
  loading.value = true
  try {
    const query = emailFilter.value ? `?email=${encodeURIComponent(emailFilter.value)}` : ''
    const response = await api.get(`/orders/${query}`)
    orders.value = response.data
    orders.value.forEach(initializeControls)
    if (selectedOrderId.value && !orders.value.some((order) => order.id === selectedOrderId.value)) {
      selectedOrderId.value = null
    }
  } catch (error) {
    console.error('Failed to load orders:', error)
    orders.value = []
  } finally {
    loading.value = false
  }
}

const refreshOrder = async (orderId: number) => {
  const response = await api.get(`/orders/${orderId}/tracking/`)
  const index = orders.value.findIndex((order) => order.id === orderId)
  if (index !== -1) {
    orders.value[index] = response.data
    initializeControls(orders.value[index])
  }
}

const toggleOrderDetail = async (orderId: number) => {
  if (selectedOrderId.value === orderId) {
    selectedOrderId.value = null
    return
  }

  try {
    await refreshOrder(orderId)
    selectedOrderId.value = orderId
  } catch (error) {
    console.error('Failed to load order detail:', error)
  }
}

const updateOrderStatus = async (orderId: number) => {
  const status = selectedStatuses.value[orderId]
  if (!status) {
    return
  }

  updatingOrderStatusId.value = orderId
  orderStatusErrors.value[orderId] = ''
  try {
    await api.post(`/orders/${orderId}/status/`, {
      status,
      note: statusNotes.value[orderId] || '',
    })
    await refreshOrder(orderId)
    selectedStatuses.value[orderId] = orders.value.find((order) => order.id === orderId)?.available_next_statuses[0]?.value || ''
  } catch (error: any) {
    orderStatusErrors.value[orderId] =
      error?.response?.data?.status?.[0] || error?.response?.data?.detail || 'Failed to update status.'
    console.error('Failed to update order status:', error)
  } finally {
    updatingOrderStatusId.value = null
  }
}

const submitReturnRequest = async (orderId: number) => {
  submittingReturnOrderId.value = orderId
  returnCreateErrors.value[orderId] = ''
  try {
    await api.post(`/orders/${orderId}/returns/`, {
      reason: returnReasons.value[orderId] || '',
      details: returnDetails.value[orderId] || '',
    })
    returnReasons.value[orderId] = ''
    returnDetails.value[orderId] = ''
    await refreshOrder(orderId)
  } catch (error: any) {
    returnCreateErrors.value[orderId] =
      error?.response?.data?.reason?.[0] || error?.response?.data?.detail || 'Failed to request return.'
    console.error('Failed to request return:', error)
  } finally {
    submittingReturnOrderId.value = null
  }
}

const updateReturnStatus = async (orderId: number, returnRequestId: number) => {
  const status = selectedReturnStatuses.value[returnRequestId]
  if (!status) {
    return
  }

  updatingReturnRequestId.value = returnRequestId
  returnStatusErrors.value[returnRequestId] = ''
  try {
    await api.post(`/orders/returns/${returnRequestId}/status/`, {
      status,
      note: returnStatusNotes.value[returnRequestId] || '',
    })
    await refreshOrder(orderId)
    const order = orders.value.find((entry) => entry.id === orderId)
    const request = order?.return_requests.find((entry) => entry.id === returnRequestId)
    selectedReturnStatuses.value[returnRequestId] = request?.available_next_statuses[0]?.value || ''
  } catch (error: any) {
    returnStatusErrors.value[returnRequestId] =
      error?.response?.data?.status?.[0] || error?.response?.data?.detail || 'Failed to update return status.'
    console.error('Failed to update return status:', error)
  } finally {
    updatingReturnRequestId.value = null
  }
}

const formatDate = (value: string) => {
  return new Date(value).toLocaleString()
}

onMounted(() => {
  loadOrders()
})
</script>
