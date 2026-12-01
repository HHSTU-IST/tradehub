<template>
  <section class="page">
    <div class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <h2 class="page-title">Shopping Cart</h2>
        <p class="page-subtitle mt-1">
          {{ cartStore.count }} {{ cartStore.count === 1 ? 'item' : 'items' }} in your cart
        </p>
      </div>
      <router-link v-if="cartStore.items.length > 0" to="/" class="btn-secondary btn-sm">
        Continue shopping
      </router-link>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="space-y-4">
      <div v-for="n in 2" :key="`sk-${n}`" class="card card-body flex items-center gap-4">
        <div class="skeleton h-20 w-20 shrink-0"></div>
        <div class="flex-1 space-y-2">
          <div class="skeleton h-4 w-1/3"></div>
          <div class="skeleton h-4 w-1/5"></div>
        </div>
      </div>
    </div>

    <!-- Empty -->
    <div v-else-if="cartStore.items.length === 0" class="empty-state">
      <div class="flex h-14 w-14 items-center justify-center rounded-full bg-surface-muted text-content-subtle">
        <svg viewBox="0 0 24 24" fill="none" class="h-7 w-7">
          <path d="M3 4h2.2l2.1 10.4a1.6 1.6 0 0 0 1.6 1.3h7.9a1.6 1.6 0 0 0 1.6-1.2L20 8H6" stroke="currentColor"
            stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" />
          <circle cx="9.5" cy="19.5" r="1.4" fill="currentColor" />
          <circle cx="17" cy="19.5" r="1.4" fill="currentColor" />
        </svg>
      </div>
      <p class="empty-title">Your cart is empty</p>
      <p class="empty-text">Add a few products and they will show up here.</p>
      <router-link to="/" class="btn-primary mt-2">Browse products</router-link>
    </div>

    <!-- Content -->
    <div v-else class="grid grid-cols-1 gap-6 lg:grid-cols-3">
      <!-- Items -->
      <div class="space-y-4 lg:col-span-2">
        <article v-for="item in cartStore.items" :key="item.id"
          class="card flex flex-col gap-4 p-4 transition hover:shadow-card-hover sm:flex-row sm:items-center sm:p-5">
          <div class="media-frame h-24 w-24 shrink-0">
            <img :src="item.image || fallbackImage" :alt="item.name" class="h-full w-full object-cover">
          </div>

          <div class="min-w-0 flex-1">
            <h3 class="truncate text-base font-semibold text-content-strong">{{ item.name }}</h3>
            <p class="mt-1 text-sm text-content-muted">Unit price <span
                class="font-semibold tabular-nums text-content-default">${{ formatMoney(item.price) }}</span></p>
            <p class="mt-0.5 text-sm text-content-muted">Line total <span
                class="money">${{ formatMoney(item.price * item.quantity) }}</span></p>
          </div>

          <div class="flex items-center justify-between gap-3 sm:flex-col sm:items-end">
            <div class="inline-flex items-center rounded-control border border-line-strong bg-surface-raised">
              <button type="button" class="flex h-9 w-9 items-center justify-center rounded-l-control text-content-muted transition hover:bg-surface-muted disabled:opacity-40"
                aria-label="Decrease quantity" @click="decreaseQuantity(item)">
                <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4">
                  <path d="M6 12h12" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
                </svg>
              </button>
              <span class="w-10 border-x border-line-default text-center text-sm font-semibold tabular-nums">{{ item.quantity
                }}</span>
              <button type="button" class="flex h-9 w-9 items-center justify-center rounded-r-control text-content-muted transition hover:bg-surface-muted"
                aria-label="Increase quantity" @click="increaseQuantity(item)">
                <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4">
                  <path d="M12 6v12M6 12h12" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
                </svg>
              </button>
            </div>

            <button type="button"
              class="inline-flex items-center gap-1.5 rounded-control px-2.5 py-1.5 text-xs font-semibold text-status-danger-fg transition hover:bg-status-danger-tint"
              @click="removeItem(item)">
              <svg viewBox="0 0 24 24" fill="none" class="h-3.5 w-3.5">
                <path d="M5 7h14M10 7V5h4v2M7 7l1 12h8l1-12" stroke="currentColor" stroke-width="1.7"
                  stroke-linecap="round" stroke-linejoin="round" />
              </svg>
              Remove
            </button>
          </div>
        </article>

        <!-- Coupon -->
        <div class="card">
          <div class="card-body">
            <h3 class="mb-3 flex items-center gap-2 text-base font-semibold text-content-strong">
              <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4 text-brand-text">
                <path d="M3 9V6.5A1.5 1.5 0 0 1 4.5 5h15A1.5 1.5 0 0 1 21 6.5V9a3 3 0 0 0 0 6v2.5a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5V15a3 3 0 0 0 0-6Z"
                  stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" />
                <path d="M12 8v8" stroke="currentColor" stroke-width="1.6" stroke-dasharray="2 2" />
              </svg>
              Coupon code
            </h3>
            <div class="flex flex-col gap-2 sm:flex-row">
              <input v-model.trim="couponCodeInput" type="text" maxlength="32" placeholder="Enter coupon code"
                class="input flex-1 uppercase" :disabled="!!appliedCoupon">
              <button v-if="!appliedCoupon" type="button" :disabled="couponApplying || !couponCodeInput"
                class="btn-primary shrink-0" @click="applyCoupon">
                {{ couponApplying ? 'Applying...' : 'Apply' }}
              </button>
              <button v-else type="button" :disabled="couponApplying" class="btn-secondary shrink-0" @click="removeCoupon">
                Remove
              </button>
            </div>

            <p v-if="couponError" class="field-error">{{ couponError }}</p>
            <p v-if="couponSuccess" class="mt-2 flex items-center gap-1.5 text-sm font-medium text-emerald-700">
              <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4">
                <path d="M20 6L9 17l-5-5" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"
                  stroke-linejoin="round" />
              </svg>
              {{ couponSuccess }}
            </p>
          </div>
        </div>
      </div>

      <!-- Summary + checkout -->
      <div class="lg:col-span-1">
        <div class="card sticky top-24">
          <div class="card-body">
            <h3 class="mb-4 text-base font-semibold text-content-strong">Order summary</h3>

            <dl class="space-y-2.5 text-sm">
              <div class="flex items-center justify-between">
                <dt class="text-content-muted">Subtotal ({{ cartStore.count }} items)</dt>
                <dd class="font-medium tabular-nums text-content-default">${{ formatMoney(subtotal) }}</dd>
              </div>
              <div v-if="discountAmount > 0" class="flex items-center justify-between">
                <dt class="text-content-muted">Discount</dt>
                <dd class="font-semibold tabular-nums text-emerald-600">−${{ formatMoney(discountAmount) }}</dd>
              </div>
              <div class="flex items-center justify-between border-t border-line-default pt-3">
                <dt class="text-base font-semibold text-content-strong">Total</dt>
                <dd class="money text-2xl">${{ formatMoney(payableTotal) }}</dd>
              </div>
            </dl>

            <button type="button" class="btn-primary btn-block btn-lg mt-5" @click="showCheckout = !showCheckout">
              <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4">
                <rect x="3" y="5" width="18" height="14" rx="2.5" stroke="currentColor" stroke-width="1.7" />
                <path d="M3 10h18" stroke="currentColor" stroke-width="1.7" />
              </svg>
              {{ showCheckout ? 'Hide checkout form' : 'Proceed to checkout' }}
            </button>
          </div>
        </div>
      </div>

      <!-- Checkout form -->
      <div v-if="showCheckout" class="lg:col-span-3">
        <form class="card" @submit.prevent="checkout">
          <div class="card-body">
            <h3 class="mb-1 text-lg font-semibold text-content-strong">Shipping details</h3>
            <p class="mb-5 text-sm text-content-muted">We need these details to deliver your order.</p>

            <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label class="label">First name</label>
                <input v-model="checkoutForm.first_name" required type="text" placeholder="John" class="input">
              </div>
              <div>
                <label class="label">Last name</label>
                <input v-model="checkoutForm.last_name" required type="text" placeholder="Doe" class="input">
              </div>
              <div class="sm:col-span-2">
                <label class="label">Email</label>
                <input v-model="checkoutForm.email" required type="email" placeholder="john@example.com" class="input">
              </div>
              <div class="sm:col-span-2">
                <label class="label">Address</label>
                <input v-model="checkoutForm.address" required type="text" placeholder="123 Main St" class="input">
              </div>
              <div>
                <label class="label">Postal code</label>
                <input v-model="checkoutForm.postal_code" required type="text" placeholder="12345" class="input">
              </div>
              <div>
                <label class="label">City</label>
                <input v-model="checkoutForm.city" required type="text" placeholder="New York" class="input">
              </div>
            </div>

            <p v-if="checkoutError" class="alert-error mt-4">{{ checkoutError }}</p>

            <div class="mt-6 flex flex-col gap-3 border-t border-line-default pt-5 sm:flex-row sm:items-center sm:justify-between">
              <p class="text-sm text-content-muted">
                Total due <span class="money text-lg">${{ formatMoney(payableTotal) }}</span>
              </p>
              <button type="submit" :disabled="submittingOrder" class="btn-primary btn-lg">
                <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4">
                  <path d="M5 12.5l4.5 4.5L19 7" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"
                    stroke-linejoin="round" />
                </svg>
                {{ submittingOrder ? 'Creating order...' : 'Place order' }}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import api from '@/api'
import { useCartStore } from '@/stores/cart'

interface CheckoutForm {
  first_name: string
  last_name: string
  email: string
  address: string
  postal_code: string
  city: string
}

interface AppliedCoupon {
  code: string
  discount_amount: number
  final_amount: number
}

const fallbackImage = 'https://placehold.co/600x400?text=Product'
const router = useRouter()
const cartStore = useCartStore()
const loading = ref(false)
const showCheckout = ref(false)
const submittingOrder = ref(false)
const checkoutError = ref("")
const couponCodeInput = ref("")
const couponApplying = ref(false)
const couponError = ref("")
const couponSuccess = ref("")
const appliedCoupon = ref<AppliedCoupon | null>(null)

const checkoutForm = reactive<CheckoutForm>({
  first_name: 'John',
  last_name: 'Doe',
  email: 'john@example.com',
  address: '123 Main St',
  postal_code: '12345',
  city: 'New York',
})

const subtotal = computed(() => Number(cartStore.total))
const discountAmount = computed(() => appliedCoupon.value?.discount_amount ?? 0)
const payableTotal = computed(() => Math.max(subtotal.value - discountAmount.value, 0))

const formatMoney = (value: number) => value.toFixed(2)

const clearCouponMessages = () => {
  couponError.value = ""
  couponSuccess.value = ""
}

const syncCartStore = (items: any[]) => {
  cartStore.items = items.map((item: any) => ({
    id: item.id,
    name: item.name,
    price: item.price,
    image: item.image,
    quantity: item.quantity,
  }))
}

const validateCouponCode = async (code: string) => {
  const response = await api.post('/orders/coupons/validate/', {
    code,
    amount: subtotal.value.toFixed(2),
  })

  appliedCoupon.value = {
    code: response.data.coupon.code,
    discount_amount: Number(response.data.discount_amount),
    final_amount: Number(response.data.final_amount),
  }
  couponCodeInput.value = response.data.coupon.code
}

const applyCoupon = async () => {
  clearCouponMessages()
  couponApplying.value = true
  try {
    await validateCouponCode(couponCodeInput.value)
    couponSuccess.value = `Coupon ${couponCodeInput.value} applied successfully.`
  } catch (error: any) {
    appliedCoupon.value = null
    couponError.value = error?.response?.data?.detail || 'Failed to apply coupon.'
  } finally {
    couponApplying.value = false
  }
}

const removeCoupon = () => {
  appliedCoupon.value = null
  couponCodeInput.value = ""
  clearCouponMessages()
}

const refreshCouponAfterCartChange = async () => {
  if (!appliedCoupon.value) {
    return
  }

  try {
    await validateCouponCode(appliedCoupon.value.code)
    couponSuccess.value = `Coupon ${appliedCoupon.value.code} recalculated.`
  } catch (error: any) {
    const detail = error?.response?.data?.detail
    appliedCoupon.value = null
    couponError.value = detail || 'Coupon is no longer valid for current cart.'
  }
}

const loadCart = async () => {
  loading.value = true
  try {
    const response = await api.get('/cart/')
    syncCartStore(response.data.items)
    await refreshCouponAfterCartChange()
  } catch (error) {
    console.error('Failed to load cart:', error)
  } finally {
    loading.value = false
  }
}

const increaseQuantity = async (item: any) => {
  try {
    await api.post(`/cart/add/${item.id}/`, {
      quantity: 1,
      override: false,
    })
    cartStore.increaseQuantity(item.id)
    await refreshCouponAfterCartChange()
  } catch (error) {
    console.error('Failed to update cart:', error)
  }
}

const decreaseQuantity = async (item: any) => {
  if (item.quantity > 1) {
    try {
      await api.post(`/cart/add/${item.id}/`, {
        quantity: item.quantity - 1,
        override: true,
      })
      cartStore.decreaseQuantity(item.id)
      await refreshCouponAfterCartChange()
    } catch (error) {
      console.error('Failed to update cart:', error)
    }
  } else {
    await removeItem(item)
  }
}

const removeItem = async (item: any) => {
  try {
    await api.post(`/cart/remove/${item.id}/`)
    cartStore.removeItem(item.id)
    await refreshCouponAfterCartChange()
  } catch (error) {
    console.error('Failed to remove item:', error)
  }
}

const checkout = async () => {
  checkoutError.value = ""
  submittingOrder.value = true
  try {
    const payload = {
      ...checkoutForm,
      coupon_code: appliedCoupon.value?.code || "",
    }
    const response = await api.post('/orders/create/', payload)
    if (response.status === 201) {
      cartStore.clearCart()
      removeCoupon()
      router.push({ path: '/orders', query: { email: response.data.email } })
    }
  } catch (error: any) {
    checkoutError.value = error?.response?.data?.detail || 'Checkout failed. Please try again.'
    console.error('Checkout failed:', error)
  } finally {
    submittingOrder.value = false
  }
}

onMounted(() => {
  void loadCart()
})
</script>
