import { useEffect, useState } from 'react'
import { NavLink, Route, Routes, useLocation } from 'react-router-dom'

import { useCartCount } from '@/stores/cart'
import { useFavoritesTotal } from '@/stores/favorites'
import { useIsDark, useTheme } from '@/stores/theme'

import Home from '@/pages/Home'
import Cart from '@/pages/Cart'
import Register from '@/pages/Register'
import Orders from '@/pages/Orders'
import Favorites from '@/pages/Favorites'
import ProductDetail from '@/pages/ProductDetail'
import ScanLogin from '@/pages/ScanLogin'
import ScanLoginConfirm from '@/pages/ScanLoginConfirm'
import Profile from '@/pages/Profile'
import Addresses from '@/pages/Addresses'
import AdminLogin from '@/pages/AdminLogin'
import Coupons from '@/pages/Coupons'

const primaryNav = [
    { to: '/', label: 'Products' },
    { to: '/favorites', label: 'Favorites' },
    { to: '/orders', label: 'Orders' },
    { to: '/coupons', label: 'Coupons' },
]

const secondaryNav = [
    { to: '/profile', label: 'Profile' },
    { to: '/addresses', label: 'Addresses' },
    { to: '/scan-login', label: 'Scan Login' },
    { to: '/admin-login', label: 'Admin' },
]

const allNav = [
    ...primaryNav,
    { to: '/cart', label: 'Cart' },
    ...secondaryNav,
]

const year = new Date().getFullYear()

const navClass = (isActive: boolean, mobile = false) =>
    [
        'rounded-control transition',
        mobile ? 'px-3 py-2.5 text-sm font-medium' : 'px-3 py-2 text-sm font-medium duration-150',
        isActive
            ? 'bg-selected-bg text-selected-fg'
            : mobile
              ? 'text-content-default hover:bg-surface-muted'
              : 'text-content-muted hover:bg-surface-muted hover:text-content-strong',
    ].join(' ')

function App() {
    const [menuOpen, setMenuOpen] = useState(false)
    const location = useLocation()
    const cartCount = useCartCount()
    const favoritesTotal = useFavoritesTotal()
    const isDark = useIsDark()
    const toggleTheme = useTheme((s) => s.toggle)

    useEffect(() => {
        setMenuOpen(false)
    }, [location.pathname, location.search])

    return (
        <div id="app" className="flex min-h-screen flex-col bg-surface-page">
            <header className="sticky top-0 z-40 border-b border-line-default/70 bg-surface-raised/85 shadow-header backdrop-blur-md">
                <div className="shell">
                    <div className="flex h-16 items-center justify-between gap-4">
                        {/* Brand */}
                        <NavLink to="/" className="group flex shrink-0 items-center gap-2.5" onClick={() => setMenuOpen(false)}>
                            <span className="flex h-9 w-9 items-center justify-center rounded-[0.625rem] bg-gradient-to-br from-brand-gradient-from to-brand-gradient-to text-white shadow-sm transition group-hover:shadow-pop">
                                <svg viewBox="0 0 24 24" fill="none" className="h-5 w-5" aria-hidden="true">
                                    <path d="M4 7h16M12 7v13" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
                                    <circle cx="12" cy="20" r="1.6" fill="currentColor" />
                                </svg>
                            </span>
                            <span className="text-lg font-extrabold tracking-tight text-content-strong">
                                Trade<span className="text-brand-text">Hub</span>
                            </span>
                        </NavLink>

                        {/* Desktop nav */}
                        <nav className="hidden items-center gap-1 lg:flex">
                            {primaryNav.map((item) => (
                                <NavLink
                                    key={item.to}
                                    to={item.to}
                                    end={item.to === '/'}
                                    className={({ isActive }) => navClass(isActive)}
                                >
                                    {item.label}
                                </NavLink>
                            ))}
                        </nav>

                        {/* Right cluster */}
                        <div className="flex items-center gap-2">
                            {/* Favorites */}
                            <NavLink
                                to="/favorites"
                                className="relative hidden h-10 w-10 items-center justify-center rounded-control text-content-muted transition hover:bg-surface-muted hover:text-rose-600 sm:flex"
                                title="Favorites"
                            >
                                <svg viewBox="0 0 24 24" fill="none" className="h-5 w-5" aria-hidden="true">
                                    <path
                                        d="M12 20s-7-4.6-9.2-8.1C1.2 9.2 2.4 6 5.4 5.3c1.7-.4 3.4.3 4.4 1.7l1.2 1.6 1.2-1.6c1-1.4 2.7-2.1 4.4-1.7 3 .7 4.2 3.9 2.6 6.6C19 15.4 12 20 12 20Z"
                                        stroke="currentColor"
                                        strokeWidth="1.7"
                                        strokeLinejoin="round"
                                    />
                                </svg>
                                {favoritesTotal > 0 && (
                                    <span className="absolute -right-0.5 -top-0.5 flex h-5 min-w-[1.25rem] items-center justify-center rounded-full bg-rose-600 px-1 text-[0.6875rem] font-bold text-white ring-2 ring-surface-raised">
                                        {favoritesTotal}
                                    </span>
                                )}
                            </NavLink>

                            {/* Cart */}
                            <NavLink
                                to="/cart"
                                className="relative flex h-10 w-10 items-center justify-center rounded-control text-content-muted transition hover:bg-surface-muted hover:text-brand-text-hover"
                                title="Cart"
                            >
                                <svg viewBox="0 0 24 24" fill="none" className="h-5 w-5" aria-hidden="true">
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
                                {cartCount > 0 && (
                                    <span className="absolute -right-0.5 -top-0.5 flex h-5 min-w-[1.25rem] items-center justify-center rounded-full bg-brand-600 px-1 text-[0.6875rem] font-bold text-white ring-2 ring-surface-raised">
                                        {cartCount}
                                    </span>
                                )}
                            </NavLink>

                            <span className="hidden h-6 w-px bg-surface-sunken sm:block"></span>

                            {/* Theme toggle */}
                            <button
                                type="button"
                                className="flex h-10 w-10 items-center justify-center rounded-control text-content-muted transition hover:bg-surface-muted hover:text-content-strong"
                                title={isDark ? 'Switch to light' : 'Switch to dark'}
                                aria-label={isDark ? 'Switch to light' : 'Switch to dark'}
                                onClick={toggleTheme}
                            >
                                {isDark ? (
                                    <svg viewBox="0 0 24 24" fill="none" className="h-5 w-5" aria-hidden="true">
                                        <circle cx="12" cy="12" r="4.2" stroke="currentColor" strokeWidth="1.7" />
                                        <path
                                            d="M12 2.6v2.2M12 19.2v2.2M2.6 12h2.2M19.2 12h2.2M5.4 5.4l1.6 1.6M17 17l1.6 1.6M18.6 5.4L17 7M7 17l-1.6 1.6"
                                            stroke="currentColor"
                                            strokeWidth="1.7"
                                            strokeLinecap="round"
                                        />
                                    </svg>
                                ) : (
                                    <svg viewBox="0 0 24 24" fill="none" className="h-5 w-5" aria-hidden="true">
                                        <path
                                            d="M20 14.2A8.2 8.2 0 0 1 9.8 4a8.4 8.4 0 1 0 10.2 10.2Z"
                                            stroke="currentColor"
                                            strokeWidth="1.7"
                                            strokeLinejoin="round"
                                        />
                                    </svg>
                                )}
                            </button>

                            <NavLink to="/register" className="btn-primary btn-sm hidden sm:inline-flex">
                                Sign up
                            </NavLink>

                            {/* Mobile toggle */}
                            <button
                                type="button"
                                className="flex h-10 w-10 items-center justify-center rounded-control text-content-default transition hover:bg-surface-muted lg:hidden"
                                aria-expanded={menuOpen}
                                aria-label="Toggle navigation"
                                onClick={() => setMenuOpen((open) => !open)}
                            >
                                {!menuOpen ? (
                                    <svg viewBox="0 0 24 24" fill="none" className="h-5 w-5">
                                        <path d="M4 7h16M4 12h16M4 17h16" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
                                    </svg>
                                ) : (
                                    <svg viewBox="0 0 24 24" fill="none" className="h-5 w-5">
                                        <path d="M6 6l12 12M18 6L6 18" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
                                    </svg>
                                )}
                            </button>
                        </div>
                    </div>
                </div>

                {/* Mobile drawer */}
                {menuOpen && (
                    <nav className="border-t border-line-default bg-surface-raised lg:hidden">
                        <div className="shell grid gap-1 py-3">
                            {allNav.map((item) => (
                                <NavLink
                                    key={item.to}
                                    to={item.to}
                                    end={item.to === '/'}
                                    className={({ isActive }) => navClass(isActive, true)}
                                    onClick={() => setMenuOpen(false)}
                                >
                                    {item.label}
                                </NavLink>
                            ))}
                            <NavLink
                                to="/register"
                                className="btn-primary btn-block mt-1"
                                onClick={() => setMenuOpen(false)}
                            >
                                Sign up
                            </NavLink>
                        </div>
                    </nav>
                )}
            </header>

            <main className="shell flex-1 py-8 sm:py-10">
                <Routes>
                    <Route path="/" element={<Home />} />
                    <Route path="/cart" element={<Cart />} />
                    <Route path="/register" element={<Register />} />
                    <Route path="/favorites" element={<Favorites />} />
                    <Route path="/orders" element={<Orders />} />
                    <Route path="/products/:id" element={<ProductDetail />} />
                    <Route path="/scan-login" element={<ScanLogin />} />
                    <Route path="/scan-login/confirm/:sessionId" element={<ScanLoginConfirm />} />
                    <Route path="/profile" element={<Profile />} />
                    <Route path="/addresses" element={<Addresses />} />
                    <Route path="/admin-login" element={<AdminLogin />} />
                    <Route path="/coupons" element={<Coupons />} />
                </Routes>
            </main>

            <footer className="border-t border-line-default bg-surface-raised">
                <div className="shell flex flex-col items-center justify-between gap-3 py-8 text-sm text-content-muted sm:flex-row">
                    <p className="font-medium text-content-muted">
                        Trade<span className="text-brand-text">Hub</span>
                    </p>
                    <p>© {year} Trade Hub. All rights reserved.</p>
                </div>
            </footer>
        </div>
    )
}

export default App
