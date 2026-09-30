<template>
  <section class="page">
    <router-link to="/" class="btn-ghost btn-sm -ml-2 self-start">
      <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4">
        <path d="M14 6l-6 6 6 6" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" />
      </svg>
      Back to products
    </router-link>

    <div v-if="loading" class="card card-body">
      <div class="grid grid-cols-1 gap-8 lg:grid-cols-2">
        <div class="skeleton aspect-[4/3] w-full"></div>
        <div class="space-y-4">
          <div class="skeleton h-4 w-1/4"></div>
          <div class="skeleton h-8 w-3/4"></div>
          <div class="skeleton h-6 w-1/3"></div>
          <div class="skeleton h-20 w-full"></div>
        </div>
      </div>
    </div>

    <div v-else-if="error" class="alert-error">{{ error }}</div>

    <template v-else-if="product">
      <!-- Hero -->
      <article class="card overflow-hidden">
        <div class="grid grid-cols-1 gap-0 lg:grid-cols-2">
          <div class="media-frame m-4 mb-0 lg:m-6 lg:mr-0">
            <img :src="product.image || fallbackImage" :alt="product.name" class="aspect-[4/3] w-full object-cover">
          </div>

          <div class="flex flex-col p-6 lg:p-8">
            <div class="mb-3 flex items-center gap-2">
              <span class="badge-brand">{{ product.category_name || 'Uncategorized' }}</span>
              <span v-if="product.average_rating !== null" class="badge-warn">
                <svg viewBox="0 0 24 24" fill="currentColor" class="h-3 w-3">
                  <path d="M12 3l2.6 5.6 6 .8-4.4 4.2 1.1 6-5.3-3-5.3 3 1.1-6L3.4 9.4l6-.8L12 3Z" />
                </svg>
                {{ product.average_rating }} / 5
              </span>
            </div>

            <h1 class="text-2xl font-bold leading-tight text-content-strong sm:text-3xl">{{ product.name }}</h1>

            <p class="money mt-3 text-3xl">${{ product.price.toFixed(2) }}</p>

            <p class="mt-4 leading-relaxed text-content-muted">{{ product.description || 'No description provided.' }}</p>

            <dl class="mt-5 grid grid-cols-2 gap-3 border-t border-line-subtle pt-5 text-sm">
              <div>
                <dt class="text-content-muted">Reviews</dt>
                <dd class="font-semibold text-content-default">{{ product.comment_count }}</dd>
              </div>
              <div>
                <dt class="text-content-muted">Published</dt>
                <dd class="font-semibold text-content-default">{{ formatDate(product.created) }}</dd>
              </div>
            </dl>

            <div class="mt-6 flex flex-wrap gap-3">
              <button type="button" class="btn-primary btn-lg flex-1 sm:flex-none" @click="addToCart(product)">
                <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4">
                  <path d="M3 4h2.2l2.1 10.4a1.6 1.6 0 0 0 1.6 1.3h7.9a1.6 1.6 0 0 0 1.6-1.2L20 8H6" stroke="currentColor"
                    stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" />
                  <circle cx="9.5" cy="19.5" r="1.4" fill="currentColor" />
                  <circle cx="17" cy="19.5" r="1.4" fill="currentColor" />
                </svg>
                Add to Cart
              </button>
              <button type="button"
                :class="favoritesStore.isFavorite(product.id) ? 'btn-favorite-active btn-lg' : 'btn-favorite btn-lg'"
                @click="toggleFavorite(product)">
                <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4">
                  <path
                    d="M12 20s-7-4.6-9.2-8.1C1.2 9.2 2.4 6 5.4 5.3c1.7-.4 3.4.3 4.4 1.7l1.2 1.6 1.2-1.6c1-1.4 2.7-2.1 4.4-1.7 3 .7 4.2 3.9 2.6 6.6C19 15.4 12 20 12 20Z"
                    stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"
                    :fill="favoritesStore.isFavorite(product.id) ? 'currentColor' : 'none'" />
                </svg>
                {{ favoritesStore.isFavorite(product.id) ? 'Saved' : 'Add to Favorites' }}
              </button>
            </div>
          </div>
        </div>
      </article>

      <!-- Reviews -->
      <div class="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <article class="card">
          <div class="card-body">
            <h3 class="mb-4 flex items-center gap-2 text-lg font-semibold text-content-strong">
              Customer Reviews
              <span class="badge-neutral">{{ product.comment_count }}</span>
            </h3>

            <div v-if="commentsLoading" class="space-y-3">
              <div v-for="n in 2" :key="`cs-${n}`" class="space-y-2 rounded-control border border-line-default p-4">
                <div class="skeleton h-4 w-1/3"></div>
                <div class="skeleton h-4 w-full"></div>
              </div>
            </div>

            <p v-else-if="commentsError" class="alert-error">{{ commentsError }}</p>

            <div v-else-if="comments.length === 0" class="empty-state !py-10">
              <div class="flex h-11 w-11 items-center justify-center rounded-full bg-surface-muted text-content-subtle">
                <svg viewBox="0 0 24 24" fill="none" class="h-5 w-5">
                  <path d="M21 12a8 8 0 0 1-11.4 7.2L4 21l1.8-5.6A8 8 0 1 1 21 12Z" stroke="currentColor" stroke-width="1.7"
                    stroke-linejoin="round" />
                </svg>
              </div>
              <p class="empty-title">No reviews yet</p>
              <p class="empty-text">Be the first to share your experience.</p>
            </div>

            <div v-else class="space-y-3">
              <article v-for="comment in comments" :key="comment.id" class="rounded-control border border-line-default p-4">
                <div class="flex items-center justify-between gap-3">
                  <p class="font-semibold text-content-strong">{{ comment.author_name }}</p>
                  <p class="text-xs text-content-muted">{{ formatDate(comment.created) }}</p>
                </div>
                <div class="mt-1.5 flex items-center gap-0.5">
                  <svg v-for="star in 5" :key="star" viewBox="0 0 24 24" class="h-3.5 w-3.5"
                    :class="star <= comment.rating ? 'text-amber-400' : 'text-content-subtle'" fill="currentColor">
                    <path d="M12 3l2.6 5.6 6 .8-4.4 4.2 1.1 6-5.3-3-5.3 3 1.1-6L3.4 9.4l6-.8L12 3Z" />
                  </svg>
                  <span class="ml-1.5 text-xs font-medium text-content-muted">{{ comment.rating }}/5</span>
                </div>
                <p class="mt-2 text-sm leading-relaxed text-content-default">{{ comment.content }}</p>
              </article>
            </div>
          </div>
        </article>

        <article class="card self-start">
          <div class="card-body">
            <h3 class="mb-1 text-lg font-semibold text-content-strong">Write a Review</h3>
            <p class="mb-4 text-sm text-content-muted">Your feedback helps other shoppers.</p>

            <form class="space-y-4" @submit.prevent="submitComment">
              <div>
                <label class="label">Your name</label>
                <input v-model.trim="commentForm.author_name" type="text" maxlength="100" placeholder="Jane Doe" required
                  class="input">
              </div>

              <div>
                <label class="label">Rating</label>
                <div class="flex items-center gap-1">
                  <button v-for="value in [1, 2, 3, 4, 5]" :key="value" type="button" class="rounded p-1 transition hover:scale-110"
                    :aria-label="`Rate ${value} out of 5`" @click="commentForm.rating = value">
                    <svg viewBox="0 0 24 24" class="h-7 w-7"
                      :class="value <= commentForm.rating ? 'text-amber-400' : 'text-content-subtle'" fill="currentColor">
                      <path d="M12 3l2.6 5.6 6 .8-4.4 4.2 1.1 6-5.3-3-5.3 3 1.1-6L3.4 9.4l6-.8L12 3Z" />
                    </svg>
                  </button>
                  <span class="ml-2 text-sm font-semibold text-content-muted">{{ commentForm.rating }} / 5</span>
                </div>
              </div>

              <div>
                <label class="label">Your review</label>
                <textarea v-model.trim="commentForm.content" maxlength="2000" placeholder="Share your experience..."
                  required rows="5" class="input resize-y"></textarea>
              </div>

              <p v-if="commentSubmitError" class="alert-error">{{ commentSubmitError }}</p>

              <button type="submit" :disabled="commentSubmitting" class="btn-primary btn-block">
                {{ commentSubmitting ? 'Submitting...' : 'Submit Review' }}
              </button>
            </form>
          </div>
        </article>
      </div>
    </template>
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
