<template>
  <section class="space-y-6">
    <div class="flex items-center justify-between">
      <h2 class="text-2xl font-bold">Orders</h2>
      <form class="flex gap-2" @submit.prevent="loadOrders">
        <input v-model="emailFilter" type="email" placeholder="Filter by email" class="border rounded px-3 py-2">
        <button class="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700">
          Search
        </button>
      </form>
    </div>

    <div v-if="loading" class="text-center py-8">Loading orders...</div>
    <div v-else-if="orders.length === 0" class="text-center py-8 text-gray-600">
      No orders found.
    </div>
    <div v-else class="space-y-4">
      <article v-for="order in orders" :key="order.id" class="bg-white rounded-lg shadow p-4">
        <div class="flex items-center justify-between">
          <div>
            <h3 class="font-semibold">Order #{{ order.id }}</h3>
            <p class="text-sm text-gray-600">
              {{ formatDate(order.created) }} · {{ order.email }}
            </p>
          </div>
          <div class="text-right">
            <p class="font-semibold">${{ order.total_cost }}</p>
            <p v-if="order.discount_amount > 0" class="text-xs text-gray-600">
              Subtotal ${{ order.subtotal_cost }} · Discount -${{ order.discount_amount }}
            </p>
            <p v-if="order.coupon_code" class="text-xs text-green-700">
              Coupon: {{ order.coupon_code }}
            </p>
            <p class="mt-1 inline-flex items-center rounded-full px-2 py-1 text-xs font-medium" :class="statusBadgeClass(order.status)">
              {{ order.status_display }}
            </p>
          </div>
        </div>

        <button class="mt-3 text-blue-600 hover:text-blue-800 text-sm" @click="toggleOrderDetail(order.id)">
          {{ selectedOrderId === order.id ? 'Hide tracking' : 'View tracking' }}
        </button>

        <div v-if="selectedOrderId === order.id" class="mt-3 border-t pt-3 space-y-4">
          <div>
            <p class="text-sm font-semibold">Status Timeline</p>
            <ol class="mt-2 space-y-2">
              <li v-for="event in order.status_history" :key="event.id" class="rounded border border-gray-200 p-2">
                <div class="flex items-center justify-between">
                  <span class="text-sm font-medium">{{ event.status_display }}</span>
                  <span class="text-xs text-gray-500">{{ formatDate(event.created) }}</span>
                </div>
                <p v-if="event.note" class="mt-1 text-xs text-gray-600">{{ event.note }}</p>
              </li>
            </ol>
          </div>

          <div v-if="order.available_next_statuses.length > 0" class="space-y-2 rounded border border-gray-200 p-3">
            <p class="text-sm font-semibold">Update Order Status</p>
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
              <select v-model="selectedStatuses[order.id]" class="border rounded px-3 py-2 text-sm">
                <option v-for="option in order.available_next_statuses" :key="option.value" :value="option.value">
                  {{ option.label }}
                </option>
              </select>
              <input v-model="statusNotes[order.id]" type="text" placeholder="Status note (optional)"
                class="border rounded px-3 py-2 text-sm sm:col-span-2">
            </div>
            <button @click="updateOrderStatus(order.id)"
              :disabled="updatingOrderStatusId === order.id || !selectedStatuses[order.id]"
              class="bg-blue-600 text-white px-3 py-2 rounded hover:bg-blue-700 disabled:opacity-50 text-sm">
              {{ updatingOrderStatusId === order.id ? 'Updating...' : 'Update Status' }}
            </button>
          </div>

          <p v-if="orderStatusErrors[order.id]" class="text-sm text-red-600">{{ orderStatusErrors[order.id] }}</p>

          <div class="space-y-2 rounded border border-gray-200 p-3">
            <p class="text-sm font-semibold">WeChat Pay</p>
            <p v-if="!canUseWeChatPay(order)" class="text-xs text-gray-600">
              WeChat payment is only available for pending unpaid orders.
            </p>
            <div v-else class="flex flex-wrap items-center gap-2">
              <button
                @click="createWeChatPayment(order.id)"
                :disabled="creatingPaymentOrderId === order.id"
                class="bg-green-600 text-white px-3 py-2 rounded hover:bg-green-700 disabled:opacity-50 text-sm"
              >
                {{ creatingPaymentOrderId === order.id ? 'Creating...' : 'Create WeChat Payment' }}
              </button>
              <button
                @click="queryWeChatPaymentStatus(order.id)"
                :disabled="queryingPaymentOrderId === order.id"
                class="bg-gray-700 text-white px-3 py-2 rounded hover:bg-gray-800 disabled:opacity-50 text-sm"
              >
                {{ queryingPaymentOrderId === order.id ? 'Querying...' : 'Query Payment Status' }}
              </button>
              <button
                @click="confirmWeChatPayment(order.id)"
                :disabled="confirmingPaymentOrderId === order.id || !paymentSessions[order.id]?.out_trade_no"
                class="bg-blue-600 text-white px-3 py-2 rounded hover:bg-blue-700 disabled:opacity-50 text-sm"
              >
                {{ confirmingPaymentOrderId === order.id ? 'Confirming...' : 'Mock Confirm Paid' }}
              </button>
            </div>

            <div v-if="paymentSessions[order.id]" class="rounded bg-gray-50 p-3 text-xs space-y-1">
              <p>
                <span class="font-medium">Status:</span>
                <span
                  class="ml-2 inline-flex items-center rounded-full px-2 py-1 font-medium"
                  :class="paymentStatusBadgeClass(paymentSessions[order.id].status)"
                >
                  {{ paymentStatusLabel(paymentSessions[order.id].status) }}
                </span>
              </p>
              <p v-if="paymentSessions[order.id].out_trade_no">
                <span class="font-medium">Out Trade No:</span>
                {{ paymentSessions[order.id].out_trade_no }}
              </p>
              <p v-if="paymentSessions[order.id].prepay_id">
                <span class="font-medium">Prepay ID:</span>
                {{ paymentSessions[order.id].prepay_id }}
              </p>
              <p v-if="paymentSessions[order.id].amount !== undefined">
                <span class="font-medium">Amount:</span>
                {{ paymentSessions[order.id].amount }} {{ paymentSessions[order.id].currency || 'CNY' }}
              </p>
              <p v-if="paymentSessions[order.id].expires_at">
                <span class="font-medium">Expires At:</span>
                {{ formatDate(paymentSessions[order.id].expires_at as string) }}
              </p>
              <p v-if="paymentSessions[order.id].paid_at">
                <span class="font-medium">Paid At:</span>
                {{ formatDate(paymentSessions[order.id].paid_at as string) }}
              </p>
              <p v-if="paymentSessions[order.id].detail" class="text-gray-600">
                {{ paymentSessions[order.id].detail }}
              </p>
              <a
                v-if="paymentSessions[order.id].code_url"
                :href="paymentSessions[order.id].code_url"
                target="_blank"
                rel="noopener noreferrer"
                class="text-blue-600 hover:text-blue-800"
              >
                Open WeChat Pay URL
              </a>
            </div>
            <p v-if="paymentErrors[order.id]" class="text-sm text-red-600">{{ paymentErrors[order.id] }}</p>
          </div>

          <div class="space-y-2 rounded border border-gray-200 p-3">
            <p class="text-sm font-semibold">Refund</p>
            <p v-if="!canUseRefund(order)" class="text-xs text-gray-600">
              Refund is only available for paid orders.
            </p>
            <div v-else class="space-y-2">
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <input
                  v-model="refundReasons[order.id]"
                  type="text"
                  maxlength="255"
                  placeholder="Refund reason"
                  class="border rounded px-3 py-2 text-sm"
                >
                <input
                  v-model="refundAmounts[order.id]"
                  type="number"
                  min="0.01"
                  step="0.01"
                  placeholder="Refund amount"
                  class="border rounded px-3 py-2 text-sm"
                >
              </div>
              <div class="flex flex-wrap items-center gap-2">
                <button
                  @click="createRefund(order.id)"
                  :disabled="creatingRefundOrderId === order.id"
                  class="bg-amber-600 text-white px-3 py-2 rounded hover:bg-amber-700 disabled:opacity-50 text-sm"
                >
                  {{ creatingRefundOrderId === order.id ? 'Creating...' : 'Create Refund' }}
                </button>
                <button
                  @click="queryRefundStatus(order.id)"
                  :disabled="queryingRefundOrderId === order.id"
                  class="bg-gray-700 text-white px-3 py-2 rounded hover:bg-gray-800 disabled:opacity-50 text-sm"
                >
                  {{ queryingRefundOrderId === order.id ? 'Querying...' : 'Query Refund Status' }}
                </button>
                <button
                  @click="confirmRefund(order.id)"
                  :disabled="confirmingRefundOrderId === order.id || !refundSessions[order.id]?.out_refund_no"
                  class="bg-red-600 text-white px-3 py-2 rounded hover:bg-red-700 disabled:opacity-50 text-sm"
                >
                  {{ confirmingRefundOrderId === order.id ? 'Confirming...' : 'Mock Confirm Refund' }}
                </button>
              </div>
            </div>

            <div v-if="refundSessions[order.id]" class="rounded bg-gray-50 p-3 text-xs space-y-1">
              <p>
                <span class="font-medium">Status:</span>
                <span
                  class="ml-2 inline-flex items-center rounded-full px-2 py-1 font-medium"
                  :class="refundStatusBadgeClass(refundSessions[order.id].status)"
                >
                  {{ refundStatusLabel(refundSessions[order.id].status) }}
                </span>
              </p>
              <p v-if="refundSessions[order.id].out_refund_no">
                <span class="font-medium">Out Refund No:</span>
                {{ refundSessions[order.id].out_refund_no }}
              </p>
              <p v-if="refundSessions[order.id].out_trade_no">
                <span class="font-medium">Out Trade No:</span>
                {{ refundSessions[order.id].out_trade_no }}
              </p>
              <p v-if="refundSessions[order.id].amount !== undefined">
                <span class="font-medium">Amount:</span>
                {{ refundSessions[order.id].amount }} {{ refundSessions[order.id].currency || 'CNY' }}
              </p>
              <p v-if="refundSessions[order.id].reason">
                <span class="font-medium">Reason:</span>
                {{ refundSessions[order.id].reason }}
              </p>
              <p v-if="refundSessions[order.id].refunded_at">
                <span class="font-medium">Refunded At:</span>
                {{ formatDate(refundSessions[order.id].refunded_at as string) }}
              </p>
              <p v-if="refundSessions[order.id].detail" class="text-gray-600">
                {{ refundSessions[order.id].detail }}
              </p>
            </div>
            <p v-if="refundErrors[order.id]" class="text-sm text-red-600">{{ refundErrors[order.id] }}</p>
          </div>

          <div class="space-y-2 rounded border border-gray-200 p-3">
            <p class="text-sm font-semibold">Return Management</p>
            <form v-if="canRequestReturn(order)" class="space-y-2" @submit.prevent="submitReturnRequest(order.id)">
              <input v-model="returnReasons[order.id]" type="text" required maxlength="255"
                placeholder="Return reason (required)"
                class="w-full border rounded px-3 py-2 text-sm">
              <textarea v-model="returnDetails[order.id]" rows="3" maxlength="2000"
                placeholder="Return details (optional)"
                class="w-full border rounded px-3 py-2 text-sm"></textarea>
              <button
                :disabled="submittingReturnOrderId === order.id"
                class="bg-blue-600 text-white px-3 py-2 rounded hover:bg-blue-700 disabled:opacity-50 text-sm"
              >
                {{ submittingReturnOrderId === order.id ? 'Submitting...' : 'Request Return' }}
              </button>
            </form>
            <p v-else-if="order.status !== 'delivered'" class="text-xs text-gray-600">
              Returns can only be requested after the order is delivered.
            </p>
            <p v-else class="text-xs text-gray-600">
              There is an active return request for this order.
            </p>
            <p v-if="returnCreateErrors[order.id]" class="text-sm text-red-600">{{ returnCreateErrors[order.id] }}</p>
          </div>

          <div v-if="order.return_requests.length > 0" class="space-y-3">
            <p class="text-sm font-semibold">Return Requests</p>
            <article v-for="request in order.return_requests" :key="request.id" class="rounded border border-gray-200 p-3 space-y-2">
              <div class="flex items-center justify-between">
                <p class="font-medium">Return #{{ request.id }}</p>
                <p class="inline-flex items-center rounded-full px-2 py-1 text-xs font-medium" :class="returnStatusBadgeClass(request.status)">
                  {{ request.status_display }}
                </p>
              </div>
              <p class="text-sm"><span class="font-medium">Reason:</span> {{ request.reason }}</p>
              <p v-if="request.details" class="text-sm text-gray-700">{{ request.details }}</p>
              <p class="text-xs text-gray-500">Requested: {{ formatDate(request.requested_at) }}</p>

              <ol class="space-y-1">
                <li v-for="event in request.status_history" :key="event.id" class="text-xs text-gray-700">
                  {{ formatDate(event.created) }} · {{ event.status_display }}<span v-if="event.note"> · {{ event.note }}</span>
                </li>
              </ol>

              <div v-if="request.available_next_statuses.length > 0" class="grid grid-cols-1 sm:grid-cols-3 gap-2">
                <select v-model="selectedReturnStatuses[request.id]" class="border rounded px-3 py-2 text-sm">
                  <option v-for="option in request.available_next_statuses" :key="option.value" :value="option.value">
                    {{ option.label }}
                  </option>
                </select>
                <input v-model="returnStatusNotes[request.id]" type="text" placeholder="Return note (optional)"
                  class="border rounded px-3 py-2 text-sm sm:col-span-2">
                <button
                  @click="updateReturnStatus(order.id, request.id)"
                  :disabled="updatingReturnRequestId === request.id || !selectedReturnStatuses[request.id]"
                  class="bg-blue-600 text-white px-3 py-2 rounded hover:bg-blue-700 disabled:opacity-50 text-sm sm:col-span-3"
                >
                  {{ updatingReturnRequestId === request.id ? 'Updating...' : 'Update Return Status' }}
                </button>
              </div>

              <p v-if="returnStatusErrors[request.id]" class="text-sm text-red-600">{{ returnStatusErrors[request.id] }}</p>
            </article>
          </div>

          <div v-for="item in order.items" :key="item.id" class="flex justify-between text-sm">
            <span>{{ item.product_name }} x {{ item.quantity }}</span>
            <span>${{ item.total_price }}</span>
          </div>
        </div>
      </article>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import api from '@/api'

interface OrderItem {
  id: number
  product_name: string
  quantity: number
  total_price: number
}

interface StatusHistory {
  id: number
  status: string
  status_display: string
  note: string
  created: string
}

interface StatusOption {
  value: string
  label: string
}

interface ReturnRequest {
  id: number
  order_id: number
  reason: string
  details: string
  status: string
  status_display: string
  status_note: string
  requested_at: string
  updated: string
  available_next_statuses: StatusOption[]
  status_history: StatusHistory[]
}

interface WeChatPaymentSession {
  order_id: number
  payment_method: string
  status: string
  order_status: string
  out_trade_no?: string
  prepay_id?: string
  code_url?: string
  amount?: number
  currency?: string
  created_at?: string
  expires_at?: string
  paid_at?: string | null
  detail?: string
}

interface RefundSession {
  order_id: number
  payment_method: string
  status: string
  order_status: string
  out_trade_no?: string
  out_refund_no?: string
  amount?: number
  currency?: string
  reason?: string
  created_at?: string
  expires_at?: string
  refunded_at?: string | null
  detail?: string
}

interface Order {
  id: number
  email: string
  paid: boolean
  status: string
  status_display: string
  status_note: string
  available_next_statuses: StatusOption[]
  created: string
  subtotal_cost: number
  discount_amount: number
  coupon_code: string
  total_cost: number
  items: OrderItem[]
  status_history: StatusHistory[]
  return_requests: ReturnRequest[]
}

const ACTIVE_RETURN_STATUSES = ['requested', 'reviewing', 'approved', 'received']

const loading = ref(false)
const orders = ref<Order[]>([])
const emailFilter = ref('')
const selectedOrderId = ref<number | null>(null)

const selectedStatuses = ref<Record<number, string>>({})
const statusNotes = ref<Record<number, string>>({})
const orderStatusErrors = ref<Record<number, string>>({})
const updatingOrderStatusId = ref<number | null>(null)
const paymentSessions = ref<Record<number, WeChatPaymentSession>>({})
const paymentErrors = ref<Record<number, string>>({})
const creatingPaymentOrderId = ref<number | null>(null)
const queryingPaymentOrderId = ref<number | null>(null)
const confirmingPaymentOrderId = ref<number | null>(null)
const refundSessions = ref<Record<number, RefundSession>>({})
const refundReasons = ref<Record<number, string>>({})
const refundAmounts = ref<Record<number, string>>({})
const refundErrors = ref<Record<number, string>>({})
const creatingRefundOrderId = ref<number | null>(null)
const queryingRefundOrderId = ref<number | null>(null)
const confirmingRefundOrderId = ref<number | null>(null)

const returnReasons = ref<Record<number, string>>({})
const returnDetails = ref<Record<number, string>>({})
const returnCreateErrors = ref<Record<number, string>>({})
const submittingReturnOrderId = ref<number | null>(null)

const selectedReturnStatuses = ref<Record<number, string>>({})
const returnStatusNotes = ref<Record<number, string>>({})
const returnStatusErrors = ref<Record<number, string>>({})
const updatingReturnRequestId = ref<number | null>(null)

const statusBadgeClass = (status: string) => {
  switch (status) {
    case 'pending':
      return 'bg-yellow-100 text-yellow-800'
    case 'paid':
      return 'bg-blue-100 text-blue-700'
    case 'processing':
      return 'bg-indigo-100 text-indigo-700'
    case 'shipped':
      return 'bg-purple-100 text-purple-700'
    case 'delivered':
      return 'bg-green-100 text-green-700'
    case 'cancelled':
      return 'bg-red-100 text-red-700'
    default:
      return 'bg-gray-100 text-gray-700'
  }
}

const returnStatusBadgeClass = (status: string) => {
  switch (status) {
    case 'requested':
      return 'bg-yellow-100 text-yellow-800'
    case 'reviewing':
      return 'bg-amber-100 text-amber-800'
    case 'approved':
      return 'bg-blue-100 text-blue-700'
    case 'received':
      return 'bg-purple-100 text-purple-700'
    case 'completed':
      return 'bg-green-100 text-green-700'
    case 'rejected':
      return 'bg-red-100 text-red-700'
    case 'cancelled':
      return 'bg-gray-100 text-gray-700'
    default:
      return 'bg-gray-100 text-gray-700'
  }
}

const initializeControls = (order: Order) => {
  if (!(order.id in selectedStatuses.value)) {
    selectedStatuses.value[order.id] = order.available_next_statuses[0]?.value || ''
  }
  if (!(order.id in statusNotes.value)) {
    statusNotes.value[order.id] = order.status_note || ''
  }
  if (!(order.id in refundReasons.value)) {
    refundReasons.value[order.id] = 'Customer requested refund'
  }
  if (!(order.id in refundAmounts.value)) {
    refundAmounts.value[order.id] = String(order.total_cost)
  }
  if (!(order.id in returnReasons.value)) {
    returnReasons.value[order.id] = ''
  }
  if (!(order.id in returnDetails.value)) {
    returnDetails.value[order.id] = ''
  }
  order.return_requests.forEach((request) => {
    if (!(request.id in selectedReturnStatuses.value)) {
      selectedReturnStatuses.value[request.id] = request.available_next_statuses[0]?.value || ''
    }
    if (!(request.id in returnStatusNotes.value)) {
      returnStatusNotes.value[request.id] = request.status_note || ''
    }
  })
}

const canRequestReturn = (order: Order) => {
  if (order.status !== 'delivered') {
    return false
  }
  return !order.return_requests.some((request) => ACTIVE_RETURN_STATUSES.includes(request.status))
}

const canUseWeChatPay = (order: Order) => !order.paid && order.status === 'pending'

const paymentStatusBadgeClass = (status: string) => {
  switch (status) {
    case 'pending':
      return 'bg-yellow-100 text-yellow-800'
    case 'success':
      return 'bg-green-100 text-green-700'
    case 'refunded':
      return 'bg-red-100 text-red-700'
    case 'not_initiated':
      return 'bg-gray-100 text-gray-700'
    default:
      return 'bg-gray-100 text-gray-700'
  }
}

const paymentStatusLabel = (status: string) => {
  switch (status) {
    case 'pending':
      return 'Pending'
    case 'success':
      return 'Success'
    case 'refunded':
      return 'Refunded'
    case 'not_initiated':
      return 'Not Initiated'
    default:
      return status
  }
}

const refundStatusBadgeClass = (status: string) => {
  switch (status) {
    case 'pending':
      return 'bg-yellow-100 text-yellow-800'
    case 'success':
      return 'bg-green-100 text-green-700'
    case 'not_initiated':
      return 'bg-gray-100 text-gray-700'
    default:
      return 'bg-gray-100 text-gray-700'
  }
}

const refundStatusLabel = (status: string) => {
  switch (status) {
    case 'pending':
      return 'Pending'
    case 'success':
      return 'Refunded'
    case 'not_initiated':
      return 'Not Initiated'
    default:
      return status
  }
}

const canUseRefund = (order: Order) => order.paid

const loadOrders = async () => {
  loading.value = true
  try {
    const query = emailFilter.value ? `?email=${encodeURIComponent(emailFilter.value)}` : ''
    const response = await api.get(`/orders/${query}`)
    orders.value = response.data
    orders.value.forEach(initializeControls)
    if (selectedOrderId.value && !orders.value.some((order) => order.id === selectedOrderId.value)) {
      selectedOrderId.value = null
    }
  } catch (error) {
    console.error('Failed to load orders:', error)
    orders.value = []
  } finally {
    loading.value = false
  }
}

const queryWeChatPaymentStatus = async (orderId: number) => {
  queryingPaymentOrderId.value = orderId
  paymentErrors.value[orderId] = ''
  try {
    const response = await api.get(`/orders/${orderId}/wechat-pay/status/`)
    paymentSessions.value[orderId] = response.data
    if (response.data.status === 'success') {
      await refreshOrder(orderId)
    }
  } catch (error: any) {
    paymentErrors.value[orderId] =
      error?.response?.data?.detail || 'Failed to query payment status.'
    console.error('Failed to query WeChat payment status:', error)
  } finally {
    queryingPaymentOrderId.value = null
  }
}

const createWeChatPayment = async (orderId: number) => {
  creatingPaymentOrderId.value = orderId
  paymentErrors.value[orderId] = ''
  try {
    const response = await api.post(`/orders/${orderId}/wechat-pay/create/`, {})
    paymentSessions.value[orderId] = response.data
  } catch (error: any) {
    paymentErrors.value[orderId] =
      error?.response?.data?.detail || 'Failed to create WeChat payment.'
    console.error('Failed to create WeChat payment session:', error)
  } finally {
    creatingPaymentOrderId.value = null
  }
}

const confirmWeChatPayment = async (orderId: number) => {
  const session = paymentSessions.value[orderId]
  if (!session?.out_trade_no) {
    paymentErrors.value[orderId] = 'Please create a payment session first.'
    return
  }

  confirmingPaymentOrderId.value = orderId
  paymentErrors.value[orderId] = ''
  try {
    const response = await api.post(`/orders/${orderId}/wechat-pay/confirm/`, {
      out_trade_no: session.out_trade_no,
    })
    paymentSessions.value[orderId] = response.data
    await refreshOrder(orderId)
  } catch (error: any) {
    paymentErrors.value[orderId] =
      error?.response?.data?.detail || 'Failed to confirm WeChat payment.'
    console.error('Failed to confirm WeChat payment:', error)
  } finally {
    confirmingPaymentOrderId.value = null
  }
}

const queryRefundStatus = async (orderId: number) => {
  queryingRefundOrderId.value = orderId
  refundErrors.value[orderId] = ''
  try {
    const response = await api.get(`/orders/${orderId}/refund/status/`)
    refundSessions.value[orderId] = response.data
    if (response.data.status === 'success') {
      await refreshOrder(orderId)
      await queryWeChatPaymentStatus(orderId)
    }
  } catch (error: any) {
    refundErrors.value[orderId] =
      error?.response?.data?.detail || 'Failed to query refund status.'
    console.error('Failed to query refund status:', error)
  } finally {
    queryingRefundOrderId.value = null
  }
}

const createRefund = async (orderId: number) => {
  creatingRefundOrderId.value = orderId
  refundErrors.value[orderId] = ''
  try {
    const payload: Record<string, string> = {
      reason: refundReasons.value[orderId] || 'Customer requested refund',
    }
    if (refundAmounts.value[orderId]) {
      payload.amount = refundAmounts.value[orderId]
    }
    const response = await api.post(`/orders/${orderId}/refund/create/`, payload)
    refundSessions.value[orderId] = response.data
  } catch (error: any) {
    refundErrors.value[orderId] =
      error?.response?.data?.detail || 'Failed to create refund.'
    console.error('Failed to create refund session:', error)
  } finally {
    creatingRefundOrderId.value = null
  }
}

const confirmRefund = async (orderId: number) => {
  const session = refundSessions.value[orderId]
  if (!session?.out_refund_no) {
    refundErrors.value[orderId] = 'Please create a refund session first.'
    return
  }

  confirmingRefundOrderId.value = orderId
  refundErrors.value[orderId] = ''
  try {
    const response = await api.post(`/orders/${orderId}/refund/confirm/`, {
      out_refund_no: session.out_refund_no,
    })
    refundSessions.value[orderId] = response.data
    await refreshOrder(orderId)
    await queryWeChatPaymentStatus(orderId)
  } catch (error: any) {
    refundErrors.value[orderId] =
      error?.response?.data?.detail || 'Failed to confirm refund.'
    console.error('Failed to confirm refund:', error)
  } finally {
    confirmingRefundOrderId.value = null
  }
}

const refreshOrder = async (orderId: number) => {
  const response = await api.get(`/orders/${orderId}/tracking/`)
  const index = orders.value.findIndex((order) => order.id === orderId)
  if (index !== -1) {
    orders.value[index] = response.data
    initializeControls(orders.value[index])
  }
}

const toggleOrderDetail = async (orderId: number) => {
  if (selectedOrderId.value === orderId) {
    selectedOrderId.value = null
    return
  }

  try {
    await refreshOrder(orderId)
    await queryWeChatPaymentStatus(orderId)
    await queryRefundStatus(orderId)
    selectedOrderId.value = orderId
  } catch (error) {
    console.error('Failed to load order detail:', error)
  }
}

const updateOrderStatus = async (orderId: number) => {
  const status = selectedStatuses.value[orderId]
  if (!status) {
    return
  }

  updatingOrderStatusId.value = orderId
  orderStatusErrors.value[orderId] = ''
  try {
    await api.post(`/orders/${orderId}/status/`, {
      status,
      note: statusNotes.value[orderId] || '',
    })
    await refreshOrder(orderId)
    selectedStatuses.value[orderId] = orders.value.find((order) => order.id === orderId)?.available_next_statuses[0]?.value || ''
  } catch (error: any) {
    orderStatusErrors.value[orderId] =
      error?.response?.data?.status?.[0] || error?.response?.data?.detail || 'Failed to update status.'
    console.error('Failed to update order status:', error)
  } finally {
    updatingOrderStatusId.value = null
  }
}

const submitReturnRequest = async (orderId: number) => {
  submittingReturnOrderId.value = orderId
  returnCreateErrors.value[orderId] = ''
  try {
    await api.post(`/orders/${orderId}/returns/`, {
      reason: returnReasons.value[orderId] || '',
      details: returnDetails.value[orderId] || '',
    })
    returnReasons.value[orderId] = ''
    returnDetails.value[orderId] = ''
    await refreshOrder(orderId)
  } catch (error: any) {
    returnCreateErrors.value[orderId] =
      error?.response?.data?.reason?.[0] || error?.response?.data?.detail || 'Failed to request return.'
    console.error('Failed to request return:', error)
  } finally {
    submittingReturnOrderId.value = null
  }
}

const updateReturnStatus = async (orderId: number, returnRequestId: number) => {
  const status = selectedReturnStatuses.value[returnRequestId]
  if (!status) {
    return
  }

  updatingReturnRequestId.value = returnRequestId
  returnStatusErrors.value[returnRequestId] = ''
  try {
    await api.post(`/orders/returns/${returnRequestId}/status/`, {
      status,
      note: returnStatusNotes.value[returnRequestId] || '',
    })
    await refreshOrder(orderId)
    const order = orders.value.find((entry) => entry.id === orderId)
    const request = order?.return_requests.find((entry) => entry.id === returnRequestId)
    selectedReturnStatuses.value[returnRequestId] = request?.available_next_statuses[0]?.value || ''
  } catch (error: any) {
    returnStatusErrors.value[returnRequestId] =
      error?.response?.data?.status?.[0] || error?.response?.data?.detail || 'Failed to update return status.'
    console.error('Failed to update return status:', error)
  } finally {
    updatingReturnRequestId.value = null
  }
}

const formatDate = (value: string) => {
  return new Date(value).toLocaleString()
}

onMounted(() => {
  loadOrders()
})
</script>
