import { useEffect, useRef, useState } from 'react'

import api from '@/api'

interface LoggedInUser {
    id: number
    username: string
    email: string
    first_name: string
    last_name: string
}

const WECHAT_PROVIDER = 'wechat'

function ScanLogin() {
    const [creatingSession, setCreatingSession] = useState(false)
    const [sessionId, setSessionId] = useState('')
    const [status, setStatus] = useState('pending')
    const [expiresIn, setExpiresIn] = useState(0)
    const [username, setUsername] = useState('')
    const [errorMessage, setErrorMessage] = useState('')
    const [loginSuccessMessage, setLoginSuccessMessage] = useState('')
    const [loggedInUser, setLoggedInUser] = useState<LoggedInUser | null>(null)
    const [loggingOut, setLoggingOut] = useState(false)

    // Vue refs update synchronously; React state only after re-render. The 2s poll
    // interval reads these, so they are mirrored in refs to keep timing identical.
    const sessionIdRef = useRef('')
    const pollToken = useRef('')
    const pollingId = useRef<number | null>(null)
    const completing = useRef(false)
    const started = useRef(false)

    const updateSessionId = (value: string) => {
        sessionIdRef.current = value
        setSessionId(value)
    }

    const confirmUrl = sessionId
        ? `${window.location.origin}/scan-login/confirm/${sessionId}?provider=${WECHAT_PROVIDER}`
        : ''

    const qrImageUrl = confirmUrl
        ? `https://api.qrserver.com/v1/create-qr-code/?size=240x240&data=${encodeURIComponent(confirmUrl)}`
        : ''

    const statusDotColor =
        status === 'confirmed' || status === 'consumed'
            ? 'bg-emerald-500'
            : status === 'expired'
              ? 'bg-rose-500'
              : 'bg-amber-500'

    const stopPolling = () => {
        if (pollingId.current !== null) {
            window.clearInterval(pollingId.current)
            pollingId.current = null
        }
    }

    const completeLogin = async (ticket: string) => {
        if (!sessionIdRef.current || completing.current) {
            return
        }
        completing.current = true
        try {
            const response = await api.post('/auth/scan-login/complete/', {
                session_id: sessionIdRef.current,
                provider: WECHAT_PROVIDER,
                login_ticket: ticket,
            })
            setLoggedInUser(response.data.user)
            if (response.data?.user) {
                localStorage.setItem('tradehub_user', JSON.stringify(response.data.user))
            }
            setLoginSuccessMessage('WeChat scan login successful.')
            setStatus(response.data.status)
            stopPolling()
        } catch (error: any) {
            setErrorMessage(error?.response?.data?.detail || 'Failed to complete scan login.')
        } finally {
            completing.current = false
        }
    }

    const pollStatus = async () => {
        if (!sessionIdRef.current) {
            return
        }
        try {
            const response = await api.get(`/auth/scan-login/status/${sessionIdRef.current}/`, {
                params: { poll_token: pollToken.current },
            })
            if (response.data?.provider && response.data.provider !== WECHAT_PROVIDER) {
                setErrorMessage('Only WeChat scan login is supported.')
                stopPolling()
                return
            }
            const nextStatus = response.data.status
            const nextTicket = response.data.login_ticket || ''
            setStatus(nextStatus)
            setExpiresIn(response.data.expires_in)
            setUsername(response.data.username || '')

            if (nextStatus === 'confirmed' && nextTicket) {
                await completeLogin(nextTicket)
            }

            if (nextStatus === 'expired' || nextStatus === 'consumed') {
                stopPolling()
            }
        } catch (error: any) {
            setErrorMessage(error?.response?.data?.detail || 'Failed to check scan status.')
            stopPolling()
        }
    }

    const startPolling = () => {
        stopPolling()
        pollingId.current = window.setInterval(() => {
            void pollStatus()
        }, 2000)
    }

    const startNewSession = async () => {
        stopPolling()
        setCreatingSession(true)
        setErrorMessage('')
        setLoginSuccessMessage('')
        setLoggedInUser(null)
        setUsername('')
        pollToken.current = ''

        try {
            const response = await api.post('/auth/scan-login/session/', {
                provider: WECHAT_PROVIDER,
            })
            updateSessionId(response.data.session_id)
            pollToken.current = response.data.poll_token || ''
            setStatus(response.data.status)
            setExpiresIn(response.data.expires_in)
            await pollStatus()
            startPolling()
        } catch (error: any) {
            setErrorMessage(error?.response?.data?.detail || 'Failed to create scan login session.')
        } finally {
            setCreatingSession(false)
        }
    }

    const logoutCurrentUser = async () => {
        setLoggingOut(true)
        setErrorMessage('')
        try {
            const response = await api.post('/auth/logout/', {})
            localStorage.removeItem('tradehub_user')
            setLoggedInUser(null)
            setLoginSuccessMessage(response.data?.message || 'Logout successful.')
        } catch (error: any) {
            setErrorMessage(error?.response?.data?.detail || 'Logout failed.')
        } finally {
            setLoggingOut(false)
        }
    }

    useEffect(() => {
        // StrictMode double-invokes mount effects in dev; create one session per mount.
        if (started.current) {
            return
        }
        started.current = true
        void startNewSession()
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [])

    useEffect(() => {
        return () => stopPolling()
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [])

    return (
        <section className="panel mx-auto max-w-3xl">
            <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                    <h2 className="page-title">WeChat Scan Login</h2>
                    <p className="page-subtitle mt-1">Scan the QR code with WeChat on your phone to sign in.</p>
                </div>
                <button type="button" className="btn-secondary btn-sm" disabled={creatingSession} onClick={startNewSession}>
                    <svg viewBox="0 0 24 24" fill="none" className={'h-4 w-4' + (creatingSession ? ' animate-spin' : '')}>
                        <path d="M20 11a8 8 0 1 0-1.6 5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                        <path
                            d="M20 5v6h-6"
                            stroke="currentColor"
                            strokeWidth="1.8"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                        />
                    </svg>
                    {creatingSession ? 'Creating...' : 'Refresh QR'}
                </button>
            </div>

            {errorMessage && <div className="alert-error">{errorMessage}</div>}

            {sessionId ? (
                <div className="grid grid-cols-1 items-start gap-6 md:grid-cols-[auto,1fr]">
                    {/* QR */}
                    <div className="mx-auto space-y-3">
                        {/* Literal white mat: QR scanners need a light quiet zone around the
                            code, so this intentionally does NOT follow the theme. */}
                        <div className="rounded-card border-4 border-white bg-white p-1 shadow-card">
                            <img src={qrImageUrl} alt="WeChat scan login QR code" className="h-56 w-56 rounded-[0.5rem]" />
                        </div>
                        <p className="max-w-[14rem] break-all text-center text-[0.6875rem] leading-relaxed text-content-subtle">{confirmUrl}</p>
                    </div>

                    {/* Status */}
                    <div className="space-y-4">
                        {/* Status pill */}
                        <div className="flex items-center gap-2 rounded-control border border-line-default bg-surface-raised px-4 py-3">
                            <span className="relative flex h-2.5 w-2.5">
                                <span className={'absolute inline-flex h-full w-full animate-ping rounded-full opacity-60 ' + statusDotColor}></span>
                                <span className={'relative inline-flex h-2.5 w-2.5 rounded-full ' + statusDotColor}></span>
                            </span>
                            <span className="text-sm font-semibold capitalize text-content-default">{status}</span>
                        </div>

                        <dl className="space-y-2 text-sm">
                            <div className="flex items-center justify-between gap-4 border-b border-line-subtle pb-2">
                                <dt className="text-content-muted">Session</dt>
                                <dd className="truncate font-mono text-xs text-content-default">{sessionId}</dd>
                            </div>
                            <div className="flex items-center justify-between gap-4 border-b border-line-subtle pb-2">
                                <dt className="text-content-muted">Expires in</dt>
                                <dd className={'font-semibold tabular-nums ' + (expiresIn <= 15 ? 'text-rose-600' : 'text-content-default')}>
                                    {expiresIn}s
                                </dd>
                            </div>
                            {username && (
                                <div className="flex items-center justify-between gap-4">
                                    <dt className="text-content-muted">Confirmed by</dt>
                                    <dd className="font-medium text-content-default">{username}</dd>
                                </div>
                            )}
                        </dl>

                        {loginSuccessMessage && <p className="alert-success">{loginSuccessMessage}</p>}

                        <ol className="space-y-1.5 text-xs text-content-muted">
                            <li>1. Open WeChat and tap the scan icon.</li>
                            <li>2. Scan the QR code on the left.</li>
                            <li>3. Confirm the login on your phone.</li>
                        </ol>
                    </div>
                </div>
            ) : creatingSession ? (
                <div className="flex flex-col items-center gap-3 py-10">
                    <div className="skeleton h-56 w-56"></div>
                    <div className="skeleton h-4 w-40"></div>
                </div>
            ) : null}

            {/* Signed-in user */}
            {loggedInUser && (
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-status-success-line bg-status-success-tint px-4 py-3">
                    <div className="flex items-center gap-3">
                        <span className="flex h-9 w-9 items-center justify-center rounded-full bg-emerald-600 text-sm font-bold text-white">
                            {loggedInUser.username.charAt(0).toUpperCase()}
                        </span>
                        <div className="text-sm text-emerald-800">
                            <p className="font-semibold">{loggedInUser.username}</p>
                            <p className="text-emerald-700">{loggedInUser.email}</p>
                        </div>
                    </div>
                    <button
                        type="button"
                        className="btn-secondary btn-sm !border-status-success-line !text-status-success-fg hover:!bg-status-success-tint"
                        disabled={loggingOut}
                        onClick={logoutCurrentUser}
                    >
                        {loggingOut ? 'Signing out...' : 'Logout'}
                    </button>
                </div>
            )}
        </section>
    )
}

export default ScanLogin
