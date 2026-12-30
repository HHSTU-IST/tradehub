import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import api from '@/api'
import { useCart } from '@/stores/cart'
import { useFavorites, useFavoritesTotal } from '@/stores/favorites'

interface Category {
    id: number
    name: string
    slug: string
    product_count: number
}

interface Product {
    id: number
    name: string
    category_name: string
    description: string
    price: number
    image: string | null
    sold_count: number
}

interface Filters {
    search: string
    category: string
    ordering: string
    minPrice: string
    maxPrice: string
    couponEligible: string
}

const PAGE_SIZE = 20
const fallbackImage = 'https://placehold.co/600x400?text=Product'

const defaultFilters: Filters = {
    search: '',
    category: '',
    ordering: '-created',
    minPrice: '',
    maxPrice: '',
    couponEligible: '',
}

const ALLOWED_ORDERING = new Set([
    'price',
    '-price',
    'sold_count',
    '-sold_count',
    '-created',
    'created',
])

const normalizeCollection = (data: unknown) => {
    if (Array.isArray(data)) {
        return {
            results: data,
            count: data.length,
            next: null as string | null,
            previous: null as string | null,
        }
    }

    const payload = data as {
        results?: unknown[]
        count?: number
        next?: string | null
        previous?: string | null
    }

    return {
        results: Array.isArray(payload?.results) ? payload.results : [],
        count: typeof payload?.count === 'number' ? payload.count : 0,
        next: payload?.next ?? null,
        previous: payload?.previous ?? null,
    }
}

const mapProduct = (product: any): Product => ({
    id: Number(product.id),
    name: String(product.name),
    category_name: String(product.category_name || ''),
    description: String(product.description || ''),
    price: Number(product.price),
    image: product.image_url || product.image || null,
    sold_count: Number(product.sold_count || 0),
})

const initializeFiltersFromRoute = (query: URLSearchParams): { filters: Filters; page: number } => {
    const next: Filters = { ...defaultFilters }
    let page = 1
    const search = query.get('search')
    if (typeof search === 'string') {
        next.search = search
    }
    const category = query.get('category')
    if (typeof category === 'string') {
        next.category = category
    }
    const ordering = query.get('ordering')
    if (typeof ordering === 'string' && ALLOWED_ORDERING.has(ordering)) {
        next.ordering = ordering
    }
    const minPrice = query.get('min_price')
    if (typeof minPrice === 'string') {
        const parsed = Number.parseFloat(minPrice)
        if (Number.isFinite(parsed) && parsed >= 0) {
            next.minPrice = minPrice
        }
    }
    const maxPrice = query.get('max_price')
    if (typeof maxPrice === 'string') {
        const parsed = Number.parseFloat(maxPrice)
        if (Number.isFinite(parsed) && parsed >= 0) {
            next.maxPrice = maxPrice
        }
    }
    const couponEligible = query.get('coupon_eligible')
    if (couponEligible === 'true' || couponEligible === 'false') {
        next.couponEligible = couponEligible
    }
    const pageParam = query.get('page')
    if (typeof pageParam === 'string') {
        const parsed = Number.parseInt(pageParam, 10)
        if (Number.isInteger(parsed) && parsed > 0) {
            page = parsed
        }
    }
    return { filters: next, page }
}

export default function Home() {
    const [searchParams, setSearchParams] = useSearchParams()
    const favoriteItems = useFavorites((s) => s.items)
    const favoritesTotal = useFavoritesTotal()
    const loadFavorites = useFavorites((s) => s.loadFavorites)
    const toggleFavoriteStore = useFavorites((s) => s.toggleFavorite)

    const [loading, setLoading] = useState(true)
    const [error, setError] = useState('')
    const [loadingNewArrivals, setLoadingNewArrivals] = useState(false)
    const [newArrivalsError, setNewArrivalsError] = useState('')
    const [products, setProducts] = useState<Product[]>([])
    const [newArrivals, setNewArrivals] = useState<Product[]>([])
    const [categories, setCategories] = useState<Category[]>([])
    const [totalCount, setTotalCount] = useState(0)
    const [currentPage, setCurrentPage] = useState(1)
    const [hasNextPage, setHasNextPage] = useState(false)
    const [hasPreviousPage, setHasPreviousPage] = useState(false)
    const [filters, setFilters] = useState<Filters>({ ...defaultFilters })

    const isFavorite = (id: number) => favoriteItems.some((item) => item.id === id)

    const pageStart = totalCount === 0 ? 0 : (currentPage - 1) * PAGE_SIZE + 1
    const pageEnd = totalCount === 0 ? 0 : Math.min(currentPage * PAGE_SIZE, totalCount)
    const totalCategoryProducts = categories.reduce((total, category) => total + category.product_count, 0)
    const selectedCategoryLabel = !filters.category
        ? 'All Categories'
        : categories.find((item) => item.slug === filters.category)?.name || filters.category

    const fetchCategories = async () => {
        try {
            const response = await api.get('/categories/')
            const payload = normalizeCollection(response.data)
            setCategories(
                payload.results.map((category: any) => ({
                    id: Number(category.id),
                    name: String(category.name),
                    slug: String(category.slug),
                    product_count: Number(category.product_count || 0),
                })),
            )
        } catch (err) {
            console.error('Failed to load categories:', err)
            setCategories([])
        }
    }

    const updateRouteQuery = (currentFilters: Filters, page: number) => {
        const query: Record<string, string> = {}
        const normalizedSearch = currentFilters.search.trim()
        if (normalizedSearch) {
            query.search = normalizedSearch
        }
        if (currentFilters.category) {
            query.category = currentFilters.category
        }
        if (currentFilters.ordering !== '-created') {
            query.ordering = currentFilters.ordering
        }
        const minPrice = currentFilters.minPrice.trim()
        if (minPrice) {
            query.min_price = minPrice
        }
        const maxPrice = currentFilters.maxPrice.trim()
        if (maxPrice) {
            query.max_price = maxPrice
        }
        if (currentFilters.couponEligible === 'true' || currentFilters.couponEligible === 'false') {
            query.coupon_eligible = currentFilters.couponEligible
        }
        if (page > 1) {
            query.page = String(page)
        }
        void setSearchParams(query, { replace: true })
    }

    const fetchProducts = async (currentFilters: Filters, page: number) => {
        setLoading(true)
        setError('')
        const normalizedSearch = currentFilters.search.trim()

        const params: Record<string, string | number> = {
            page,
            ordering: currentFilters.ordering,
        }
        const endpoint = normalizedSearch ? '/products/search/' : '/products/'
        if (normalizedSearch) {
            params.q = normalizedSearch
        }
        if (currentFilters.category) {
            params.category = currentFilters.category
        }
        const minPrice = currentFilters.minPrice.trim()
        if (minPrice) {
            params.min_price = minPrice
        }
        const maxPrice = currentFilters.maxPrice.trim()
        if (maxPrice) {
            params.max_price = maxPrice
        }
        if (currentFilters.couponEligible === 'true' || currentFilters.couponEligible === 'false') {
            params.coupon_eligible = currentFilters.couponEligible
        }

        try {
            const response = await api.get(endpoint, { params })
            const payload = normalizeCollection(response.data)
            setProducts(payload.results.map((product: any) => mapProduct(product)))
            setTotalCount(payload.count)
            setHasNextPage(Boolean(payload.next))
            setHasPreviousPage(Boolean(payload.previous))
        } catch (err) {
            setError('Failed to load products')
            setProducts([])
            setTotalCount(0)
            setHasNextPage(false)
            setHasPreviousPage(false)
            console.error(err)
        } finally {
            setLoading(false)
        }
    }

    const fetchNewArrivals = async () => {
        setLoadingNewArrivals(true)
        setNewArrivalsError('')
        try {
            const response = await api.get('/products/new-arrivals/', {
                params: { limit: 6 },
            })
            const payload = normalizeCollection(response.data)
            setNewArrivals(payload.results.map((item: any) => mapProduct(item)))
        } catch (err) {
            setNewArrivals([])
            setNewArrivalsError('Failed to load new arrivals.')
            console.error(err)
        } finally {
            setLoadingNewArrivals(false)
        }
    }

    const applyFilters = async () => {
        setCurrentPage(1)
        updateRouteQuery(filters, 1)
        await fetchProducts(filters, 1)
    }

    const resetFilters = async () => {
        const next = { ...defaultFilters }
        setFilters(next)
        setCurrentPage(1)
        updateRouteQuery(next, 1)
        await fetchProducts(next, 1)
    }

    const selectCategory = async (categorySlug: string) => {
        const next = { ...filters, category: categorySlug }
        setFilters(next)
        setCurrentPage(1)
        updateRouteQuery(next, 1)
        await fetchProducts(next, 1)
    }

    const goToPreviousPage = async () => {
        if (!hasPreviousPage || currentPage <= 1) {
            return
        }
        const page = currentPage - 1
        setCurrentPage(page)
        updateRouteQuery(filters, page)
        await fetchProducts(filters, page)
    }

    const goToNextPage = async () => {
        if (!hasNextPage) {
            return
        }
        const page = currentPage + 1
        setCurrentPage(page)
        updateRouteQuery(filters, page)
        await fetchProducts(filters, page)
    }

    const addToCart = async (product: Product) => {
        try {
            await api.post(`/cart/add/${product.id}/`, {
                quantity: 1,
                override: false,
            })
            useCart.getState().addItem({ ...product, image: product.image ?? '' })
        } catch (err) {
            console.error('Failed to add to cart:', err)
        }
    }

    const toggleFavorite = async (product: Product) => {
        try {
            await toggleFavoriteStore(product)
        } catch (err) {
            console.error('Failed to update favorites:', err)
        }
    }

    useEffect(() => {
        const initial = initializeFiltersFromRoute(searchParams)
        setFilters(initial.filters)
        setCurrentPage(initial.page)
        void Promise.all([
            fetchCategories(),
            fetchProducts(initial.filters, initial.page),
            fetchNewArrivals(),
            loadFavorites(),
        ])
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [])

    return (
        <section className="page">
            {/* Header */}
            <div className="flex flex-wrap items-end justify-between gap-4">
                <div>
                    <h2 className="page-title">Products</h2>
                    <p className="page-subtitle mt-1">Browse the catalog, filter by category, price or coupon eligibility.</p>
                </div>
                <Link to="/favorites" className="btn-secondary btn-sm">
                    <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
                        <path
                            d="M12 20s-7-4.6-9.2-8.1C1.2 9.2 2.4 6 5.4 5.3c1.7-.4 3.4.3 4.4 1.7l1.2 1.6 1.2-1.6c1-1.4 2.7-2.1 4.4-1.7 3 .7 4.2 3.9 2.6 6.6C19 15.4 12 20 12 20Z"
                            stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" />
                    </svg>
                    Favorites ({favoritesTotal})
                </Link>
            </div>

            {/* New arrivals */}
            <div className="card">
                <div className="card-body">
                    <div className="mb-4 flex items-center justify-between gap-3">
                        <div className="flex items-center gap-2">
                            <h3 className="text-base font-semibold text-content-strong">New Arrivals</h3>
                            <span className="badge-brand">Fresh</span>
                        </div>
                        <button type="button" onClick={() => { void fetchNewArrivals() }} disabled={loadingNewArrivals} className="btn-ghost btn-sm">
                            <svg viewBox="0 0 24 24" fill="none" className={`h-4 w-4${loadingNewArrivals ? ' animate-spin' : ''}`}>
                                <path d="M20 11a8 8 0 1 0-1.6 5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                                <path d="M20 5v6h-6" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"
                                    strokeLinejoin="round" />
                            </svg>
                            {loadingNewArrivals ? 'Loading...' : 'Refresh'}
                        </button>
                    </div>

                    {newArrivalsError ? (
                        <p className="alert-error">{newArrivalsError}</p>
                    ) : loadingNewArrivals ? (
                        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                            {[1, 2, 3].map((n) => (
                                <div key={n} className="space-y-3 rounded-card border border-line-default p-3">
                                    <div className="skeleton aspect-[4/3] w-full"></div>
                                    <div className="skeleton h-4 w-2/3"></div>
                                    <div className="skeleton h-4 w-1/3"></div>
                                </div>
                            ))}
                        </div>
                    ) : newArrivals.length === 0 ? (
                        <p className="text-sm text-content-muted">No new arrivals yet.</p>
                    ) : (
                        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                            {newArrivals.map((product) => (
                                <article key={`new-${product.id}`}
                                    className="group flex flex-col overflow-hidden rounded-card border border-line-default bg-surface-raised transition duration-200 hover:border-line-strong hover:shadow-card-hover">
                                    <Link to={`/products/${product.id}`} className="media-frame m-3 mb-0 block">
                                        <img src={product.image || fallbackImage} alt={product.name} className="product-media" loading="lazy" />
                                    </Link>
                                    <div className="flex flex-1 flex-col p-3 pt-3">
                                        <div className="mb-1.5 flex items-center justify-between gap-2">
                                            <p className="truncate text-xs font-medium text-content-muted">{product.category_name || 'Uncategorized'}</p>
                                            <span className="badge-success">NEW</span>
                                        </div>
                                        <h4 className="text-sm font-semibold leading-snug text-content-strong">
                                            <Link to={`/products/${product.id}`} className="transition hover:text-brand-text-hover">
                                                {product.name}
                                            </Link>
                                        </h4>
                                        <p className="money mt-2 text-base">${product.price.toFixed(2)}</p>
                                        <div className="mt-3 flex gap-2">
                                            <button type="button" onClick={() => { void toggleFavorite(product) }}
                                                className={`${isFavorite(product.id) ? 'btn-favorite-active btn-sm' : 'btn-favorite btn-sm'} flex-1`}>
                                                <svg viewBox="0 0 24 24" fill="none" className="h-3.5 w-3.5">
                                                    <path
                                                        d="M12 20s-7-4.6-9.2-8.1C1.2 9.2 2.4 6 5.4 5.3c1.7-.4 3.4.3 4.4 1.7l1.2 1.6 1.2-1.6c1-1.4 2.7-2.1 4.4-1.7 3 .7 4.2 3.9 2.6 6.6C19 15.4 12 20 12 20Z"
                                                        stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round"
                                                        fill={isFavorite(product.id) ? 'currentColor' : 'none'} />
                                                </svg>
                                                {isFavorite(product.id) ? 'Saved' : 'Save'}
                                            </button>
                                            <button type="button" onClick={() => { void addToCart(product) }} className="btn-primary btn-sm flex-1">Add to Cart</button>
                                        </div>
                                    </div>
                                </article>
                            ))}
                        </div>
                    )}
                </div>
            </div>

            {/* Filters */}
            <form className="card" onSubmit={(e) => { e.preventDefault(); void applyFilters() }}>
                <div className="card-body">
                    <div className="mb-4 flex items-center justify-between">
                        <h3 className="text-base font-semibold text-content-strong">Filter</h3>
                        <span className="text-xs text-content-muted">{totalCount} products</span>
                    </div>
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
                        <div className="relative lg:col-span-2">
                            <svg viewBox="0 0 24 24" fill="none"
                                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-content-subtle">
                                <circle cx="11" cy="11" r="6" stroke="currentColor" strokeWidth="1.8" />
                                <path d="M20 20l-3.5-3.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                            </svg>
                            <input value={filters.search} onChange={(e) => setFilters({ ...filters, search: e.target.value })} type="text" placeholder="Search products..." className="input pl-9" />
                        </div>
                        <select value={filters.category} onChange={(e) => setFilters({ ...filters, category: e.target.value })} className="input">
                            <option value="">All Categories</option>
                            {categories.map((category) => (
                                <option key={category.id} value={category.slug}>
                                    {category.name}
                                </option>
                            ))}
                        </select>
                        <select value={filters.ordering} onChange={(e) => setFilters({ ...filters, ordering: e.target.value })} className="input">
                            <option value="price">Price Low-High</option>
                            <option value="-price">Price High-Low</option>
                            <option value="-sold_count">Best Selling</option>
                            <option value="sold_count">Lowest Sales</option>
                            <option value="-created">Newest</option>
                            <option value="created">Oldest</option>
                        </select>
                        <input value={filters.minPrice} onChange={(e) => setFilters({ ...filters, minPrice: e.target.value })} type="number" min="0" step="0.01" placeholder="Min price" className="input" />
                        <input value={filters.maxPrice} onChange={(e) => setFilters({ ...filters, maxPrice: e.target.value })} type="number" min="0" step="0.01" placeholder="Max price" className="input" />
                    </div>
                    <div className="mt-3 flex flex-wrap items-center gap-2">
                        <select value={filters.couponEligible} onChange={(e) => setFilters({ ...filters, couponEligible: e.target.value })} className="input w-auto min-w-[11rem]">
                            <option value="">Coupon: All</option>
                            <option value="true">Coupon: Available</option>
                            <option value="false">Coupon: Unavailable</option>
                        </select>
                        <button type="submit" disabled={loading} className="btn-primary">
                            <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
                                <circle cx="11" cy="11" r="6" stroke="currentColor" strokeWidth="1.9" />
                                <path d="M20 20l-3.5-3.5" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
                            </svg>
                            Search
                        </button>
                        <button type="button" onClick={() => { void resetFilters() }} disabled={loading} className="btn-secondary">Reset</button>
                    </div>
                </div>
            </form>

            {/* Category chips */}
            <div className="card">
                <div className="card-body">
                    <p className="card-section-title mb-3">Browse by Category</p>
                    <div className="flex flex-wrap gap-2">
                        <button type="button" onClick={() => { void selectCategory('') }} disabled={loading}
                            className={!filters.category ? 'chip chip-active' : 'chip'}>
                            All Categories
                            <span className="rounded-full bg-surface-raised/70 px-1.5 py-0.5 text-xs font-semibold">{totalCategoryProducts}</span>
                        </button>
                        {categories.map((category) => (
                            <button key={category.id} type="button" onClick={() => { void selectCategory(category.slug) }}
                                disabled={loading} className={filters.category === category.slug ? 'chip chip-active' : 'chip'}>
                                {category.name}
                                <span className="rounded-full bg-surface-raised/70 px-1.5 py-0.5 text-xs font-semibold">{category.product_count}</span>
                            </button>
                        ))}
                    </div>
                </div>
            </div>

            {/* Result meta */}
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-content-muted">
                <span>Showing <span className="font-semibold text-content-default">{pageStart}–{pageEnd}</span> of {totalCount}</span>
                <span className="hidden h-1 w-1 rounded-full bg-surface-sunken sm:block"></span>
                <span>Category: <span className="font-medium text-content-default">{selectedCategoryLabel}</span></span>
            </div>

            {/* Loading skeletons */}
            {loading ? (
                <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
                    {[1, 2, 3, 4, 5, 6].map((n) => (
                        <div key={`sk-${n}`} className="card card-body space-y-4">
                            <div className="skeleton aspect-[4/3] w-full"></div>
                            <div className="skeleton h-4 w-1/3"></div>
                            <div className="skeleton h-5 w-3/4"></div>
                            <div className="skeleton h-4 w-full"></div>
                        </div>
                    ))}
                </div>
            ) : error ? (
                <div className="alert-error">{error}</div>
            ) : products.length === 0 ? (
                <div className="empty-state">
                    <div className="flex h-12 w-12 items-center justify-center rounded-full bg-surface-muted text-content-subtle">
                        <svg viewBox="0 0 24 24" fill="none" className="h-6 w-6">
                            <circle cx="11" cy="11" r="7" stroke="currentColor" strokeWidth="1.7" />
                            <path d="M20 20l-4-4" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
                        </svg>
                    </div>
                    <p className="empty-title">No products found</p>
                    <p className="empty-text">Try adjusting your filters or search terms.</p>
                    <button type="button" className="btn-secondary btn-sm mt-2" onClick={() => { void resetFilters() }}>Clear all filters</button>
                </div>
            ) : (
                <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
                    {products.map((product) => (
                        <article key={product.id} className="group card card-hover flex flex-col overflow-hidden">
                            <Link to={`/products/${product.id}`} className="media-frame m-4 mb-0 block">
                                <img src={product.image || fallbackImage} alt={product.name} className="product-media" loading="lazy" />
                            </Link>

                            <div className="flex flex-1 flex-col p-4">
                                <div className="mb-2 flex items-center justify-between gap-2">
                                    <span className="badge-neutral">{product.category_name || 'Uncategorized'}</span>
                                    <span className="text-xs text-content-muted">{product.sold_count} sold</span>
                                </div>

                                <h3 className="text-base font-semibold leading-snug text-content-strong">
                                    <Link to={`/products/${product.id}`} className="transition hover:text-brand-text-hover">
                                        {product.name}
                                    </Link>
                                </h3>

                                <p className="mt-1.5 line-clamp-2 flex-1 text-sm text-content-muted">{product.description}</p>

                                <div className="mt-4 flex items-center justify-between gap-3 border-t border-line-subtle pt-4">
                                    <span className="money text-xl">${product.price.toFixed(2)}</span>
                                    <div className="flex items-center gap-2">
                                        <Link to={`/products/${product.id}`} className="btn-secondary btn-sm">Details</Link>
                                        <button type="button" onClick={() => { void toggleFavorite(product) }} title={
                                            isFavorite(product.id) ? 'Remove from favorites' : 'Add to favorites'
                                        } className={isFavorite(product.id) ? 'btn-favorite-active btn-sm !px-2.5' : 'btn-favorite btn-sm !px-2.5'}>
                                            <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
                                                <path
                                                    d="M12 20s-7-4.6-9.2-8.1C1.2 9.2 2.4 6 5.4 5.3c1.7-.4 3.4.3 4.4 1.7l1.2 1.6 1.2-1.6c1-1.4 2.7-2.1 4.4-1.7 3 .7 4.2 3.9 2.6 6.6C19 15.4 12 20 12 20Z"
                                                    stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round"
                                                    fill={isFavorite(product.id) ? 'currentColor' : 'none'} />
                                            </svg>
                                        </button>
                                        <button type="button" onClick={() => { void addToCart(product) }} className="btn-primary btn-sm">Add to Cart</button>
                                    </div>
                                </div>
                            </div>
                        </article>
                    ))}
                </div>
            )}

            {/* Pagination */}
            {!loading && products.length > 0 && (
                <div className="flex items-center justify-center gap-2 pt-2">
                    <button type="button" onClick={() => { void goToPreviousPage() }} disabled={loading || !hasPreviousPage} className="btn-secondary">
                        <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
                            <path d="M14 6l-6 6 6 6" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round"
                                strokeLinejoin="round" />
                        </svg>
                        Previous
                    </button>
                    <span className="rounded-control border border-line-default bg-surface-raised px-4 py-2 text-sm font-medium text-content-default">
                        Page {currentPage}
                    </span>
                    <button type="button" onClick={() => { void goToNextPage() }} disabled={loading || !hasNextPage} className="btn-secondary">
                        Next
                        <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
                            <path d="M10 6l6 6-6 6" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round"
                                strokeLinejoin="round" />
                        </svg>
                    </button>
                </div>
            )}
        </section>
    )
}
