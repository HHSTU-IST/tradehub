import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import api from '@/api'

export interface FavoriteProduct {
    id: number
    name: string
    description: string
    price: number
    image: string | null
}

export const useFavoritesStore = defineStore('favorites', () => {
    const items = ref<FavoriteProduct[]>([])
    const loading = ref(false)

    const productIds = computed(() => items.value.map((item) => item.id))
    const total = computed(() => items.value.length)

    const isFavorite = (productId: number) => productIds.value.includes(productId)

    const loadFavorites = async () => {
        loading.value = true
        try {
            const response = await api.get('/favorites/')
            items.value = response.data.items
        } catch (error) {
            console.error('Failed to load favorites:', error)
            items.value = []
        } finally {
            loading.value = false
        }
    }

    const toggleFavorite = async (product: FavoriteProduct) => {
        const response = await api.post(`/favorites/toggle/${product.id}/`)
        if (response.data.is_favorite) {
            if (!isFavorite(product.id)) {
                items.value.push(product)
            }
            return true
        }

        items.value = items.value.filter((item) => item.id !== product.id)
        return false
    }

    const removeFavorite = async (productId: number) => {
        await api.post(`/favorites/remove/${productId}/`)
        items.value = items.value.filter((item) => item.id !== productId)
    }

    return {
        items,
        loading,
        total,
        productIds,
        isFavorite,
        loadFavorites,
        toggleFavorite,
        removeFavorite,
    }
})
