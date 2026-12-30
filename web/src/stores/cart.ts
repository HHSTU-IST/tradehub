import { create } from 'zustand'

export interface CartItem {
    id: number
    name: string
    price: number
    image: string
    quantity: number
}

interface CartState {
    items: CartItem[]
    setItems: (items: CartItem[]) => void
    addItem: (product: Omit<CartItem, 'quantity'> & { quantity?: number }) => void
    removeItem: (id: number) => void
    increaseQuantity: (id: number) => void
    decreaseQuantity: (id: number) => void
    clearCart: () => void
}

export const useCart = create<CartState>((set) => ({
    items: [],
    setItems: (items) => set({ items }),
    addItem: (product) =>
        set((state) => {
            const existing = state.items.find((item) => item.id === product.id)
            if (existing) {
                return {
                    items: state.items.map((item) =>
                        item.id === product.id ? { ...item, quantity: item.quantity + 1 } : item
                    ),
                }
            }
            return { items: [...state.items, { ...product, quantity: 1 }] }
        }),
    removeItem: (id) => set((state) => ({ items: state.items.filter((item) => item.id !== id) })),
    increaseQuantity: (id) =>
        set((state) => ({
            items: state.items.map((item) =>
                item.id === id ? { ...item, quantity: item.quantity + 1 } : item
            ),
        })),
    decreaseQuantity: (id) =>
        set((state) => {
            const item = state.items.find((i) => i.id === id)
            if (item && item.quantity > 1) {
                return {
                    items: state.items.map((i) =>
                        i.id === id ? { ...i, quantity: i.quantity - 1 } : i
                    ),
                }
            }
            return { items: state.items.filter((i) => i.id !== id) }
        }),
    clearCart: () => set({ items: [] }),
}))

export const cartCount = (items: CartItem[]) =>
    items.reduce((sum, item) => sum + item.quantity, 0)

export const cartTotal = (items: CartItem[]) =>
    items.reduce((sum, item) => sum + item.price * item.quantity, 0)

export const useCartCount = () => useCart((s) => cartCount(s.items))
