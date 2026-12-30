import { useEffect, useState, type FormEvent } from 'react'

import api from '@/api'

interface AdminUser {
    id: number
    username: string
    email: string
    first_name: string
    last_name: string
    is_staff: boolean
    is_superuser: boolean
}

function AdminLogin() {
    const [form, setForm] = useState({ username: '', password: '' })

    const [submitting, setSubmitting] = useState(false)
    const [loggingOut, setLoggingOut] = useState(false)
    const [authenticated, setAuthenticated] = useState(false)
    const [adminUser, setAdminUser] = useState<AdminUser | null>(null)
    const [errorMessage, setErrorMessage] = useState('')
    const [successMessage, setSuccessMessage] = useState('')

    const clearMessages = () => {
        setErrorMessage('')
        setSuccessMessage('')
    }

    const loadAdminStatus = async () => {
        try {
            const response = await api.get('/auth/admin/status/')
            const isAuthed = Boolean(response.data?.authenticated)
            const admin = isAuthed ? (response.data.admin as AdminUser) : null
            setAuthenticated(isAuthed)
            setAdminUser(admin)
            if (admin) {
                localStorage.setItem('tradehub_admin_user', JSON.stringify(admin))
            } else {
                localStorage.removeItem('tradehub_admin_user')
            }
        } catch {
            setAuthenticated(false)
            setAdminUser(null)
        }
    }

    const submitLogin = async (event: FormEvent<HTMLFormElement>) => {
        event.preventDefault()
        clearMessages()
        setSubmitting(true)
        try {
            const response = await api.post('/auth/admin/login/', {
                username: form.username,
                password: form.password,
            })
            const admin = response.data.admin as AdminUser
            setAuthenticated(true)
            setAdminUser(admin)
            localStorage.setItem('tradehub_admin_user', JSON.stringify(admin))
            setSuccessMessage(response.data.message || 'Admin login successful.')
            setForm((prev) => ({ ...prev, password: '' }))
        } catch (error: any) {
            const data = error?.response?.data || {}
            setErrorMessage(data.detail || 'Admin login failed.')
        } finally {
            setSubmitting(false)
        }
    }

    const submitLogout = async () => {
        clearMessages()
        setLoggingOut(true)
        try {
            const response = await api.post('/auth/admin/logout/', {})
            setAuthenticated(false)
            setAdminUser(null)
            localStorage.removeItem('tradehub_admin_user')
            setSuccessMessage(response.data?.message || 'Admin logout successful.')
        } catch (error: any) {
            const data = error?.response?.data || {}
            setErrorMessage(data.detail || 'Admin logout failed.')
        } finally {
            setLoggingOut(false)
        }
    }

    useEffect(() => {
        const cached = localStorage.getItem('tradehub_admin_user')
        if (cached) {
            try {
                const admin = JSON.parse(cached) as AdminUser
                setAdminUser(admin)
                setAuthenticated(true)
                setForm((prev) => ({ ...prev, username: admin.username }))
            } catch {
                localStorage.removeItem('tradehub_admin_user')
            }
        }
        void loadAdminStatus()
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [])

    return (
        <section className="panel mx-auto">
            <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                    <h2 className="page-title">Admin Login</h2>
                    <p className="page-subtitle mt-1">Sign in with a staff or superuser account.</p>
                </div>
            </div>

            {/* Signed-in panel */}
            {authenticated && adminUser && (
                <div className="flex items-start gap-3 rounded-card border border-status-success-line bg-status-success-tint p-4">
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-emerald-600 text-white">
                        <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
                            <path
                                d="M20 6L9 17l-5-5"
                                stroke="currentColor"
                                strokeWidth="2.4"
                                strokeLinecap="round"
                                strokeLinejoin="round"
                            />
                        </svg>
                    </span>
                    <div className="text-sm text-emerald-800">
                        <p className="font-semibold">Signed in as {adminUser.username}</p>
                        <p className="mt-0.5 text-emerald-700">{adminUser.email || 'No email on file'}</p>
                        <div className="mt-2 flex flex-wrap gap-1.5">
                            <span
                                className={'badge' + (adminUser.is_staff ? ' bg-emerald-600 text-white' : ' bg-status-success-tint text-status-success-fg')}
                            >
                                {adminUser.is_staff ? 'Staff' : 'Not staff'}
                            </span>
                            <span
                                className={'badge' + (adminUser.is_superuser ? ' bg-emerald-600 text-white' : ' bg-status-success-tint text-status-success-fg')}
                            >
                                {adminUser.is_superuser ? 'Superuser' : 'Not superuser'}
                            </span>
                        </div>
                    </div>
                </div>
            )}

            <form className="space-y-4" onSubmit={submitLogin}>
                <div>
                    <label className="label" htmlFor="admin-username">Username</label>
                    <input
                        id="admin-username"
                        value={form.username}
                        onChange={(e) => setForm({ ...form, username: e.target.value.trim() })}
                        type="text"
                        required
                        autoComplete="username"
                        placeholder="admin"
                        className="input"
                    />
                </div>

                <div>
                    <label className="label" htmlFor="admin-password">Password</label>
                    <input
                        id="admin-password"
                        value={form.password}
                        onChange={(e) => setForm({ ...form, password: e.target.value })}
                        type="password"
                        required
                        autoComplete="current-password"
                        placeholder="••••••••"
                        className="input"
                    />
                </div>

                {errorMessage && <p className="alert-error">{errorMessage}</p>}
                {successMessage && <p className="alert-success">{successMessage}</p>}

                <div className="flex gap-2">
                    <button type="submit" disabled={submitting} className="btn-primary flex-1">
                        {submitting ? 'Signing in...' : 'Admin Sign In'}
                    </button>
                    <button
                        type="button"
                        disabled={loggingOut || !authenticated}
                        className="btn-secondary flex-1"
                        onClick={submitLogout}
                    >
                        {loggingOut ? 'Signing out...' : 'Sign Out'}
                    </button>
                </div>
            </form>
        </section>
    )
}

export default AdminLogin
