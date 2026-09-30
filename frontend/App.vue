<template>
  <div id="app" class="flex min-h-screen flex-col bg-surface-page">
    <header class="sticky top-0 z-40 border-b border-line-default/70 bg-surface-raised/85 shadow-header backdrop-blur-md">
      <div class="shell">
        <div class="flex h-16 items-center justify-between gap-4">
          <!-- Brand -->
          <router-link to="/" class="group flex shrink-0 items-center gap-2.5" @click="closeMenu">
            <span
              class="flex h-9 w-9 items-center justify-center rounded-[0.625rem] bg-gradient-to-br from-brand-gradient-from to-brand-gradient-to text-white shadow-sm transition group-hover:shadow-pop">
              <svg viewBox="0 0 24 24" fill="none" class="h-5 w-5" aria-hidden="true">
                <path d="M4 7h16M12 7v13" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" />
                <circle cx="12" cy="20" r="1.6" fill="currentColor" />
              </svg>
            </span>
            <span class="text-lg font-extrabold tracking-tight text-content-strong">Trade<span
                class="text-brand-text">Hub</span></span>
          </router-link>

          <!-- Desktop nav -->
          <nav class="hidden items-center gap-1 lg:flex">
            <router-link v-for="item in primaryNav" :key="item.to" :to="item.to" custom v-slot="{ href, navigate, isActive }">
              <a :href="href" @click="navigate"
                class="rounded-control px-3 py-2 text-sm font-medium transition duration-150"
                :class="isActive ? 'bg-selected-bg text-selected-fg' : 'text-content-muted hover:bg-surface-muted hover:text-content-strong'">
                {{ item.label }}
              </a>
            </router-link>
          </nav>

          <!-- Right cluster -->
          <div class="flex items-center gap-2">
            <!-- Favorites -->
            <router-link to="/favorites"
              class="relative hidden h-10 w-10 items-center justify-center rounded-control text-content-muted transition hover:bg-surface-muted hover:text-rose-600 sm:flex"
              title="Favorites">
              <svg viewBox="0 0 24 24" fill="none" class="h-5 w-5" aria-hidden="true">
                <path
                  d="M12 20s-7-4.6-9.2-8.1C1.2 9.2 2.4 6 5.4 5.3c1.7-.4 3.4.3 4.4 1.7l1.2 1.6 1.2-1.6c1-1.4 2.7-2.1 4.4-1.7 3 .7 4.2 3.9 2.6 6.6C19 15.4 12 20 12 20Z"
                  stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" />
              </svg>
              <span v-if="favoritesStore.total > 0"
                class="absolute -right-0.5 -top-0.5 flex h-5 min-w-[1.25rem] items-center justify-center rounded-full bg-rose-600 px-1 text-[0.6875rem] font-bold text-white ring-2 ring-surface-raised">
                {{ favoritesStore.total }}
              </span>
            </router-link>

            <!-- Cart -->
            <router-link to="/cart"
              class="relative flex h-10 w-10 items-center justify-center rounded-control text-content-muted transition hover:bg-surface-muted hover:text-brand-text-hover"
              title="Cart">
              <svg viewBox="0 0 24 24" fill="none" class="h-5 w-5" aria-hidden="true">
                <path d="M3 4h2.2l2.1 10.4a1.6 1.6 0 0 0 1.6 1.3h7.9a1.6 1.6 0 0 0 1.6-1.2L20 8H6"
                  stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" />
                <circle cx="9.5" cy="19.5" r="1.4" fill="currentColor" />
                <circle cx="17" cy="19.5" r="1.4" fill="currentColor" />
              </svg>
              <span v-if="cartStore.count > 0"
                class="absolute -right-0.5 -top-0.5 flex h-5 min-w-[1.25rem] items-center justify-center rounded-full bg-brand-600 px-1 text-[0.6875rem] font-bold text-white ring-2 ring-surface-raised">
                {{ cartStore.count }}
              </span>
            </router-link>

            <span class="hidden h-6 w-px bg-surface-sunken sm:block"></span>

            <!-- Theme toggle -->
            <button type="button"
              class="flex h-10 w-10 items-center justify-center rounded-control text-content-muted transition hover:bg-surface-muted hover:text-content-strong"
              :title="themeStore.isDark ? 'Switch to light' : 'Switch to dark'"
              :aria-label="themeStore.isDark ? 'Switch to light' : 'Switch to dark'" @click="themeStore.toggle()">
              <svg v-if="themeStore.isDark" viewBox="0 0 24 24" fill="none" class="h-5 w-5" aria-hidden="true">
                <circle cx="12" cy="12" r="4.2" stroke="currentColor" stroke-width="1.7" />
                <path d="M12 2.6v2.2M12 19.2v2.2M2.6 12h2.2M19.2 12h2.2M5.4 5.4l1.6 1.6M17 17l1.6 1.6M18.6 5.4L17 7M7 17l-1.6 1.6"
                  stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
              </svg>
              <svg v-else viewBox="0 0 24 24" fill="none" class="h-5 w-5" aria-hidden="true">
                <path d="M20 14.2A8.2 8.2 0 0 1 9.8 4a8.4 8.4 0 1 0 10.2 10.2Z" stroke="currentColor"
                  stroke-width="1.7" stroke-linejoin="round" />
              </svg>
            </button>

            <router-link to="/register" class="btn-primary btn-sm hidden sm:inline-flex">Sign up</router-link>

            <!-- Mobile toggle -->
            <button type="button"
              class="flex h-10 w-10 items-center justify-center rounded-control text-content-default transition hover:bg-surface-muted lg:hidden"
              :aria-expanded="menuOpen" aria-label="Toggle navigation" @click="menuOpen = !menuOpen">
              <svg v-if="!menuOpen" viewBox="0 0 24 24" fill="none" class="h-5 w-5">
                <path d="M4 7h16M4 12h16M4 17h16" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" />
              </svg>
              <svg v-else viewBox="0 0 24 24" fill="none" class="h-5 w-5">
                <path d="M6 6l12 12M18 6L6 18" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" />
              </svg>
            </button>
          </div>
        </div>
      </div>

      <!-- Mobile drawer -->
      <transition enter-active-class="transition duration-200 ease-out" enter-from-class="opacity-0 -translate-y-2"
        leave-active-class="transition duration-150 ease-in" leave-to-class="opacity-0 -translate-y-2">
        <nav v-if="menuOpen" class="border-t border-line-default bg-surface-raised lg:hidden">
          <div class="shell grid gap-1 py-3">
            <router-link v-for="item in allNav" :key="item.to" :to="item.to" custom
              v-slot="{ href, navigate, isActive }">
              <a :href="href" @click="navigate(); closeMenu()"
                class="rounded-control px-3 py-2.5 text-sm font-medium transition"
                :class="isActive ? 'bg-selected-bg text-selected-fg' : 'text-content-default hover:bg-surface-muted'">
                {{ item.label }}
              </a>
            </router-link>
            <router-link to="/register" class="btn-primary btn-block mt-1" @click="closeMenu">Sign up</router-link>
          </div>
        </nav>
      </transition>
    </header>

    <main class="shell flex-1 py-8 sm:py-10">
      <router-view v-slot="{ Component }">
        <transition mode="out-in" enter-active-class="transition duration-200 ease-out"
          enter-from-class="opacity-0 translate-y-1" leave-active-class="transition duration-100 ease-in"
          leave-to-class="opacity-0">
          <component :is="Component" />
        </transition>
      </router-view>
    </main>

    <footer class="border-t border-line-default bg-surface-raised">
      <div class="shell flex flex-col items-center justify-between gap-3 py-8 text-sm text-content-muted sm:flex-row">
        <p class="font-medium text-content-muted">Trade<span class="text-brand-text">Hub</span></p>
        <p>© {{ year }} Trade Hub. All rights reserved.</p>
      </div>
    </footer>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import { useCartStore } from '@/stores/cart'
import { useFavoritesStore } from '@/stores/favorites'
import { useThemeStore } from '@/stores/theme'

const primaryNav = [
  { to: '/', label: 'Products' },
  { to: '/favorites', label: 'Favorites' },
  { to: '/orders', label: 'Orders' },
  { to: '/coupons', label: 'Coupons' },
]

const secondaryNav = [
  { to: '/profile', label: 'Profile' },
  { to: '/addresses', label: 'Addresses' },
  { to: '/scan-login', label: 'Scan Login' },
  { to: '/admin-login', label: 'Admin' },
]

const allNav = computed(() => [
  ...primaryNav,
  { to: '/cart', label: 'Cart' },
  ...secondaryNav,
])

const cartStore = useCartStore()
const favoritesStore = useFavoritesStore()
const themeStore = useThemeStore()
const route = useRoute()
const menuOpen = ref(false)
const year = new Date().getFullYear()

const closeMenu = () => {
  menuOpen.value = false
}

watch(() => route.fullPath, closeMenu)
</script>
