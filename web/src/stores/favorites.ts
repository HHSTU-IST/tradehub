import { create } from 'zustand'

import api from '@/api'

export interface FavoriteProduct {
    id: number
    name: string
    description: string
    price: number
    image: string | null
}

interface FavoritesState {
    items: FavoriteProduct[]
    loading: boolean
    loadFavorites: () => Promise<void>
    toggleFavorite: (product: FavoriteProduct) => Promise<boolean>
    removeFavorite: (productId: number) => Promise<void>
}

export const useFavorites = create<FavoritesState>((set, get) => ({
    items: [],
    loading: false,
    loadFavorites: async () => {
        set({ loading: true })
        try {
            const response = await api.get('/favorites/')
            set({ items: response.data.items })
        } catch (error) {
            console.error('Failed to load favorites:', error)
            set({ items: [] })
        } finally {
            set({ loading: false })
        }
    },
    toggleFavorite: async (product) => {
        const response = await api.post(`/favorites/toggle/${product.id}/`)
        if (response.data.is_favorite) {
            if (!get().items.some((item) => item.id === product.id)) {
                set((state) => ({ items: [...state.items, product] }))
            }
            return true
        }
        set((state) => ({ items: state.items.filter((item) => item.id !== product.id) }))
        return false
    },
    removeFavorite: async (productId) => {
        await api.post(`/favorites/remove/${productId}/`)
        set((state) => ({ items: state.items.filter((item) => item.id !== productId) }))
    },
}))

export const useFavoritesTotal = () => useFavorites((s) => s.items.length)

/** Membership check that keeps the subscription narrow (selector -> boolean). */
export const useIsFavorite = (productId: number) =>
    useFavorites((s) => s.items.some((item) => item.id === productId))
