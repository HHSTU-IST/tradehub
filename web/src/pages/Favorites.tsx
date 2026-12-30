import { useEffect } from 'react'
import { Link } from 'react-router-dom'

import api from '@/api'
import { useCart } from '@/stores/cart'
import { useFavorites, useFavoritesTotal, type FavoriteProduct } from '@/stores/favorites'

const fallbackImage = 'https://placehold.co/600x400?text=Product'

function Favorites() {
    const addItem = useCart((s) => s.addItem)
    const items = useFavorites((s) => s.items)
    const loading = useFavorites((s) => s.loading)
    const loadFavorites = useFavorites((s) => s.loadFavorites)
    const removeFavoriteFromStore = useFavorites((s) => s.removeFavorite)
    const total = useFavoritesTotal()

    const addToCart = async (product: FavoriteProduct) => {
        try {
            await api.post(`/cart/add/${product.id}/`, {
                quantity: 1,
                override: false,
            })
            addItem({
                id: product.id,
                name: product.name,
                price: product.price,
                image: product.image ?? '',
            })
        } catch (error) {
            console.error('Failed to add to cart:', error)
        }
    }

    const removeFavorite = async (productId: number) => {
        try {
            await removeFavoriteFromStore(productId)
        } catch (error) {
            console.error('Failed to remove favorite:', error)
        }
    }

    useEffect(() => {
        void loadFavorites()
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [])

    return (
        <section className="page">
            <div className="flex flex-wrap items-end justify-between gap-4">
                <div>
                    <h2 className="page-title">Favorites</h2>
                    <p className="page-subtitle mt-1">
                        {total} {total === 1 ? 'saved item' : 'saved items'}
                    </p>
                </div>
                <Link to="/" className="btn-secondary btn-sm">
                    Browse products
                </Link>
            </div>

            {loading ? (
                <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
                    {Array.from({ length: 3 }, (_, n) => n + 1).map((n) => (
                        <div key={`sk-${n}`} className="card card-body space-y-4">
                            <div className="skeleton aspect-[4/3] w-full"></div>
                            <div className="skeleton h-5 w-3/4"></div>
                            <div className="skeleton h-4 w-full"></div>
                        </div>
                    ))}
                </div>
            ) : (
                <>
                    {items.length === 0 ? (
                        <div className="empty-state">
                            <div className="flex h-14 w-14 items-center justify-center rounded-full bg-status-danger-tint text-status-danger-fg">
                                <svg viewBox="0 0 24 24" fill="none" className="h-7 w-7">
                                    <path
                                        d="M12 20s-7-4.6-9.2-8.1C1.2 9.2 2.4 6 5.4 5.3c1.7-.4 3.4.3 4.4 1.7l1.2 1.6 1.2-1.6c1-1.4 2.7-2.1 4.4-1.7 3 .7 4.2 3.9 2.6 6.6C19 15.4 12 20 12 20Z"
                                        stroke="currentColor"
                                        strokeWidth="1.7"
                                        strokeLinejoin="round"
                                    />
                                </svg>
                            </div>
                            <p className="empty-title">No favorites yet</p>
                            <p className="empty-text">Tap the heart icon on any product to save it here for later.</p>
                            <Link to="/" className="btn-primary mt-2">
                                Browse products
                            </Link>
                        </div>
                    ) : (
                        <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
                            {items.map((item) => (
                                <article key={item.id} className="group card card-hover flex flex-col overflow-hidden">
                                    <Link to={`/products/${item.id}`} className="media-frame m-4 mb-0 block">
                                        <img src={item.image || fallbackImage} alt={item.name} className="product-media" loading="lazy" />
                                    </Link>

                                    <div className="flex flex-1 flex-col p-4">
                                        <h3 className="text-base font-semibold leading-snug text-content-strong">
                                            <Link to={`/products/${item.id}`} className="transition hover:text-brand-text-hover">
                                                {item.name}
                                            </Link>
                                        </h3>
                                        <p className="mt-1.5 line-clamp-2 flex-1 text-sm text-content-muted">{item.description}</p>

                                        <div className="mt-4 flex items-center justify-between gap-3 border-t border-line-subtle pt-4">
                                            <span className="money text-xl">${item.price}</span>
                                            <div className="flex items-center gap-2">
                                                <Link to={`/products/${item.id}`} className="btn-secondary btn-sm">
                                                    Details
                                                </Link>
                                                <button
                                                    type="button"
                                                    title="Remove from favorites"
                                                    className="btn-favorite btn-sm !px-2.5 hover:border-rose-400"
                                                    onClick={() => void removeFavorite(item.id)}
                                                >
                                                    <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
                                                        <path
                                                            d="M5 7h14M10 7V5h4v2M7 7l1 12h8l1-12"
                                                            stroke="currentColor"
                                                            strokeWidth="1.7"
                                                            strokeLinecap="round"
                                                            strokeLinejoin="round"
                                                        />
                                                    </svg>
                                                </button>
                                                <button type="button" className="btn-primary btn-sm" onClick={() => void addToCart(item)}>
                                                    Add to Cart
                                                </button>
                                            </div>
                                        </div>
                                    </div>
                                </article>
                            ))}
                        </div>
                    )}
                </>
            )}
        </section>
    )
}

export default Favorites
