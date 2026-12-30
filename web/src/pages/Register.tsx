import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'

import api from '@/api'

interface RegistrationForm {
    username: string
    email: string
    password: string
    first_name: string
    last_name: string
}

const emptyForm = (): RegistrationForm => ({
    username: '',
    email: '',
    password: '',
    first_name: '',
    last_name: '',
})

const emptyErrors = () => ({
    username: '',
    email: '',
    password: '',
})

function Register() {
    const [form, setForm] = useState<RegistrationForm>(emptyForm)
    const [confirmPassword, setConfirmPassword] = useState('')
    const [submitting, setSubmitting] = useState(false)
    const [formError, setFormError] = useState('')
    const [successMessage, setSuccessMessage] = useState('')
    const [errors, setErrors] = useState(emptyErrors)

    const clearMessages = () => {
        setFormError('')
        setSuccessMessage('')
        setErrors(emptyErrors())
    }

    const submitRegistration = async (event: FormEvent<HTMLFormElement>) => {
        event.preventDefault()
        clearMessages()

        if (form.password !== confirmPassword) {
            setFormError('Passwords do not match.')
            return
        }

        setSubmitting(true)
        try {
            const response = await api.post('/auth/register/', { ...form })
            if (response.data?.user) {
                localStorage.setItem('tradehub_user', JSON.stringify(response.data.user))
            }
            setSuccessMessage('Registration successful. You can now use this account.')
            setForm(emptyForm())
            setConfirmPassword('')
        } catch (error: any) {
            const data = error?.response?.data ?? {}
            setErrors({
                username: Array.isArray(data.username) ? data.username[0] : '',
                email: Array.isArray(data.email) ? data.email[0] : '',
                password: Array.isArray(data.password) ? data.password[0] : '',
            })
            setFormError(data.detail || 'Registration failed. Please check your input.')
        } finally {
            setSubmitting(false)
        }
    }

    return (
        <section className="panel mx-auto">
            <div className="text-center">
                <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-card bg-gradient-to-br from-brand-gradient-from to-brand-gradient-to text-white shadow-sm">
                    <svg viewBox="0 0 24 24" fill="none" className="h-6 w-6">
                        <path d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z" stroke="currentColor" strokeWidth="1.8" />
                        <path d="M4.5 20a7.5 7.5 0 0 1 15 0" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                    </svg>
                </span>
                <h2 className="page-title mt-4">Create Account</h2>
                <p className="page-subtitle mt-1">Join Trade Hub and start shopping in seconds.</p>
            </div>

            <form className="space-y-4" onSubmit={submitRegistration}>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <div>
                        <label className="label" htmlFor="reg-first">First name</label>
                        <input
                            id="reg-first"
                            value={form.first_name}
                            onChange={(e) => setForm({ ...form, first_name: e.target.value })}
                            type="text"
                            placeholder="Jane"
                            className="input"
                            autoComplete="given-name"
                        />
                    </div>
                    <div>
                        <label className="label" htmlFor="reg-last">Last name</label>
                        <input
                            id="reg-last"
                            value={form.last_name}
                            onChange={(e) => setForm({ ...form, last_name: e.target.value })}
                            type="text"
                            placeholder="Doe"
                            className="input"
                            autoComplete="family-name"
                        />
                    </div>
                </div>

                <div>
                    <label className="label" htmlFor="reg-username">Username</label>
                    <input
                        id="reg-username"
                        value={form.username}
                        onChange={(e) => setForm({ ...form, username: e.target.value })}
                        type="text"
                        required
                        className={'input' + (errors.username ? ' border-rose-400' : '')}
                        placeholder="janedoe"
                        autoComplete="username"
                    />
                    {errors.username && <p className="field-error">{errors.username}</p>}
                </div>

                <div>
                    <label className="label" htmlFor="reg-email">Email</label>
                    <input
                        id="reg-email"
                        value={form.email}
                        onChange={(e) => setForm({ ...form, email: e.target.value })}
                        type="email"
                        required
                        className={'input' + (errors.email ? ' border-rose-400' : '')}
                        placeholder="jane@example.com"
                        autoComplete="email"
                    />
                    {errors.email && <p className="field-error">{errors.email}</p>}
                </div>

                <div>
                    <label className="label" htmlFor="reg-password">Password</label>
                    <input
                        id="reg-password"
                        value={form.password}
                        onChange={(e) => setForm({ ...form, password: e.target.value })}
                        type="password"
                        required
                        minLength={8}
                        className={'input' + (errors.password ? ' border-rose-400' : '')}
                        placeholder="At least 8 characters"
                        autoComplete="new-password"
                    />
                    {errors.password ? (
                        <p className="field-error">{errors.password}</p>
                    ) : (
                        <p className="field-hint">Use at least 8 characters.</p>
                    )}
                </div>

                <div>
                    <label className="label" htmlFor="reg-confirm">Confirm password</label>
                    <input
                        id="reg-confirm"
                        value={confirmPassword}
                        onChange={(e) => setConfirmPassword(e.target.value)}
                        type="password"
                        required
                        minLength={8}
                        className="input"
                        placeholder="Repeat your password"
                        autoComplete="new-password"
                    />
                </div>

                {formError && <p className="alert-error">{formError}</p>}
                {successMessage && <p className="alert-success">{successMessage}</p>}

                <button type="submit" disabled={submitting} className="btn-primary btn-block btn-lg">
                    {submitting ? 'Registering...' : 'Create account'}
                </button>
            </form>

            <p className="border-t border-line-default pt-4 text-center text-sm text-content-muted">
                Already have an account?{' '}
                <Link to="/scan-login" className="link">Sign in with WeChat</Link>
            </p>
        </section>
    )
}

export default Register
