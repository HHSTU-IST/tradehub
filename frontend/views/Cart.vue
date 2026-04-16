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
    <div v-else>
      <div class="space-y-4 mb-6">
        <div v-for="item in cartStore.items" :key="item.id" class="bg-white rounded-lg shadow p-4 flex justify-between items-center">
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
            <button @click="removeItem(item)" class="bg-red-500 text-white px-2 py-1 rounded hover:bg-red-600">Remove</button>
          </div>
        </div>
      </div>
      <div class="bg-white rounded-lg shadow p-4">
        <div class="flex justify-between items-center mb-4">
          <span class="text-xl font-bold">Total: ${{ cartStore.total }}</span>
        </div>
        <button @click="checkout" class="w-full bg-green-600 text-white py-2 rounded hover:bg-green-700">
          Checkout
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useCartStore } from '@/stores/cart'
import api from '@/api'

const cartStore = useCartStore()
const loading = ref(false)

const loadCart = async () => {
  loading.value = true
  try {
    const response = await api.get('/cart/')
    // 同步本地购物车状态
    cartStore.items = response.data.items.map((item: any) => ({
      id: item.id,
      name: item.name,
      price: item.price,
      image: item.image,
      quantity: item.quantity
    }))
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
      override: false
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
        override: true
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
  try {
    const response = await api.post('/orders/create/', {
      first_name: 'John',
      last_name: 'Doe',
      email: 'john@example.com',
      address: '123 Main St',
      postal_code: '12345',
      city: 'New York'
    })

    if (response.status === 201) {
      cartStore.clearCart()
      alert('Order placed successfully!')
    }
  } catch (error) {
    console.error('Checkout failed:', error)
    alert('Checkout failed. Please try again.')
  }
}

onMounted(() => {
  loadCart()
})
</script>
