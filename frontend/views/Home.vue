<template>
  <section class="page">
    <!-- Header -->
    <div class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <h2 class="page-title">Products</h2>
        <p class="page-subtitle mt-1">Browse the catalog, filter by category, price or coupon eligibility.</p>
      </div>
      <router-link to="/favorites" class="btn-secondary btn-sm">
        <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4">
          <path
            d="M12 20s-7-4.6-9.2-8.1C1.2 9.2 2.4 6 5.4 5.3c1.7-.4 3.4.3 4.4 1.7l1.2 1.6 1.2-1.6c1-1.4 2.7-2.1 4.4-1.7 3 .7 4.2 3.9 2.6 6.6C19 15.4 12 20 12 20Z"
            stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" />
        </svg>
        Favorites ({{ favoritesStore.total }})
      </router-link>
    </div>

    <!-- New arrivals -->
    <div class="card">
      <div class="card-body">
        <div class="mb-4 flex items-center justify-between gap-3">
          <div class="flex items-center gap-2">
            <h3 class="text-base font-semibold text-content-strong">New Arrivals</h3>
            <span class="badge-brand">Fresh</span>
          </div>
          <button type="button" @click="fetchNewArrivals" :disabled="loadingNewArrivals" class="btn-ghost btn-sm">
            <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4" :class="{ 'animate-spin': loadingNewArrivals }">
              <path d="M20 11a8 8 0 1 0-1.6 5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
              <path d="M20 5v6h-6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
                stroke-linejoin="round" />
            </svg>
            {{ loadingNewArrivals ? 'Loading...' : 'Refresh' }}
          </button>
        </div>

        <p v-if="newArrivalsError" class="alert-error">{{ newArrivalsError }}</p>
        <div v-else-if="loadingNewArrivals" class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div v-for="n in 3" :key="n" class="space-y-3 rounded-card border border-line-default p-3">
            <div class="skeleton aspect-[4/3] w-full"></div>
            <div class="skeleton h-4 w-2/3"></div>
            <div class="skeleton h-4 w-1/3"></div>
          </div>
        </div>
        <p v-else-if="newArrivals.length === 0" class="text-sm text-content-muted">No new arrivals yet.</p>

        <div v-else class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <article v-for="product in newArrivals" :key="`new-${product.id}`"
            class="group flex flex-col overflow-hidden rounded-card border border-line-default bg-surface-raised transition duration-200 hover:border-line-strong hover:shadow-card-hover">
            <router-link :to="`/products/${product.id}`" class="media-frame m-3 mb-0 block">
              <img :src="product.image || fallbackImage" :alt="product.name" class="product-media" loading="lazy">
            </router-link>
            <div class="flex flex-1 flex-col p-3 pt-3">
              <div class="mb-1.5 flex items-center justify-between gap-2">
                <p class="truncate text-xs font-medium text-content-muted">{{ product.category_name || 'Uncategorized' }}</p>
                <span class="badge-success">NEW</span>
              </div>
              <h4 class="text-sm font-semibold leading-snug text-content-strong">
                <router-link :to="`/products/${product.id}`" class="transition hover:text-brand-text-hover">
                  {{ product.name }}
                </router-link>
              </h4>
              <p class="money mt-2 text-base">${{ product.price.toFixed(2) }}</p>
              <div class="mt-3 flex gap-2">
                <button type="button" @click="toggleFavorite(product)"
                  :class="favoritesStore.isFavorite(product.id) ? 'btn-favorite-active btn-sm' : 'btn-favorite btn-sm'"
                  class="flex-1">
                  <svg viewBox="0 0 24 24" fill="none" class="h-3.5 w-3.5">
                    <path
                      d="M12 20s-7-4.6-9.2-8.1C1.2 9.2 2.4 6 5.4 5.3c1.7-.4 3.4.3 4.4 1.7l1.2 1.6 1.2-1.6c1-1.4 2.7-2.1 4.4-1.7 3 .7 4.2 3.9 2.6 6.6C19 15.4 12 20 12 20Z"
                      stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"
                      :fill="favoritesStore.isFavorite(product.id) ? 'currentColor' : 'none'" />
                  </svg>
                  {{ favoritesStore.isFavorite(product.id) ? 'Saved' : 'Save' }}
                </button>
                <button type="button" @click="addToCart(product)" class="btn-primary btn-sm flex-1">Add to Cart</button>
              </div>
            </div>
          </article>
        </div>
      </div>
    </div>

    <!-- Filters -->
    <form class="card" @submit.prevent="applyFilters">
      <div class="card-body">
        <div class="mb-4 flex items-center justify-between">
          <h3 class="text-base font-semibold text-content-strong">Filter</h3>
          <span class="text-xs text-content-muted">{{ totalCount }} products</span>
        </div>
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <div class="relative lg:col-span-2">
            <svg viewBox="0 0 24 24" fill="none"
              class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-content-subtle">
              <circle cx="11" cy="11" r="6" stroke="currentColor" stroke-width="1.8" />
              <path d="M20 20l-3.5-3.5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
            </svg>
            <input v-model="filters.search" type="text" placeholder="Search products..." class="input pl-9">
          </div>
          <select v-model="filters.category" class="input">
            <option value="">All Categories</option>
            <option v-for="category in categories" :key="category.id" :value="category.slug">
              {{ category.name }}
            </option>
          </select>
          <select v-model="filters.ordering" class="input">
            <option value="price">Price Low-High</option>
            <option value="-price">Price High-Low</option>
            <option value="-sold_count">Best Selling</option>
            <option value="sold_count">Lowest Sales</option>
            <option value="-created">Newest</option>
            <option value="created">Oldest</option>
          </select>
          <input v-model="filters.minPrice" type="number" min="0" step="0.01" placeholder="Min price" class="input">
          <input v-model="filters.maxPrice" type="number" min="0" step="0.01" placeholder="Max price" class="input">
        </div>
        <div class="mt-3 flex flex-wrap items-center gap-2">
          <select v-model="filters.couponEligible" class="input w-auto min-w-[11rem]">
            <option value="">Coupon: All</option>
            <option value="true">Coupon: Available</option>
            <option value="false">Coupon: Unavailable</option>
          </select>
          <button type="submit" :disabled="loading" class="btn-primary">
            <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4">
              <circle cx="11" cy="11" r="6" stroke="currentColor" stroke-width="1.9" />
              <path d="M20 20l-3.5-3.5" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" />
            </svg>
            Search
          </button>
          <button type="button" @click="resetFilters" :disabled="loading" class="btn-secondary">Reset</button>
        </div>
      </div>
    </form>

    <!-- Category chips -->
    <div class="card">
      <div class="card-body">
        <p class="card-section-title mb-3">Browse by Category</p>
        <div class="flex flex-wrap gap-2">
          <button type="button" @click="selectCategory('')" :disabled="loading"
            :class="!filters.category ? 'chip chip-active' : 'chip'">
            All Categories
            <span class="rounded-full bg-surface-raised/70 px-1.5 py-0.5 text-xs font-semibold">{{ totalCategoryProducts }}</span>
          </button>
          <button v-for="category in categories" :key="category.id" type="button" @click="selectCategory(category.slug)"
            :disabled="loading" :class="filters.category === category.slug ? 'chip chip-active' : 'chip'">
            {{ category.name }}
            <span class="rounded-full bg-surface-raised/70 px-1.5 py-0.5 text-xs font-semibold">{{ category.product_count }}</span>
          </button>
        </div>
      </div>
    </div>

    <!-- Result meta -->
    <div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-content-muted">
      <span>Showing <span class="font-semibold text-content-default">{{ pageStart }}–{{ pageEnd }}</span> of {{
        totalCount }}</span>
      <span class="hidden h-1 w-1 rounded-full bg-surface-sunken sm:block"></span>
      <span>Category: <span class="font-medium text-content-default">{{ selectedCategoryLabel }}</span></span>
    </div>

    <!-- Loading skeletons -->
    <div v-if="loading" class="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
      <div v-for="n in 6" :key="`sk-${n}`" class="card card-body space-y-4">
        <div class="skeleton aspect-[4/3] w-full"></div>
        <div class="skeleton h-4 w-1/3"></div>
        <div class="skeleton h-5 w-3/4"></div>
        <div class="skeleton h-4 w-full"></div>
      </div>
    </div>

    <div v-else-if="error" class="alert-error">{{ error }}</div>

    <div v-else-if="products.length === 0" class="empty-state">
      <div class="flex h-12 w-12 items-center justify-center rounded-full bg-surface-muted text-content-subtle">
        <svg viewBox="0 0 24 24" fill="none" class="h-6 w-6">
          <circle cx="11" cy="11" r="7" stroke="currentColor" stroke-width="1.7" />
          <path d="M20 20l-4-4" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
        </svg>
      </div>
      <p class="empty-title">No products found</p>
      <p class="empty-text">Try adjusting your filters or search terms.</p>
      <button type="button" class="btn-secondary btn-sm mt-2" @click="resetFilters">Clear all filters</button>
    </div>

    <!-- Product grid -->
    <div v-else class="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
      <article v-for="product in products" :key="product.id"
        class="group card card-hover flex flex-col overflow-hidden">
        <router-link :to="`/products/${product.id}`" class="media-frame m-4 mb-0 block">
          <img :src="product.image || fallbackImage" :alt="product.name" class="product-media" loading="lazy">
        </router-link>

        <div class="flex flex-1 flex-col p-4">
          <div class="mb-2 flex items-center justify-between gap-2">
            <span class="badge-neutral">{{ product.category_name || 'Uncategorized' }}</span>
            <span class="text-xs text-content-muted">{{ product.sold_count }} sold</span>
          </div>

          <h3 class="text-base font-semibold leading-snug text-content-strong">
            <router-link :to="`/products/${product.id}`" class="transition hover:text-brand-text-hover">
              {{ product.name }}
            </router-link>
          </h3>

          <p class="mt-1.5 line-clamp-2 flex-1 text-sm text-content-muted">{{ product.description }}</p>

          <div class="mt-4 flex items-center justify-between gap-3 border-t border-line-subtle pt-4">
            <span class="money text-xl">${{ product.price.toFixed(2) }}</span>
            <div class="flex items-center gap-2">
              <router-link :to="`/products/${product.id}`" class="btn-secondary btn-sm">Details</router-link>
              <button type="button" @click="toggleFavorite(product)" :title="
                favoritesStore.isFavorite(product.id) ? 'Remove from favorites' : 'Add to favorites'
              " :class="favoritesStore.isFavorite(product.id) ? 'btn-favorite-active btn-sm !px-2.5' : 'btn-favorite btn-sm !px-2.5'">
                <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4">
                  <path
                    d="M12 20s-7-4.6-9.2-8.1C1.2 9.2 2.4 6 5.4 5.3c1.7-.4 3.4.3 4.4 1.7l1.2 1.6 1.2-1.6c1-1.4 2.7-2.1 4.4-1.7 3 .7 4.2 3.9 2.6 6.6C19 15.4 12 20 12 20Z"
                    stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"
                    :fill="favoritesStore.isFavorite(product.id) ? 'currentColor' : 'none'" />
                </svg>
              </button>
              <button type="button" @click="addToCart(product)" class="btn-primary btn-sm">Add to Cart</button>
            </div>
          </div>
        </div>
      </article>
    </div>

    <!-- Pagination -->
    <div v-if="!loading && products.length > 0" class="flex items-center justify-center gap-2 pt-2">
      <button type="button" @click="goToPreviousPage" :disabled="loading || !hasPreviousPage" class="btn-secondary">
        <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4">
          <path d="M14 6l-6 6 6 6" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"
            stroke-linejoin="round" />
        </svg>
        Previous
      </button>
      <span class="rounded-control border border-line-default bg-surface-raised px-4 py-2 text-sm font-medium text-content-default">
        Page {{ currentPage }}
      </span>
      <button type="button" @click="goToNextPage" :disabled="loading || !hasNextPage" class="btn-secondary">
        Next
        <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4">
          <path d="M10 6l6 6-6 6" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"
            stroke-linejoin="round" />
        </svg>
      </button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import api from '@/api'
import { useCartStore } from '@/stores/cart'
import { useFavoritesStore } from '@/stores/favorites'

interface Category {
  id: number
  name: string
  slug: string
  product_count: number
}

interface Product {
  id: number
  name: string
  category_name: string
  description: string
  price: number
  image: string | null
  sold_count: number
}

const PAGE_SIZE = 20
const fallbackImage = 'https://placehold.co/600x400?text=Product'
const cartStore = useCartStore()
const favoritesStore = useFavoritesStore()
const route = useRoute()
const router = useRouter()

const loading = ref(true)
const error = ref('')
const loadingNewArrivals = ref(false)
const newArrivalsError = ref('')
const products = ref<Product[]>([])
const newArrivals = ref<Product[]>([])
const categories = ref<Category[]>([])
const totalCount = ref(0)
const currentPage = ref(1)
const hasNextPage = ref(false)
const hasPreviousPage = ref(false)

const filters = reactive({
  search: '',
  category: '',
  ordering: '-created',
  minPrice: '',
  maxPrice: '',
  couponEligible: '',
})

const ALLOWED_ORDERING = new Set([
  'price',
  '-price',
  'sold_count',
  '-sold_count',
  '-created',
  'created',
])

const pageStart = computed(() => {
  if (totalCount.value === 0) {
    return 0
  }
  return (currentPage.value - 1) * PAGE_SIZE + 1
})

const pageEnd = computed(() => {
  if (totalCount.value === 0) {
    return 0
  }
  return Math.min(currentPage.value * PAGE_SIZE, totalCount.value)
})

const totalCategoryProducts = computed(() =>
  categories.value.reduce((total, category) => total + category.product_count, 0)
)

const selectedCategoryLabel = computed(() => {
  if (!filters.category) {
    return 'All Categories'
  }
  const current = categories.value.find((item) => item.slug === filters.category)
  return current?.name || filters.category
})

const normalizeCollection = (data: unknown) => {
  if (Array.isArray(data)) {
    return {
      results: data,
      count: data.length,
      next: null as string | null,
      previous: null as string | null,
    }
  }

  const payload = data as {
    results?: unknown[]
    count?: number
    next?: string | null
    previous?: string | null
  }

  return {
    results: Array.isArray(payload?.results) ? payload.results : [],
    count: typeof payload?.count === 'number' ? payload.count : 0,
    next: payload?.next ?? null,
    previous: payload?.previous ?? null,
  }
}

const fetchCategories = async () => {
  try {
    const response = await api.get('/categories/')
    const payload = normalizeCollection(response.data)
    categories.value = payload.results.map((category: any) => ({
      id: Number(category.id),
      name: String(category.name),
      slug: String(category.slug),
      product_count: Number(category.product_count || 0),
    }))
  } catch (err) {
    console.error('Failed to load categories:', err)
    categories.value = []
  }
}

const updateRouteQuery = () => {
  const query: Record<string, string> = {}
  const normalizedSearch = filters.search.trim()
  if (normalizedSearch) {
    query.search = normalizedSearch
  }
  if (filters.category) {
    query.category = filters.category
  }
  if (filters.ordering !== '-created') {
    query.ordering = filters.ordering
  }
  const minPrice = filters.minPrice.trim()
  if (minPrice) {
    query.min_price = minPrice
  }
  const maxPrice = filters.maxPrice.trim()
  if (maxPrice) {
    query.max_price = maxPrice
  }
  if (filters.couponEligible === 'true' || filters.couponEligible === 'false') {
    query.coupon_eligible = filters.couponEligible
  }
  if (currentPage.value > 1) {
    query.page = String(currentPage.value)
  }
  void router.replace({ query })
}

const initializeFiltersFromRoute = () => {
  if (typeof route.query.search === 'string') {
    filters.search = route.query.search
  }
  if (typeof route.query.category === 'string') {
    filters.category = route.query.category
  }
  if (
    typeof route.query.ordering === 'string' &&
    ALLOWED_ORDERING.has(route.query.ordering)
  ) {
    filters.ordering = route.query.ordering
  }
  if (typeof route.query.min_price === 'string') {
    const minPrice = Number.parseFloat(route.query.min_price)
    if (Number.isFinite(minPrice) && minPrice >= 0) {
      filters.minPrice = route.query.min_price
    }
  }
  if (typeof route.query.max_price === 'string') {
    const maxPrice = Number.parseFloat(route.query.max_price)
    if (Number.isFinite(maxPrice) && maxPrice >= 0) {
      filters.maxPrice = route.query.max_price
    }
  }
  if (
    route.query.coupon_eligible === 'true' ||
    route.query.coupon_eligible === 'false'
  ) {
    filters.couponEligible = route.query.coupon_eligible
  }
  if (typeof route.query.page === 'string') {
    const parsed = Number.parseInt(route.query.page, 10)
    if (Number.isInteger(parsed) && parsed > 0) {
      currentPage.value = parsed
    }
  }
}

const fetchProducts = async () => {
  loading.value = true
  error.value = ''
  const normalizedSearch = filters.search.trim()

  const params: Record<string, string | number> = {
    page: currentPage.value,
    ordering: filters.ordering,
  }
  const endpoint = normalizedSearch ? '/products/search/' : '/products/'
  if (normalizedSearch) {
    params.q = normalizedSearch
  }
  if (filters.category) {
    params.category = filters.category
  }
  const minPrice = filters.minPrice.trim()
  if (minPrice) {
    params.min_price = minPrice
  }
  const maxPrice = filters.maxPrice.trim()
  if (maxPrice) {
    params.max_price = maxPrice
  }
  if (filters.couponEligible === 'true' || filters.couponEligible === 'false') {
    params.coupon_eligible = filters.couponEligible
  }

  try {
    const response = await api.get(endpoint, { params })
    const payload = normalizeCollection(response.data)
    products.value = payload.results.map((product: any) => mapProduct(product))
    totalCount.value = payload.count
    hasNextPage.value = Boolean(payload.next)
    hasPreviousPage.value = Boolean(payload.previous)
  } catch (err) {
    error.value = 'Failed to load products'
    products.value = []
    totalCount.value = 0
    hasNextPage.value = false
    hasPreviousPage.value = false
    console.error(err)
  } finally {
    loading.value = false
  }
}

const mapProduct = (product: any): Product => ({
  id: Number(product.id),
  name: String(product.name),
  category_name: String(product.category_name || ''),
  description: String(product.description || ''),
  price: Number(product.price),
  image: product.image_url || product.image || null,
  sold_count: Number(product.sold_count || 0),
})

const fetchNewArrivals = async () => {
  loadingNewArrivals.value = true
  newArrivalsError.value = ''
  try {
    const response = await api.get('/products/new-arrivals/', {
      params: { limit: 6 },
    })
    const payload = normalizeCollection(response.data)
    newArrivals.value = payload.results.map((item: any) => mapProduct(item))
  } catch (err) {
    newArrivals.value = []
    newArrivalsError.value = 'Failed to load new arrivals.'
    console.error(err)
  } finally {
    loadingNewArrivals.value = false
  }
}

const applyFilters = async () => {
  currentPage.value = 1
  updateRouteQuery()
  await fetchProducts()
}

const resetFilters = async () => {
  filters.search = ''
  filters.category = ''
  filters.ordering = '-created'
  filters.minPrice = ''
  filters.maxPrice = ''
  filters.couponEligible = ''
  currentPage.value = 1
  updateRouteQuery()
  await fetchProducts()
}

const selectCategory = async (categorySlug: string) => {
  filters.category = categorySlug
  currentPage.value = 1
  updateRouteQuery()
  await fetchProducts()
}

const goToPreviousPage = async () => {
  if (!hasPreviousPage.value || currentPage.value <= 1) {
    return
  }
  currentPage.value -= 1
  updateRouteQuery()
  await fetchProducts()
}

const goToNextPage = async () => {
  if (!hasNextPage.value) {
    return
  }
  currentPage.value += 1
  updateRouteQuery()
  await fetchProducts()
}

const addToCart = async (product: Product) => {
  try {
    await api.post(`/cart/add/${product.id}/`, {
      quantity: 1,
      override: false,
    })
    cartStore.addItem(product)
  } catch (err) {
    console.error('Failed to add to cart:', err)
  }
}

const toggleFavorite = async (product: Product) => {
  try {
    await favoritesStore.toggleFavorite(product)
  } catch (err) {
    console.error('Failed to update favorites:', err)
  }
}

onMounted(() => {
  initializeFiltersFromRoute()
  Promise.all([
    fetchCategories(),
    fetchProducts(),
    fetchNewArrivals(),
    favoritesStore.loadFavorites(),
  ])
})
</script>
