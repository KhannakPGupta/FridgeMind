import { useEffect, useMemo, useState } from 'react'
import { logRecipeFeedback, type Ingredient, type Preferences, type Recipe } from '../services/api'
import { PageHeader } from '../components/Illustrations'
import { FALLBACK_DISH_IMAGE, FALLBACK_RECIPES, parseRecipeMinutes, type Screen, type VibeTheme } from '../utils/kitchen'

export function ResultsScreen({
  onNavigate,
  onViewRecipe,
  onStartOver,
  theme,
  ingredients,
  preferences,
  recipes = FALLBACK_RECIPES,
}: {
  onNavigate: (s: Screen) => void
  onViewRecipe: (recipe: Recipe) => void
  onStartOver: () => void
  theme: VibeTheme
  ingredients: Ingredient[]
  preferences: Preferences
  recipes?: Recipe[]
}) {
  const uniqueRecipes = useMemo(() => {
    const seen = new Set<string>()
    return (recipes || []).filter(recipe => {
      const key = (recipe.name || '').trim().toLowerCase()
      if (!key || seen.has(key)) return false
      seen.add(key)
      return true
    })
  }, [recipes])

  const [saved, setSaved] = useState(() => {
    try {
      return new Set<number>(JSON.parse(localStorage.getItem('fridgemind-saved') ?? '[]'))
    } catch {
      return new Set<number>()
    }
  })
  const [tagFilter, setTagFilter] = useState<string | null>(null)
  const [cuisineFilter, setCuisineFilter] = useState<string | null>(null)
  const [maxMinutesFilter, setMaxMinutesFilter] = useState<number | null>(null)
  const [maxMissingOne, setMaxMissingOne] = useState(false)
  const [recipeOrder, setRecipeOrder] = useState(uniqueRecipes.map(recipe => recipe.id))
  const [isShuffled, setIsShuffled] = useState(false)

  useEffect(() => {
    setRecipeOrder(uniqueRecipes.map(recipe => recipe.id))
    setIsShuffled(false)
    setTagFilter(null)
    setCuisineFilter(null)
    setMaxMinutesFilter(null)
    setMaxMissingOne(false)
  }, [uniqueRecipes])

  function toggleSave(id: number) {
    setSaved(prev => {
      const n = new Set(prev)
      const adding = !n.has(id)
      adding ? n.add(id) : n.delete(id)
      localStorage.setItem('fridgemind-saved', JSON.stringify([...n]))
      if (adding) {
        logRecipeFeedback(id, 'save', ingredients, preferences)
      }
      return n
    })
  }

  const allTags = useMemo(() => [...new Set(uniqueRecipes.flatMap(r => r.tags))].slice(0, 8), [uniqueRecipes])
  const allCuisines = useMemo(
    () => [...new Set(uniqueRecipes.map(r => r.cuisine).filter((c): c is string => Boolean(c)))].slice(0, 8),
    [uniqueRecipes]
  )

  const pantryNames = new Set(ingredients.map(item => item.name.toLowerCase()))
  const pantryMatch = (recipe: Recipe) =>
    recipe.matched_ingredients
      ? recipe.matched_ingredients.length
      : recipe.ingredients.filter(item => pantryNames.has(item.name.toLowerCase())).length

  const orderedRecipes = recipeOrder
    .map(id => uniqueRecipes.find(recipe => recipe.id === id)!)
    .filter(Boolean)

  const displayed = orderedRecipes.filter(r => {
    if (tagFilter && !r.tags.includes(tagFilter)) return false
    if (cuisineFilter && r.cuisine !== cuisineFilter) return false
    if (maxMinutesFilter !== null && parseRecipeMinutes(r.time) > maxMinutesFilter) return false
    if (maxMissingOne && (r.missing_ingredients?.length ?? 0) > 1) return false
    return true
  })

  const hasActiveFilters = Boolean(tagFilter || cuisineFilter || maxMinutesFilter !== null || maxMissingOne)

  function clearAllFilters() {
    setTagFilter(null)
    setCuisineFilter(null)
    setMaxMinutesFilter(null)
    setMaxMissingOne(false)
  }

  function shuffleRecipes() {
    setIsShuffled(true)
    setRecipeOrder(previous => {
      const next = [...previous]
      for (let i = next.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1))
        ;[next[i], next[j]] = [next[j], next[i]]
      }
      return next
    })
  }

  function resetBestMatchOrder() {
    setIsShuffled(false)
    setRecipeOrder(uniqueRecipes.map(recipe => recipe.id))
  }

  return (
    <div className={`experience-shell screen-enter min-h-screen bg-butter flex flex-col paper-texture results-theme theme-${theme}`}>
      <PageHeader onBack={() => onNavigate('vibe')} label="Step 4 of 4" />

      <div className="flex-1 px-6 md:px-12 lg:px-20 py-10">
        <div className="max-w-5xl mx-auto">
          <div className="screen-title text-center mb-8">
            <div className="inline-flex items-center gap-2 bg-sage/50 border border-sage text-olive px-4 py-1.5 rounded-full font-body font-bold text-[0.7rem] tracking-[0.12em] uppercase mb-4">
              🎉 Ranked by LightGBM LambdaRank
            </div>
            <h1 className="font-heading text-4xl md:text-5xl font-semibold text-olive mb-3">
              We cooked up some magic! ✨
            </h1>
            <p className="font-body text-olive/60 text-lg">
              Based on your <strong>{ingredients.length} ingredients</strong> + your {theme} vibe — showing{' '}
              <strong>{displayed.length}</strong> of {uniqueRecipes.length} matches!
            </p>
          </div>

          {/* Smart Filter Bar: Quick Time, Missing <= 1, Cuisine & Dietary Tags */}
          <div className="bg-cream/90 rounded-2xl p-4 border border-yellow/40 shadow-2xs mb-7 space-y-3">
            <div className="flex items-center gap-2 flex-wrap justify-between">
              <div className="flex gap-2 flex-wrap items-center">
                <button
                  onClick={clearAllFilters}
                  aria-pressed={!hasActiveFilters}
                  className={`px-3.5 py-1.5 rounded-full font-body font-bold text-xs border transition-all ${
                    !hasActiveFilters
                      ? 'bg-olive text-butter border-olive'
                      : 'bg-vanilla text-olive border-yellow/40 hover:border-yellow'
                  }`}
                >
                  All ({uniqueRecipes.length})
                </button>
                <button
                  onClick={() => setMaxMissingOne(v => !v)}
                  aria-pressed={maxMissingOne}
                  className={`px-3.5 py-1.5 rounded-full font-body font-bold text-xs border transition-all ${
                    maxMissingOne
                      ? 'bg-tomato text-white border-tomato'
                      : 'bg-vanilla text-olive border-yellow/40 hover:border-yellow'
                  }`}
                >
                  ✨ Missing ≤ 1 item
                </button>
                {[15, 30].map(mins => (
                  <button
                    key={mins}
                    onClick={() => setMaxMinutesFilter(maxMinutesFilter === mins ? null : mins)}
                    aria-pressed={maxMinutesFilter === mins}
                    className={`px-3.5 py-1.5 rounded-full font-body font-bold text-xs border transition-all ${
                      maxMinutesFilter === mins
                        ? 'bg-tomato text-white border-tomato'
                        : 'bg-vanilla text-olive border-yellow/40 hover:border-yellow'
                    }`}
                  >
                    ⏱ ≤ {mins} min
                  </button>
                ))}
                {allTags.map(tag => (
                  <button
                    key={tag}
                    onClick={() => setTagFilter(tagFilter === tag ? null : tag)}
                    aria-pressed={tagFilter === tag}
                    className={`px-3.5 py-1.5 rounded-full font-body font-bold text-xs border transition-all ${
                      tagFilter === tag
                        ? 'bg-olive text-butter border-olive'
                        : 'bg-cream text-olive border-yellow/40 hover:border-yellow'
                    }`}
                  >
                    {tag}
                  </button>
                ))}
              </div>

              <div className="flex items-center gap-2">
                {isShuffled && (
                  <button
                    onClick={resetBestMatchOrder}
                    className="bg-vanilla text-olive font-body font-bold px-3.5 py-2 rounded-full text-xs border border-yellow/60 hover:bg-cream transition-colors"
                  >
                    ↺ Best match
                  </button>
                )}
                <button
                  onClick={shuffleRecipes}
                  className="flex items-center gap-1.5 bg-yellow text-olive font-body font-bold px-4 py-2 rounded-full text-xs hover:scale-105 transition-transform border border-yellow/60 shadow-sm"
                >
                  🎲 Shuffle
                </button>
              </div>
            </div>

            {allCuisines.length > 1 && (
              <div className="flex items-center gap-2 flex-wrap pt-2 border-t border-yellow/25">
                <span className="font-body text-[11px] font-extrabold uppercase tracking-wider text-olive/45">
                  Cuisine:
                </span>
                {allCuisines.map(c => (
                  <button
                    key={c}
                    onClick={() => setCuisineFilter(cuisineFilter === c ? null : c)}
                    aria-pressed={cuisineFilter === c}
                    className={`px-3 py-1 rounded-lg font-body font-bold text-[11px] border transition-all ${
                      cuisineFilter === c
                        ? 'bg-sage text-olive border-olive/40'
                        : 'bg-white/70 text-olive/75 border-yellow/35 hover:border-yellow'
                    }`}
                  >
                    🌍 {c}
                  </button>
                ))}
              </div>
            )}
          </div>

          {displayed.length === 0 && (
            <div className="bg-cream rounded-3xl p-10 border border-yellow/40 text-center mb-10 shadow-sm">
              <div className="text-5xl mb-3">🥗</div>
              <h3 className="font-heading text-2xl font-semibold text-olive mb-2">
                {hasActiveFilters ? 'No dishes match these active filters' : 'No recipes matched all your strict filters'}
              </h3>
              <p className="font-body text-olive/60 text-sm mb-5">
                {hasActiveFilters
                  ? 'Try clearing one of the quick filters above to see all ML recommendations.'
                  : 'We kept your dietary constraints strict for safety. Try relaxing a tag or adjusting your preferences.'}
              </p>
              {hasActiveFilters ? (
                <button
                  onClick={clearAllFilters}
                  className="bg-olive text-butter font-body font-bold px-6 py-3 rounded-xl text-sm hover:bg-[#4A5740] transition-colors"
                >
                  Clear active filters
                </button>
              ) : (
                <button
                  onClick={() => onNavigate('vibe')}
                  className="bg-tomato text-white font-body font-bold px-6 py-3 rounded-xl text-sm hover:bg-[#D4614F] transition-colors"
                >
                  ← Adjust dietary preferences
                </button>
              )}
            </div>
          )}

          {/* Recipe grid */}
          <div className="grid md:grid-cols-2 gap-6 mb-10">
            {displayed.map((recipe, i) => (
              <article
                key={recipe.id}
                role="button"
                tabIndex={0}
                onClick={() => onViewRecipe(recipe)}
                onKeyDown={e => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault()
                    onViewRecipe(recipe)
                  }
                }}
                className="recipe-note bg-cream rounded-3xl overflow-hidden border border-yellow/30 shadow-sm hover:shadow-xl transition-all hover:-translate-y-1 group cursor-pointer focus:outline-none focus:ring-2 focus:ring-tomato"
              >
                <div className="relative h-52 overflow-hidden" style={{ backgroundColor: recipe.accent }}>
                  <img
                    src={recipe.image || FALLBACK_DISH_IMAGE}
                    alt={recipe.name}
                    onError={e => {
                      const img = e.currentTarget
                      if (img.src !== FALLBACK_DISH_IMAGE) {
                        img.src = FALLBACK_DISH_IMAGE
                      }
                    }}
                    className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500"
                    loading={i < 2 ? 'eager' : 'lazy'}
                  />
                  <div className="absolute top-3 left-3 bg-olive/90 text-butter font-body font-bold text-xs px-3 py-1.5 rounded-full shadow-md backdrop-blur-sm">
                    {recipe.match ?? Math.min(99, 70 + pantryMatch(recipe) * 5)}% match 🎯
                  </div>
                  <button
                    onClick={e => {
                      e.stopPropagation()
                      toggleSave(recipe.id)
                    }}
                    aria-label={saved.has(recipe.id) ? 'Unsave recipe' : 'Save recipe'}
                    aria-pressed={saved.has(recipe.id)}
                    className={`save-heart absolute top-3 right-3 w-9 h-9 rounded-full flex items-center justify-center text-lg transition-all shadow-md ${
                      saved.has(recipe.id) ? 'is-saved bg-tomato text-white' : 'bg-white/85 text-olive hover:bg-white'
                    }`}
                  >
                    {saved.has(recipe.id) ? '♥' : '♡'}
                  </button>
                  <div className="absolute bottom-3 left-3 flex gap-1.5">
                    <span className="bg-black/55 backdrop-blur-xs text-white font-body font-bold text-[11px] px-2.5 py-1 rounded-full">
                      ⏱ {recipe.time}
                    </span>
                    <span className="bg-black/55 backdrop-blur-xs text-white font-body font-bold text-[11px] px-2.5 py-1 rounded-full">
                      {recipe.difficulty}
                    </span>
                    {recipe.cuisine && (
                      <span className="bg-black/55 backdrop-blur-xs text-white font-body font-bold text-[11px] px-2.5 py-1 rounded-full">
                        {recipe.cuisine}
                      </span>
                    )}
                  </div>
                </div>

                <div className="p-6">
                  <div className="flex flex-wrap gap-1.5 mb-3">
                    {recipe.tags.slice(0, 3).map(tag => (
                      <span
                        key={tag}
                        className="pantry-label bg-sage/35 text-olive font-body font-bold text-xs px-2.5 py-1 rounded-full border border-sage/30"
                      >
                        {tag}
                      </span>
                    ))}
                    <span className="bg-vanilla text-olive/45 font-body text-xs px-2.5 py-1 rounded-full">
                      {recipe.cal}
                    </span>
                  </div>

                  <h3 className="font-heading text-[1.3rem] font-semibold text-olive mb-2 leading-tight">
                    {recipe.name}
                  </h3>
                  <p className="font-body text-olive/55 text-sm leading-relaxed mb-3">{recipe.desc}</p>

                  {recipe.missing_ingredients && recipe.missing_ingredients.length > 0 ? (
                    <div className="mb-3 px-3 py-1.5 rounded-xl bg-peach/25 border border-peach/50 text-xs font-body flex items-center justify-between gap-1.5 text-olive/75">
                      <div className="flex items-center gap-1.5 truncate">
                        <span className="text-tomato font-extrabold">Missing:</span>
                        <span className="font-semibold truncate">{recipe.missing_ingredients.join(', ')}</span>
                      </div>
                      {recipe.substitution && (
                        <span className="shrink-0 text-[10px] font-extrabold text-olive/80 bg-yellow/50 px-2 py-0.5 rounded-md border border-yellow/60">
                          💡 Swap available
                        </span>
                      )}
                    </div>
                  ) : (
                    <div className="mb-3 px-3 py-1.5 rounded-xl bg-sage/30 border border-sage/50 text-xs font-body font-bold text-olive flex items-center gap-1.5">
                      <span>✨ 100% pantry match! Zero waste hero.</span>
                    </div>
                  )}

                  <div className="ai-reason mb-4">
                    <span>✦</span>
                    <p>
                      {recipe.ai_reason ||
                        `You have ${pantryMatch(recipe)} of ${recipe.ingredients.length} ingredients already, so this is a low-waste ${theme} match.`}
                    </p>
                  </div>

                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-0.5">
                      {[1, 2, 3, 4, 5].map(star => (
                        <span
                          key={star}
                          className={`text-base ${star <= Math.round(recipe.rating) ? 'text-yellow' : 'text-olive/15'}`}
                        >
                          ★
                        </span>
                      ))}
                      <span className="font-body text-olive/40 text-xs ml-1.5">{recipe.rating}</span>
                    </div>
                    <button
                      onClick={e => {
                        e.stopPropagation()
                        onViewRecipe(recipe)
                      }}
                      className="bg-tomato text-white font-body font-bold text-sm px-5 py-2.5 rounded-xl hover:bg-[#D4614F] hover:scale-105 transition-all shadow-sm"
                    >
                      View Recipe →
                    </button>
                  </div>
                </div>
              </article>
            ))}
          </div>

          <div className="bg-cream rounded-3xl p-8 border border-yellow/30 shadow-sm text-center mb-8">
            <div className="text-4xl mb-3">🍳</div>
            <h3 className="font-heading text-2xl font-semibold text-olive mb-2">Not quite hitting the spot?</h3>
            <p className="font-body text-olive/55 text-sm mb-6">
              Tweak your preferences or start fresh — we've got endless ideas for you!
            </p>
            <div className="flex flex-col sm:flex-row gap-3 justify-center">
              <button
                onClick={() => onNavigate('vibe')}
                className="bg-vanilla text-olive font-body font-bold px-8 py-3.5 rounded-2xl border-2 border-yellow/40 hover:border-yellow transition-all hover:scale-[1.02] shadow-sm"
              >
                ← Tweak preferences
              </button>
              <button
                onClick={() => onNavigate('ingredients')}
                className="bg-vanilla text-olive font-body font-bold px-8 py-3.5 rounded-2xl border-2 border-yellow/40 hover:border-yellow transition-all hover:scale-[1.02] shadow-sm"
              >
                Change ingredients
              </button>
              <button
                onClick={onStartOver}
                className="bg-olive text-butter font-body font-bold px-8 py-3.5 rounded-2xl hover:bg-[#4A5740] transition-all hover:scale-[1.02] shadow-sm"
              >
                Start over 🔄
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

