<template>
  <div class="home">
    <div class="mb-6 flex items-center justify-between">
      <h2 class="text-2xl font-bold">Products</h2>
      <router-link to="/favorites" class="text-blue-600 hover:text-blue-800">
        Favorites ({{ favoritesStore.total }})
      </router-link>
    </div>
    <div v-if="loading" class="text-center py-8">Loading...</div>
    <div v-else-if="error" class="text-red-600 text-center py-8">{{ error }}</div>
    <div v-else class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
      <div v-for="product in products" :key="product.id" class="bg-white rounded-lg shadow p-6">
        <img :src="product.image || fallbackImage" :alt="product.name" class="w-full h-48 object-cover rounded mb-4">
        <h3 class="text-lg font-semibold mb-2">{{ product.name }}</h3>
        <p class="text-gray-600 mb-4">{{ product.description }}</p>
        <div class="flex justify-between items-center gap-2">
          <span class="text-xl font-bold text-blue-600">${{ product.price }}</span>
          <div class="flex gap-2">
            <button @click="toggleFavorite(product)"
              class="border px-3 py-2 rounded hover:bg-gray-50"
              :class="favoritesStore.isFavorite(product.id) ? 'border-red-400 text-red-600' : 'border-gray-300 text-gray-700'">
              {{ favoritesStore.isFavorite(product.id) ? 'Favorited' : 'Favorite' }}
            </button>
            <button @click="addToCart(product)" class="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700">
              Add to Cart
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useCartStore } from '@/stores/cart'
import { useFavoritesStore } from '@/stores/favorites'
import api from '@/api'

interface Product {
  id: number
  name: string
  description: string
  price: number
  image: string | null
}

const products = ref<Product[]>([])
const loading = ref(true)
const error = ref('')
const fallbackImage = 'https://placehold.co/600x400?text=Product'
const cartStore = useCartStore()
const favoritesStore = useFavoritesStore()

const fetchProducts = async () => {
  try {
    const response = await api.get('/products/')
    const rawProducts = Array.isArray(response.data) ? response.data : response.data.results || []
    products.value = rawProducts.map((product: any) => ({
      id: product.id,
      name: product.name,
      description: product.description,
      price: Number(product.price),
      image: product.image_url || product.image || null,
    }))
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

const toggleFavorite = async (product: Product) => {
  try {
    await favoritesStore.toggleFavorite(product)
  } catch (err) {
    console.error('Failed to update favorites:', err)
  }
}

onMounted(() => {
  Promise.all([fetchProducts(), favoritesStore.loadFavorites()])
})
</script>
