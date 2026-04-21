import { createRouter, createWebHistory } from 'vue-router'
import Home from '@/views/Home.vue'
import Cart from '@/views/Cart.vue'
import Register from '@/views/Register.vue'
import Orders from '@/views/Orders.vue'
import Favorites from '@/views/Favorites.vue'
import ProductDetail from '@/views/ProductDetail.vue'

const router = createRouter({
    history: createWebHistory(),
    routes: [
        {
            path: '/',
            name: 'Home',
            component: Home,
        },
        {
            path: '/cart',
            name: 'Cart',
            component: Cart,
        },
        {
            path: '/register',
            name: 'Register',
            component: Register,
        },
        {
            path: '/favorites',
            name: 'Favorites',
            component: Favorites,
        },
        {
            path: '/orders',
            name: 'Orders',
            component: Orders,
        },
        {
            path: '/products/:id',
            name: 'ProductDetail',
            component: ProductDetail,
        },
    ],
})

export default router
