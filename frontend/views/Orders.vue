<template>
  <section class="page">
    <!-- Header -->
    <div class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <h2 class="page-title">Orders</h2>
        <p class="page-subtitle mt-1">Track status, manage payments, refunds and returns.</p>
      </div>
      <form class="flex gap-2" @submit.prevent="loadOrders">
        <input v-model="emailFilter" type="email" placeholder="Filter by email" class="input w-56">
        <button class="btn-primary shrink-0">
          <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4">
            <circle cx="11" cy="11" r="6" stroke="currentColor" stroke-width="1.9" />
            <path d="M20 20l-3.5-3.5" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" />
          </svg>
          Search
        </button>
      </form>
    </div>

    <p v-if="listError" class="alert-error mt-4">{{ listError }}</p>
    <p v-else-if="isAdmin" class="mt-4">
      <span class="badge-brand">Admin mode</span>
      <span class="ml-2 text-xs text-content-muted">Viewing all orders; you can update order and return statuses.</span>
    </p>

    <div v-if="loading" class="space-y-4">
      <div v-for="n in 3" :key="`sk-${n}`" class="card card-body space-y-3">
        <div class="skeleton h-5 w-1/4"></div>
        <div class="skeleton h-4 w-1/3"></div>
      </div>
    </div>

    <div v-else-if="orders.length === 0" class="empty-state">
      <div class="flex h-14 w-14 items-center justify-center rounded-full bg-surface-muted text-content-subtle">
        <svg viewBox="0 0 24 24" fill="none" class="h-7 w-7">
          <path d="M6 4h12a1 1 0 0 1 1 1v14l-3-2-2 2-2-2-2 2-2-2-3 2V5a1 1 0 0 1 1-1Z" stroke="currentColor"
            stroke-width="1.6" stroke-linejoin="round" />
          <path d="M9 9h6M9 13h4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
        </svg>
      </div>
      <p class="empty-title">No orders found</p>
      <p class="empty-text">Once you place an order it will appear here with full tracking.</p>
      <router-link to="/" class="btn-primary mt-2">Browse products</router-link>
    </div>

    <div v-else class="space-y-4">
      <article v-for="order in orders" :key="order.id" class="card overflow-hidden">
        <!-- Summary row -->
        <div class="flex flex-wrap items-start justify-between gap-4 p-5">
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-2">
              <h3 class="text-base font-semibold text-content-strong">Order #{{ order.id }}</h3>
              <span class="inline-flex items-center rounded-full px-2.5 py-1 text-xs font-semibold leading-none"
                :class="statusBadgeClass(order.status)">
                {{ order.status_display }}
              </span>
              <span v-if="order.paid" class="badge-success">Paid</span>
              <span v-else class="badge-warn">Unpaid</span>
            </div>
            <p class="mt-1.5 text-sm text-content-muted">
              {{ formatDate(order.created) }} · {{ order.email }}
            </p>
          </div>

          <div class="text-right">
            <p class="money text-xl">${{ order.total_cost }}</p>
            <p v-if="order.discount_amount > 0" class="mt-0.5 text-xs text-content-muted">
              Subtotal ${{ order.subtotal_cost }} · Discount
              <span class="font-medium text-emerald-600">−${{ order.discount_amount }}</span>
            </p>
            <p v-if="order.coupon_code" class="mt-0.5 inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
              <svg viewBox="0 0 24 24" fill="none" class="h-3 w-3">
                <path d="M3 9V6.5A1.5 1.5 0 0 1 4.5 5h15A1.5 1.5 0 0 1 21 6.5V9a3 3 0 0 0 0 6v2.5a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5V15a3 3 0 0 0 0-6Z"
                  stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" />
              </svg>
              {{ order.coupon_code }}
            </p>
          </div>
        </div>

        <!-- Items preview -->
        <div class="border-t border-line-subtle px-5 py-3">
          <div class="flex flex-wrap gap-x-4 gap-y-1 text-sm text-content-muted">
            <span v-for="item in order.items" :key="item.id" class="inline-flex items-center gap-1.5">
              <span class="font-medium text-content-default">{{ item.product_name }}</span>
              <span class="text-content-subtle">×{{ item.quantity }}</span>
            </span>
          </div>
        </div>

        <!-- Toggle -->
        <button type="button"
          class="flex w-full items-center justify-center gap-2 border-t border-line-subtle bg-surface-page/60 px-5 py-3 text-sm font-semibold text-brand-text-hover transition hover:bg-surface-muted"
          @click="toggleOrderDetail(order.id)">
          {{ selectedOrderId === order.id ? 'Hide details' : 'View details & tracking' }}
          <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4 transition-transform"
            :class="{ 'rotate-180': selectedOrderId === order.id }">
            <path d="M6 9l6 6 6-6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
        </button>

        <!-- Detail -->
        <div v-if="selectedOrderId === order.id" class="space-y-5 border-t border-line-subtle p-5 animate-fade-in">
          <!-- Status timeline -->
          <div>
            <p class="card-section-title mb-3">Status Timeline</p>
            <ol class="relative space-y-3 border-l-2 border-line-default pl-5">
              <li v-for="event in order.status_history" :key="event.id" class="relative">
                <span class="absolute -left-[1.625rem] top-1 h-3 w-3 rounded-full border-2 border-surface-raised bg-brand-500"></span>
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <span class="text-sm font-semibold text-content-default">{{ event.status_display }}</span>
                  <span class="text-xs text-content-muted">{{ formatDate(event.created) }}</span>
                </div>
                <p v-if="event.note" class="mt-0.5 text-xs text-content-muted">{{ event.note }}</p>
              </li>
            </ol>
          </div>

          <!-- Update status -->
          <div v-if="isAdmin && order.available_next_statuses.length > 0" class="surface-muted p-4">
            <p class="card-section-title mb-3">Update Order Status</p>
            <div class="grid grid-cols-1 gap-2 sm:grid-cols-3">
              <select v-model="selectedStatuses[order.id]" class="input">
                <option v-for="option in order.available_next_statuses" :key="option.value" :value="option.value">
                  {{ option.label }}
                </option>
              </select>
              <input v-model="statusNotes[order.id]" type="text" placeholder="Status note (optional)" class="input sm:col-span-2">
            </div>
            <button type="button" class="btn-primary btn-sm mt-3"
              :disabled="updatingOrderStatusId === order.id || !selectedStatuses[order.id]" @click="updateOrderStatus(order.id)">
              {{ updatingOrderStatusId === order.id ? 'Updating...' : 'Update Status' }}
            </button>
          </div>

          <p v-if="orderStatusErrors[order.id]" class="alert-error">{{ orderStatusErrors[order.id] }}</p>

          <!-- WeChat Pay -->
          <div class="surface-muted p-4">
            <div class="mb-3 flex items-center gap-2">
              <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4 text-emerald-600">
                <path d="M8.5 4C5 4 2 6.5 2 9.6c0 1.8 1 3.4 2.6 4.5l-.6 2 2.2-1.2c.7.2 1.5.3 2.3.3" stroke="currentColor"
                  stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
                <path d="M22 15.4c0-2.6-2.5-4.7-5.6-4.7s-5.6 2.1-5.6 4.7 2.5 4.7 5.6 4.7c.7 0 1.3-.1 1.9-.3l1.9 1-.5-1.7c1.4-.9 2.3-2.2 2.3-3.7Z"
                  stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
              <p class="card-section-title !text-content-default">WeChat Pay</p>
            </div>

            <p v-if="!canUseWeChatPay(order)" class="text-xs text-content-muted">
              WeChat payment is only available for pending unpaid orders.
            </p>
            <div v-else class="flex flex-wrap items-center gap-2">
              <button type="button" class="btn-success btn-sm" :disabled="creatingPaymentOrderId === order.id"
                @click="createWeChatPayment(order.id)">
                {{ creatingPaymentOrderId === order.id ? 'Creating...' : 'Create WeChat Payment' }}
              </button>
              <button type="button" class="btn-dark btn-sm" :disabled="queryingPaymentOrderId === order.id"
                @click="queryWeChatPaymentStatus(order.id)">
                {{ queryingPaymentOrderId === order.id ? 'Querying...' : 'Query Payment Status' }}
              </button>
              <button type="button" class="btn-primary btn-sm"
                :disabled="confirmingPaymentOrderId === order.id || !paymentSessions[order.id]?.out_trade_no"
                @click="confirmWeChatPayment(order.id)">
                {{ confirmingPaymentOrderId === order.id ? 'Confirming...' : 'Mock Confirm Paid' }}
              </button>
            </div>

            <div v-if="paymentSessions[order.id]" class="mt-3 space-y-1.5 rounded-control border border-line-default bg-surface-raised p-3 text-xs">
              <p class="flex items-center gap-2">
                <span class="font-medium text-content-muted">Status:</span>
                <span class="inline-flex items-center rounded-full px-2 py-0.5 font-semibold"
                  :class="paymentStatusBadgeClass(paymentSessions[order.id].status)">
                  {{ paymentStatusLabel(paymentSessions[order.id].status) }}
                </span>
              </p>
              <p v-if="paymentSessions[order.id].out_trade_no">
                <span class="font-medium text-content-muted">Out Trade No:</span>
                <span class="font-mono text-content-default">{{ paymentSessions[order.id].out_trade_no }}</span>
              </p>
              <p v-if="paymentSessions[order.id].prepay_id">
                <span class="font-medium text-content-muted">Prepay ID:</span>
                <span class="font-mono text-content-default">{{ paymentSessions[order.id].prepay_id }}</span>
              </p>
              <p v-if="paymentSessions[order.id].amount !== undefined">
                <span class="font-medium text-content-muted">Amount:</span>
                {{ paymentSessions[order.id].amount }} {{ paymentSessions[order.id].currency || 'CNY' }}
              </p>
              <p v-if="paymentSessions[order.id].expires_at">
                <span class="font-medium text-content-muted">Expires At:</span>
                {{ formatDate(paymentSessions[order.id].expires_at as string) }}
              </p>
              <p v-if="paymentSessions[order.id].paid_at">
                <span class="font-medium text-content-muted">Paid At:</span>
                {{ formatDate(paymentSessions[order.id].paid_at as string) }}
              </p>
              <p v-if="paymentSessions[order.id].detail" class="text-content-muted">
                {{ paymentSessions[order.id].detail }}
              </p>
              <a v-if="paymentSessions[order.id].code_url" :href="paymentSessions[order.id].code_url" target="_blank"
                rel="noopener noreferrer" class="link inline-flex items-center gap-1">
                Open WeChat Pay URL
                <svg viewBox="0 0 24 24" fill="none" class="h-3 w-3">
                  <path d="M14 5h5v5M19 5l-8 8" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
                    stroke-linejoin="round" />
                </svg>
              </a>
            </div>
            <p v-if="paymentErrors[order.id]" class="alert-error mt-3">{{ paymentErrors[order.id] }}</p>
          </div>

          <!-- Refund -->
          <div class="surface-muted p-4">
            <p class="card-section-title mb-3 !text-content-default">Refund</p>
            <p v-if="!canUseRefund(order)" class="text-xs text-content-muted">Refund is only available for paid orders.</p>
            <div v-else class="space-y-2">
              <div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <input v-model="refundReasons[order.id]" type="text" maxlength="255" placeholder="Refund reason" class="input">
                <input v-model="refundAmounts[order.id]" type="number" min="0.01" step="0.01" placeholder="Refund amount"
                  class="input">
              </div>
              <div class="flex flex-wrap items-center gap-2">
                <button type="button" class="btn-amber btn-sm" :disabled="creatingRefundOrderId === order.id"
                  @click="createRefund(order.id)">
                  {{ creatingRefundOrderId === order.id ? 'Creating...' : 'Create Refund' }}
                </button>
                <button type="button" class="btn-dark btn-sm" :disabled="queryingRefundOrderId === order.id"
                  @click="queryRefundStatus(order.id)">
                  {{ queryingRefundOrderId === order.id ? 'Querying...' : 'Query Refund Status' }}
                </button>
                <button type="button" class="btn-danger btn-sm"
                  :disabled="confirmingRefundOrderId === order.id || !refundSessions[order.id]?.out_refund_no"
                  @click="confirmRefund(order.id)">
                  {{ confirmingRefundOrderId === order.id ? 'Confirming...' : 'Mock Confirm Refund' }}
                </button>
              </div>
            </div>

            <div v-if="refundSessions[order.id]" class="mt-3 space-y-1.5 rounded-control border border-line-default bg-surface-raised p-3 text-xs">
              <p class="flex items-center gap-2">
                <span class="font-medium text-content-muted">Status:</span>
                <span class="inline-flex items-center rounded-full px-2 py-0.5 font-semibold"
                  :class="refundStatusBadgeClass(refundSessions[order.id].status)">
                  {{ refundStatusLabel(refundSessions[order.id].status) }}
                </span>
              </p>
              <p v-if="refundSessions[order.id].out_refund_no">
                <span class="font-medium text-content-muted">Out Refund No:</span>
                <span class="font-mono text-content-default">{{ refundSessions[order.id].out_refund_no }}</span>
              </p>
              <p v-if="refundSessions[order.id].out_trade_no">
                <span class="font-medium text-content-muted">Out Trade No:</span>
                <span class="font-mono text-content-default">{{ refundSessions[order.id].out_trade_no }}</span>
              </p>
              <p v-if="refundSessions[order.id].amount !== undefined">
                <span class="font-medium text-content-muted">Amount:</span>
                {{ refundSessions[order.id].amount }} {{ refundSessions[order.id].currency || 'CNY' }}
              </p>
              <p v-if="refundSessions[order.id].reason">
                <span class="font-medium text-content-muted">Reason:</span> {{ refundSessions[order.id].reason }}
              </p>
              <p v-if="refundSessions[order.id].refunded_at">
                <span class="font-medium text-content-muted">Refunded At:</span>
                {{ formatDate(refundSessions[order.id].refunded_at as string) }}
              </p>
              <p v-if="refundSessions[order.id].detail" class="text-content-muted">
                {{ refundSessions[order.id].detail }}
              </p>
            </div>
            <p v-if="refundErrors[order.id]" class="alert-error mt-3">{{ refundErrors[order.id] }}</p>
          </div>

          <!-- Returns -->
          <div class="surface-muted p-4">
            <p class="card-section-title mb-3 !text-content-default">Return Management</p>
            <form v-if="canRequestReturn(order)" class="space-y-2" @submit.prevent="submitReturnRequest(order.id)">
              <input v-model="returnReasons[order.id]" type="text" required maxlength="255"
                placeholder="Return reason (required)" class="input">
              <textarea v-model="returnDetails[order.id]" rows="3" maxlength="2000" placeholder="Return details (optional)"
                class="input resize-y"></textarea>
              <button class="btn-primary btn-sm" :disabled="submittingReturnOrderId === order.id">
                {{ submittingReturnOrderId === order.id ? 'Submitting...' : 'Request Return' }}
              </button>
            </form>
            <p v-else-if="order.status !== 'delivered'" class="text-xs text-content-muted">
              Returns can only be requested after the order is delivered.
            </p>
            <p v-else class="text-xs text-content-muted">There is an active return request for this order.</p>
            <p v-if="returnCreateErrors[order.id]" class="alert-error mt-3">{{ returnCreateErrors[order.id] }}</p>
          </div>

          <!-- Return requests -->
          <div v-if="order.return_requests.length > 0" class="space-y-3">
            <p class="card-section-title">Return Requests</p>
            <article v-for="request in order.return_requests" :key="request.id"
              class="space-y-3 rounded-control border border-line-default p-4">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <p class="font-semibold text-content-strong">Return #{{ request.id }}</p>
                <span class="inline-flex items-center rounded-full px-2.5 py-1 text-xs font-semibold leading-none"
                  :class="returnStatusBadgeClass(request.status)">
                  {{ request.status_display }}
                </span>
              </div>
              <p class="text-sm"><span class="font-medium text-content-muted">Reason:</span> {{ request.reason }}</p>
              <p v-if="request.details" class="text-sm text-content-default">{{ request.details }}</p>
              <p class="text-xs text-content-muted">Requested: {{ formatDate(request.requested_at) }}</p>

              <ol class="space-y-1">
                <li v-for="event in request.status_history" :key="event.id" class="text-xs text-content-muted">
                  {{ formatDate(event.created) }} · {{ event.status_display }}<span v-if="event.note"> · {{ event.note }}</span>
                </li>
              </ol>

              <div v-if="isAdmin && request.available_next_statuses.length > 0" class="grid grid-cols-1 gap-2 sm:grid-cols-3">
                <select v-model="selectedReturnStatuses[request.id]" class="input">
                  <option v-for="option in request.available_next_statuses" :key="option.value" :value="option.value">
                    {{ option.label }}
                  </option>
                </select>
                <input v-model="returnStatusNotes[request.id]" type="text" placeholder="Return note (optional)"
                  class="input sm:col-span-2">
                <button type="button" class="btn-primary btn-sm sm:col-span-3"
                  :disabled="updatingReturnRequestId === request.id || !selectedReturnStatuses[request.id]"
                  @click="updateReturnStatus(order.id, request.id)">
                  {{ updatingReturnRequestId === request.id ? 'Updating...' : 'Update Return Status' }}
                </button>
              </div>

              <p v-if="returnStatusErrors[request.id]" class="alert-error">{{ returnStatusErrors[request.id] }}</p>
            </article>
          </div>

          <!-- Line items -->
          <div class="divider pt-4">
            <div v-for="item in order.items" :key="item.id" class="flex justify-between py-1 text-sm">
              <span class="text-content-muted">{{ item.product_name }} <span class="text-content-subtle">×{{ item.quantity }}</span></span>
              <span class="font-semibold tabular-nums text-content-default">${{ item.total_price }}</span>
            </div>
          </div>
        </div>
      </article>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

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

const route = useRoute()

const loading = ref(false)
const orders = ref<Order[]>([])
const emailFilter = ref('')
const selectedOrderId = ref<number | null>(null)
const isAdmin = ref(false)
const listError = ref('')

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

/**
 * Single semantic badge vocabulary — replaces the four separate hard-coded
 * colour maps that used to live on each status family.
 * Classes are written literally so Tailwind's scanner picks them up.
 */
const STATUS_BADGE: Record<string, string> = {
  pending: 'badge-warn',
  paid: 'badge-info',
  processing: 'badge-brand',
  shipped: 'badge-accent',
  delivered: 'badge-success',
  cancelled: 'badge-danger',
}

const RETURN_BADGE: Record<string, string> = {
  requested: 'badge-warn',
  reviewing: 'badge-warn',
  approved: 'badge-info',
  received: 'badge-accent',
  completed: 'badge-success',
  rejected: 'badge-danger',
  cancelled: 'badge-neutral',
}

const PAYMENT_BADGE: Record<string, string> = {
  pending: 'badge-warn',
  success: 'badge-success',
  refunded: 'badge-danger',
  not_initiated: 'badge-neutral',
}

const REFUND_BADGE: Record<string, string> = {
  pending: 'badge-warn',
  success: 'badge-success',
  not_initiated: 'badge-neutral',
}

const statusBadgeClass = (status: string) => STATUS_BADGE[status] || 'badge-neutral'
const returnStatusBadgeClass = (status: string) => RETURN_BADGE[status] || 'badge-neutral'
const paymentStatusBadgeClass = (status: string) => PAYMENT_BADGE[status] || 'badge-neutral'
const refundStatusBadgeClass = (status: string) => REFUND_BADGE[status] || 'badge-neutral'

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

const canUseRefund = (order: Order) => order.paid

const emailForOrder = (orderId: number) => {
  const order = orders.value.find((entry) => entry.id === orderId)
  return order?.email || emailFilter.value
}

const checkAdmin = async () => {
  try {
    const response = await api.get('/auth/admin/status/')
    isAdmin.value = Boolean(response.data?.authenticated)
  } catch (error) {
    console.error('Failed to check admin status:', error)
    isAdmin.value = false
  }
}

const loadOrders = async () => {
  if (!isAdmin.value && !emailFilter.value) {
    orders.value = []
    selectedOrderId.value = null
    listError.value = 'Enter the email you used to place orders, or sign in as admin, to view them.'
    return
  }

  listError.value = ''
  loading.value = true
  try {
    const params: Record<string, string> = {}
    if (emailFilter.value) {
      params.email = emailFilter.value
    }
    const response = await api.get('/orders/', { params })
    orders.value = response.data
    orders.value.forEach(initializeControls)
    if (selectedOrderId.value && !orders.value.some((order) => order.id === selectedOrderId.value)) {
      selectedOrderId.value = null
    }
  } catch (error: any) {
    console.error('Failed to load orders:', error)
    orders.value = []
    listError.value =
      error?.response?.data?.email?.[0] ||
      error?.response?.data?.detail ||
      'Failed to load orders.'
  } finally {
    loading.value = false
  }
}

const queryWeChatPaymentStatus = async (orderId: number) => {
  queryingPaymentOrderId.value = orderId
  paymentErrors.value[orderId] = ''
  try {
    const response = await api.get(`/orders/${orderId}/wechat-pay/status/`, {
      params: { email: emailForOrder(orderId) },
    })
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
    const response = await api.post(`/orders/${orderId}/wechat-pay/create/`, {
      email: emailForOrder(orderId),
    })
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
      email: emailForOrder(orderId),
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
    const response = await api.get(`/orders/${orderId}/refund/status/`, {
      params: { email: emailForOrder(orderId) },
    })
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
      email: emailForOrder(orderId),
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
      email: emailForOrder(orderId),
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
  const response = await api.get(`/orders/${orderId}/tracking/`, {
    params: { email: emailForOrder(orderId) },
  })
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
      email: emailForOrder(orderId),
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

onMounted(async () => {
  const queryEmail = route.query.email
  if (typeof queryEmail === 'string' && queryEmail) {
    emailFilter.value = queryEmail
  }
  await checkAdmin()
  await loadOrders()
})
</script>
