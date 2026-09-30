<template>
  <section class="page">
    <div class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <h2 class="page-title">Favorites</h2>
        <p class="page-subtitle mt-1">
          {{ favoritesStore.total }} {{ favoritesStore.total === 1 ? 'saved item' : 'saved items' }}
        </p>
      </div>
      <router-link to="/" class="btn-secondary btn-sm">Browse products</router-link>
    </div>

    <div v-if="favoritesStore.loading" class="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
      <div v-for="n in 3" :key="`sk-${n}`" class="card card-body space-y-4">
        <div class="skeleton aspect-[4/3] w-full"></div>
        <div class="skeleton h-5 w-3/4"></div>
        <div class="skeleton h-4 w-full"></div>
      </div>
    </div>

    <div v-else-if="favoritesStore.items.length === 0" class="empty-state">
      <div class="flex h-14 w-14 items-center justify-center rounded-full bg-status-danger-tint text-status-danger-fg">
        <svg viewBox="0 0 24 24" fill="none" class="h-7 w-7">
          <path
            d="M12 20s-7-4.6-9.2-8.1C1.2 9.2 2.4 6 5.4 5.3c1.7-.4 3.4.3 4.4 1.7l1.2 1.6 1.2-1.6c1-1.4 2.7-2.1 4.4-1.7 3 .7 4.2 3.9 2.6 6.6C19 15.4 12 20 12 20Z"
            stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" />
        </svg>
      </div>
      <p class="empty-title">No favorites yet</p>
      <p class="empty-text">Tap the heart icon on any product to save it here for later.</p>
      <router-link to="/" class="btn-primary mt-2">Browse products</router-link>
    </div>

    <div v-else class="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
      <article v-for="item in favoritesStore.items" :key="item.id" class="group card card-hover flex flex-col overflow-hidden">
        <router-link :to="`/products/${item.id}`" class="media-frame m-4 mb-0 block">
          <img :src="item.image || fallbackImage" :alt="item.name" class="product-media" loading="lazy">
        </router-link>

        <div class="flex flex-1 flex-col p-4">
          <h3 class="text-base font-semibold leading-snug text-content-strong">
            <router-link :to="`/products/${item.id}`" class="transition hover:text-brand-text-hover">{{ item.name }}</router-link>
          </h3>
          <p class="mt-1.5 line-clamp-2 flex-1 text-sm text-content-muted">{{ item.description }}</p>

          <div class="mt-4 flex items-center justify-between gap-3 border-t border-line-subtle pt-4">
            <span class="money text-xl">${{ item.price }}</span>
            <div class="flex items-center gap-2">
              <router-link :to="`/products/${item.id}`" class="btn-secondary btn-sm">Details</router-link>
              <button type="button" title="Remove from favorites"
                class="btn-favorite btn-sm !px-2.5 hover:border-rose-400" @click="removeFavorite(item.id)">
                <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4">
                  <path d="M5 7h14M10 7V5h4v2M7 7l1 12h8l1-12" stroke="currentColor" stroke-width="1.7"
                    stroke-linecap="round" stroke-linejoin="round" />
                </svg>
              </button>
              <button type="button" class="btn-primary btn-sm" @click="addToCart(item)">Add to Cart</button>
            </div>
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
