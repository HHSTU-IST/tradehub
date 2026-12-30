import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import api from '@/api'

interface Coupon {
    id: number
    code: string
    discount_type: 'percent' | 'fixed'
    discount_value: string | number
    min_order_amount: string | number
    active: boolean
    valid_from: string | null
    valid_to: string | null
    usage_limit: number | null
    used_count: number
    created: string
    updated: string
}

interface CouponForm {
    code: string
    discount_type: 'percent' | 'fixed'
    /** `number` inputs mirror Vue's `.number` modifier: an unparsable value stays as ''. */
    discount_value: number | ''
    min_order_amount: number | ''
    active: boolean
    valid_from: string
    valid_to: string
    usage_limit: number | '' | null | undefined
}

const emptyForm = (): CouponForm => ({
    code: '',
    discount_type: 'percent',
    discount_value: 10,
    min_order_amount: 0,
    active: true,
    valid_from: '',
    valid_to: '',
    usage_limit: null,
})

/** Mirrors Vue's `v-model.number`: unparsable input (e.g. a cleared field) stays empty. */
const parseInputNumber = (value: string): number | '' => {
    const parsed = Number.parseFloat(value)
    return Number.isNaN(parsed) ? '' : parsed
}

const mapServerError = (error: any) => {
    const data = error?.response?.data || {}
    return (
        data.detail ||
        data.code?.[0] ||
        data.discount_value?.[0] ||
        data.valid_to?.[0] ||
        'Request failed.'
    )
}

const toLocalDatetimeInput = (value: string | null) => {
    if (!value) {
        return ''
    }
    const date = new Date(value)
    if (Number.isNaN(date.getTime())) {
        return ''
    }
    const pad = (num: number) => String(num).padStart(2, '0')
    const year = date.getFullYear()
    const month = pad(date.getMonth() + 1)
    const day = pad(date.getDate())
    const hours = pad(date.getHours())
    const minutes = pad(date.getMinutes())
    return `${year}-${month}-${day}T${hours}:${minutes}`
}

const toServerDatetime = (value: string) => (value ? value : null)

const toNumber = (value: string | number | null) => {
    if (value === null) {
        return 0
    }
    return Number(value)
}

const formatMoney = (value: string | number | null) => toNumber(value).toFixed(2)

const formatDiscount = (discountType: 'percent' | 'fixed', discountValue: string | number) => {
    if (discountType === 'percent') {
        return `${toNumber(discountValue).toFixed(2)}%`
    }
    return `$${toNumber(discountValue).toFixed(2)}`
}

const formatDate = (value: string | null) => {
    if (!value) {
        return 'N/A'
    }
    const date = new Date(value)
    if (Number.isNaN(date.getTime())) {
        return value
    }
    return date.toLocaleString()
}

const toPayload = (form: CouponForm) => ({
    code: form.code.trim().toUpperCase(),
    discount_type: form.discount_type,
    discount_value: Number(form.discount_value),
    min_order_amount: Number(form.min_order_amount),
    active: form.active,
    valid_from: toServerDatetime(form.valid_from),
    valid_to: toServerDatetime(form.valid_to),
    usage_limit:
        form.usage_limit === null || form.usage_limit === undefined || Number(form.usage_limit) <= 0
            ? null
            : Number(form.usage_limit),
})

export default function Coupons() {
    const [loading, setLoading] = useState(false)
    const [creating, setCreating] = useState(false)
    const [updatingId, setUpdatingId] = useState<number | null>(null)
    const [adminAuthenticated, setAdminAuthenticated] = useState(false)
    const [coupons, setCoupons] = useState<Coupon[]>([])
    const [editingId, setEditingId] = useState<number | null>(null)
    const [errorMessage, setErrorMessage] = useState('')
    const [successMessage, setSuccessMessage] = useState('')

    const [createForm, setCreateForm] = useState<CouponForm>(emptyForm())
    const [editForm, setEditForm] = useState<CouponForm>(emptyForm())

    const clearMessages = () => {
        setErrorMessage('')
        setSuccessMessage('')
    }

    const loadAdminStatus = async () => {
        try {
            const response = await api.get('/auth/admin/status/')
            setAdminAuthenticated(Boolean(response.data?.authenticated))
        } catch {
            setAdminAuthenticated(false)
        }
    }

    const loadCoupons = async () => {
        setLoading(true)
        clearMessages()
        try {
            const response = await api.get('/orders/coupons/')
            setCoupons(response.data || [])
        } catch (error: any) {
            setCoupons([])
            setErrorMessage(mapServerError(error))
        } finally {
            setLoading(false)
        }
    }

    const reloadPageData = async () => {
        await loadAdminStatus()
        await loadCoupons()
    }

    const resetCreateForm = () => {
        setCreateForm(emptyForm())
    }

    const createCoupon = async () => {
        if (!adminAuthenticated) {
            setErrorMessage('Admin login required.')
            return
        }

        setCreating(true)
        clearMessages()
        try {
            await api.post('/orders/coupons/create/', toPayload(createForm))
            setSuccessMessage('Coupon created successfully.')
            resetCreateForm()
            await loadCoupons()
        } catch (error: any) {
            setErrorMessage(mapServerError(error))
        } finally {
            setCreating(false)
        }
    }

    const startEdit = (coupon: Coupon) => {
        setEditingId(coupon.id)
        setEditForm({
            code: coupon.code,
            discount_type: coupon.discount_type,
            discount_value: toNumber(coupon.discount_value),
            min_order_amount: toNumber(coupon.min_order_amount),
            active: coupon.active,
            valid_from: toLocalDatetimeInput(coupon.valid_from),
            valid_to: toLocalDatetimeInput(coupon.valid_to),
            usage_limit: coupon.usage_limit,
        })
        clearMessages()
    }

    const cancelEdit = () => {
        setEditingId(null)
    }

    const updateCoupon = async (couponId: number) => {
        if (!adminAuthenticated) {
            setErrorMessage('Admin login required.')
            return
        }

        setUpdatingId(couponId)
        clearMessages()
        try {
            await api.post(`/orders/coupons/${couponId}/update/`, toPayload(editForm))
            setSuccessMessage('Coupon updated successfully.')
            setEditingId(null)
            await loadCoupons()
        } catch (error: any) {
            setErrorMessage(mapServerError(error))
        } finally {
            setUpdatingId(null)
        }
    }

    useEffect(() => {
        void reloadPageData()
    }, [])

    return (
        <section className="page mx-auto max-w-5xl">
            <div className="flex flex-wrap items-end justify-between gap-4">
                <div>
                    <h2 className="page-title">Coupon Management</h2>
                    <p className="page-subtitle mt-1">Create and track discount coupons for your storefront.</p>
                </div>
                <button type="button" className="btn-secondary btn-sm" disabled={loading} onClick={() => void reloadPageData()}>
                    <svg viewBox="0 0 24 24" fill="none" className={`h-4 w-4${loading ? ' animate-spin' : ''}`}>
                        <path d="M20 11a8 8 0 1 0-1.6 5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                        <path
                            d="M20 5v6h-6"
                            stroke="currentColor"
                            strokeWidth="1.8"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                        />
                    </svg>
                    {loading ? 'Loading...' : 'Refresh'}
                </button>
            </div>

            <div
                className={`alert ${
                    adminAuthenticated
                        ? 'border-status-success-line bg-status-success-tint text-status-success-fg'
                        : 'border-status-info-line bg-status-info-tint text-status-info-fg'
                }`}
            >
                {adminAuthenticated ? (
                    <span>You are signed in as admin — you can create and update coupons.</span>
                ) : (
                    <span>
                        You are viewing in read-only mode.{' '}
                        <Link to="/admin-login" className="link">
                            Sign in as admin
                        </Link>{' '}
                        to manage coupons.
                    </span>
                )}
            </div>

            {errorMessage && <p className="alert-error">{errorMessage}</p>}
            {successMessage && <p className="alert-success">{successMessage}</p>}

            {/* Create */}
            {adminAuthenticated && (
                <form
                    className="card"
                    onSubmit={(e) => {
                        e.preventDefault()
                        void createCoupon()
                    }}
                >
                    <div className="card-body">
                        <h3 className="mb-4 text-lg font-semibold text-content-strong">Create Coupon</h3>
                        <div className="space-y-4">
                            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                                <div>
                                    <label className="label">Coupon code</label>
                                    <input
                                        value={createForm.code}
                                        onChange={(e) =>
                                            setCreateForm((prev) => ({ ...prev, code: e.target.value.trim() }))
                                        }
                                        required
                                        maxLength={32}
                                        type="text"
                                        placeholder="SAVE20"
                                        className="input uppercase"
                                    />
                                </div>
                                <div>
                                    <label className="label">Discount type</label>
                                    <select
                                        value={createForm.discount_type}
                                        onChange={(e) =>
                                            setCreateForm((prev) => ({
                                                ...prev,
                                                discount_type: e.target.value as CouponForm['discount_type'],
                                            }))
                                        }
                                        className="input"
                                    >
                                        <option value="percent">Percent</option>
                                        <option value="fixed">Fixed Amount</option>
                                    </select>
                                </div>
                            </div>

                            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                                <div>
                                    <label className="label">Discount value</label>
                                    <input
                                        value={createForm.discount_value}
                                        onChange={(e) =>
                                            setCreateForm((prev) => ({ ...prev, discount_value: parseInputNumber(e.target.value) }))
                                        }
                                        required
                                        type="number"
                                        min="0.01"
                                        step="0.01"
                                        placeholder="10"
                                        className="input"
                                    />
                                </div>
                                <div>
                                    <label className="label">Min order amount</label>
                                    <input
                                        value={createForm.min_order_amount}
                                        onChange={(e) =>
                                            setCreateForm((prev) => ({
                                                ...prev,
                                                min_order_amount: parseInputNumber(e.target.value),
                                            }))
                                        }
                                        required
                                        type="number"
                                        min="0"
                                        step="0.01"
                                        placeholder="0"
                                        className="input"
                                    />
                                </div>
                                <div>
                                    <label className="label">Usage limit</label>
                                    <input
                                        value={createForm.usage_limit ?? ''}
                                        onChange={(e) =>
                                            setCreateForm((prev) => ({ ...prev, usage_limit: parseInputNumber(e.target.value) }))
                                        }
                                        type="number"
                                        min="1"
                                        step="1"
                                        placeholder="Unlimited"
                                        className="input"
                                    />
                                </div>
                            </div>

                            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                                <div>
                                    <label className="label">Valid from</label>
                                    <input
                                        value={createForm.valid_from}
                                        onChange={(e) => setCreateForm((prev) => ({ ...prev, valid_from: e.target.value }))}
                                        type="datetime-local"
                                        className="input"
                                    />
                                </div>
                                <div>
                                    <label className="label">Valid to</label>
                                    <input
                                        value={createForm.valid_to}
                                        onChange={(e) => setCreateForm((prev) => ({ ...prev, valid_to: e.target.value }))}
                                        type="datetime-local"
                                        className="input"
                                    />
                                </div>
                            </div>

                            <label className="checkbox-row cursor-pointer">
                                <input
                                    checked={createForm.active}
                                    onChange={(e) => setCreateForm((prev) => ({ ...prev, active: e.target.checked }))}
                                    type="checkbox"
                                />
                                Active coupon
                            </label>

                            <button type="submit" disabled={creating} className="btn-primary btn-block">
                                {creating ? 'Creating...' : 'Create Coupon'}
                            </button>
                        </div>
                    </div>
                </form>
            )}

            {coupons.length === 0 ? (
                /* Empty */
                <div className="empty-state">
                    <div className="flex h-14 w-14 items-center justify-center rounded-full bg-surface-muted text-content-subtle">
                        <svg viewBox="0 0 24 24" fill="none" className="h-7 w-7">
                            <path
                                d="M3 9V6.5A1.5 1.5 0 0 1 4.5 5h15A1.5 1.5 0 0 1 21 6.5V9a3 3 0 0 0 0 6v2.5a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5V15a3 3 0 0 0 0-6Z"
                                stroke="currentColor"
                                strokeWidth="1.6"
                                strokeLinejoin="round"
                            />
                        </svg>
                    </div>
                    <p className="empty-title">No coupons found</p>
                    <p className="empty-text">Create your first coupon to start offering discounts.</p>
                </div>
            ) : (
                /* List */
                <div className="space-y-4">
                    {coupons.map((coupon) => (
                        <article key={coupon.id} className="card overflow-hidden">
                            <div className="flex flex-wrap items-start justify-between gap-4 p-5">
                                <div className="flex items-start gap-4">
                                    <span
                                        className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-control ${
                                            coupon.active ? 'bg-selected-bg text-selected-fg' : 'bg-surface-muted text-content-subtle'
                                        }`}
                                    >
                                        <svg viewBox="0 0 24 24" fill="none" className="h-6 w-6">
                                            <path
                                                d="M3 9V6.5A1.5 1.5 0 0 1 4.5 5h15A1.5 1.5 0 0 1 21 6.5V9a3 3 0 0 0 0 6v2.5a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5V15a3 3 0 0 0 0-6Z"
                                                stroke="currentColor"
                                                strokeWidth="1.6"
                                                strokeLinejoin="round"
                                            />
                                            <path d="M12 8v8" stroke="currentColor" strokeWidth="1.6" strokeDasharray="2 2" />
                                        </svg>
                                    </span>
                                    <div>
                                        <div className="flex flex-wrap items-center gap-2">
                                            <p className="font-mono text-lg font-bold tracking-tight text-content-strong">
                                                {coupon.code}
                                            </p>
                                            <span className={coupon.active ? 'badge-success' : 'badge-neutral'}>
                                                {coupon.active ? 'Active' : 'Inactive'}
                                            </span>
                                        </div>
                                        <p className="mt-1 text-sm text-content-muted">
                                            <span className="font-semibold text-content-default">
                                                {formatDiscount(coupon.discount_type, coupon.discount_value)}
                                            </span>
                                            {' off · Min order $'}
                                            {formatMoney(coupon.min_order_amount)}
                                        </p>
                                    </div>
                                </div>

                                {adminAuthenticated && (
                                    <button type="button" className="btn-amber btn-sm" onClick={() => startEdit(coupon)}>
                                        <svg viewBox="0 0 24 24" fill="none" className="h-3.5 w-3.5">
                                            <path
                                                d="M4 20h4l10-10-4-4L4 16v4Z"
                                                stroke="currentColor"
                                                strokeWidth="1.8"
                                                strokeLinejoin="round"
                                            />
                                            <path d="M13.5 6.5l4 4" stroke="currentColor" strokeWidth="1.8" />
                                        </svg>
                                        Edit
                                    </button>
                                )}
                            </div>

                            <dl className="grid grid-cols-2 gap-x-4 gap-y-2 border-t border-line-subtle px-5 py-3 text-xs sm:grid-cols-4">
                                <div>
                                    <dt className="text-content-muted">Usage</dt>
                                    <dd className="mt-0.5 font-semibold text-content-default">
                                        {coupon.used_count} / {coupon.usage_limit ?? '∞'}
                                    </dd>
                                </div>
                                <div>
                                    <dt className="text-content-muted">Valid from</dt>
                                    <dd className="mt-0.5 font-medium text-content-default">{formatDate(coupon.valid_from)}</dd>
                                </div>
                                <div>
                                    <dt className="text-content-muted">Valid to</dt>
                                    <dd className="mt-0.5 font-medium text-content-default">{formatDate(coupon.valid_to)}</dd>
                                </div>
                                <div>
                                    <dt className="text-content-muted">Updated</dt>
                                    <dd className="mt-0.5 font-medium text-content-default">{formatDate(coupon.updated)}</dd>
                                </div>
                            </dl>

                            {editingId === coupon.id && (
                                <form
                                    className="space-y-4 border-t border-line-default bg-surface-page p-5"
                                    onSubmit={(e) => {
                                        e.preventDefault()
                                        void updateCoupon(coupon.id)
                                    }}
                                >
                                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                                        <div>
                                            <label className="label">Coupon code</label>
                                            <input
                                                value={editForm.code}
                                                onChange={(e) =>
                                                    setEditForm((prev) => ({ ...prev, code: e.target.value.trim() }))
                                                }
                                                required
                                                maxLength={32}
                                                type="text"
                                                className="input uppercase"
                                            />
                                        </div>
                                        <div>
                                            <label className="label">Discount type</label>
                                            <select
                                                value={editForm.discount_type}
                                                onChange={(e) =>
                                                    setEditForm((prev) => ({
                                                        ...prev,
                                                        discount_type: e.target.value as CouponForm['discount_type'],
                                                    }))
                                                }
                                                className="input"
                                            >
                                                <option value="percent">Percent</option>
                                                <option value="fixed">Fixed Amount</option>
                                            </select>
                                        </div>
                                    </div>

                                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                                        <div>
                                            <label className="label">Discount value</label>
                                            <input
                                                value={editForm.discount_value}
                                                onChange={(e) =>
                                                    setEditForm((prev) => ({
                                                        ...prev,
                                                        discount_value: parseInputNumber(e.target.value),
                                                    }))
                                                }
                                                required
                                                type="number"
                                                min="0.01"
                                                step="0.01"
                                                className="input"
                                            />
                                        </div>
                                        <div>
                                            <label className="label">Min order amount</label>
                                            <input
                                                value={editForm.min_order_amount}
                                                onChange={(e) =>
                                                    setEditForm((prev) => ({
                                                        ...prev,
                                                        min_order_amount: parseInputNumber(e.target.value),
                                                    }))
                                                }
                                                required
                                                type="number"
                                                min="0"
                                                step="0.01"
                                                className="input"
                                            />
                                        </div>
                                        <div>
                                            <label className="label">Usage limit</label>
                                            <input
                                                value={editForm.usage_limit ?? ''}
                                                onChange={(e) =>
                                                    setEditForm((prev) => ({
                                                        ...prev,
                                                        usage_limit: parseInputNumber(e.target.value),
                                                    }))
                                                }
                                                type="number"
                                                min="1"
                                                step="1"
                                                placeholder="Unlimited"
                                                className="input"
                                            />
                                        </div>
                                    </div>

                                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                                        <div>
                                            <label className="label">Valid from</label>
                                            <input
                                                value={editForm.valid_from}
                                                onChange={(e) =>
                                                    setEditForm((prev) => ({ ...prev, valid_from: e.target.value }))
                                                }
                                                type="datetime-local"
                                                className="input"
                                            />
                                        </div>
                                        <div>
                                            <label className="label">Valid to</label>
                                            <input
                                                value={editForm.valid_to}
                                                onChange={(e) => setEditForm((prev) => ({ ...prev, valid_to: e.target.value }))}
                                                type="datetime-local"
                                                className="input"
                                            />
                                        </div>
                                    </div>

                                    <label className="checkbox-row cursor-pointer">
                                        <input
                                            checked={editForm.active}
                                            onChange={(e) => setEditForm((prev) => ({ ...prev, active: e.target.checked }))}
                                            type="checkbox"
                                        />
                                        Active coupon
                                    </label>

                                    <div className="flex gap-2">
                                        <button type="submit" disabled={updatingId === coupon.id} className="btn-primary btn-sm">
                                            {updatingId === coupon.id ? 'Saving...' : 'Save changes'}
                                        </button>
                                        <button type="button" className="btn-secondary btn-sm" onClick={cancelEdit}>
                                            Cancel
                                        </button>
                                    </div>
                                </form>
                            )}
                        </article>
                    ))}
                </div>
            )}
        </section>
    )
}
