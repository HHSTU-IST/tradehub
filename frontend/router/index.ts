import { createRouter, createWebHistory } from 'vue-router'
import Home from '@/views/Home.vue'
import Cart from '@/views/Cart.vue'
import Register from '@/views/Register.vue'
import Orders from '@/views/Orders.vue'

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
            path: '/orders',
            name: 'Orders',
            component: Orders,
        },
    ],
})

export default router
