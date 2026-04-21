<template>
  <section class="space-y-6">
    <div>
      <router-link to="/" class="text-blue-600 hover:text-blue-800">
        ← Back to Products
      </router-link>
    </div>

    <div v-if="loading" class="py-10 text-center">Loading product detail...</div>
    <div v-else-if="error" class="py-10 text-center text-red-600">{{ error }}</div>
    <article v-else-if="product" class="rounded-lg bg-white p-6 shadow">
      <div class="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <img
          :src="product.image || fallbackImage"
          :alt="product.name"
          class="h-80 w-full rounded object-cover"
        >

        <div class="space-y-4">
          <p class="text-sm text-gray-500">{{ product.category_name }}</p>
          <h2 class="text-3xl font-bold text-gray-900">{{ product.name }}</h2>
          <p class="text-2xl font-bold text-blue-600">${{ product.price.toFixed(2) }}</p>
          <p class="leading-relaxed text-gray-700">{{ product.description || 'No description.' }}</p>
          <p class="text-sm text-gray-600">
            Rating: {{ product.average_rating ?? 'N/A' }} / 5
            ({{ product.comment_count }} comments)
          </p>
          <p class="text-sm text-gray-500">Published: {{ formatDate(product.created) }}</p>

          <div class="flex flex-wrap gap-3 pt-2">
            <button
              @click="toggleFavorite(product)"
              class="rounded border px-4 py-2 hover:bg-gray-50"
              :class="favoritesStore.isFavorite(product.id) ? 'border-red-400 text-red-600' : 'border-gray-300 text-gray-700'"
            >
              {{ favoritesStore.isFavorite(product.id) ? 'Favorited' : 'Add to Favorites' }}
            </button>
            <button
              @click="addToCart(product)"
              class="rounded bg-blue-600 px-4 py-2 text-white hover:bg-blue-700"
            >
              Add to Cart
            </button>
          </div>
        </div>
      </div>
    </article>

    <section v-if="!loading && product" class="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <article class="rounded-lg bg-white p-6 shadow">
        <h3 class="mb-4 text-xl font-semibold">Customer Reviews</h3>
        <div v-if="commentsLoading" class="text-sm text-gray-600">Loading comments...</div>
        <p v-else-if="commentsError" class="text-sm text-red-600">{{ commentsError }}</p>
        <div v-else-if="comments.length === 0" class="text-sm text-gray-600">
          No comments yet. Be the first to review this product.
        </div>
        <div v-else class="space-y-4">
          <article
            v-for="comment in comments"
            :key="comment.id"
            class="rounded border border-gray-200 p-3"
          >
            <div class="flex items-center justify-between">
              <p class="font-semibold text-gray-900">{{ comment.author_name }}</p>
              <p class="text-sm text-gray-500">{{ formatDate(comment.created) }}</p>
            </div>
            <p class="text-sm text-yellow-600">Rating: {{ comment.rating }}/5</p>
            <p class="mt-1 text-gray-700">{{ comment.content }}</p>
          </article>
        </div>
      </article>

      <article class="rounded-lg bg-white p-6 shadow">
        <h3 class="mb-4 text-xl font-semibold">Write a Review</h3>
        <form class="space-y-3" @submit.prevent="submitComment">
          <input
            v-model.trim="commentForm.author_name"
            type="text"
            maxlength="100"
            placeholder="Your name"
            required
            class="w-full rounded border border-gray-300 px-3 py-2"
          >
          <select
            v-model.number="commentForm.rating"
            class="w-full rounded border border-gray-300 px-3 py-2"
          >
            <option v-for="value in [5, 4, 3, 2, 1]" :key="value" :value="value">
              {{ value }} / 5
            </option>
          </select>
          <textarea
            v-model.trim="commentForm.content"
            maxlength="2000"
            placeholder="Share your experience..."
            required
            rows="5"
            class="w-full rounded border border-gray-300 px-3 py-2"
          ></textarea>
          <p v-if="commentSubmitError" class="text-sm text-red-600">{{ commentSubmitError }}</p>
          <button
            type="submit"
            :disabled="commentSubmitting"
            class="rounded bg-blue-600 px-4 py-2 text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {{ commentSubmitting ? 'Submitting...' : 'Submit Review' }}
          </button>
        </form>
      </article>
    </section>
  </section>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import api from '@/api'
import { useCartStore } from '@/stores/cart'
import { useFavoritesStore } from '@/stores/favorites'

interface ProductDetail {
  id: number
  name: string
  category_name: string
  description: string
  price: number
  image: string | null
  created: string
  comment_count: number
  average_rating: number | null
}

interface ProductComment {
  id: number
  author_name: string
  rating: number
  content: string
  created: string
}

const fallbackImage = 'https://placehold.co/600x400?text=Product'
const route = useRoute()
const cartStore = useCartStore()
const favoritesStore = useFavoritesStore()

const loading = ref(true)
const error = ref('')
const product = ref<ProductDetail | null>(null)

const comments = ref<ProductComment[]>([])
const commentsLoading = ref(false)
const commentsError = ref('')
const commentSubmitting = ref(false)
const commentSubmitError = ref('')

const commentForm = reactive({
  author_name: '',
  rating: 5,
  content: '',
})

const currentProductId = () => Number(route.params.id)

const normalizeCollection = (data: unknown) => {
  if (Array.isArray(data)) {
    return data
  }
  const payload = data as { results?: unknown[] }
  return Array.isArray(payload?.results) ? payload.results : []
}

const fetchProductDetail = async () => {
  loading.value = true
  error.value = ''
  product.value = null

  const id = currentProductId()
  if (!Number.isInteger(id) || id <= 0) {
    loading.value = false
    error.value = 'Invalid product ID.'
    return
  }

  try {
    const response = await api.get(`/products/${id}/`)
    product.value = {
      id: Number(response.data.id),
      name: String(response.data.name),
      category_name: String(response.data.category_name || ''),
      description: String(response.data.description || ''),
      price: Number(response.data.price),
      image: response.data.image_url || response.data.image || null,
      created: String(response.data.created),
      comment_count: Number(response.data.comment_count || 0),
      average_rating:
        response.data.average_rating === null
          ? null
          : Number(response.data.average_rating),
    }
  } catch (err: any) {
    if (err?.response?.status === 404) {
      error.value = 'Product not found.'
    } else {
      error.value = 'Failed to load product detail.'
    }
    console.error(err)
  } finally {
    loading.value = false
  }
}

const fetchComments = async () => {
  commentsLoading.value = true
  commentsError.value = ''

  const id = currentProductId()
  if (!Number.isInteger(id) || id <= 0) {
    comments.value = []
    commentsLoading.value = false
    return
  }

  try {
    const response = await api.get(`/products/${id}/comments/`)
    const rawComments = normalizeCollection(response.data)
    comments.value = rawComments.map((entry: any) => ({
      id: Number(entry.id),
      author_name: String(entry.author_name),
      rating: Number(entry.rating),
      content: String(entry.content),
      created: String(entry.created),
    }))
  } catch (err) {
    commentsError.value = 'Failed to load comments.'
    comments.value = []
    console.error(err)
  } finally {
    commentsLoading.value = false
  }
}

const reloadDetailAndComments = async () => {
  await Promise.all([fetchProductDetail(), fetchComments()])
}

const addToCart = async (target: ProductDetail) => {
  try {
    await api.post(`/cart/add/${target.id}/`, {
      quantity: 1,
      override: false,
    })
    cartStore.addItem(target)
  } catch (err) {
    console.error('Failed to add to cart:', err)
  }
}

const toggleFavorite = async (target: ProductDetail) => {
  try {
    await favoritesStore.toggleFavorite(target)
  } catch (err) {
    console.error('Failed to update favorites:', err)
  }
}

const submitComment = async () => {
  commentSubmitting.value = true
  commentSubmitError.value = ''

  const id = currentProductId()
  if (!Number.isInteger(id) || id <= 0) {
    commentSubmitting.value = false
    commentSubmitError.value = 'Invalid product ID.'
    return
  }

  try {
    await api.post(`/products/${id}/comments/`, {
      author_name: commentForm.author_name,
      rating: commentForm.rating,
      content: commentForm.content,
    })
    commentForm.author_name = ''
    commentForm.rating = 5
    commentForm.content = ''
    await reloadDetailAndComments()
  } catch (err: any) {
    commentSubmitError.value =
      err?.response?.data?.detail ||
      err?.response?.data?.content?.[0] ||
      'Failed to submit comment.'
    console.error(err)
  } finally {
    commentSubmitting.value = false
  }
}

const formatDate = (value: string) => new Date(value).toLocaleString()

onMounted(() => {
  Promise.all([favoritesStore.loadFavorites(), reloadDetailAndComments()])
})

watch(
  () => route.params.id,
  () => {
    reloadDetailAndComments()
  }
)
</script>
