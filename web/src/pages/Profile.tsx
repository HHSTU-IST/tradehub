import { useEffect, useState } from 'react'

import api from '@/api'

interface UserStats {
    order_count: number
    paid_order_count: number
    latest_order_at: string | null
}

interface UserProfile {
    id: number
    username: string
    email: string
    first_name: string
    last_name: string
    date_joined: string
    last_login: string | null
    stats: UserStats
}

interface EditForm {
    first_name: string
    last_name: string
    email: string
    current_password: string
}

const emptyEditForm: EditForm = {
    first_name: '',
    last_name: '',
    email: '',
    current_password: '',
}

function Profile() {
    const [queryUsername, setQueryUsername] = useState('')
    const [queryPassword, setQueryPassword] = useState('')
    const [profile, setProfile] = useState<UserProfile | null>(null)
    const [loadingProfile, setLoadingProfile] = useState(false)
    const [updatingProfile, setUpdatingProfile] = useState(false)
    const [loggingOut, setLoggingOut] = useState(false)
    const [loadError, setLoadError] = useState('')
    const [updateError, setUpdateError] = useState('')
    const [updateSuccess, setUpdateSuccess] = useState('')
    const [editForm, setEditForm] = useState<EditForm>(emptyEditForm)

    const updateEditForm = (value: UserProfile) => {
        setEditForm({
            first_name: value.first_name || '',
            last_name: value.last_name || '',
            email: value.email || '',
            current_password: '',
        })
    }

    const resetEditForm = () => {
        setEditForm({ ...emptyEditForm })
    }

    const setEditField = (key: keyof EditForm, value: string) =>
        setEditForm((form) => ({ ...form, [key]: value }))

    const loadProfile = async (usernameOverride?: string) => {
        const username = usernameOverride ?? queryUsername
        if (!username) {
            return
        }
        setLoadingProfile(true)
        setLoadError('')
        setUpdateSuccess('')
        try {
            const response = await api.post('/auth/profile/', {
                username,
                current_password: queryPassword,
            })
            setProfile(response.data.user)
            updateEditForm(response.data.user)
        } catch (error: any) {
            setProfile(null)
            const status = error?.response?.status
            const data = error?.response?.data || {}
            if (status === 401 || status === 403) {
                setLoadError('Enter your current password, or sign in, to view this profile.')
            } else {
                setLoadError(data.current_password?.[0] || data.detail || 'Failed to load profile.')
            }
        } finally {
            setLoadingProfile(false)
        }
    }

    const updateProfile = async () => {
        if (!profile) {
            return
        }
        setUpdatingProfile(true)
        setUpdateError('')
        setUpdateSuccess('')
        try {
            const response = await api.post('/auth/profile/update/', {
                username: profile.username,
                current_password: editForm.current_password,
                first_name: editForm.first_name,
                last_name: editForm.last_name,
                email: editForm.email,
            })
            setProfile(response.data.user)
            updateEditForm(response.data.user)
            localStorage.setItem(
                'tradehub_user',
                JSON.stringify({
                    id: response.data.user.id,
                    username: response.data.user.username,
                    email: response.data.user.email,
                    first_name: response.data.user.first_name,
                    last_name: response.data.user.last_name,
                }),
            )
            setUpdateSuccess(response.data.message || 'Profile updated successfully.')
        } catch (error: any) {
            const data = error?.response?.data || {}
            setUpdateError(
                data.current_password?.[0] || data.email?.[0] || data.detail || 'Failed to update profile.',
            )
        } finally {
            setUpdatingProfile(false)
        }
    }

    const logoutUser = async () => {
        setLoggingOut(true)
        setLoadError('')
        setUpdateError('')
        setUpdateSuccess('')
        try {
            const response = await api.post('/auth/logout/', {})
            localStorage.removeItem('tradehub_user')
            setQueryUsername('')
            setQueryPassword('')
            setProfile(null)
            resetEditForm()
            setUpdateSuccess(response.data?.message || 'Logout successful.')
        } catch (error: any) {
            setLoadError(error?.response?.data?.detail || 'Logout failed.')
        } finally {
            setLoggingOut(false)
        }
    }

    const formatDate = (value: string) => new Date(value).toLocaleString()

    useEffect(() => {
        const storedUser = localStorage.getItem('tradehub_user')
        if (!storedUser) {
            return
        }
        try {
            const parsed = JSON.parse(storedUser)
            if (parsed?.username) {
                setQueryUsername(parsed.username)
                void loadProfile(parsed.username)
            }
        } catch {
            localStorage.removeItem('tradehub_user')
        }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [])

    return (
        <section className="panel mx-auto">
            <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                    <h2 className="page-title">Profile Center</h2>
                    <p className="page-subtitle mt-1">Load your account and keep your details up to date.</p>
                </div>
                <div className="flex gap-2">
                    <button
                        type="button"
                        className="btn-secondary btn-sm"
                        disabled={loadingProfile || !queryUsername}
                        onClick={() => void loadProfile()}
                    >
                        {loadingProfile ? 'Loading...' : 'Refresh'}
                    </button>
                    <button
                        type="button"
                        className="btn-secondary btn-sm !border-status-danger-line !text-status-danger-fg hover:!bg-status-danger-tint"
                        disabled={loggingOut}
                        onClick={() => void logoutUser()}
                    >
                        {loggingOut ? 'Signing out...' : 'Logout'}
                    </button>
                </div>
            </div>

            <div className="surface-muted space-y-3 p-4">
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div>
                        <label className="label" htmlFor="profile-username">
                            Username
                        </label>
                        <input
                            id="profile-username"
                            value={queryUsername}
                            onChange={(e) => setQueryUsername(e.target.value.trim())}
                            type="text"
                            placeholder="Enter your username"
                            className="input"
                            onKeyUp={(e) => {
                                if (e.key === 'Enter') void loadProfile()
                            }}
                        />
                    </div>
                    <div>
                        <label className="label" htmlFor="profile-query-password">
                            Current password
                        </label>
                        <input
                            id="profile-query-password"
                            value={queryPassword}
                            onChange={(e) => setQueryPassword(e.target.value)}
                            type="password"
                            placeholder="••••••••"
                            className="input"
                            autoComplete="current-password"
                            onKeyUp={(e) => {
                                if (e.key === 'Enter') void loadProfile()
                            }}
                        />
                        <p className="field-hint">Skip if you are already signed in; otherwise confirm your password to view the profile.</p>
                    </div>
                </div>
                <button
                    type="button"
                    className="btn-primary w-full sm:w-auto"
                    disabled={loadingProfile || !queryUsername}
                    onClick={() => void loadProfile()}
                >
                    {loadingProfile ? 'Loading...' : 'Load Profile'}
                </button>
            </div>

            {loadError && <p className="alert-error">{loadError}</p>}

            {profile && (
                <>
                    {/* Identity card */}
                    <div className="flex items-center gap-4 rounded-card border border-line-default bg-gradient-to-br from-brand-50 to-white p-5">
                        <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-brand-600 text-xl font-bold text-white">
                            {profile.username.charAt(0).toUpperCase()}
                        </span>
                        <div className="min-w-0">
                            <p className="truncate text-lg font-bold text-content-strong">{profile.username}</p>
                            <p className="truncate text-sm text-content-muted">{profile.email}</p>
                        </div>
                    </div>

                    {/* Stats */}
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                        <div className="rounded-card border border-line-default bg-surface-raised p-4">
                            <p className="text-xs font-medium uppercase tracking-wide text-content-muted">Total orders</p>
                            <p className="mt-1 text-2xl font-bold tabular-nums text-content-strong">{profile.stats.order_count}</p>
                        </div>
                        <div className="rounded-card border border-line-default bg-surface-raised p-4">
                            <p className="text-xs font-medium uppercase tracking-wide text-content-muted">Paid orders</p>
                            <p className="mt-1 text-2xl font-bold tabular-nums text-emerald-600">{profile.stats.paid_order_count}</p>
                        </div>
                        <div className="rounded-card border border-line-default bg-surface-raised p-4">
                            <p className="text-xs font-medium uppercase tracking-wide text-content-muted">Latest order</p>
                            <p className="mt-1 text-sm font-semibold text-content-default">
                                {profile.stats.latest_order_at ? formatDate(profile.stats.latest_order_at) : 'N/A'}
                            </p>
                        </div>
                    </div>

                    {/* Meta */}
                    <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                        <div className="flex items-center justify-between rounded-control border border-line-default px-4 py-3 text-sm">
                            <dt className="text-content-muted">Joined</dt>
                            <dd className="font-medium text-content-default">{formatDate(profile.date_joined)}</dd>
                        </div>
                        <div className="flex items-center justify-between rounded-control border border-line-default px-4 py-3 text-sm">
                            <dt className="text-content-muted">Last login</dt>
                            <dd className="font-medium text-content-default">
                                {profile.last_login ? formatDate(profile.last_login) : 'Never'}
                            </dd>
                        </div>
                    </dl>

                    {/* Update form */}
                    <form
                        className="space-y-4 border-t border-line-default pt-6"
                        onSubmit={(e) => {
                            e.preventDefault()
                            void updateProfile()
                        }}
                    >
                        <h3 className="text-lg font-semibold text-content-strong">Update Profile</h3>

                        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                            <div>
                                <label className="label">First name</label>
                                <input
                                    value={editForm.first_name}
                                    onChange={(e) => setEditField('first_name', e.target.value.trim())}
                                    type="text"
                                    placeholder="Jane"
                                    className="input"
                                />
                            </div>
                            <div>
                                <label className="label">Last name</label>
                                <input
                                    value={editForm.last_name}
                                    onChange={(e) => setEditField('last_name', e.target.value.trim())}
                                    type="text"
                                    placeholder="Doe"
                                    className="input"
                                />
                            </div>
                        </div>

                        <div>
                            <label className="label">Email</label>
                            <input
                                value={editForm.email}
                                onChange={(e) => setEditField('email', e.target.value.trim())}
                                type="email"
                                placeholder="jane@example.com"
                                className="input"
                            />
                        </div>

                        <div>
                            <label className="label">Current password</label>
                            <input
                                value={editForm.current_password}
                                onChange={(e) => setEditField('current_password', e.target.value)}
                                type="password"
                                placeholder="Required to save changes"
                                className="input"
                            />
                            <p className="field-hint">For security we need your current password to apply changes.</p>
                        </div>

                        {updateError && <p className="alert-error">{updateError}</p>}
                        {updateSuccess && <p className="alert-success">{updateSuccess}</p>}

                        <button type="submit" disabled={updatingProfile} className="btn-success btn-block">
                            {updatingProfile ? 'Updating...' : 'Save Changes'}
                        </button>
                    </form>
                </>
            )}
        </section>
    )
}

export default Profile
