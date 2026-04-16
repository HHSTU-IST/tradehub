<template>
  <div class="home">
    <h2 class="text-2xl font-bold mb-6">Products</h2>
    <div v-if="loading" class="text-center py-8">Loading...</div>
    <div v-else-if="error" class="text-red-600 text-center py-8">{{ error }}</div>
    <div v-else class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
      <div v-for="product in products" :key="product.id" class="bg-white rounded-lg shadow p-6">
        <img :src="product.image" :alt="product.name" class="w-full h-48 object-cover rounded mb-4">
        <h3 class="text-lg font-semibold mb-2">{{ product.name }}</h3>
        <p class="text-gray-600 mb-4">{{ product.description }}</p>
        <div class="flex justify-between items-center">
          <span class="text-xl font-bold text-blue-600">${{ product.price }}</span>
          <button
            @click="addToCart(product)"
            class="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700"
          >
            Add to Cart
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useCartStore } from '@/stores/cart'
import api from '@/api'

interface Product {
  id: number
  name: string
  description: string
  price: number
  image: string
}

const products = ref<Product[]>([])
const loading = ref(true)
const error = ref('')
const cartStore = useCartStore()

const fetchProducts = async () => {
  try {
    const response = await api.get('/products/')
    products.value = response.data
  } catch (err) {
    error.value = 'Failed to load products'
    console.error(err)
  } finally {
    loading.value = false
  }
}

const addToCart = async (product: Product) => {
  try {
    await api.post(`/cart/add/${product.id}/`, {
      quantity: 1,
      override: false
    })
    cartStore.addItem(product)
  } catch (err) {
    console.error('Failed to add to cart:', err)
  }
}

onMounted(() => {
  fetchProducts()
})
</script>
