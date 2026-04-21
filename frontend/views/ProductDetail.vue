<template>
  <section class="space-y-6">
    <div>
      <router-link to="/" class="text-blue-600 hover:text-blue-800">
        ← Back to Products
      </router-link>
    </div>

    <div v-if="loading" class="py-10 text-center">Loading product detail...</div>
    <div v-else-if="error" class="py-10 text-center text-red-600">{{ error }}</div>
    <article v-else-if="product" class="rounded-lg bg-white p-6 shadow">
      <div class="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <img
          :src="product.image || fallbackImage"
          :alt="product.name"
          class="h-80 w-full rounded object-cover"
        >

        <div class="space-y-4">
          <p class="text-sm text-gray-500">{{ product.category_name }}</p>
          <h2 class="text-3xl font-bold text-gray-900">{{ product.name }}</h2>
          <p class="text-2xl font-bold text-blue-600">${{ product.price.toFixed(2) }}</p>
          <p class="leading-relaxed text-gray-700">{{ product.description || 'No description.' }}</p>
          <p class="text-sm text-gray-500">Published: {{ formatDate(product.created) }}</p>

          <div class="flex flex-wrap gap-3 pt-2">
            <button
              @click="toggleFavorite(product)"
              class="rounded border px-4 py-2 hover:bg-gray-50"
              :class="favoritesStore.isFavorite(product.id) ? 'border-red-400 text-red-600' : 'border-gray-300 text-gray-700'"
            >
              {{ favoritesStore.isFavorite(product.id) ? 'Favorited' : 'Add to Favorites' }}
            </button>
            <button
              @click="addToCart(product)"
              class="rounded bg-blue-600 px-4 py-2 text-white hover:bg-blue-700"
            >
              Add to Cart
            </button>
          </div>
        </div>
      </div>
    </article>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import api from '@/api'
import { useCartStore } from '@/stores/cart'
import { useFavoritesStore } from '@/stores/favorites'

interface ProductDetail {
  id: number
  name: string
  category_name: string
  description: string
  price: number
  image: string | null
  created: string
}

const fallbackImage = 'https://placehold.co/600x400?text=Product'
const route = useRoute()
const cartStore = useCartStore()
const favoritesStore = useFavoritesStore()

const loading = ref(true)
const error = ref('')
const product = ref<ProductDetail | null>(null)

const fetchProductDetail = async () => {
  loading.value = true
  error.value = ''
  product.value = null

  const id = Number(route.params.id)
  if (!Number.isInteger(id) || id <= 0) {
    loading.value = false
    error.value = 'Invalid product ID.'
    return
  }

  try {
    const response = await api.get(`/products/${id}/`)
    product.value = {
      id: Number(response.data.id),
      name: String(response.data.name),
      category_name: String(response.data.category_name || ''),
      description: String(response.data.description || ''),
      price: Number(response.data.price),
      image: response.data.image_url || response.data.image || null,
      created: String(response.data.created),
    }
  } catch (err: any) {
    if (err?.response?.status === 404) {
      error.value = 'Product not found.'
    } else {
      error.value = 'Failed to load product detail.'
    }
    console.error(err)
  } finally {
    loading.value = false
  }
}

const addToCart = async (target: ProductDetail) => {
  try {
    await api.post(`/cart/add/${target.id}/`, {
      quantity: 1,
      override: false,
    })
    cartStore.addItem(target)
  } catch (err) {
    console.error('Failed to add to cart:', err)
  }
}

const toggleFavorite = async (target: ProductDetail) => {
  try {
    await favoritesStore.toggleFavorite(target)
  } catch (err) {
    console.error('Failed to update favorites:', err)
  }
}

const formatDate = (value: string) => new Date(value).toLocaleString()

onMounted(() => {
  Promise.all([fetchProductDetail(), favoritesStore.loadFavorites()])
})
</script>
