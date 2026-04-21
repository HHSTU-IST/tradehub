<template>
  <section class="space-y-6">
    <div class="flex items-center justify-between">
      <h2 class="text-2xl font-bold">Favorites</h2>
      <span class="text-gray-600">{{ favoritesStore.total }} items</span>
    </div>

    <div v-if="favoritesStore.loading" class="text-center py-8">Loading...</div>
    <div v-else-if="favoritesStore.items.length === 0" class="text-center py-8">
      <p class="text-gray-600">You have no favorite products yet.</p>
      <router-link to="/" class="text-blue-600 hover:text-blue-800 mt-4 inline-block">
        Browse Products
      </router-link>
    </div>
    <div v-else class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
      <article v-for="item in favoritesStore.items" :key="item.id" class="bg-white rounded-lg shadow p-6">
        <img :src="item.image || fallbackImage" :alt="item.name" class="w-full h-48 object-cover rounded mb-4">
        <h3 class="text-lg font-semibold mb-2">{{ item.name }}</h3>
        <p class="text-gray-600 mb-4">{{ item.description }}</p>
        <div class="flex justify-between items-center gap-2">
          <span class="text-xl font-bold text-blue-600">${{ item.price }}</span>
          <div class="flex gap-2">
            <router-link
              :to="`/products/${item.id}`"
              class="border border-gray-300 text-gray-700 px-3 py-2 rounded hover:bg-gray-50"
            >
              Details
            </router-link>
            <button @click="removeFavorite(item.id)" class="border border-red-400 text-red-600 px-3 py-2 rounded hover:bg-red-50">
              Remove
            </button>
            <button @click="addToCart(item)" class="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700">
              Add to Cart
            </button>
          </div>
        </div>
      </article>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'

import api from '@/api'
import { useCartStore } from '@/stores/cart'
import { useFavoritesStore, type FavoriteProduct } from '@/stores/favorites'

const fallbackImage = 'https://placehold.co/600x400?text=Product'
const cartStore = useCartStore()
const favoritesStore = useFavoritesStore()

const addToCart = async (product: FavoriteProduct) => {
  try {
    await api.post(`/cart/add/${product.id}/`, {
      quantity: 1,
      override: false,
    })
    cartStore.addItem(product)
  } catch (error) {
    console.error('Failed to add to cart:', error)
  }
}

const removeFavorite = async (productId: number) => {
  try {
    await favoritesStore.removeFavorite(productId)
  } catch (error) {
    console.error('Failed to remove favorite:', error)
  }
}

onMounted(() => {
  favoritesStore.loadFavorites()
})
</script>
