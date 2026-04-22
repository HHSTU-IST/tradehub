<template>
  <div class="cart">
    <h2 class="mb-6 text-2xl font-bold">Shopping Cart</h2>
    <div v-if="loading" class="py-8 text-center">Loading...</div>
    <div v-else-if="cartStore.items.length === 0" class="py-8 text-center">
      <p class="text-gray-600">Your cart is empty</p>
      <router-link to="/" class="mt-4 inline-block text-blue-600 hover:text-blue-800">
        Continue Shopping
      </router-link>
    </div>
    <div v-else class="space-y-6">
      <div class="space-y-4">
        <div v-for="item in cartStore.items" :key="item.id"
          class="flex items-center justify-between rounded-lg bg-white p-4 shadow">
          <div class="flex items-center space-x-4">
            <img :src="item.image" :alt="item.name" class="h-16 w-16 rounded object-cover">
            <div>
              <h3 class="font-semibold">{{ item.name }}</h3>
              <p class="text-gray-600">${{ formatMoney(item.price) }}</p>
            </div>
          </div>
          <div class="flex items-center space-x-2">
            <button @click="decreaseQuantity(item)" class="rounded bg-gray-200 px-2 py-1">-</button>
            <span>{{ item.quantity }}</span>
            <button @click="increaseQuantity(item)" class="rounded bg-gray-200 px-2 py-1">+</button>
            <button @click="removeItem(item)" class="rounded bg-red-500 px-2 py-1 text-white hover:bg-red-600">
              Remove
            </button>
          </div>
        </div>
      </div>

      <div class="rounded-lg bg-white p-4 shadow">
        <div class="mb-4 space-y-2">
          <p class="text-sm font-semibold text-gray-700">Coupon</p>
          <div class="flex gap-2">
            <input v-model.trim="couponCodeInput" type="text" maxlength="32" placeholder="Enter coupon code"
              class="flex-1 rounded border px-3 py-2">
            <button type="button" :disabled="couponApplying || !couponCodeInput" @click="applyCoupon"
              class="rounded bg-blue-600 px-4 py-2 text-white hover:bg-blue-700 disabled:opacity-50">
              {{ couponApplying ? 'Applying...' : 'Apply' }}
            </button>
            <button type="button" :disabled="couponApplying || !appliedCoupon" @click="removeCoupon"
              class="rounded border border-gray-300 px-4 py-2 text-gray-700 hover:bg-gray-50 disabled:opacity-50">
              Remove
            </button>
          </div>
          <p v-if="couponError" class="text-sm text-red-600">{{ couponError }}</p>
          <p v-if="couponSuccess" class="text-sm text-green-700">{{ couponSuccess }}</p>
        </div>

        <div class="mb-4 space-y-1 rounded border border-gray-200 bg-gray-50 p-3 text-sm">
          <div class="flex items-center justify-between">
            <span>Subtotal</span>
            <span>${{ formatMoney(subtotal) }}</span>
          </div>
          <div class="flex items-center justify-between">
            <span>Discount</span>
            <span class="text-green-700">-${{ formatMoney(discountAmount) }}</span>
          </div>
          <div class="flex items-center justify-between border-t border-gray-200 pt-2 text-base font-semibold">
            <span>Total</span>
            <span>${{ formatMoney(payableTotal) }}</span>
          </div>
        </div>

        <form class="space-y-3" @submit.prevent="checkout">
          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <input v-model="checkoutForm.first_name" required type="text" placeholder="First name"
              class="rounded border px-3 py-2">
            <input v-model="checkoutForm.last_name" required type="text" placeholder="Last name"
              class="rounded border px-3 py-2">
          </div>
          <input v-model="checkoutForm.email" required type="email" placeholder="Email"
            class="w-full rounded border px-3 py-2">
          <input v-model="checkoutForm.address" required type="text" placeholder="Address"
            class="w-full rounded border px-3 py-2">
          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <input v-model="checkoutForm.postal_code" required type="text" placeholder="Postal code"
              class="rounded border px-3 py-2">
            <input v-model="checkoutForm.city" required type="text" placeholder="City" class="rounded border px-3 py-2">
          </div>

          <p v-if="checkoutError" class="text-sm text-red-600">{{ checkoutError }}</p>

          <button :disabled="submittingOrder"
            class="w-full rounded bg-green-600 py-2 text-white hover:bg-green-700 disabled:opacity-50">
            {{ submittingOrder ? 'Creating order...' : `Checkout ($${formatMoney(payableTotal)})` }}
          </button>
        </form>
      </div>
    </div>
  </div>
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

const router = useRouter()
const cartStore = useCartStore()
const loading = ref(false)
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
      router.push('/orders')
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
