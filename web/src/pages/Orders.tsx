import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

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

const canRequestReturn = (order: Order) => {
    if (order.status !== 'delivered') {
        return false
    }
    return !order.return_requests.some((request) => ACTIVE_RETURN_STATUSES.includes(request.status))
}

const canUseWeChatPay = (order: Order) => !order.paid && order.status === 'pending'

const canUseRefund = (order: Order) => order.paid

const formatDate = (value: string) => {
    return new Date(value).toLocaleString()
}

/**
 * State that also keeps a ref in sync, so chained async handlers read the
 * freshly written value (Vue's `ref.value` behaviour) instead of the value
 * captured by the render-time closure.
 */
function useStateRef<T>(initial: T) {
    const [value, setValue] = useState<T>(initial)
    const ref = useRef<T>(initial)
    const update = (next: T) => {
        ref.current = next
        setValue(next)
    }
    return { value, ref, update }
}

export default function Orders() {
    const [searchParams] = useSearchParams()

    const { value: orders, ref: ordersRef, update: setOrders } = useStateRef<Order[]>([])
    const { value: emailFilter, ref: emailFilterRef, update: setEmailFilter } = useStateRef('')
    const { value: isAdmin, ref: isAdminRef, update: setIsAdmin } = useStateRef(false)
    const { value: selectedOrderId, ref: selectedOrderIdRef, update: setSelectedOrderId } = useStateRef<number | null>(
        null,
    )
    const [loading, setLoading] = useState(false)
    const [listError, setListError] = useState('')

    const [selectedStatuses, setSelectedStatuses] = useState<Record<number, string | undefined>>({})
    const [statusNotes, setStatusNotes] = useState<Record<number, string | undefined>>({})
    const [orderStatusErrors, setOrderStatusErrors] = useState<Record<number, string | undefined>>({})
    const [updatingOrderStatusId, setUpdatingOrderStatusId] = useState<number | null>(null)
    const [paymentSessions, setPaymentSessions] = useState<Record<number, WeChatPaymentSession | undefined>>({})
    const [paymentErrors, setPaymentErrors] = useState<Record<number, string | undefined>>({})
    const [creatingPaymentOrderId, setCreatingPaymentOrderId] = useState<number | null>(null)
    const [queryingPaymentOrderId, setQueryingPaymentOrderId] = useState<number | null>(null)
    const [confirmingPaymentOrderId, setConfirmingPaymentOrderId] = useState<number | null>(null)
    const [refundSessions, setRefundSessions] = useState<Record<number, RefundSession | undefined>>({})
    const [refundReasons, setRefundReasons] = useState<Record<number, string | undefined>>({})
    const [refundAmounts, setRefundAmounts] = useState<Record<number, string | undefined>>({})
    const [refundErrors, setRefundErrors] = useState<Record<number, string | undefined>>({})
    const [creatingRefundOrderId, setCreatingRefundOrderId] = useState<number | null>(null)
    const [queryingRefundOrderId, setQueryingRefundOrderId] = useState<number | null>(null)
    const [confirmingRefundOrderId, setConfirmingRefundOrderId] = useState<number | null>(null)

    const [returnReasons, setReturnReasons] = useState<Record<number, string | undefined>>({})
    const [returnDetails, setReturnDetails] = useState<Record<number, string | undefined>>({})
    const [returnCreateErrors, setReturnCreateErrors] = useState<Record<number, string | undefined>>({})
    const [submittingReturnOrderId, setSubmittingReturnOrderId] = useState<number | null>(null)

    const [selectedReturnStatuses, setSelectedReturnStatuses] = useState<Record<number, string | undefined>>({})
    const [returnStatusNotes, setReturnStatusNotes] = useState<Record<number, string | undefined>>({})
    const [returnStatusErrors, setReturnStatusErrors] = useState<Record<number, string | undefined>>({})
    const [updatingReturnRequestId, setUpdatingReturnRequestId] = useState<number | null>(null)

    const initializeControls = (order: Order) => {
        setSelectedStatuses((prev) =>
            order.id in prev ? prev : { ...prev, [order.id]: order.available_next_statuses[0]?.value || '' },
        )
        setStatusNotes((prev) => (order.id in prev ? prev : { ...prev, [order.id]: order.status_note || '' }))
        setRefundReasons((prev) =>
            order.id in prev ? prev : { ...prev, [order.id]: 'Customer requested refund' },
        )
        setRefundAmounts((prev) => (order.id in prev ? prev : { ...prev, [order.id]: String(order.total_cost) }))
        setReturnReasons((prev) => (order.id in prev ? prev : { ...prev, [order.id]: '' }))
        setReturnDetails((prev) => (order.id in prev ? prev : { ...prev, [order.id]: '' }))
        order.return_requests.forEach((request) => {
            setSelectedReturnStatuses((prev) =>
                request.id in prev ? prev : { ...prev, [request.id]: request.available_next_statuses[0]?.value || '' },
            )
            setReturnStatusNotes((prev) =>
                request.id in prev ? prev : { ...prev, [request.id]: request.status_note || '' },
            )
        })
    }

    const emailForOrder = (orderId: number) => {
        const order = ordersRef.current.find((entry) => entry.id === orderId)
        return order?.email || emailFilterRef.current
    }

    const checkAdmin = async () => {
        try {
            const response = await api.get('/auth/admin/status/')
            setIsAdmin(Boolean(response.data?.authenticated))
        } catch (error) {
            console.error('Failed to check admin status:', error)
            setIsAdmin(false)
        }
    }

    const refreshOrder = async (orderId: number) => {
        const response = await api.get(`/orders/${orderId}/tracking/`, {
            params: { email: emailForOrder(orderId) },
        })
        const updated = response.data as Order
        const next = [...ordersRef.current]
        const index = next.findIndex((order) => order.id === orderId)
        if (index !== -1) {
            next[index] = updated
            setOrders(next)
            initializeControls(updated)
        }
    }

    const loadOrders = async () => {
        if (!isAdminRef.current && !emailFilterRef.current) {
            setOrders([])
            setSelectedOrderId(null)
            setListError('Enter the email you used to place orders, or sign in as admin, to view them.')
            return
        }

        setListError('')
        setLoading(true)
        try {
            const params: Record<string, string> = {}
            if (emailFilterRef.current) {
                params.email = emailFilterRef.current
            }
            const response = await api.get('/orders/', { params })
            const list = response.data as Order[]
            setOrders(list)
            list.forEach(initializeControls)
            if (selectedOrderIdRef.current && !list.some((order) => order.id === selectedOrderIdRef.current)) {
                setSelectedOrderId(null)
            }
        } catch (error: any) {
            console.error('Failed to load orders:', error)
            setOrders([])
            setListError(
                error?.response?.data?.email?.[0] ||
                    error?.response?.data?.detail ||
                    'Failed to load orders.',
            )
        } finally {
            setLoading(false)
        }
    }

    const queryWeChatPaymentStatus = async (orderId: number) => {
        setQueryingPaymentOrderId(orderId)
        setPaymentErrors((prev) => ({ ...prev, [orderId]: '' }))
        try {
            const response = await api.get(`/orders/${orderId}/wechat-pay/status/`, {
                params: { email: emailForOrder(orderId) },
            })
            setPaymentSessions((prev) => ({ ...prev, [orderId]: response.data }))
            if (response.data.status === 'success') {
                await refreshOrder(orderId)
            }
        } catch (error: any) {
            setPaymentErrors((prev) => ({
                ...prev,
                [orderId]: error?.response?.data?.detail || 'Failed to query payment status.',
            }))
            console.error('Failed to query WeChat payment status:', error)
        } finally {
            setQueryingPaymentOrderId(null)
        }
    }

    const createWeChatPayment = async (orderId: number) => {
        setCreatingPaymentOrderId(orderId)
        setPaymentErrors((prev) => ({ ...prev, [orderId]: '' }))
        try {
            const response = await api.post(`/orders/${orderId}/wechat-pay/create/`, {
                email: emailForOrder(orderId),
            })
            setPaymentSessions((prev) => ({ ...prev, [orderId]: response.data }))
        } catch (error: any) {
            setPaymentErrors((prev) => ({
                ...prev,
                [orderId]: error?.response?.data?.detail || 'Failed to create WeChat payment.',
            }))
            console.error('Failed to create WeChat payment session:', error)
        } finally {
            setCreatingPaymentOrderId(null)
        }
    }

    const confirmWeChatPayment = async (orderId: number) => {
        const session = paymentSessions[orderId]
        if (!session?.out_trade_no) {
            setPaymentErrors((prev) => ({ ...prev, [orderId]: 'Please create a payment session first.' }))
            return
        }

        setConfirmingPaymentOrderId(orderId)
        setPaymentErrors((prev) => ({ ...prev, [orderId]: '' }))
        try {
            const response = await api.post(`/orders/${orderId}/wechat-pay/confirm/`, {
                out_trade_no: session.out_trade_no,
                email: emailForOrder(orderId),
            })
            setPaymentSessions((prev) => ({ ...prev, [orderId]: response.data }))
            await refreshOrder(orderId)
        } catch (error: any) {
            setPaymentErrors((prev) => ({
                ...prev,
                [orderId]: error?.response?.data?.detail || 'Failed to confirm WeChat payment.',
            }))
            console.error('Failed to confirm WeChat payment:', error)
        } finally {
            setConfirmingPaymentOrderId(null)
        }
    }

    const queryRefundStatus = async (orderId: number) => {
        setQueryingRefundOrderId(orderId)
        setRefundErrors((prev) => ({ ...prev, [orderId]: '' }))
        try {
            const response = await api.get(`/orders/${orderId}/refund/status/`, {
                params: { email: emailForOrder(orderId) },
            })
            setRefundSessions((prev) => ({ ...prev, [orderId]: response.data }))
            if (response.data.status === 'success') {
                await refreshOrder(orderId)
                await queryWeChatPaymentStatus(orderId)
            }
        } catch (error: any) {
            setRefundErrors((prev) => ({
                ...prev,
                [orderId]: error?.response?.data?.detail || 'Failed to query refund status.',
            }))
            console.error('Failed to query refund status:', error)
        } finally {
            setQueryingRefundOrderId(null)
        }
    }

    const createRefund = async (orderId: number) => {
        setCreatingRefundOrderId(orderId)
        setRefundErrors((prev) => ({ ...prev, [orderId]: '' }))
        try {
            const payload: Record<string, string> = {
                reason: refundReasons[orderId] || 'Customer requested refund',
                email: emailForOrder(orderId),
            }
            const amount = refundAmounts[orderId]
            if (amount) {
                payload.amount = amount
            }
            const response = await api.post(`/orders/${orderId}/refund/create/`, payload)
            setRefundSessions((prev) => ({ ...prev, [orderId]: response.data }))
        } catch (error: any) {
            setRefundErrors((prev) => ({
                ...prev,
                [orderId]: error?.response?.data?.detail || 'Failed to create refund.',
            }))
            console.error('Failed to create refund session:', error)
        } finally {
            setCreatingRefundOrderId(null)
        }
    }

    const confirmRefund = async (orderId: number) => {
        const session = refundSessions[orderId]
        if (!session?.out_refund_no) {
            setRefundErrors((prev) => ({ ...prev, [orderId]: 'Please create a refund session first.' }))
            return
        }

        setConfirmingRefundOrderId(orderId)
        setRefundErrors((prev) => ({ ...prev, [orderId]: '' }))
        try {
            const response = await api.post(`/orders/${orderId}/refund/confirm/`, {
                out_refund_no: session.out_refund_no,
                email: emailForOrder(orderId),
            })
            setRefundSessions((prev) => ({ ...prev, [orderId]: response.data }))
            await refreshOrder(orderId)
            await queryWeChatPaymentStatus(orderId)
        } catch (error: any) {
            setRefundErrors((prev) => ({
                ...prev,
                [orderId]: error?.response?.data?.detail || 'Failed to confirm refund.',
            }))
            console.error('Failed to confirm refund:', error)
        } finally {
            setConfirmingRefundOrderId(null)
        }
    }

    const toggleOrderDetail = async (orderId: number) => {
        if (selectedOrderId === orderId) {
            setSelectedOrderId(null)
            return
        }

        try {
            await refreshOrder(orderId)
            await queryWeChatPaymentStatus(orderId)
            await queryRefundStatus(orderId)
            setSelectedOrderId(orderId)
        } catch (error) {
            console.error('Failed to load order detail:', error)
        }
    }

    const updateOrderStatus = async (orderId: number) => {
        const status = selectedStatuses[orderId]
        if (!status) {
            return
        }

        setUpdatingOrderStatusId(orderId)
        setOrderStatusErrors((prev) => ({ ...prev, [orderId]: '' }))
        try {
            await api.post(`/orders/${orderId}/status/`, {
                status,
                note: statusNotes[orderId] || '',
            })
            await refreshOrder(orderId)
            setSelectedStatuses((prev) => ({
                ...prev,
                [orderId]:
                    ordersRef.current.find((order) => order.id === orderId)?.available_next_statuses[0]?.value || '',
            }))
        } catch (error: any) {
            setOrderStatusErrors((prev) => ({
                ...prev,
                [orderId]:
                    error?.response?.data?.status?.[0] ||
                    error?.response?.data?.detail ||
                    'Failed to update status.',
            }))
            console.error('Failed to update order status:', error)
        } finally {
            setUpdatingOrderStatusId(null)
        }
    }

    const submitReturnRequest = async (orderId: number) => {
        setSubmittingReturnOrderId(orderId)
        setReturnCreateErrors((prev) => ({ ...prev, [orderId]: '' }))
        try {
            await api.post(`/orders/${orderId}/returns/`, {
                reason: returnReasons[orderId] || '',
                details: returnDetails[orderId] || '',
                email: emailForOrder(orderId),
            })
            setReturnReasons((prev) => ({ ...prev, [orderId]: '' }))
            setReturnDetails((prev) => ({ ...prev, [orderId]: '' }))
            await refreshOrder(orderId)
        } catch (error: any) {
            setReturnCreateErrors((prev) => ({
                ...prev,
                [orderId]:
                    error?.response?.data?.reason?.[0] ||
                    error?.response?.data?.detail ||
                    'Failed to request return.',
            }))
            console.error('Failed to request return:', error)
        } finally {
            setSubmittingReturnOrderId(null)
        }
    }

    const updateReturnStatus = async (orderId: number, returnRequestId: number) => {
        const status = selectedReturnStatuses[returnRequestId]
        if (!status) {
            return
        }

        setUpdatingReturnRequestId(returnRequestId)
        setReturnStatusErrors((prev) => ({ ...prev, [returnRequestId]: '' }))
        try {
            await api.post(`/orders/returns/${returnRequestId}/status/`, {
                status,
                note: returnStatusNotes[returnRequestId] || '',
            })
            await refreshOrder(orderId)
            const order = ordersRef.current.find((entry) => entry.id === orderId)
            const request = order?.return_requests.find((entry) => entry.id === returnRequestId)
            setSelectedReturnStatuses((prev) => ({
                ...prev,
                [returnRequestId]: request?.available_next_statuses[0]?.value || '',
            }))
        } catch (error: any) {
            setReturnStatusErrors((prev) => ({
                ...prev,
                [returnRequestId]:
                    error?.response?.data?.status?.[0] ||
                    error?.response?.data?.detail ||
                    'Failed to update return status.',
            }))
            console.error('Failed to update return status:', error)
        } finally {
            setUpdatingReturnRequestId(null)
        }
    }

    useEffect(() => {
        const mount = async () => {
            const queryEmail = searchParams.get('email')
            if (typeof queryEmail === 'string' && queryEmail) {
                setEmailFilter(queryEmail)
            }
            await checkAdmin()
            await loadOrders()
        }
        void mount()
    }, [])

    return (
        <section className="page">
            {/* Header */}
            <div className="flex flex-wrap items-end justify-between gap-4">
                <div>
                    <h2 className="page-title">Orders</h2>
                    <p className="page-subtitle mt-1">Track status, manage payments, refunds and returns.</p>
                </div>
                <form
                    className="flex gap-2"
                    onSubmit={(e) => {
                        e.preventDefault()
                        void loadOrders()
                    }}
                >
                    <input
                        value={emailFilter}
                        onChange={(e) => setEmailFilter(e.target.value)}
                        type="email"
                        placeholder="Filter by email"
                        className="input w-56"
                    />
                    <button className="btn-primary shrink-0">
                        <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
                            <circle cx="11" cy="11" r="6" stroke="currentColor" strokeWidth="1.9" />
                            <path d="M20 20l-3.5-3.5" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
                        </svg>
                        Search
                    </button>
                </form>
            </div>

            {listError ? (
                <p className="alert-error mt-4">{listError}</p>
            ) : isAdmin ? (
                <p className="mt-4">
                    <span className="badge-brand">Admin mode</span>
                    <span className="ml-2 text-xs text-content-muted">
                        Viewing all orders; you can update order and return statuses.
                    </span>
                </p>
            ) : null}

            {loading ? (
                <div className="space-y-4">
                    {[1, 2, 3].map((n) => (
                        <div key={`sk-${n}`} className="card card-body space-y-3">
                            <div className="skeleton h-5 w-1/4"></div>
                            <div className="skeleton h-4 w-1/3"></div>
                        </div>
                    ))}
                </div>
            ) : orders.length === 0 ? (
                <div className="empty-state">
                    <div className="flex h-14 w-14 items-center justify-center rounded-full bg-surface-muted text-content-subtle">
                        <svg viewBox="0 0 24 24" fill="none" className="h-7 w-7">
                            <path
                                d="M6 4h12a1 1 0 0 1 1 1v14l-3-2-2 2-2-2-2 2-2-2-3 2V5a1 1 0 0 1 1-1Z"
                                stroke="currentColor"
                                strokeWidth="1.6"
                                strokeLinejoin="round"
                            />
                            <path d="M9 9h6M9 13h4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
                        </svg>
                    </div>
                    <p className="empty-title">No orders found</p>
                    <p className="empty-text">Once you place an order it will appear here with full tracking.</p>
                    <Link to="/" className="btn-primary mt-2">
                        Browse products
                    </Link>
                </div>
            ) : (
                <div className="space-y-4">
                    {orders.map((order) => (
                        <article key={order.id} className="card overflow-hidden">
                            {/* Summary row */}
                            <div className="flex flex-wrap items-start justify-between gap-4 p-5">
                                <div className="min-w-0">
                                    <div className="flex flex-wrap items-center gap-2">
                                        <h3 className="text-base font-semibold text-content-strong">
                                            Order #{order.id}
                                        </h3>
                                        <span
                                            className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-semibold leading-none ${statusBadgeClass(order.status)}`}
                                        >
                                            {order.status_display}
                                        </span>
                                        {order.paid ? (
                                            <span className="badge-success">Paid</span>
                                        ) : (
                                            <span className="badge-warn">Unpaid</span>
                                        )}
                                    </div>
                                    <p className="mt-1.5 text-sm text-content-muted">
                                        {formatDate(order.created)} · {order.email}
                                    </p>
                                </div>

                                <div className="text-right">
                                    <p className="money text-xl">${order.total_cost}</p>
                                    {order.discount_amount > 0 && (
                                        <p className="mt-0.5 text-xs text-content-muted">
                                            Subtotal ${order.subtotal_cost} · Discount{' '}
                                            <span className="font-medium text-emerald-600">−${order.discount_amount}</span>
                                        </p>
                                    )}
                                    {order.coupon_code && (
                                        <p className="mt-0.5 inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
                                            <svg viewBox="0 0 24 24" fill="none" className="h-3 w-3">
                                                <path
                                                    d="M3 9V6.5A1.5 1.5 0 0 1 4.5 5h15A1.5 1.5 0 0 1 21 6.5V9a3 3 0 0 0 0 6v2.5a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5V15a3 3 0 0 0 0-6Z"
                                                    stroke="currentColor"
                                                    strokeWidth="1.6"
                                                    strokeLinejoin="round"
                                                />
                                            </svg>
                                            {order.coupon_code}
                                        </p>
                                    )}
                                </div>
                            </div>

                            {/* Items preview */}
                            <div className="border-t border-line-subtle px-5 py-3">
                                <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-content-muted">
                                    {order.items.map((item) => (
                                        <span key={item.id} className="inline-flex items-center gap-1.5">
                                            <span className="font-medium text-content-default">{item.product_name}</span>
                                            <span className="text-content-subtle">×{item.quantity}</span>
                                        </span>
                                    ))}
                                </div>
                            </div>

                            {/* Toggle */}
                            <button
                                type="button"
                                className="flex w-full items-center justify-center gap-2 border-t border-line-subtle bg-surface-page/60 px-5 py-3 text-sm font-semibold text-brand-text-hover transition hover:bg-surface-muted"
                                onClick={() => void toggleOrderDetail(order.id)}
                            >
                                {selectedOrderId === order.id ? 'Hide details' : 'View details & tracking'}
                                <svg
                                    viewBox="0 0 24 24"
                                    fill="none"
                                    className={`h-4 w-4 transition-transform${selectedOrderId === order.id ? ' rotate-180' : ''}`}
                                >
                                    <path
                                        d="M6 9l6 6 6-6"
                                        stroke="currentColor"
                                        strokeWidth="2"
                                        strokeLinecap="round"
                                        strokeLinejoin="round"
                                    />
                                </svg>
                            </button>

                            {/* Detail */}
                            {selectedOrderId === order.id && (
                                <div className="space-y-5 border-t border-line-subtle p-5 animate-fade-in">
                                    {/* Status timeline */}
                                    <div>
                                        <p className="card-section-title mb-3">Status Timeline</p>
                                        <ol className="relative space-y-3 border-l-2 border-line-default pl-5">
                                            {order.status_history.map((event) => (
                                                <li key={event.id} className="relative">
                                                    <span className="absolute -left-[1.625rem] top-1 h-3 w-3 rounded-full border-2 border-surface-raised bg-brand-500"></span>
                                                    <div className="flex flex-wrap items-center justify-between gap-2">
                                                        <span className="text-sm font-semibold text-content-default">
                                                            {event.status_display}
                                                        </span>
                                                        <span className="text-xs text-content-muted">
                                                            {formatDate(event.created)}
                                                        </span>
                                                    </div>
                                                    {event.note && (
                                                        <p className="mt-0.5 text-xs text-content-muted">{event.note}</p>
                                                    )}
                                                </li>
                                            ))}
                                        </ol>
                                    </div>

                                    {/* Update status */}
                                    {isAdmin && order.available_next_statuses.length > 0 && (
                                        <div className="surface-muted p-4">
                                            <p className="card-section-title mb-3">Update Order Status</p>
                                            <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                                                <select
                                                    value={selectedStatuses[order.id] ?? ''}
                                                    className="input"
                                                    onChange={(e) => {
                                                        const value = e.target.value
                                                        setSelectedStatuses((prev) => ({ ...prev, [order.id]: value }))
                                                    }}
                                                >
                                                    {order.available_next_statuses.map((option) => (
                                                        <option key={option.value} value={option.value}>
                                                            {option.label}
                                                        </option>
                                                    ))}
                                                </select>
                                                <input
                                                    value={statusNotes[order.id] ?? ''}
                                                    onChange={(e) => {
                                                        const value = e.target.value
                                                        setStatusNotes((prev) => ({ ...prev, [order.id]: value }))
                                                    }}
                                                    type="text"
                                                    placeholder="Status note (optional)"
                                                    className="input sm:col-span-2"
                                                />
                                            </div>
                                            <button
                                                type="button"
                                                className="btn-primary btn-sm mt-3"
                                                disabled={updatingOrderStatusId === order.id || !selectedStatuses[order.id]}
                                                onClick={() => void updateOrderStatus(order.id)}
                                            >
                                                {updatingOrderStatusId === order.id ? 'Updating...' : 'Update Status'}
                                            </button>
                                        </div>
                                    )}

                                    {orderStatusErrors[order.id] && (
                                        <p className="alert-error">{orderStatusErrors[order.id]}</p>
                                    )}

                                    {/* WeChat Pay */}
                                    <div className="surface-muted p-4">
                                        <div className="mb-3 flex items-center gap-2">
                                            <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4 text-emerald-600">
                                                <path
                                                    d="M8.5 4C5 4 2 6.5 2 9.6c0 1.8 1 3.4 2.6 4.5l-.6 2 2.2-1.2c.7.2 1.5.3 2.3.3"
                                                    stroke="currentColor"
                                                    strokeWidth="1.6"
                                                    strokeLinecap="round"
                                                    strokeLinejoin="round"
                                                />
                                                <path
                                                    d="M22 15.4c0-2.6-2.5-4.7-5.6-4.7s-5.6 2.1-5.6 4.7 2.5 4.7 5.6 4.7c.7 0 1.3-.1 1.9-.3l1.9 1-.5-1.7c1.4-.9 2.3-2.2 2.3-3.7Z"
                                                    stroke="currentColor"
                                                    strokeWidth="1.6"
                                                    strokeLinecap="round"
                                                    strokeLinejoin="round"
                                                />
                                            </svg>
                                            <p className="card-section-title !text-content-default">WeChat Pay</p>
                                        </div>

                                        {!canUseWeChatPay(order) ? (
                                            <p className="text-xs text-content-muted">
                                                WeChat payment is only available for pending unpaid orders.
                                            </p>
                                        ) : (
                                            <div className="flex flex-wrap items-center gap-2">
                                                <button
                                                    type="button"
                                                    className="btn-success btn-sm"
                                                    disabled={creatingPaymentOrderId === order.id}
                                                    onClick={() => void createWeChatPayment(order.id)}
                                                >
                                                    {creatingPaymentOrderId === order.id
                                                        ? 'Creating...'
                                                        : 'Create WeChat Payment'}
                                                </button>
                                                <button
                                                    type="button"
                                                    className="btn-dark btn-sm"
                                                    disabled={queryingPaymentOrderId === order.id}
                                                    onClick={() => void queryWeChatPaymentStatus(order.id)}
                                                >
                                                    {queryingPaymentOrderId === order.id
                                                        ? 'Querying...'
                                                        : 'Query Payment Status'}
                                                </button>
                                                <button
                                                    type="button"
                                                    className="btn-primary btn-sm"
                                                    disabled={
                                                        confirmingPaymentOrderId === order.id ||
                                                        !paymentSessions[order.id]?.out_trade_no
                                                    }
                                                    onClick={() => void confirmWeChatPayment(order.id)}
                                                >
                                                    {confirmingPaymentOrderId === order.id
                                                        ? 'Confirming...'
                                                        : 'Mock Confirm Paid'}
                                                </button>
                                            </div>
                                        )}

                                        {paymentSessions[order.id] && (
                                            <div className="mt-3 space-y-1.5 rounded-control border border-line-default bg-surface-raised p-3 text-xs">
                                                <p className="flex items-center gap-2">
                                                    <span className="font-medium text-content-muted">Status:</span>
                                                    <span
                                                        className={`inline-flex items-center rounded-full px-2 py-0.5 font-semibold ${paymentStatusBadgeClass(paymentSessions[order.id]!.status)}`}
                                                    >
                                                        {paymentStatusLabel(paymentSessions[order.id]!.status)}
                                                    </span>
                                                </p>
                                                {paymentSessions[order.id]!.out_trade_no && (
                                                    <p>
                                                        <span className="font-medium text-content-muted">
                                                            Out Trade No:
                                                        </span>
                                                        <span className="font-mono text-content-default">
                                                            {paymentSessions[order.id]!.out_trade_no}
                                                        </span>
                                                    </p>
                                                )}
                                                {paymentSessions[order.id]!.prepay_id && (
                                                    <p>
                                                        <span className="font-medium text-content-muted">Prepay ID:</span>
                                                        <span className="font-mono text-content-default">
                                                            {paymentSessions[order.id]!.prepay_id}
                                                        </span>
                                                    </p>
                                                )}
                                                {paymentSessions[order.id]!.amount !== undefined && (
                                                    <p>
                                                        <span className="font-medium text-content-muted">Amount:</span>{' '}
                                                        {paymentSessions[order.id]!.amount}{' '}
                                                        {paymentSessions[order.id]!.currency || 'CNY'}
                                                    </p>
                                                )}
                                                {paymentSessions[order.id]!.expires_at && (
                                                    <p>
                                                        <span className="font-medium text-content-muted">Expires At:</span>{' '}
                                                        {formatDate(paymentSessions[order.id]!.expires_at as string)}
                                                    </p>
                                                )}
                                                {paymentSessions[order.id]!.paid_at && (
                                                    <p>
                                                        <span className="font-medium text-content-muted">Paid At:</span>{' '}
                                                        {formatDate(paymentSessions[order.id]!.paid_at as string)}
                                                    </p>
                                                )}
                                                {paymentSessions[order.id]!.detail && (
                                                    <p className="text-content-muted">{paymentSessions[order.id]!.detail}</p>
                                                )}
                                                {paymentSessions[order.id]!.code_url && (
                                                    <a
                                                        href={paymentSessions[order.id]!.code_url}
                                                        target="_blank"
                                                        rel="noopener noreferrer"
                                                        className="link inline-flex items-center gap-1"
                                                    >
                                                        Open WeChat Pay URL
                                                        <svg viewBox="0 0 24 24" fill="none" className="h-3 w-3">
                                                            <path
                                                                d="M14 5h5v5M19 5l-8 8"
                                                                stroke="currentColor"
                                                                strokeWidth="1.8"
                                                                strokeLinecap="round"
                                                                strokeLinejoin="round"
                                                            />
                                                        </svg>
                                                    </a>
                                                )}
                                            </div>
                                        )}
                                        {paymentErrors[order.id] && (
                                            <p className="alert-error mt-3">{paymentErrors[order.id]}</p>
                                        )}
                                    </div>

                                    {/* Refund */}
                                    <div className="surface-muted p-4">
                                        <p className="card-section-title mb-3 !text-content-default">Refund</p>
                                        {!canUseRefund(order) ? (
                                            <p className="text-xs text-content-muted">
                                                Refund is only available for paid orders.
                                            </p>
                                        ) : (
                                            <div className="space-y-2">
                                                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                                                    <input
                                                        value={refundReasons[order.id] ?? ''}
                                                        onChange={(e) => {
                                                            const value = e.target.value
                                                            setRefundReasons((prev) => ({ ...prev, [order.id]: value }))
                                                        }}
                                                        type="text"
                                                        maxLength={255}
                                                        placeholder="Refund reason"
                                                        className="input"
                                                    />
                                                    <input
                                                        value={refundAmounts[order.id] ?? ''}
                                                        onChange={(e) => {
                                                            const value = e.target.value
                                                            setRefundAmounts((prev) => ({ ...prev, [order.id]: value }))
                                                        }}
                                                        type="number"
                                                        min="0.01"
                                                        step="0.01"
                                                        placeholder="Refund amount"
                                                        className="input"
                                                    />
                                                </div>
                                                <div className="flex flex-wrap items-center gap-2">
                                                    <button
                                                        type="button"
                                                        className="btn-amber btn-sm"
                                                        disabled={creatingRefundOrderId === order.id}
                                                        onClick={() => void createRefund(order.id)}
                                                    >
                                                        {creatingRefundOrderId === order.id ? 'Creating...' : 'Create Refund'}
                                                    </button>
                                                    <button
                                                        type="button"
                                                        className="btn-dark btn-sm"
                                                        disabled={queryingRefundOrderId === order.id}
                                                        onClick={() => void queryRefundStatus(order.id)}
                                                    >
                                                        {queryingRefundOrderId === order.id
                                                            ? 'Querying...'
                                                            : 'Query Refund Status'}
                                                    </button>
                                                    <button
                                                        type="button"
                                                        className="btn-danger btn-sm"
                                                        disabled={
                                                            confirmingRefundOrderId === order.id ||
                                                            !refundSessions[order.id]?.out_refund_no
                                                        }
                                                        onClick={() => void confirmRefund(order.id)}
                                                    >
                                                        {confirmingRefundOrderId === order.id
                                                            ? 'Confirming...'
                                                            : 'Mock Confirm Refund'}
                                                    </button>
                                                </div>
                                            </div>
                                        )}

                                        {refundSessions[order.id] && (
                                            <div className="mt-3 space-y-1.5 rounded-control border border-line-default bg-surface-raised p-3 text-xs">
                                                <p className="flex items-center gap-2">
                                                    <span className="font-medium text-content-muted">Status:</span>
                                                    <span
                                                        className={`inline-flex items-center rounded-full px-2 py-0.5 font-semibold ${refundStatusBadgeClass(refundSessions[order.id]!.status)}`}
                                                    >
                                                        {refundStatusLabel(refundSessions[order.id]!.status)}
                                                    </span>
                                                </p>
                                                {refundSessions[order.id]!.out_refund_no && (
                                                    <p>
                                                        <span className="font-medium text-content-muted">
                                                            Out Refund No:
                                                        </span>
                                                        <span className="font-mono text-content-default">
                                                            {refundSessions[order.id]!.out_refund_no}
                                                        </span>
                                                    </p>
                                                )}
                                                {refundSessions[order.id]!.out_trade_no && (
                                                    <p>
                                                        <span className="font-medium text-content-muted">
                                                            Out Trade No:
                                                        </span>
                                                        <span className="font-mono text-content-default">
                                                            {refundSessions[order.id]!.out_trade_no}
                                                        </span>
                                                    </p>
                                                )}
                                                {refundSessions[order.id]!.amount !== undefined && (
                                                    <p>
                                                        <span className="font-medium text-content-muted">Amount:</span>{' '}
                                                        {refundSessions[order.id]!.amount}{' '}
                                                        {refundSessions[order.id]!.currency || 'CNY'}
                                                    </p>
                                                )}
                                                {refundSessions[order.id]!.reason && (
                                                    <p>
                                                        <span className="font-medium text-content-muted">Reason:</span>{' '}
                                                        {refundSessions[order.id]!.reason}
                                                    </p>
                                                )}
                                                {refundSessions[order.id]!.refunded_at && (
                                                    <p>
                                                        <span className="font-medium text-content-muted">
                                                            Refunded At:
                                                        </span>{' '}
                                                        {formatDate(refundSessions[order.id]!.refunded_at as string)}
                                                    </p>
                                                )}
                                                {refundSessions[order.id]!.detail && (
                                                    <p className="text-content-muted">{refundSessions[order.id]!.detail}</p>
                                                )}
                                            </div>
                                        )}
                                        {refundErrors[order.id] && <p className="alert-error mt-3">{refundErrors[order.id]}</p>}
                                    </div>

                                    {/* Returns */}
                                    <div className="surface-muted p-4">
                                        <p className="card-section-title mb-3 !text-content-default">Return Management</p>
                                        {canRequestReturn(order) ? (
                                            <form
                                                className="space-y-2"
                                                onSubmit={(e) => {
                                                    e.preventDefault()
                                                    void submitReturnRequest(order.id)
                                                }}
                                            >
                                                <input
                                                    value={returnReasons[order.id] ?? ''}
                                                    onChange={(e) => {
                                                        const value = e.target.value
                                                        setReturnReasons((prev) => ({ ...prev, [order.id]: value }))
                                                    }}
                                                    type="text"
                                                    required
                                                    maxLength={255}
                                                    placeholder="Return reason (required)"
                                                    className="input"
                                                />
                                                <textarea
                                                    value={returnDetails[order.id] ?? ''}
                                                    onChange={(e) => {
                                                        const value = e.target.value
                                                        setReturnDetails((prev) => ({ ...prev, [order.id]: value }))
                                                    }}
                                                    rows={3}
                                                    maxLength={2000}
                                                    placeholder="Return details (optional)"
                                                    className="input resize-y"
                                                ></textarea>
                                                <button className="btn-primary btn-sm" disabled={submittingReturnOrderId === order.id}>
                                                    {submittingReturnOrderId === order.id ? 'Submitting...' : 'Request Return'}
                                                </button>
                                            </form>
                                        ) : order.status !== 'delivered' ? (
                                            <p className="text-xs text-content-muted">
                                                Returns can only be requested after the order is delivered.
                                            </p>
                                        ) : (
                                            <p className="text-xs text-content-muted">
                                                There is an active return request for this order.
                                            </p>
                                        )}
                                        {returnCreateErrors[order.id] && (
                                            <p className="alert-error mt-3">{returnCreateErrors[order.id]}</p>
                                        )}
                                    </div>

                                    {/* Return requests */}
                                    {order.return_requests.length > 0 && (
                                        <div className="space-y-3">
                                            <p className="card-section-title">Return Requests</p>
                                            {order.return_requests.map((request) => (
                                                <article
                                                    key={request.id}
                                                    className="space-y-3 rounded-control border border-line-default p-4"
                                                >
                                                    <div className="flex flex-wrap items-center justify-between gap-2">
                                                        <p className="font-semibold text-content-strong">
                                                            Return #{request.id}
                                                        </p>
                                                        <span
                                                            className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-semibold leading-none ${returnStatusBadgeClass(request.status)}`}
                                                        >
                                                            {request.status_display}
                                                        </span>
                                                    </div>
                                                    <p className="text-sm">
                                                        <span className="font-medium text-content-muted">Reason:</span>{' '}
                                                        {request.reason}
                                                    </p>
                                                    {request.details && (
                                                        <p className="text-sm text-content-default">{request.details}</p>
                                                    )}
                                                    <p className="text-xs text-content-muted">
                                                        Requested: {formatDate(request.requested_at)}
                                                    </p>

                                                    <ol className="space-y-1">
                                                        {request.status_history.map((event) => (
                                                            <li key={event.id} className="text-xs text-content-muted">
                                                                {formatDate(event.created)} · {event.status_display}
                                                                {event.note && <span> · {event.note}</span>}
                                                            </li>
                                                        ))}
                                                    </ol>

                                                    {isAdmin && request.available_next_statuses.length > 0 && (
                                                        <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                                                            <select
                                                                value={selectedReturnStatuses[request.id] ?? ''}
                                                                className="input"
                                                                onChange={(e) => {
                                                                    const value = e.target.value
                                                                    setSelectedReturnStatuses((prev) => ({
                                                                        ...prev,
                                                                        [request.id]: value,
                                                                    }))
                                                                }}
                                                            >
                                                                {request.available_next_statuses.map((option) => (
                                                                    <option key={option.value} value={option.value}>
                                                                        {option.label}
                                                                    </option>
                                                                ))}
                                                            </select>
                                                            <input
                                                                value={returnStatusNotes[request.id] ?? ''}
                                                                onChange={(e) => {
                                                                    const value = e.target.value
                                                                    setReturnStatusNotes((prev) => ({
                                                                        ...prev,
                                                                        [request.id]: value,
                                                                    }))
                                                                }}
                                                                type="text"
                                                                placeholder="Return note (optional)"
                                                                className="input sm:col-span-2"
                                                            />
                                                            <button
                                                                type="button"
                                                                className="btn-primary btn-sm sm:col-span-3"
                                                                disabled={
                                                                    updatingReturnRequestId === request.id ||
                                                                    !selectedReturnStatuses[request.id]
                                                                }
                                                                onClick={() => void updateReturnStatus(order.id, request.id)}
                                                            >
                                                                {updatingReturnRequestId === request.id
                                                                    ? 'Updating...'
                                                                    : 'Update Return Status'}
                                                            </button>
                                                        </div>
                                                    )}

                                                    {returnStatusErrors[request.id] && (
                                                        <p className="alert-error">{returnStatusErrors[request.id]}</p>
                                                    )}
                                                </article>
                                            ))}
                                        </div>
                                    )}

                                    {/* Line items */}
                                    <div className="divider pt-4">
                                        {order.items.map((item) => (
                                            <div key={item.id} className="flex justify-between py-1 text-sm">
                                                <span className="text-content-muted">
                                                    {item.product_name}{' '}
                                                    <span className="text-content-subtle">×{item.quantity}</span>
                                                </span>
                                                <span className="font-semibold tabular-nums text-content-default">
                                                    ${item.total_price}
                                                </span>
                                            </div>
                                        ))}
                                    </div>
                                </div>
                            )}
                        </article>
                    ))}
                </div>
            )}
        </section>
    )
}
