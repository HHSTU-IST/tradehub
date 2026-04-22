import { createRouter, createWebHistory } from 'vue-router'
import Home from '@/views/Home.vue'
import Cart from '@/views/Cart.vue'
import Register from '@/views/Register.vue'
import Orders from '@/views/Orders.vue'
import Favorites from '@/views/Favorites.vue'
import ProductDetail from '@/views/ProductDetail.vue'
import ScanLogin from '@/views/ScanLogin.vue'
import ScanLoginConfirm from '@/views/ScanLoginConfirm.vue'
import Profile from '@/views/Profile.vue'
import Addresses from '@/views/Addresses.vue'
import AdminLogin from '@/views/AdminLogin.vue'
import Coupons from '@/views/Coupons.vue'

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
        {
            path: '/scan-login',
            name: 'ScanLogin',
            component: ScanLogin,
        },
        {
            path: '/scan-login/confirm/:sessionId',
            name: 'ScanLoginConfirm',
            component: ScanLoginConfirm,
        },
        {
            path: '/profile',
            name: 'Profile',
            component: Profile,
        },
        {
            path: '/addresses',
            name: 'Addresses',
            component: Addresses,
        },
        {
            path: '/admin-login',
            name: 'AdminLogin',
            component: AdminLogin,
        },
        {
            path: '/coupons',
            name: 'Coupons',
            component: Coupons,
        },
    ],
})

export default router
