import { useEffect, useState } from 'react'
import { fetchCatalogStats, type CatalogStats } from '../services/api'
import { DoodleSprinkles, FridgeHeroSVG } from '../components/Illustrations'
import type { Screen } from '../utils/kitchen'

export function HomeScreen({
  onNavigate,
  onSurpriseMe,
}: {
  onNavigate: (s: Screen) => void
  onSurpriseMe: () => void
}) {
  const [eyes, setEyes] = useState({ x: 0, y: 0 })
  const [catalogStats, setCatalogStats] = useState<CatalogStats | null>(null)
  const [showCatalogModal, setShowCatalogModal] = useState(false)

  useEffect(() => {
    let isMounted = true
    fetchCatalogStats().then(data => {
      if (isMounted && data) setCatalogStats(data)
    })
    return () => { isMounted = false }
  }, [])

  useEffect(() => {
    if (!showCatalogModal) return
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setShowCatalogModal(false)
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [showCatalogModal])

  return (
    <div className="experience-shell screen-enter min-h-screen bg-butter flex flex-col paper-texture">
      <nav className="app-header sticky top-0 z-50 px-6 md:px-12 py-4 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <span className="brand-mark" aria-hidden="true">F</span>
          <span className="font-heading text-[1.6rem] font-semibold text-olive tracking-wide">FridgeMind</span>
        </div>
        <div className="flex items-center gap-4 md:gap-6">
          <button
            onClick={() => setShowCatalogModal(true)}
            className="inline-flex items-center gap-1.5 font-body text-xs font-bold text-olive/80 hover:text-olive bg-cream px-3 py-1.5 rounded-full border border-yellow/50 hover:border-yellow shadow-2xs transition-all hover:scale-105"
            title="Explore our ML-indexed recipe catalog"
          >
            <span>🌍</span>
            <span>{catalogStats ? `${catalogStats.total_recipes.toLocaleString()}+ Dishes` : 'World Catalog'}</span>
          </button>
          <a href="#how" className="hidden md:block font-body text-olive/55 hover:text-olive transition-colors font-semibold text-sm">
            How it works ↓
          </a>
          <button
            onClick={() => onNavigate('input')}
            className="bg-tomato text-white font-body font-bold px-5 py-2.5 rounded-full hover:bg-[#D4614F] transition-all hover:scale-105 shadow-md text-sm"
          >
            Let's Cook! 🍳
          </button>
        </div>
      </nav>

      <section className="hero-section flex-1 px-6 md:px-12 lg:px-20 pt-12 md:pt-16 pb-12">
        <div className="max-w-7xl mx-auto grid md:grid-cols-2 gap-8 lg:gap-16 items-center min-h-[540px]">
          <div className="hero-copy space-y-6 order-2 md:order-1 relative">
            <div className="inline-flex items-center gap-2 bg-sage/50 border border-sage text-olive px-4 py-1.5 rounded-full font-body font-bold text-[0.7rem] tracking-[0.12em] uppercase">
              ✨ Your ML Cooking Buddy
            </div>
            <h1 className="font-heading text-5xl md:text-[3.8rem] lg:text-[4.4rem] font-semibold text-olive leading-[1.08] tracking-tight">
              Your fridge has<br />
              <span className="text-tomato italic">secrets.</span><br />
              Let's make dinner.
            </h1>
            <p className="font-body text-olive/65 text-lg leading-relaxed max-w-md">
              Show us what's hiding in your kitchen, pick your vibe, and let's turn those random ingredients into something{' '}
              <strong className="text-olive font-extrabold">absolutely delicious!</strong> 🍳
            </p>
            <div className="flex flex-wrap gap-3 pt-1">
              <button
                onClick={() => onNavigate('input')}
                className="bg-olive text-butter font-body font-bold px-8 py-4 rounded-2xl text-lg hover:scale-[1.03] active:scale-[0.97] transition-transform shadow-lg"
              >
                Let's Cook! →
              </button>
              <button
                onClick={onSurpriseMe}
                className="bg-yellow text-olive font-body font-bold px-8 py-4 rounded-2xl text-lg hover:scale-[1.03] active:scale-[0.97] transition-transform border-2 border-olive/10 shadow-sm"
              >
                Surprise Me! ✨
              </button>
            </div>
            <div className="flex items-center gap-3 pt-1">
              <div className="flex -space-x-2">
                {['🧑‍🍳', '👩‍🍳', '🧑', '👩'].map((e, i) => (
                  <div key={i} className="w-9 h-9 rounded-full bg-peach border-2 border-butter flex items-center justify-center text-sm shadow-sm">{e}</div>
                ))}
              </div>
              <span className="font-body text-sm text-olive/50 font-semibold">Powered by LightGBM LambdaRank &amp; 37k+ culinary baskets</span>
            </div>
          </div>

          <div
            className="hero-illustration flex justify-center items-center relative order-1 md:order-2"
            onMouseMove={event => {
              const rect = event.currentTarget.getBoundingClientRect()
              setEyes({
                x: Math.max(-5, Math.min(5, (event.clientX - rect.left - rect.width / 2) / 35)),
                y: Math.max(-4, Math.min(4, (event.clientY - rect.top - rect.height / 2) / 45)),
              })
            }}
            onMouseLeave={() => setEyes({ x: 0, y: 0 })}
          >
            <div
              className="absolute inset-0 rounded-[50%_42%_58%_46%/46%_54%_42%_58%] opacity-55"
              style={{ background: 'radial-gradient(ellipse at 50% 50%, #FFD5C2 0%, #FFF1B8 65%, transparent 100%)' }}
            />
            <FridgeHeroSVG eyeX={eyes.x} eyeY={eyes.y} className="w-full max-w-[320px] md:max-w-[390px] relative z-10 fridge-float" />
            <DoodleSprinkles />
          </div>
        </div>
      </section>

      <div className="ingredient-marquee" aria-hidden="true">
        <div className="marquee-track">
          <span>FRESH IDEAS</span><i>✦</i><span>ZERO WASTE</span><i>🍅</i><span>COOK YOUR MOOD</span><i>✿</i>
          <span>FRESH IDEAS</span><i>✦</i><span>ZERO WASTE</span><i>🍅</i><span>COOK YOUR MOOD</span><i>✿</i>
        </div>
      </div>

      <section id="how" className="px-6 md:px-12 lg:px-20 py-16 bg-vanilla">
        <div className="max-w-7xl mx-auto">
          <div className="text-center mb-12">
            <span className="inline-block font-body font-bold text-[0.7rem] uppercase tracking-[0.12em] text-tomato bg-pink/40 px-4 py-1.5 rounded-full mb-4 border border-pink">
              The Magic
            </span>
            <h2 className="font-heading text-4xl md:text-5xl font-semibold text-olive">
              Three easy steps ✨
            </h2>
            <p className="font-body text-olive/50 mt-2 text-lg">From empty fridge to dinner table in minutes</p>
          </div>
          <div className="grid md:grid-cols-3 gap-6">
            {[
              { n: '01', emoji: '📸', title: 'Scan or type', desc: 'Upload a fridge photo or paste comma-separated ingredients with instant ML autocomplete.' },
              { n: '02', emoji: '🎨', title: 'Pick your vibe', desc: 'Spicy or sweet? Lazy mode or chef era? Vegetarian or high-protein? You decide.' },
              { n: '03', emoji: '🍽️', title: 'Get inspired!', desc: 'LightGBM LambdaRank + 64-d ingredient embeddings surface the highest-fit recipes in milliseconds.' },
            ].map(({ n, emoji, title, desc }) => (
              <div key={n} className="scrap-card relative bg-cream rounded-3xl p-8 border border-yellow/30 shadow-sm hover:shadow-md transition-shadow overflow-hidden group">
                <span className="absolute top-5 right-6 font-heading text-[5rem] text-yellow/35 font-semibold leading-none select-none group-hover:text-yellow/50 transition-colors">{n}</span>
                <div className="text-5xl mb-4">{emoji}</div>
                <h3 className="font-heading text-2xl font-semibold text-olive mb-2">{title}</h3>
                <p className="font-body text-olive/55 leading-relaxed text-sm">{desc}</p>
              </div>
            ))}
          </div>
          <div className="text-center mt-12">
            <button
              onClick={() => onNavigate('input')}
              className="bg-tomato text-white font-body font-bold px-10 py-4 rounded-2xl text-lg hover:bg-[#D4614F] hover:scale-[1.03] transition-all shadow-lg"
            >
              Start cooking now →
            </button>
          </div>
        </div>
      </section>

      <footer className="px-6 md:px-12 py-6 bg-vanilla border-t border-yellow/30 text-center">
        <p className="font-body text-olive/40 text-sm">Made with 🧡 by FridgeMind &nbsp;·&nbsp; Your kitchen, your mood, your next meal.</p>
      </footer>

      {showCatalogModal && (
        <div
          onClick={e => {
            if (e.target === e.currentTarget) setShowCatalogModal(false)
          }}
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-olive/50 backdrop-blur-sm animate-fade-in"
          role="dialog"
          aria-modal="true"
        >
          <div className="bg-cream rounded-3xl p-6 md:p-8 max-w-2xl w-full border-2 border-yellow/40 shadow-2xl space-y-5 max-h-[90vh] flex flex-col paper-texture">
            <div className="flex items-center justify-between border-b border-yellow/30 pb-3">
              <div>
                <h3 className="font-heading text-2xl font-semibold text-olive flex items-center gap-2">
                  <span>🌍</span> World Recipe Catalog
                </h3>
                <p className="font-body text-xs text-olive/60 mt-0.5">SQLite FTS5 + TF-IDF + 64-d Embeddings + LightGBM LambdaRank</p>
              </div>
              <button
                onClick={() => setShowCatalogModal(false)}
                className="w-8 h-8 rounded-full bg-peach/40 hover:bg-peach text-olive flex items-center justify-center font-bold text-sm transition-colors"
                aria-label="Close catalog dialog"
              >
                ✕
              </button>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              <div className="bg-white/80 p-3.5 rounded-2xl border border-yellow/30 text-center">
                <span className="block font-heading text-3xl font-semibold text-tomato">{catalogStats?.total_recipes.toLocaleString() || '4,678+'}</span>
                <span className="font-body text-[11px] uppercase tracking-wider font-extrabold text-olive/60">Total Dishes</span>
              </div>
              <div className="bg-white/80 p-3.5 rounded-2xl border border-yellow/30 text-center">
                <span className="block font-heading text-3xl font-semibold text-olive">{catalogStats ? Object.keys(catalogStats.by_cuisine).length : '19'}</span>
                <span className="font-body text-[11px] uppercase tracking-wider font-extrabold text-olive/60">World Cuisines</span>
              </div>
              <div className="bg-white/80 p-3.5 rounded-2xl border border-yellow/30 text-center col-span-2 sm:col-span-1">
                <span className="block font-heading text-3xl font-semibold text-olive">&lt; 25ms</span>
                <span className="font-body text-[11px] uppercase tracking-wider font-extrabold text-olive/60">ML Ranking</span>
              </div>
            </div>

            <div>
              <h4 className="font-heading text-base font-semibold text-olive mb-2.5">Cuisine Diversity:</h4>
              <div className="flex flex-wrap gap-2 max-h-52 overflow-y-auto pr-1">
                {catalogStats && catalogStats.by_cuisine ? (
                  Object.entries(catalogStats.by_cuisine)
                    .sort(([, a], [, b]) => b - a)
                    .map(([cuisine, count]) => (
                      <span key={cuisine} className="px-3 py-1.5 rounded-xl bg-white/70 border border-yellow/40 font-body text-xs font-bold text-olive flex items-center gap-1.5 shadow-2xs">
                        <span>🥘</span>
                        <span>{cuisine}</span>
                        <span className="bg-yellow/50 text-[10px] px-1.5 py-0.5 rounded-md font-extrabold">{count}</span>
                      </span>
                    ))
                ) : null}
              </div>
            </div>

            <div className="flex items-center justify-between pt-2 border-t border-yellow/30">
              <button
                onClick={() => setShowCatalogModal(false)}
                className="bg-vanilla text-olive font-body font-bold text-xs px-5 py-2.5 rounded-xl border border-yellow/40 hover:border-yellow"
              >
                Close
              </button>
              <button
                onClick={() => {
                  setShowCatalogModal(false)
                  onNavigate('input')
                }}
                className="bg-tomato hover:bg-[#d04332] text-white font-body font-bold text-xs px-6 py-2.5 rounded-xl transition-all shadow-sm hover:scale-105"
              >
                Start Cooking Now →
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

