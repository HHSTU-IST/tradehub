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
            <p class="text-sm text-gray-500">
              {{ order.paid ? 'Paid' : 'Pending' }}
            </p>
          </div>
        </div>

        <button class="mt-3 text-blue-600 hover:text-blue-800 text-sm" @click="toggleOrderDetail(order.id)">
          {{ selectedOrderId === order.id ? 'Hide details' : 'View details' }}
        </button>

        <div v-if="selectedOrderId === order.id" class="mt-3 border-t pt-3 space-y-2">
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

interface Order {
  id: number
  email: string
  paid: boolean
  created: string
  total_cost: number
  items: OrderItem[]
}

const loading = ref(false)
const orders = ref<Order[]>([])
const emailFilter = ref('')
const selectedOrderId = ref<number | null>(null)

const loadOrders = async () => {
  loading.value = true
  try {
    const query = emailFilter.value ? `?email=${encodeURIComponent(emailFilter.value)}` : ''
    const response = await api.get(`/orders/${query}`)
    orders.value = response.data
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
    const response = await api.get(`/orders/${orderId}/`)
    const index = orders.value.findIndex((order) => order.id === orderId)
    if (index !== -1) {
      orders.value[index] = response.data
    }
    selectedOrderId.value = orderId
  } catch (error) {
    console.error('Failed to load order detail:', error)
  }
}

const formatDate = (value: string) => {
  return new Date(value).toLocaleString()
}

onMounted(() => {
  loadOrders()
})
</script>
