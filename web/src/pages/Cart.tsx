import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import api from '@/api'
import { cartTotal, useCart, useCartCount, type CartItem } from '@/stores/cart'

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

const formatMoney = (value: number) => value.toFixed(2)

function Cart() {
    const navigate = useNavigate()
    const items = useCart((s) => s.items)
    const count = useCartCount()
    const setItems = useCart((s) => s.setItems)
    const storeIncreaseQuantity = useCart((s) => s.increaseQuantity)
    const storeDecreaseQuantity = useCart((s) => s.decreaseQuantity)
    const storeRemoveItem = useCart((s) => s.removeItem)
    const clearCart = useCart((s) => s.clearCart)

    const [loading, setLoading] = useState(false)
    const [showCheckout, setShowCheckout] = useState(false)
    const [submittingOrder, setSubmittingOrder] = useState(false)
    const [checkoutError, setCheckoutError] = useState('')
    const [couponCodeInput, setCouponCodeInput] = useState('')
    const [couponApplying, setCouponApplying] = useState(false)
    const [couponError, setCouponError] = useState('')
    const [couponSuccess, setCouponSuccess] = useState('')
    const [appliedCoupon, setAppliedCoupon] = useState<AppliedCoupon | null>(null)

    const [checkoutForm, setCheckoutForm] = useState<CheckoutForm>({
        first_name: 'John',
        last_name: 'Doe',
        email: 'john@example.com',
        address: '123 Main St',
        postal_code: '12345',
        city: 'New York',
    })

    const subtotal = Number(cartTotal(items))
    const discountAmount = appliedCoupon?.discount_amount ?? 0
    const payableTotal = Math.max(subtotal - discountAmount, 0)

    const setCheckoutField = (key: keyof CheckoutForm, value: string) =>
        setCheckoutForm((form) => ({ ...form, [key]: value }))

    const clearCouponMessages = () => {
        setCouponError('')
        setCouponSuccess('')
    }

    const syncCartStore = (apiItems: any[]) => {
        setItems(
            apiItems.map((item: any) => ({
                id: item.id,
                name: item.name,
                price: item.price,
                image: item.image,
                quantity: item.quantity,
            })),
        )
    }

    const validateCouponCode = async (code: string) => {
        // Read the cart total from the store at call time (equivalent of Vue's computed
        // `subtotal`, which reflects quantity mutations made earlier in the same handler).
        const currentSubtotal = Number(cartTotal(useCart.getState().items))
        const response = await api.post('/orders/coupons/validate/', {
            code,
            amount: currentSubtotal.toFixed(2),
        })

        const applied: AppliedCoupon = {
            code: response.data.coupon.code,
            discount_amount: Number(response.data.discount_amount),
            final_amount: Number(response.data.final_amount),
        }
        setAppliedCoupon(applied)
        setCouponCodeInput(applied.code)
        return applied.code
    }

    const applyCoupon = async () => {
        clearCouponMessages()
        setCouponApplying(true)
        try {
            const code = await validateCouponCode(couponCodeInput)
            setCouponSuccess(`Coupon ${code} applied successfully.`)
        } catch (error: any) {
            setAppliedCoupon(null)
            setCouponError(error?.response?.data?.detail || 'Failed to apply coupon.')
        } finally {
            setCouponApplying(false)
        }
    }

    const removeCoupon = () => {
        setAppliedCoupon(null)
        setCouponCodeInput('')
        clearCouponMessages()
    }

    const refreshCouponAfterCartChange = async () => {
        if (!appliedCoupon) {
            return
        }

        try {
            const code = await validateCouponCode(appliedCoupon.code)
            setCouponSuccess(`Coupon ${code} recalculated.`)
        } catch (error: any) {
            const detail = error?.response?.data?.detail
            setAppliedCoupon(null)
            setCouponError(detail || 'Coupon is no longer valid for current cart.')
        }
    }

    const loadCart = async () => {
        setLoading(true)
        try {
            const response = await api.get('/cart/')
            syncCartStore(response.data.items)
            await refreshCouponAfterCartChange()
        } catch (error) {
            console.error('Failed to load cart:', error)
        } finally {
            setLoading(false)
        }
    }

    const increaseQuantity = async (item: CartItem) => {
        try {
            await api.post(`/cart/add/${item.id}/`, {
                quantity: 1,
                override: false,
            })
            storeIncreaseQuantity(item.id)
            await refreshCouponAfterCartChange()
        } catch (error) {
            console.error('Failed to update cart:', error)
        }
    }

    const decreaseQuantity = async (item: CartItem) => {
        if (item.quantity > 1) {
            try {
                await api.post(`/cart/add/${item.id}/`, {
                    quantity: item.quantity - 1,
                    override: true,
                })
                storeDecreaseQuantity(item.id)
                await refreshCouponAfterCartChange()
            } catch (error) {
                console.error('Failed to update cart:', error)
            }
        } else {
            await removeItem(item)
        }
    }

    const removeItem = async (item: CartItem) => {
        try {
            await api.post(`/cart/remove/${item.id}/`)
            storeRemoveItem(item.id)
            await refreshCouponAfterCartChange()
        } catch (error) {
            console.error('Failed to remove item:', error)
        }
    }

    const checkout = async () => {
        setCheckoutError('')
        setSubmittingOrder(true)
        try {
            const payload = {
                ...checkoutForm,
                coupon_code: appliedCoupon?.code || '',
            }
            const response = await api.post('/orders/create/', payload)
            if (response.status === 201) {
                clearCart()
                removeCoupon()
                navigate({
                    pathname: '/orders',
                    search: `?${new URLSearchParams({ email: response.data.email }).toString()}`,
                })
            }
        } catch (error: any) {
            setCheckoutError(error?.response?.data?.detail || 'Checkout failed. Please try again.')
            console.error('Checkout failed:', error)
        } finally {
            setSubmittingOrder(false)
        }
    }

    useEffect(() => {
        void loadCart()
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [])

    return (
        <section className="page">
            <div className="flex flex-wrap items-end justify-between gap-4">
                <div>
                    <h2 className="page-title">Shopping Cart</h2>
                    <p className="page-subtitle mt-1">
                        {count} {count === 1 ? 'item' : 'items'} in your cart
                    </p>
                </div>
                {items.length > 0 && (
                    <Link to="/" className="btn-secondary btn-sm">
                        Continue shopping
                    </Link>
                )}
            </div>

            {/* Loading */}
            {loading ? (
                <div className="space-y-4">
                    {Array.from({ length: 2 }, (_, n) => n + 1).map((n) => (
                        <div key={`sk-${n}`} className="card card-body flex items-center gap-4">
                            <div className="skeleton h-20 w-20 shrink-0"></div>
                            <div className="flex-1 space-y-2">
                                <div className="skeleton h-4 w-1/3"></div>
                                <div className="skeleton h-4 w-1/5"></div>
                            </div>
                        </div>
                    ))}
                </div>
            ) : (
                <>
                    {/* Empty */}
                    {items.length === 0 ? (
                        <div className="empty-state">
                            <div className="flex h-14 w-14 items-center justify-center rounded-full bg-surface-muted text-content-subtle">
                                <svg viewBox="0 0 24 24" fill="none" className="h-7 w-7">
                                    <path
                                        d="M3 4h2.2l2.1 10.4a1.6 1.6 0 0 0 1.6 1.3h7.9a1.6 1.6 0 0 0 1.6-1.2L20 8H6"
                                        stroke="currentColor"
                                        strokeWidth="1.7"
                                        strokeLinecap="round"
                                        strokeLinejoin="round"
                                    />
                                    <circle cx="9.5" cy="19.5" r="1.4" fill="currentColor" />
                                    <circle cx="17" cy="19.5" r="1.4" fill="currentColor" />
                                </svg>
                            </div>
                            <p className="empty-title">Your cart is empty</p>
                            <p className="empty-text">Add a few products and they will show up here.</p>
                            <Link to="/" className="btn-primary mt-2">
                                Browse products
                            </Link>
                        </div>
                    ) : (
                        /* Content */
                        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
                            {/* Items */}
                            <div className="space-y-4 lg:col-span-2">
                                {items.map((item) => (
                                    <article
                                        key={item.id}
                                        className="card flex flex-col gap-4 p-4 transition hover:shadow-card-hover sm:flex-row sm:items-center sm:p-5"
                                    >
                                        <div className="media-frame h-24 w-24 shrink-0">
                                            <img src={item.image || fallbackImage} alt={item.name} className="h-full w-full object-cover" />
                                        </div>

                                        <div className="min-w-0 flex-1">
                                            <h3 className="truncate text-base font-semibold text-content-strong">{item.name}</h3>
                                            <p className="mt-1 text-sm text-content-muted">
                                                Unit price{' '}
                                                <span className="font-semibold tabular-nums text-content-default">${formatMoney(item.price)}</span>
                                            </p>
                                            <p className="mt-0.5 text-sm text-content-muted">
                                                Line total <span className="money">${formatMoney(item.price * item.quantity)}</span>
                                            </p>
                                        </div>

                                        <div className="flex items-center justify-between gap-3 sm:flex-col sm:items-end">
                                            <div className="inline-flex items-center rounded-control border border-line-strong bg-surface-raised">
                                                <button
                                                    type="button"
                                                    className="flex h-9 w-9 items-center justify-center rounded-l-control text-content-muted transition hover:bg-surface-muted disabled:opacity-40"
                                                    aria-label="Decrease quantity"
                                                    onClick={() => void decreaseQuantity(item)}
                                                >
                                                    <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
                                                        <path d="M6 12h12" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
                                                    </svg>
                                                </button>
                                                <span className="w-10 border-x border-line-default text-center text-sm font-semibold tabular-nums">
                                                    {item.quantity}
                                                </span>
                                                <button
                                                    type="button"
                                                    className="flex h-9 w-9 items-center justify-center rounded-r-control text-content-muted transition hover:bg-surface-muted"
                                                    aria-label="Increase quantity"
                                                    onClick={() => void increaseQuantity(item)}
                                                >
                                                    <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
                                                        <path d="M12 6v12M6 12h12" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
                                                    </svg>
                                                </button>
                                            </div>

                                            <button
                                                type="button"
                                                className="inline-flex items-center gap-1.5 rounded-control px-2.5 py-1.5 text-xs font-semibold text-status-danger-fg transition hover:bg-status-danger-tint"
                                                onClick={() => void removeItem(item)}
                                            >
                                                <svg viewBox="0 0 24 24" fill="none" className="h-3.5 w-3.5">
                                                    <path
                                                        d="M5 7h14M10 7V5h4v2M7 7l1 12h8l1-12"
                                                        stroke="currentColor"
                                                        strokeWidth="1.7"
                                                        strokeLinecap="round"
                                                        strokeLinejoin="round"
                                                    />
                                                </svg>
                                                Remove
                                            </button>
                                        </div>
                                    </article>
                                ))}

                                {/* Coupon */}
                                <div className="card">
                                    <div className="card-body">
                                        <h3 className="mb-3 flex items-center gap-2 text-base font-semibold text-content-strong">
                                            <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4 text-brand-text">
                                                <path
                                                    d="M3 9V6.5A1.5 1.5 0 0 1 4.5 5h15A1.5 1.5 0 0 1 21 6.5V9a3 3 0 0 0 0 6v2.5a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5V15a3 3 0 0 0 0-6Z"
                                                    stroke="currentColor"
                                                    strokeWidth="1.6"
                                                    strokeLinejoin="round"
                                                />
                                                <path d="M12 8v8" stroke="currentColor" strokeWidth="1.6" strokeDasharray="2 2" />
                                            </svg>
                                            Coupon code
                                        </h3>
                                        <div className="flex flex-col gap-2 sm:flex-row">
                                            <input
                                                value={couponCodeInput}
                                                onChange={(e) => setCouponCodeInput(e.target.value.trim())}
                                                type="text"
                                                maxLength={32}
                                                placeholder="Enter coupon code"
                                                className="input flex-1 uppercase"
                                                disabled={!!appliedCoupon}
                                            />
                                            {!appliedCoupon ? (
                                                <button
                                                    type="button"
                                                    disabled={couponApplying || !couponCodeInput}
                                                    className="btn-primary shrink-0"
                                                    onClick={() => void applyCoupon()}
                                                >
                                                    {couponApplying ? 'Applying...' : 'Apply'}
                                                </button>
                                            ) : (
                                                <button
                                                    type="button"
                                                    disabled={couponApplying}
                                                    className="btn-secondary shrink-0"
                                                    onClick={removeCoupon}
                                                >
                                                    Remove
                                                </button>
                                            )}
                                        </div>

                                        {couponError && <p className="field-error">{couponError}</p>}
                                        {couponSuccess && (
                                            <p className="mt-2 flex items-center gap-1.5 text-sm font-medium text-emerald-700">
                                                <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
                                                    <path
                                                        d="M20 6L9 17l-5-5"
                                                        stroke="currentColor"
                                                        strokeWidth="2.2"
                                                        strokeLinecap="round"
                                                        strokeLinejoin="round"
                                                    />
                                                </svg>
                                                {couponSuccess}
                                            </p>
                                        )}
                                    </div>
                                </div>
                            </div>

                            {/* Summary + checkout */}
                            <div className="lg:col-span-1">
                                <div className="card sticky top-24">
                                    <div className="card-body">
                                        <h3 className="mb-4 text-base font-semibold text-content-strong">Order summary</h3>

                                        <dl className="space-y-2.5 text-sm">
                                            <div className="flex items-center justify-between">
                                                <dt className="text-content-muted">Subtotal ({count} items)</dt>
                                                <dd className="font-medium tabular-nums text-content-default">${formatMoney(subtotal)}</dd>
                                            </div>
                                            {discountAmount > 0 && (
                                                <div className="flex items-center justify-between">
                                                    <dt className="text-content-muted">Discount</dt>
                                                    <dd className="font-semibold tabular-nums text-emerald-600">−${formatMoney(discountAmount)}</dd>
                                                </div>
                                            )}
                                            <div className="flex items-center justify-between border-t border-line-default pt-3">
                                                <dt className="text-base font-semibold text-content-strong">Total</dt>
                                                <dd className="money text-2xl">${formatMoney(payableTotal)}</dd>
                                            </div>
                                        </dl>

                                        <button type="button" className="btn-primary btn-block btn-lg mt-5" onClick={() => setShowCheckout(!showCheckout)}>
                                            <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
                                                <rect x="3" y="5" width="18" height="14" rx="2.5" stroke="currentColor" strokeWidth="1.7" />
                                                <path d="M3 10h18" stroke="currentColor" strokeWidth="1.7" />
                                            </svg>
                                            {showCheckout ? 'Hide checkout form' : 'Proceed to checkout'}
                                        </button>
                                    </div>
                                </div>
                            </div>

                            {/* Checkout form */}
                            {showCheckout && (
                                <div className="lg:col-span-3">
                                    <form
                                        className="card"
                                        onSubmit={(e) => {
                                            e.preventDefault()
                                            void checkout()
                                        }}
                                    >
                                        <div className="card-body">
                                            <h3 className="mb-1 text-lg font-semibold text-content-strong">Shipping details</h3>
                                            <p className="mb-5 text-sm text-content-muted">We need these details to deliver your order.</p>

                                            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                                                <div>
                                                    <label className="label">First name</label>
                                                    <input
                                                        value={checkoutForm.first_name}
                                                        onChange={(e) => setCheckoutField('first_name', e.target.value)}
                                                        required
                                                        type="text"
                                                        placeholder="John"
                                                        className="input"
                                                    />
                                                </div>
                                                <div>
                                                    <label className="label">Last name</label>
                                                    <input
                                                        value={checkoutForm.last_name}
                                                        onChange={(e) => setCheckoutField('last_name', e.target.value)}
                                                        required
                                                        type="text"
                                                        placeholder="Doe"
                                                        className="input"
                                                    />
                                                </div>
                                                <div className="sm:col-span-2">
                                                    <label className="label">Email</label>
                                                    <input
                                                        value={checkoutForm.email}
                                                        onChange={(e) => setCheckoutField('email', e.target.value)}
                                                        required
                                                        type="email"
                                                        placeholder="john@example.com"
                                                        className="input"
                                                    />
                                                </div>
                                                <div className="sm:col-span-2">
                                                    <label className="label">Address</label>
                                                    <input
                                                        value={checkoutForm.address}
                                                        onChange={(e) => setCheckoutField('address', e.target.value)}
                                                        required
                                                        type="text"
                                                        placeholder="123 Main St"
                                                        className="input"
                                                    />
                                                </div>
                                                <div>
                                                    <label className="label">Postal code</label>
                                                    <input
                                                        value={checkoutForm.postal_code}
                                                        onChange={(e) => setCheckoutField('postal_code', e.target.value)}
                                                        required
                                                        type="text"
                                                        placeholder="12345"
                                                        className="input"
                                                    />
                                                </div>
                                                <div>
                                                    <label className="label">City</label>
                                                    <input
                                                        value={checkoutForm.city}
                                                        onChange={(e) => setCheckoutField('city', e.target.value)}
                                                        required
                                                        type="text"
                                                        placeholder="New York"
                                                        className="input"
                                                    />
                                                </div>
                                            </div>

                                            {checkoutError && <p className="alert-error mt-4">{checkoutError}</p>}

                                            <div className="mt-6 flex flex-col gap-3 border-t border-line-default pt-5 sm:flex-row sm:items-center sm:justify-between">
                                                <p className="text-sm text-content-muted">
                                                    Total due <span className="money text-lg">${formatMoney(payableTotal)}</span>
                                                </p>
                                                <button type="submit" disabled={submittingOrder} className="btn-primary btn-lg">
                                                    <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
                                                        <path
                                                            d="M5 12.5l4.5 4.5L19 7"
                                                            stroke="currentColor"
                                                            strokeWidth="2.2"
                                                            strokeLinecap="round"
                                                            strokeLinejoin="round"
                                                        />
                                                    </svg>
                                                    {submittingOrder ? 'Creating order...' : 'Place order'}
                                                </button>
                                            </div>
                                        </div>
                                    </form>
                                </div>
                            )}
                        </div>
                    )}
                </>
            )}
        </section>
    )
}

export default Cart
