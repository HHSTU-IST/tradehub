import { useEffect, useState, type FormEvent } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'

import api from '@/api'

const WECHAT_PROVIDER = 'wechat'

function ScanLoginConfirm() {
    const { sessionId: sessionIdParam } = useParams<{ sessionId: string }>()
    const [searchParams] = useSearchParams()
    const sessionId = String(sessionIdParam || '')
    const provider = String(searchParams.get('provider') || WECHAT_PROVIDER).toLowerCase()

    const [form, setForm] = useState({ username: '', password: '' })
    const [status, setStatus] = useState('pending')
    const [submitting, setSubmitting] = useState(false)
    const [errorMessage, setErrorMessage] = useState('')
    const [successMessage, setSuccessMessage] = useState('')

    const statusBadgeClass =
        status === 'confirmed' || status === 'consumed'
            ? 'badge-success'
            : status === 'expired' || status === 'invalid'
              ? 'badge-danger'
              : 'badge-warn'

    const loadStatus = async () => {
        if (!sessionId) {
            setStatus('invalid')
            setErrorMessage('Invalid session id.')
            return
        }
        if (provider !== WECHAT_PROVIDER) {
            setStatus('invalid')
            setErrorMessage('Only WeChat scan login is supported.')
            return
        }
        try {
            const response = await api.get(`/auth/scan-login/status/${sessionId}/`)
            if (response.data?.provider && response.data.provider !== WECHAT_PROVIDER) {
                setStatus('invalid')
                setErrorMessage('Only WeChat scan login is supported.')
                return
            }
            setStatus(response.data.status)
        } catch (error: any) {
            setErrorMessage(error?.response?.data?.detail || 'Failed to load session status.')
        }
    }

    const confirmScanLogin = async (event: FormEvent<HTMLFormElement>) => {
        event.preventDefault()
        setSubmitting(true)
        setErrorMessage('')
        setSuccessMessage('')

        try {
            const response = await api.post('/auth/scan-login/confirm/', {
                session_id: sessionId,
                provider: WECHAT_PROVIDER,
                username: form.username,
                password: form.password,
            })
            setStatus(response.data.status)
            setSuccessMessage('WeChat scan confirmed. Return to desktop to complete login.')
            setForm((prev) => ({ ...prev, password: '' }))
        } catch (error: any) {
            setErrorMessage(error?.response?.data?.detail || 'Scan confirmation failed.')
        } finally {
            setSubmitting(false)
        }
    }

    useEffect(() => {
        void loadStatus()
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [])

    return (
        <section className="panel mx-auto max-w-lg">
            <div className="text-center">
                <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-card bg-gradient-to-br from-emerald-500 to-emerald-700 text-white shadow-sm">
                    <svg viewBox="0 0 24 24" fill="none" className="h-6 w-6">
                        <path
                            d="M4 8V6a2 2 0 0 1 2-2h2M16 4h2a2 2 0 0 1 2 2v2M20 16v2a2 2 0 0 1-2 2h-2M8 20H6a2 2 0 0 1-2-2v-2"
                            stroke="currentColor"
                            strokeWidth="1.8"
                            strokeLinecap="round"
                        />
                        <path d="M8 12h8" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                    </svg>
                </span>
                <h2 className="page-title mt-4">WeChat Scan Confirmation</h2>
                <p className="page-subtitle mt-1">Confirm your identity to finish signing in on the desktop.</p>
            </div>

            <div className="surface-muted p-3">
                <div className="flex items-center justify-between gap-3 text-sm">
                    <span className="text-content-muted">Session</span>
                    <span className="truncate font-mono text-xs text-content-default">{sessionId}</span>
                </div>
                <div className="mt-2 flex items-center justify-between gap-3 text-sm">
                    <span className="text-content-muted">Status</span>
                    <span className={'badge ' + statusBadgeClass}>{status}</span>
                </div>
            </div>

            <form className="space-y-4" onSubmit={confirmScanLogin}>
                <div>
                    <label className="label" htmlFor="scan-username">Username</label>
                    <input
                        id="scan-username"
                        value={form.username}
                        onChange={(e) => setForm({ ...form, username: e.target.value.trim() })}
                        type="text"
                        required
                        placeholder="Your username"
                        className="input"
                        autoComplete="username"
                    />
                </div>
                <div>
                    <label className="label" htmlFor="scan-password">Password</label>
                    <input
                        id="scan-password"
                        value={form.password}
                        onChange={(e) => setForm({ ...form, password: e.target.value })}
                        type="password"
                        required
                        placeholder="••••••••"
                        className="input"
                        autoComplete="current-password"
                    />
                </div>

                {errorMessage && <p className="alert-error">{errorMessage}</p>}
                {successMessage && <p className="alert-success">{successMessage}</p>}

                <div className="flex flex-col gap-2 sm:flex-row">
                    <button type="submit" disabled={submitting || status !== 'pending'} className="btn-primary flex-1">
                        {submitting ? 'Confirming...' : 'Confirm WeChat Login'}
                    </button>
                    <button type="button" disabled={submitting} className="btn-secondary flex-1" onClick={loadStatus}>
                        Refresh Status
                    </button>
                </div>
            </form>
        </section>
    )
}

export default ScanLoginConfirm
