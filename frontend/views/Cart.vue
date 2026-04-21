<template>
  <div class="cart">
    <h2 class="text-2xl font-bold mb-6">Shopping Cart</h2>
    <div v-if="loading" class="text-center py-8">Loading...</div>
    <div v-else-if="cartStore.items.length === 0" class="text-center py-8">
      <p class="text-gray-600">Your cart is empty</p>
      <router-link to="/" class="text-blue-600 hover:text-blue-800 mt-4 inline-block">
        Continue Shopping
      </router-link>
    </div>
    <div v-else class="space-y-6">
      <div class="space-y-4">
        <div v-for="item in cartStore.items" :key="item.id"
          class="bg-white rounded-lg shadow p-4 flex justify-between items-center">
          <div class="flex items-center space-x-4">
            <img :src="item.image" :alt="item.name" class="w-16 h-16 object-cover rounded">
            <div>
              <h3 class="font-semibold">{{ item.name }}</h3>
              <p class="text-gray-600">${{ item.price }}</p>
            </div>
          </div>
          <div class="flex items-center space-x-2">
            <button @click="decreaseQuantity(item)" class="bg-gray-200 px-2 py-1 rounded">-</button>
            <span>{{ item.quantity }}</span>
            <button @click="increaseQuantity(item)" class="bg-gray-200 px-2 py-1 rounded">+</button>
            <button @click="removeItem(item)" class="bg-red-500 text-white px-2 py-1 rounded hover:bg-red-600">
              Remove
            </button>
          </div>
        </div>
      </div>

      <div class="bg-white rounded-lg shadow p-4">
        <div class="flex justify-between items-center mb-4">
          <span class="text-xl font-bold">Total: ${{ cartStore.total }}</span>
        </div>

        <form class="space-y-3" @submit.prevent="checkout">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input v-model="checkoutForm.first_name" required type="text" placeholder="First name"
              class="border rounded px-3 py-2">
            <input v-model="checkoutForm.last_name" required type="text" placeholder="Last name"
              class="border rounded px-3 py-2">
          </div>
          <input v-model="checkoutForm.email" required type="email" placeholder="Email"
            class="w-full border rounded px-3 py-2">
          <input v-model="checkoutForm.address" required type="text" placeholder="Address"
            class="w-full border rounded px-3 py-2">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input v-model="checkoutForm.postal_code" required type="text" placeholder="Postal code"
              class="border rounded px-3 py-2">
            <input v-model="checkoutForm.city" required type="text" placeholder="City" class="border rounded px-3 py-2">
          </div>

          <p v-if="checkoutError" class="text-red-600 text-sm">{{ checkoutError }}</p>

          <button :disabled="submittingOrder"
            class="w-full bg-green-600 text-white py-2 rounded hover:bg-green-700 disabled:opacity-50">
            {{ submittingOrder ? 'Creating order...' : 'Checkout' }}
          </button>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import api from '@/api'
import { useCartStore } from '@/stores/cart'

interface CheckoutForm {
  first_name: string
  last_name: string
  email: string
  address: string
  postal_code: string
  city: string
}

const router = useRouter()
const cartStore = useCartStore()
const loading = ref(false)
const submittingOrder = ref(false)
const checkoutError = ref("")
const checkoutForm = reactive<CheckoutForm>({
  first_name: 'John',
  last_name: 'Doe',
  email: 'john@example.com',
  address: '123 Main St',
  postal_code: '12345',
  city: 'New York',
})

const syncCartStore = (items: any[]) => {
  cartStore.items = items.map((item: any) => ({
    id: item.id,
    name: item.name,
    price: item.price,
    image: item.image,
    quantity: item.quantity,
  }))
}

const loadCart = async () => {
  loading.value = true
  try {
    const response = await api.get('/cart/')
    syncCartStore(response.data.items)
  } catch (error) {
    console.error('Failed to load cart:', error)
  } finally {
    loading.value = false
  }
}

const increaseQuantity = async (item: any) => {
  try {
    await api.post(`/cart/add/${item.id}/`, {
      quantity: 1,
      override: false,
    })
    cartStore.increaseQuantity(item.id)
  } catch (error) {
    console.error('Failed to update cart:', error)
  }
}

const decreaseQuantity = async (item: any) => {
  if (item.quantity > 1) {
    try {
      await api.post(`/cart/add/${item.id}/`, {
        quantity: item.quantity - 1,
        override: true,
      })
      cartStore.decreaseQuantity(item.id)
    } catch (error) {
      console.error('Failed to update cart:', error)
    }
  } else {
    removeItem(item)
  }
}

const removeItem = async (item: any) => {
  try {
    await api.post(`/cart/remove/${item.id}/`)
    cartStore.removeItem(item.id)
  } catch (error) {
    console.error('Failed to remove item:', error)
  }
}

const checkout = async () => {
  checkoutError.value = ""
  submittingOrder.value = true
  try {
    const response = await api.post('/orders/create/', { ...checkoutForm })
    if (response.status === 201) {
      cartStore.clearCart()
      router.push('/orders')
    }
  } catch (error: any) {
    checkoutError.value = error?.response?.data?.detail || 'Checkout failed. Please try again.'
    console.error('Checkout failed:', error)
  } finally {
    submittingOrder.value = false
  }
}

onMounted(() => {
  loadCart()
})
</script>
