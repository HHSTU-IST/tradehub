import { useEffect, useState } from 'react'

import api from '@/api'

interface ShippingAddress {
    id: number
    recipient_name: string
    phone: string
    province: string
    city: string
    district: string
    address_line: string
    postal_code: string
    is_default: boolean
    full_address: string
}

interface AddressForm {
    recipient_name: string
    phone: string
    province: string
    city: string
    district: string
    address_line: string
    postal_code: string
    is_default: boolean
}

const emptyAddressForm: AddressForm = {
    recipient_name: '',
    phone: '',
    province: '',
    city: '',
    district: '',
    address_line: '',
    postal_code: '',
    is_default: false,
}

function Addresses() {
    const [username, setUsername] = useState('')
    const [currentPassword, setCurrentPassword] = useState('')
    const [loading, setLoading] = useState(false)
    const [creating, setCreating] = useState(false)
    const [updatingId, setUpdatingId] = useState<number | null>(null)
    const [updatingDefaultId, setUpdatingDefaultId] = useState<number | null>(null)
    const [deletingId, setDeletingId] = useState<number | null>(null)
    const [editingId, setEditingId] = useState<number | null>(null)
    const [loadError, setLoadError] = useState('')
    const [successMessage, setSuccessMessage] = useState('')

    const [addresses, setAddresses] = useState<ShippingAddress[]>([])
    const [createForm, setCreateForm] = useState<AddressForm>({ ...emptyAddressForm })
    const [editForm, setEditForm] = useState<AddressForm>({ ...emptyAddressForm })

    const setCreateValue = <K extends keyof AddressForm>(key: K, value: AddressForm[K]) =>
        setCreateForm((form) => ({ ...form, [key]: value }))

    const setEditValue = <K extends keyof AddressForm>(key: K, value: AddressForm[K]) =>
        setEditForm((form) => ({ ...form, [key]: value }))

    const resetCreateForm = () => {
        setCreateForm({ ...emptyAddressForm })
    }

    const mapServerError = (error: any) => {
        const data = error?.response?.data || {}
        return data.detail || data.current_password?.[0] || data.username?.[0] || 'Request failed.'
    }

    const loadAddresses = async () => {
        if (!username || !currentPassword) {
            return
        }

        setLoading(true)
        setLoadError('')
        setSuccessMessage('')
        try {
            const response = await api.post('/auth/addresses/list/', {
                username,
                current_password: currentPassword,
            })
            setAddresses(response.data.addresses || [])
        } catch (error: any) {
            setAddresses([])
            setLoadError(mapServerError(error))
        } finally {
            setLoading(false)
        }
    }

    const createAddress = async () => {
        setCreating(true)
        setLoadError('')
        setSuccessMessage('')
        try {
            await api.post('/auth/addresses/', {
                username,
                current_password: currentPassword,
                ...createForm,
            })
            setSuccessMessage('Address created successfully.')
            resetCreateForm()
            await loadAddresses()
        } catch (error: any) {
            setLoadError(mapServerError(error))
        } finally {
            setCreating(false)
        }
    }

    const startEdit = (address: ShippingAddress) => {
        setEditingId(address.id)
        setEditForm({
            recipient_name: address.recipient_name,
            phone: address.phone,
            province: address.province,
            city: address.city,
            district: address.district || '',
            address_line: address.address_line,
            postal_code: address.postal_code || '',
            is_default: address.is_default,
        })
    }

    const cancelEdit = () => {
        setEditingId(null)
    }

    const updateAddress = async (addressId: number) => {
        setUpdatingId(addressId)
        setLoadError('')
        setSuccessMessage('')
        try {
            await api.post(`/auth/addresses/${addressId}/update/`, {
                username,
                current_password: currentPassword,
                ...editForm,
            })
            setSuccessMessage('Address updated successfully.')
            setEditingId(null)
            await loadAddresses()
        } catch (error: any) {
            setLoadError(mapServerError(error))
        } finally {
            setUpdatingId(null)
        }
    }

    const setDefaultAddress = async (addressId: number) => {
        setUpdatingDefaultId(addressId)
        setLoadError('')
        setSuccessMessage('')
        try {
            await api.post(`/auth/addresses/${addressId}/default/`, {
                username,
                current_password: currentPassword,
            })
            setSuccessMessage('Default address updated successfully.')
            await loadAddresses()
        } catch (error: any) {
            setLoadError(mapServerError(error))
        } finally {
            setUpdatingDefaultId(null)
        }
    }

    const deleteAddress = async (addressId: number) => {
        setDeletingId(addressId)
        setLoadError('')
        setSuccessMessage('')
        try {
            await api.post(`/auth/addresses/${addressId}/delete/`, {
                username,
                current_password: currentPassword,
            })
            setSuccessMessage('Address deleted successfully.')
            if (editingId === addressId) {
                setEditingId(null)
            }
            await loadAddresses()
        } catch (error: any) {
            setLoadError(mapServerError(error))
        } finally {
            setDeletingId(null)
        }
    }

    useEffect(() => {
        const storedUser = localStorage.getItem('tradehub_user')
        if (!storedUser) {
            return
        }

        try {
            const parsed = JSON.parse(storedUser)
            if (parsed?.username) {
                setUsername(parsed.username)
                void loadAddresses()
            }
        } catch {
            localStorage.removeItem('tradehub_user')
        }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [])

    return (
        <section className="page mx-auto max-w-4xl">
            <div className="flex flex-wrap items-end justify-between gap-4">
                <div>
                    <h2 className="page-title">Shipping Addresses</h2>
                    <p className="page-subtitle mt-1">Manage where your orders are delivered.</p>
                </div>
                <button
                    type="button"
                    className="btn-secondary btn-sm"
                    disabled={loading || !username || !currentPassword}
                    onClick={() => void loadAddresses()}
                >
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

            {/* Auth gate */}
            <div className="card">
                <div className="card-body">
                    <h3 className="mb-1 text-base font-semibold text-content-strong">Account verification</h3>
                    <p className="mb-4 text-sm text-content-muted">
                        Enter your username and current password. The password is required to view your saved addresses and for any create, update or delete action.
                    </p>
                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                        <div>
                            <label className="label">Username</label>
                            <input
                                value={username}
                                onChange={(e) => setUsername(e.target.value.trim())}
                                type="text"
                                placeholder="Your username"
                                className="input"
                            />
                        </div>
                        <div>
                            <label className="label">Current password</label>
                            <input
                                value={currentPassword}
                                onChange={(e) => setCurrentPassword(e.target.value)}
                                type="password"
                                placeholder="••••••••"
                                className="input"
                            />
                        </div>
                    </div>
                </div>
            </div>

            {loadError && <p className="alert-error">{loadError}</p>}
            {successMessage && <p className="alert-success">{successMessage}</p>}

            {/* Create */}
            <form
                className="card"
                onSubmit={(e) => {
                    e.preventDefault()
                    void createAddress()
                }}
            >
                <div className="card-body">
                    <h3 className="mb-4 text-lg font-semibold text-content-strong">Add New Address</h3>
                    <div className="space-y-4">
                        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                            <div>
                                <label className="label">Recipient name</label>
                                <input
                                    value={createForm.recipient_name}
                                    onChange={(e) => setCreateValue('recipient_name', e.target.value.trim())}
                                    type="text"
                                    placeholder="Jane Doe"
                                    className="input"
                                    required
                                />
                            </div>
                            <div>
                                <label className="label">Phone number</label>
                                <input
                                    value={createForm.phone}
                                    onChange={(e) => setCreateValue('phone', e.target.value.trim())}
                                    type="text"
                                    placeholder="+1 555 0100"
                                    className="input"
                                    required
                                />
                            </div>
                        </div>

                        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                            <div>
                                <label className="label">Province</label>
                                <input
                                    value={createForm.province}
                                    onChange={(e) => setCreateValue('province', e.target.value.trim())}
                                    type="text"
                                    placeholder="Province"
                                    className="input"
                                    required
                                />
                            </div>
                            <div>
                                <label className="label">City</label>
                                <input
                                    value={createForm.city}
                                    onChange={(e) => setCreateValue('city', e.target.value.trim())}
                                    type="text"
                                    placeholder="City"
                                    className="input"
                                    required
                                />
                            </div>
                            <div>
                                <label className="label">District</label>
                                <input
                                    value={createForm.district}
                                    onChange={(e) => setCreateValue('district', e.target.value.trim())}
                                    type="text"
                                    placeholder="Optional"
                                    className="input"
                                />
                            </div>
                        </div>

                        <div>
                            <label className="label">Address line</label>
                            <input
                                value={createForm.address_line}
                                onChange={(e) => setCreateValue('address_line', e.target.value.trim())}
                                type="text"
                                placeholder="123 Main St, Apt 4B"
                                className="input"
                                required
                            />
                        </div>

                        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                            <div>
                                <label className="label">Postal code</label>
                                <input
                                    value={createForm.postal_code}
                                    onChange={(e) => setCreateValue('postal_code', e.target.value.trim())}
                                    type="text"
                                    placeholder="Optional"
                                    className="input"
                                />
                            </div>
                            <label className="checkbox-row mt-6 cursor-pointer sm:mt-[1.875rem]">
                                <input
                                    checked={createForm.is_default}
                                    onChange={(e) => setCreateValue('is_default', e.target.checked)}
                                    type="checkbox"
                                />
                                Set as default address
                            </label>
                        </div>

                        <button type="submit" disabled={creating || !username || !currentPassword} className="btn-primary btn-block">
                            {creating ? 'Creating...' : 'Create Address'}
                        </button>
                    </div>
                </div>
            </form>

            {addresses.length === 0 ? (
                /* Empty */
                <div className="empty-state">
                    <div className="flex h-14 w-14 items-center justify-center rounded-full bg-surface-muted text-content-subtle">
                        <svg viewBox="0 0 24 24" fill="none" className="h-7 w-7">
                            <path
                                d="M12 21s7-5.5 7-11a7 7 0 1 0-14 0c0 5.5 7 11 7 11Z"
                                stroke="currentColor"
                                strokeWidth="1.7"
                                strokeLinejoin="round"
                            />
                            <circle cx="12" cy="10" r="2.5" stroke="currentColor" strokeWidth="1.7" />
                        </svg>
                    </div>
                    <p className="empty-title">No shipping addresses</p>
                    <p className="empty-text">Add your first address above to speed up future checkouts.</p>
                </div>
            ) : (
                /* List */
                <div className="space-y-4">
                    {addresses.map((address) => (
                        <article key={address.id} className="card overflow-hidden">
                            <div className="flex flex-wrap items-start justify-between gap-3 p-5">
                                <div className="flex items-start gap-3">
                                    <span
                                        className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-control ${
                                            address.is_default ? 'bg-selected-bg text-selected-fg' : 'bg-surface-muted text-content-subtle'
                                        }`}
                                    >
                                        <svg viewBox="0 0 24 24" fill="none" className="h-5 w-5">
                                            <path
                                                d="M12 21s7-5.5 7-11a7 7 0 1 0-14 0c0 5.5 7 11 7 11Z"
                                                stroke="currentColor"
                                                strokeWidth="1.7"
                                                strokeLinejoin="round"
                                            />
                                            <circle cx="12" cy="10" r="2.5" stroke="currentColor" strokeWidth="1.7" />
                                        </svg>
                                    </span>
                                    <div>
                                        <div className="flex flex-wrap items-center gap-2">
                                            <h4 className="font-semibold text-content-strong">{address.recipient_name}</h4>
                                            <span className={address.is_default ? 'badge-brand' : 'badge-neutral'}>
                                                {address.is_default ? 'Default' : 'Normal'}
                                            </span>
                                        </div>
                                        <p className="mt-0.5 text-sm text-content-muted">{address.phone}</p>
                                        <p className="mt-1.5 text-sm text-content-default">{address.full_address}</p>
                                        {address.postal_code && (
                                            <p className="mt-0.5 text-xs text-content-muted">Postal code: {address.postal_code}</p>
                                        )}
                                    </div>
                                </div>

                                <div className="flex flex-wrap gap-2">
                                    {!address.is_default && (
                                        <button
                                            type="button"
                                            className="btn-success btn-sm"
                                            disabled={updatingDefaultId === address.id || !username || !currentPassword}
                                            onClick={() => void setDefaultAddress(address.id)}
                                        >
                                            {updatingDefaultId === address.id ? 'Updating...' : 'Set Default'}
                                        </button>
                                    )}
                                    <button type="button" className="btn-amber btn-sm" onClick={() => startEdit(address)}>
                                        Edit
                                    </button>
                                    <button
                                        type="button"
                                        className="btn-danger btn-sm"
                                        disabled={deletingId === address.id || !username || !currentPassword}
                                        onClick={() => void deleteAddress(address.id)}
                                    >
                                        {deletingId === address.id ? 'Deleting...' : 'Delete'}
                                    </button>
                                </div>
                            </div>

                            {editingId === address.id && (
                                <form
                                    className="space-y-4 border-t border-line-default bg-surface-page p-5"
                                    onSubmit={(e) => {
                                        e.preventDefault()
                                        void updateAddress(address.id)
                                    }}
                                >
                                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                                        <div>
                                            <label className="label">Recipient name</label>
                                            <input
                                                value={editForm.recipient_name}
                                                onChange={(e) => setEditValue('recipient_name', e.target.value.trim())}
                                                type="text"
                                                className="input"
                                                required
                                            />
                                        </div>
                                        <div>
                                            <label className="label">Phone number</label>
                                            <input
                                                value={editForm.phone}
                                                onChange={(e) => setEditValue('phone', e.target.value.trim())}
                                                type="text"
                                                className="input"
                                                required
                                            />
                                        </div>
                                    </div>

                                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                                        <div>
                                            <label className="label">Province</label>
                                            <input
                                                value={editForm.province}
                                                onChange={(e) => setEditValue('province', e.target.value.trim())}
                                                type="text"
                                                className="input"
                                                required
                                            />
                                        </div>
                                        <div>
                                            <label className="label">City</label>
                                            <input
                                                value={editForm.city}
                                                onChange={(e) => setEditValue('city', e.target.value.trim())}
                                                type="text"
                                                className="input"
                                                required
                                            />
                                        </div>
                                        <div>
                                            <label className="label">District</label>
                                            <input
                                                value={editForm.district}
                                                onChange={(e) => setEditValue('district', e.target.value.trim())}
                                                type="text"
                                                className="input"
                                            />
                                        </div>
                                    </div>

                                    <div>
                                        <label className="label">Address line</label>
                                        <input
                                            value={editForm.address_line}
                                            onChange={(e) => setEditValue('address_line', e.target.value.trim())}
                                            type="text"
                                            className="input"
                                            required
                                        />
                                    </div>

                                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                                        <div>
                                            <label className="label">Postal code</label>
                                            <input
                                                value={editForm.postal_code}
                                                onChange={(e) => setEditValue('postal_code', e.target.value.trim())}
                                                type="text"
                                                className="input"
                                            />
                                        </div>
                                        <label className="checkbox-row mt-6 cursor-pointer sm:mt-[1.875rem]">
                                            <input
                                                checked={editForm.is_default}
                                                onChange={(e) => setEditValue('is_default', e.target.checked)}
                                                type="checkbox"
                                            />
                                            Set as default
                                        </label>
                                    </div>

                                    <div className="flex gap-2">
                                        <button
                                            type="submit"
                                            disabled={updatingId === address.id || !username || !currentPassword}
                                            className="btn-primary btn-sm"
                                        >
                                            {updatingId === address.id ? 'Saving...' : 'Save changes'}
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

export default Addresses
