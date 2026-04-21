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
            <p class="text-sm font-semibold">Update Status</p>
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
              :disabled="updatingStatusOrderId === order.id || !selectedStatuses[order.id]"
              class="bg-blue-600 text-white px-3 py-2 rounded hover:bg-blue-700 disabled:opacity-50 text-sm">
              {{ updatingStatusOrderId === order.id ? 'Updating...' : 'Update Status' }}
            </button>
          </div>

          <p v-if="statusErrors[order.id]" class="text-sm text-red-600">{{ statusErrors[order.id] }}</p>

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

interface OrderStatusHistory {
  id: number
  status: string
  status_display: string
  note: string
  created: string
}

interface OrderStatusOption {
  value: string
  label: string
}

interface Order {
  id: number
  email: string
  paid: boolean
  status: string
  status_display: string
  status_note: string
  available_next_statuses: OrderStatusOption[]
  created: string
  total_cost: number
  items: OrderItem[]
  status_history: OrderStatusHistory[]
}

const loading = ref(false)
const orders = ref<Order[]>([])
const emailFilter = ref('')
const selectedOrderId = ref<number | null>(null)
const selectedStatuses = ref<Record<number, string>>({})
const statusNotes = ref<Record<number, string>>({})
const statusErrors = ref<Record<number, string>>({})
const updatingStatusOrderId = ref<number | null>(null)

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

const initializeStatusControls = (order: Order) => {
  if (!(order.id in selectedStatuses.value)) {
    selectedStatuses.value[order.id] = order.available_next_statuses[0]?.value || ''
  }
  if (!(order.id in statusNotes.value)) {
    statusNotes.value[order.id] = order.status_note || ''
  }
}

const loadOrders = async () => {
  loading.value = true
  try {
    const query = emailFilter.value ? `?email=${encodeURIComponent(emailFilter.value)}` : ''
    const response = await api.get(`/orders/${query}`)
    orders.value = response.data
    orders.value.forEach(initializeStatusControls)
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

const toggleOrderDetail = async (orderId: number) => {
  if (selectedOrderId.value === orderId) {
    selectedOrderId.value = null
    return
  }

  try {
    const response = await api.get(`/orders/${orderId}/tracking/`)
    const index = orders.value.findIndex((order) => order.id === orderId)
    if (index !== -1) {
      orders.value[index] = response.data
      initializeStatusControls(orders.value[index])
    }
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

  updatingStatusOrderId.value = orderId
  statusErrors.value[orderId] = ''
  try {
    const response = await api.post(`/orders/${orderId}/status/`, {
      status,
      note: statusNotes.value[orderId] || '',
    })

    const index = orders.value.findIndex((order) => order.id === orderId)
    if (index !== -1) {
      orders.value[index] = response.data
      initializeStatusControls(orders.value[index])
      selectedStatuses.value[orderId] = orders.value[index].available_next_statuses[0]?.value || ''
    }
  } catch (error: any) {
    statusErrors.value[orderId] =
      error?.response?.data?.status?.[0] || error?.response?.data?.detail || 'Failed to update status.'
    console.error('Failed to update order status:', error)
  } finally {
    updatingStatusOrderId.value = null
  }
}

const formatDate = (value: string) => {
  return new Date(value).toLocaleString()
}

onMounted(() => {
  loadOrders()
})
</script>
