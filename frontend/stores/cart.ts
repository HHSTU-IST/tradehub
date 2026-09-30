import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

interface CartItem {
    id: number
    name: string
    price: number
    image: string
    quantity: number
}

export const useCartStore = defineStore('cart', () => {
    const items = ref<CartItem[]>([])

    const total = computed(() => {
        return items.value.reduce((sum, item) => sum + (item.price * item.quantity), 0)
    })

    const count = computed(() => {
        return items.value.reduce((sum, item) => sum + item.quantity, 0)
    })

    const addItem = (product: any) => {
        const existingItem = items.value.find(item => item.id === product.id)
        if (existingItem) {
            existingItem.quantity++
        } else {
            items.value.push({
                ...product,
                quantity: 1
            })
        }
    }

    const removeItem = (id: number) => {
        const index = items.value.findIndex(item => item.id === id)
        if (index > -1) {
            items.value.splice(index, 1)
        }
    }

    const increaseQuantity = (id: number) => {
        const item = items.value.find(item => item.id === id)
        if (item) {
            item.quantity++
        }
    }

    const decreaseQuantity = (id: number) => {
        const item = items.value.find(item => item.id === id)
        if (item && item.quantity > 1) {
            item.quantity--
        } else {
            removeItem(id)
        }
    }

    const clearCart = () => {
        items.value = []
    }

    return {
        items,
        total,
        count,
        addItem,
        removeItem,
        increaseQuantity,
        decreaseQuantity,
        clearCart
    }
})
