import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import api from '@/api'
import { useCart } from '@/stores/cart'
import { useFavorites, useIsFavorite } from '@/stores/favorites'

interface ProductDetail {
    id: number
    name: string
    category_name: string
    description: string
    price: number
    image: string | null
    created: string
    comment_count: number
    average_rating: number | null
}

interface ProductComment {
    id: number
    author_name: string
    rating: number
    content: string
    created: string
}

interface CommentForm {
    author_name: string
    rating: number
    content: string
}

const fallbackImage = 'https://placehold.co/600x400?text=Product'

const emptyCommentForm: CommentForm = {
    author_name: '',
    rating: 5,
    content: '',
}

const normalizeCollection = (data: unknown) => {
    if (Array.isArray(data)) {
        return data
    }
    const payload = data as { results?: unknown[] }
    return Array.isArray(payload?.results) ? payload.results : []
}

export default function ProductDetail() {
    const { id: routeId } = useParams<{ id: string }>()
    const loadFavorites = useFavorites((s) => s.loadFavorites)
    const toggleFavoriteStore = useFavorites((s) => s.toggleFavorite)

    const [loading, setLoading] = useState(true)
    const [error, setError] = useState('')
    const [product, setProduct] = useState<ProductDetail | null>(null)

    const [comments, setComments] = useState<ProductComment[]>([])
    const [commentsLoading, setCommentsLoading] = useState(false)
    const [commentsError, setCommentsError] = useState('')
    const [commentSubmitting, setCommentSubmitting] = useState(false)
    const [commentSubmitError, setCommentSubmitError] = useState('')

    const [commentForm, setCommentForm] = useState<CommentForm>({ ...emptyCommentForm })

    const isFavorite = useIsFavorite(product?.id ?? -1)

    const currentProductId = () => Number(routeId)

    const fetchProductDetail = async () => {
        setLoading(true)
        setError('')
        setProduct(null)

        const id = currentProductId()
        if (!Number.isInteger(id) || id <= 0) {
            setLoading(false)
            setError('Invalid product ID.')
            return
        }

        try {
            const response = await api.get(`/products/${id}/`)
            setProduct({
                id: Number(response.data.id),
                name: String(response.data.name),
                category_name: String(response.data.category_name || ''),
                description: String(response.data.description || ''),
                price: Number(response.data.price),
                image: response.data.image_url || response.data.image || null,
                created: String(response.data.created),
                comment_count: Number(response.data.comment_count || 0),
                average_rating:
                    response.data.average_rating === null
                        ? null
                        : Number(response.data.average_rating),
            })
        } catch (err: any) {
            if (err?.response?.status === 404) {
                setError('Product not found.')
            } else {
                setError('Failed to load product detail.')
            }
            console.error(err)
        } finally {
            setLoading(false)
        }
    }

    const fetchComments = async () => {
        setCommentsLoading(true)
        setCommentsError('')

        const id = currentProductId()
        if (!Number.isInteger(id) || id <= 0) {
            setComments([])
            setCommentsLoading(false)
            return
        }

        try {
            const response = await api.get(`/products/${id}/comments/`)
            const rawComments = normalizeCollection(response.data)
            setComments(
                rawComments.map((entry: any) => ({
                    id: Number(entry.id),
                    author_name: String(entry.author_name),
                    rating: Number(entry.rating),
                    content: String(entry.content),
                    created: String(entry.created),
                })),
            )
        } catch (err) {
            setCommentsError('Failed to load comments.')
            setComments([])
            console.error(err)
        } finally {
            setCommentsLoading(false)
        }
    }

    const reloadDetailAndComments = async () => {
        await Promise.all([fetchProductDetail(), fetchComments()])
    }

    const addToCart = async (target: ProductDetail) => {
        try {
            await api.post(`/cart/add/${target.id}/`, {
                quantity: 1,
                override: false,
            })
            useCart.getState().addItem({ ...target, image: target.image ?? '' })
        } catch (err) {
            console.error('Failed to add to cart:', err)
        }
    }

    const toggleFavorite = async (target: ProductDetail) => {
        try {
            await toggleFavoriteStore(target)
        } catch (err) {
            console.error('Failed to update favorites:', err)
        }
    }

    const submitComment = async () => {
        setCommentSubmitting(true)
        setCommentSubmitError('')

        const id = currentProductId()
        if (!Number.isInteger(id) || id <= 0) {
            setCommentSubmitting(false)
            setCommentSubmitError('Invalid product ID.')
            return
        }

        try {
            await api.post(`/products/${id}/comments/`, {
                author_name: commentForm.author_name,
                rating: commentForm.rating,
                content: commentForm.content,
            })
            setCommentForm({ ...emptyCommentForm })
            await reloadDetailAndComments()
        } catch (err: any) {
            setCommentSubmitError(
                err?.response?.data?.detail ||
                err?.response?.data?.content?.[0] ||
                'Failed to submit comment.',
            )
            console.error(err)
        } finally {
            setCommentSubmitting(false)
        }
    }

    const formatDate = (value: string) => new Date(value).toLocaleString()

    useEffect(() => {
        void Promise.all([loadFavorites(), reloadDetailAndComments()])
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [])

    // Mirrors the Vue `watch(() => route.params.id, ...)`: reload only when the id changes.
    const lastWatchedIdRef = useRef(routeId)
    useEffect(() => {
        if (lastWatchedIdRef.current === routeId) {
            return
        }
        lastWatchedIdRef.current = routeId
        void reloadDetailAndComments()
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [routeId])

    return (
        <section className="page">
            <Link to="/" className="btn-ghost btn-sm -ml-2 self-start">
                <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
                    <path d="M14 6l-6 6 6 6" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
                Back to products
            </Link>

            {loading ? (
                <div className="card card-body">
                    <div className="grid grid-cols-1 gap-8 lg:grid-cols-2">
                        <div className="skeleton aspect-[4/3] w-full"></div>
                        <div className="space-y-4">
                            <div className="skeleton h-4 w-1/4"></div>
                            <div className="skeleton h-8 w-3/4"></div>
                            <div className="skeleton h-6 w-1/3"></div>
                            <div className="skeleton h-20 w-full"></div>
                        </div>
                    </div>
                </div>
            ) : error ? (
                <div className="alert-error">{error}</div>
            ) : product ? (
                <>
                    {/* Hero */}
                    <article className="card overflow-hidden">
                        <div className="grid grid-cols-1 gap-0 lg:grid-cols-2">
                            <div className="media-frame m-4 mb-0 lg:m-6 lg:mr-0">
                                <img src={product.image || fallbackImage} alt={product.name} className="aspect-[4/3] w-full object-cover" />
                            </div>

                            <div className="flex flex-col p-6 lg:p-8">
                                <div className="mb-3 flex items-center gap-2">
                                    <span className="badge-brand">{product.category_name || 'Uncategorized'}</span>
                                    {product.average_rating !== null && (
                                        <span className="badge-warn">
                                            <svg viewBox="0 0 24 24" fill="currentColor" className="h-3 w-3">
                                                <path d="M12 3l2.6 5.6 6 .8-4.4 4.2 1.1 6-5.3-3-5.3 3 1.1-6L3.4 9.4l6-.8L12 3Z" />
                                            </svg>
                                            {product.average_rating} / 5
                                        </span>
                                    )}
                                </div>

                                <h1 className="text-2xl font-bold leading-tight text-content-strong sm:text-3xl">{product.name}</h1>

                                <p className="money mt-3 text-3xl">${product.price.toFixed(2)}</p>

                                <p className="mt-4 leading-relaxed text-content-muted">{product.description || 'No description provided.'}</p>

                                <dl className="mt-5 grid grid-cols-2 gap-3 border-t border-line-subtle pt-5 text-sm">
                                    <div>
                                        <dt className="text-content-muted">Reviews</dt>
                                        <dd className="font-semibold text-content-default">{product.comment_count}</dd>
                                    </div>
                                    <div>
                                        <dt className="text-content-muted">Published</dt>
                                        <dd className="font-semibold text-content-default">{formatDate(product.created)}</dd>
                                    </div>
                                </dl>

                                <div className="mt-6 flex flex-wrap gap-3">
                                    <button type="button" className="btn-primary btn-lg flex-1 sm:flex-none" onClick={() => { void addToCart(product) }}>
                                        <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
                                            <path d="M3 4h2.2l2.1 10.4a1.6 1.6 0 0 0 1.6 1.3h7.9a1.6 1.6 0 0 0 1.6-1.2L20 8H6" stroke="currentColor"
                                                strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
                                            <circle cx="9.5" cy="19.5" r="1.4" fill="currentColor" />
                                            <circle cx="17" cy="19.5" r="1.4" fill="currentColor" />
                                        </svg>
                                        Add to Cart
                                    </button>
                                    <button type="button"
                                        className={isFavorite ? 'btn-favorite-active btn-lg' : 'btn-favorite btn-lg'}
                                        onClick={() => { void toggleFavorite(product) }}>
                                        <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
                                            <path
                                                d="M12 20s-7-4.6-9.2-8.1C1.2 9.2 2.4 6 5.4 5.3c1.7-.4 3.4.3 4.4 1.7l1.2 1.6 1.2-1.6c1-1.4 2.7-2.1 4.4-1.7 3 .7 4.2 3.9 2.6 6.6C19 15.4 12 20 12 20Z"
                                                stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round"
                                                fill={isFavorite ? 'currentColor' : 'none'} />
                                        </svg>
                                        {isFavorite ? 'Saved' : 'Add to Favorites'}
                                    </button>
                                </div>
                            </div>
                        </div>
                    </article>

                    {/* Reviews */}
                    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                        <article className="card">
                            <div className="card-body">
                                <h3 className="mb-4 flex items-center gap-2 text-lg font-semibold text-content-strong">
                                    Customer Reviews
                                    <span className="badge-neutral">{product.comment_count}</span>
                                </h3>

                                {commentsLoading ? (
                                    <div className="space-y-3">
                                        {[1, 2].map((n) => (
                                            <div key={`cs-${n}`} className="space-y-2 rounded-control border border-line-default p-4">
                                                <div className="skeleton h-4 w-1/3"></div>
                                                <div className="skeleton h-4 w-full"></div>
                                            </div>
                                        ))}
                                    </div>
                                ) : commentsError ? (
                                    <p className="alert-error">{commentsError}</p>
                                ) : comments.length === 0 ? (
                                    <div className="empty-state !py-10">
                                        <div className="flex h-11 w-11 items-center justify-center rounded-full bg-surface-muted text-content-subtle">
                                            <svg viewBox="0 0 24 24" fill="none" className="h-5 w-5">
                                                <path d="M21 12a8 8 0 0 1-11.4 7.2L4 21l1.8-5.6A8 8 0 1 1 21 12Z" stroke="currentColor" strokeWidth="1.7"
                                                    strokeLinejoin="round" />
                                            </svg>
                                        </div>
                                        <p className="empty-title">No reviews yet</p>
                                        <p className="empty-text">Be the first to share your experience.</p>
                                    </div>
                                ) : (
                                    <div className="space-y-3">
                                        {comments.map((comment) => (
                                            <article key={comment.id} className="rounded-control border border-line-default p-4">
                                                <div className="flex items-center justify-between gap-3">
                                                    <p className="font-semibold text-content-strong">{comment.author_name}</p>
                                                    <p className="text-xs text-content-muted">{formatDate(comment.created)}</p>
                                                </div>
                                                <div className="mt-1.5 flex items-center gap-0.5">
                                                    {[1, 2, 3, 4, 5].map((star) => (
                                                        <svg key={star} viewBox="0 0 24 24" className={`h-3.5 w-3.5 ${star <= comment.rating ? 'text-amber-400' : 'text-content-subtle'}`}
                                                            fill="currentColor">
                                                            <path d="M12 3l2.6 5.6 6 .8-4.4 4.2 1.1 6-5.3-3-5.3 3 1.1-6L3.4 9.4l6-.8L12 3Z" />
                                                        </svg>
                                                    ))}
                                                    <span className="ml-1.5 text-xs font-medium text-content-muted">{comment.rating}/5</span>
                                                </div>
                                                <p className="mt-2 text-sm leading-relaxed text-content-default">{comment.content}</p>
                                            </article>
                                        ))}
                                    </div>
                                )}
                            </div>
                        </article>

                        <article className="card self-start">
                            <div className="card-body">
                                <h3 className="mb-1 text-lg font-semibold text-content-strong">Write a Review</h3>
                                <p className="mb-4 text-sm text-content-muted">Your feedback helps other shoppers.</p>

                                <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); void submitComment() }}>
                                    <div>
                                        <label className="label">Your name</label>
                                        <input value={commentForm.author_name}
                                            onChange={(e) => setCommentForm({ ...commentForm, author_name: e.target.value.trim() })}
                                            type="text" maxLength={100} placeholder="Jane Doe" required
                                            className="input" />
                                    </div>

                                    <div>
                                        <label className="label">Rating</label>
                                        <div className="flex items-center gap-1">
                                            {[1, 2, 3, 4, 5].map((value) => (
                                                <button key={value} type="button" className="rounded p-1 transition hover:scale-110"
                                                    aria-label={`Rate ${value} out of 5`} onClick={() => setCommentForm({ ...commentForm, rating: value })}>
                                                    <svg viewBox="0 0 24 24" className={`h-7 w-7 ${value <= commentForm.rating ? 'text-amber-400' : 'text-content-subtle'}`}
                                                        fill="currentColor">
                                                        <path d="M12 3l2.6 5.6 6 .8-4.4 4.2 1.1 6-5.3-3-5.3 3 1.1-6L3.4 9.4l6-.8L12 3Z" />
                                                    </svg>
                                                </button>
                                            ))}
                                            <span className="ml-2 text-sm font-semibold text-content-muted">{commentForm.rating} / 5</span>
                                        </div>
                                    </div>

                                    <div>
                                        <label className="label">Your review</label>
                                        <textarea value={commentForm.content}
                                            onChange={(e) => setCommentForm({ ...commentForm, content: e.target.value.trim() })}
                                            maxLength={2000} placeholder="Share your experience..."
                                            required rows={5} className="input resize-y"></textarea>
                                    </div>

                                    {commentSubmitError && <p className="alert-error">{commentSubmitError}</p>}

                                    <button type="submit" disabled={commentSubmitting} className="btn-primary btn-block">
                                        {commentSubmitting ? 'Submitting...' : 'Submit Review'}
                                    </button>
                                </form>
                            </div>
                        </article>
                    </div>
                </>
            ) : null}
        </section>
    )
}
