<template>
  <section class="space-y-6">
    <div class="mb-6 flex items-center justify-between">
      <h2 class="text-2xl font-bold">Products</h2>
      <router-link to="/favorites" class="text-blue-600 hover:text-blue-800">
        Favorites ({{ favoritesStore.total }})
      </router-link>
    </div>

    <div class="rounded-lg border border-gray-200 bg-white p-4">
      <div class="mb-3 flex items-center justify-between">
        <p class="text-sm font-semibold text-gray-700">New Arrivals</p>
        <button @click="fetchNewArrivals" :disabled="loadingNewArrivals"
          class="rounded border border-gray-300 px-3 py-1 text-xs text-gray-700 hover:bg-gray-50 disabled:opacity-50">
          {{ loadingNewArrivals ? 'Loading...' : 'Refresh' }}
        </button>
      </div>

      <p v-if="newArrivalsError" class="text-sm text-red-600">{{ newArrivalsError }}</p>
      <p v-else-if="loadingNewArrivals" class="text-sm text-gray-600">Loading new arrivals...</p>
      <p v-else-if="newArrivals.length === 0" class="text-sm text-gray-600">No new arrivals yet.</p>

      <div v-else class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <article v-for="product in newArrivals" :key="`new-${product.id}`" class="rounded border border-gray-200 p-3">
          <router-link :to="`/products/${product.id}`" class="block">
            <img :src="product.image || fallbackImage" :alt="product.name"
              class="mb-3 h-36 w-full rounded object-cover">
          </router-link>
          <div class="mb-2 flex items-center justify-between">
            <p class="text-xs text-gray-500">{{ product.category_name }}</p>
            <span class="rounded-full bg-green-100 px-2 py-1 text-xs font-medium text-green-700">
              NEW
            </span>
          </div>
          <h3 class="text-sm font-semibold">
            <router-link :to="`/products/${product.id}`" class="hover:text-blue-700">
              {{ product.name }}
            </router-link>
          </h3>
          <p class="mt-2 text-sm font-bold text-blue-600">${{ product.price.toFixed(2) }}</p>
          <div class="mt-3 flex gap-2">
            <button @click="toggleFavorite(product)" class="flex-1 rounded border px-3 py-2 text-xs hover:bg-gray-50"
              :class="favoritesStore.isFavorite(product.id) ? 'border-red-400 text-red-600' : 'border-gray-300 text-gray-700'">
              {{ favoritesStore.isFavorite(product.id) ? 'Favorited' : 'Favorite' }}
            </button>
            <button @click="addToCart(product)"
              class="flex-1 rounded bg-blue-600 px-3 py-2 text-xs text-white hover:bg-blue-700">
              Add to Cart
            </button>
          </div>
        </article>
      </div>
    </div>

    <form class="rounded-lg border border-gray-200 bg-white p-4" @submit.prevent="applyFilters">
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
        <input v-model="filters.search" type="text" placeholder="Search products..."
          class="rounded border border-gray-300 px-3 py-2">
        <select v-model="filters.category" class="rounded border border-gray-300 px-3 py-2">
          <option value="">All Categories</option>
          <option v-for="category in categories" :key="category.id" :value="category.slug">
            {{ category.name }}
          </option>
        </select>
        <select v-model="filters.ordering" class="rounded border border-gray-300 px-3 py-2">
          <option value="price">Price Low-High</option>
          <option value="-price">Price High-Low</option>
          <option value="-sold_count">Best Selling</option>
          <option value="sold_count">Lowest Sales</option>
          <option value="-created">Newest</option>
          <option value="created">Oldest</option>
        </select>
        <input v-model="filters.minPrice" type="number" min="0" step="0.01" placeholder="Min Price"
          class="rounded border border-gray-300 px-3 py-2">
        <input v-model="filters.maxPrice" type="number" min="0" step="0.01" placeholder="Max Price"
          class="rounded border border-gray-300 px-3 py-2">
        <select v-model="filters.couponEligible" class="rounded border border-gray-300 px-3 py-2">
          <option value="">Coupon: All</option>
          <option value="true">Coupon: Available</option>
          <option value="false">Coupon: Unavailable</option>
        </select>
      </div>
      <div class="mt-3 flex gap-2">
        <button type="submit" :disabled="loading"
          class="rounded bg-blue-600 px-4 py-2 text-white hover:bg-blue-700 disabled:opacity-50">
          Search
        </button>
        <button type="button" @click="resetFilters" :disabled="loading"
          class="rounded border border-gray-300 px-4 py-2 text-gray-700 hover:bg-gray-50 disabled:opacity-50">
          Reset
        </button>
      </div>
    </form>

    <div class="rounded-lg border border-gray-200 bg-white p-4">
      <p class="mb-3 text-sm font-semibold text-gray-700">Browse by Category</p>
      <div class="flex flex-wrap gap-2">
        <button @click="selectCategory('')" :disabled="loading"
          class="rounded-full border px-3 py-1 text-sm disabled:opacity-50"
          :class="!filters.category ? 'border-blue-600 bg-blue-50 text-blue-700' : 'border-gray-300 text-gray-700 hover:bg-gray-50'">
          All Categories ({{ totalCategoryProducts }})
        </button>
        <button v-for="category in categories" :key="category.id" @click="selectCategory(category.slug)"
          :disabled="loading" class="rounded-full border px-3 py-1 text-sm disabled:opacity-50"
          :class="filters.category === category.slug ? 'border-blue-600 bg-blue-50 text-blue-700' : 'border-gray-300 text-gray-700 hover:bg-gray-50'">
          {{ category.name }} ({{ category.product_count }})
        </button>
      </div>
    </div>

    <p class="text-sm text-gray-600">
      Showing {{ pageStart }}-{{ pageEnd }} of {{ totalCount }} products
      <span class="ml-2">· Category: {{ selectedCategoryLabel }}</span>
    </p>

    <div v-if="loading" class="py-10 text-center">Loading products...</div>
    <div v-else-if="error" class="py-10 text-center text-red-600">{{ error }}</div>
    <div v-else-if="products.length === 0" class="py-10 text-center text-gray-600">
      No products found. Try adjusting your filters.
    </div>
    <div v-else class="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
      <article v-for="product in products" :key="product.id" class="rounded-lg bg-white p-6 shadow">
        <router-link :to="`/products/${product.id}`" class="block">
          <img :src="product.image || fallbackImage" :alt="product.name" class="mb-4 h-48 w-full rounded object-cover">
        </router-link>
        <p class="text-sm text-gray-500">{{ product.category_name }}</p>
        <p class="mb-1 text-xs text-gray-500">Sold {{ product.sold_count }}</p>
        <h3 class="mb-2 text-lg font-semibold">
          <router-link :to="`/products/${product.id}`" class="hover:text-blue-700">
            {{ product.name }}
          </router-link>
        </h3>
        <p class="mb-4 text-gray-600">{{ product.description }}</p>
        <div class="flex items-center justify-between gap-2">
          <span class="text-xl font-bold text-blue-600">${{ product.price.toFixed(2) }}</span>
          <div class="flex gap-2">
            <router-link :to="`/products/${product.id}`"
              class="rounded border border-gray-300 px-3 py-2 text-gray-700 hover:bg-gray-50">
              Details
            </router-link>
            <button @click="toggleFavorite(product)" class="rounded border px-3 py-2 hover:bg-gray-50"
              :class="favoritesStore.isFavorite(product.id) ? 'border-red-400 text-red-600' : 'border-gray-300 text-gray-700'">
              {{ favoritesStore.isFavorite(product.id) ? 'Favorited' : 'Favorite' }}
            </button>
            <button @click="addToCart(product)" class="rounded bg-blue-600 px-4 py-2 text-white hover:bg-blue-700">
              Add to Cart
            </button>
          </div>
        </div>
      </article>
    </div>

    <div class="flex items-center justify-end gap-2">
      <button @click="goToPreviousPage" :disabled="loading || !hasPreviousPage"
        class="rounded border border-gray-300 px-4 py-2 text-gray-700 hover:bg-gray-50 disabled:opacity-50">
        Previous
      </button>
      <span class="px-2 text-sm text-gray-600">Page {{ currentPage }}</span>
      <button @click="goToNextPage" :disabled="loading || !hasNextPage"
        class="rounded border border-gray-300 px-4 py-2 text-gray-700 hover:bg-gray-50 disabled:opacity-50">
        Next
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
