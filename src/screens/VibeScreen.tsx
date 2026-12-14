import { useState } from 'react'
import { getRecipeRecommendations, type Ingredient, type Preferences, type Recipe } from '../services/api'
import { PageHeader } from '../components/Illustrations'
import { DIET_OPTIONS, EFFORT_OPTIONS, TASTE_OPTIONS, TIME_OPTIONS, type Screen, type VibeTheme } from '../utils/kitchen'

export function VibeScreen({
  onNavigate,
  onFind,
  initialPreferences,
  ingredients,
}: {
  onNavigate: (s: Screen) => void
  onFind: (theme: VibeTheme, preferences: Preferences, recipes?: Recipe[]) => void
  initialPreferences: Preferences
  ingredients: Ingredient[]
}) {
  const [tastes, setTastes] = useState(new Set(initialPreferences.tastes))
  const [effort, setEffort] = useState<string | null>(initialPreferences.effort)
  const [time, setTime] = useState<string | null>(initialPreferences.time)
  const [diets, setDiets] = useState(new Set(initialPreferences.diets))
  const [generating, setGenerating] = useState(false)

  function toggle<T>(set: Set<T>, val: T): Set<T> {
    const n = new Set(set)
    n.has(val) ? n.delete(val) : n.add(val)
    return n
  }

  async function findMeal(surprise = false) {
    setGenerating(true)
    const selectedTheme: VibeTheme = surprise
      ? (['cozy', 'spicy', 'fresh', 'chef'] as VibeTheme[])[Math.floor(Math.random() * 4)]
      : tastes.has('spicy')
      ? 'spicy'
      : tastes.has('fresh')
      ? 'fresh'
      : effort === 'chef'
      ? 'chef'
      : 'cozy'
    const nextPreferences = { tastes: [...tastes], effort, time, diets: [...diets] }
    try {
      const res = await getRecipeRecommendations(ingredients, nextPreferences, selectedTheme, surprise)
      const finalTheme = (['cozy', 'spicy', 'fresh', 'chef'].includes(res.theme) ? res.theme : selectedTheme) as VibeTheme
      const resolvedRecipes = res.source === 'offline_fallback' ? undefined : res.recipes
      window.setTimeout(() => {
        setGenerating(false)
        onFind(finalTheme, nextPreferences, resolvedRecipes)
      }, 300)
    } catch {
      window.setTimeout(() => {
        setGenerating(false)
        onFind(selectedTheme, nextPreferences)
      }, 300)
    }
  }

  return (
    <div className="experience-shell screen-enter min-h-screen bg-butter flex flex-col paper-texture">
      <PageHeader onBack={() => onNavigate('ingredients')} label="Step 3 of 4" />

      <div className="flex-1 px-6 md:px-12 lg:px-20 py-10">
        <div className="max-w-4xl mx-auto space-y-6">
          <div className="screen-title text-center">
            <h1 className="font-heading text-4xl md:text-5xl font-semibold text-olive mb-3">
              Okay, chef. What's the vibe? 🎨
            </h1>
            <p className="font-body text-olive/60 text-lg">Tell us your preferences and we'll find the perfect match!</p>
          </div>

          <section className="bg-cream rounded-3xl p-6 md:p-8 border border-yellow/30 shadow-sm">
            <h2 className="font-heading text-2xl font-semibold text-olive mb-5 flex items-center gap-2">
              👅 Taste preferences
              <span className="font-body text-sm text-olive/40 font-normal">(pick all that apply)</span>
            </h2>
            <div className="flex flex-wrap gap-3">
              {TASTE_OPTIONS.map(({ id, label, emoji, bg }) => {
                const active = tastes.has(id)
                return (
                  <button
                    key={id}
                    onClick={() => setTastes(toggle(tastes, id))}
                    aria-pressed={active}
                    className={`vibe-sticker flex items-center gap-2 px-5 py-3 rounded-2xl font-body font-bold text-sm transition-all border-2 hover:scale-[1.04] ${
                      active
                        ? 'is-selected border-olive text-olive scale-[1.04] shadow-md'
                        : 'border-transparent text-olive/70 hover:border-yellow/50'
                    }`}
                    style={{ backgroundColor: bg }}
                  >
                    <span>{emoji}</span> {label}
                    {active && <span className="text-tomato text-xs">✓</span>}
                  </button>
                )
              })}
            </div>
          </section>

          <section className="bg-cream rounded-3xl p-6 md:p-8 border border-yellow/30 shadow-sm">
            <h2 className="font-heading text-2xl font-semibold text-olive mb-5 flex items-center gap-2">
              ⚡ Cooking effort
            </h2>
            <div className="grid sm:grid-cols-3 gap-4">
              {EFFORT_OPTIONS.map(({ id, label, emoji, desc }) => (
                <button
                  key={id}
                  onClick={() => setEffort(effort === id ? null : id)}
                  aria-pressed={effort === id}
                  className={`effort-card p-5 rounded-2xl text-left border-2 transition-all hover:scale-[1.02] ${
                    effort === id
                      ? 'is-selected border-olive bg-yellow/45 shadow-md'
                      : 'border-yellow/30 bg-vanilla hover:border-yellow hover:bg-yellow/20'
                  }`}
                >
                  <div className="text-4xl mb-2 effort-mascot">{emoji}</div>
                  <div className="font-body font-bold text-olive text-sm mb-1">{label}</div>
                  <div className="font-body text-olive/50 text-xs leading-snug">{desc}</div>
                  {effort === id && <div className="mt-2 font-body text-tomato text-xs font-bold">Selected ✓</div>}
                </button>
              ))}
            </div>
          </section>

          <section className="bg-cream rounded-3xl p-6 md:p-8 border border-yellow/30 shadow-sm">
            <h2 className="font-heading text-2xl font-semibold text-olive mb-5 flex items-center gap-2">
              ⏱️ How much time do you have?
            </h2>
            <div className="flex flex-wrap gap-3">
              {TIME_OPTIONS.map(t => (
                <button
                  key={t}
                  onClick={() => setTime(time === t ? null : t)}
                  aria-pressed={time === t}
                  className={`px-6 py-3 rounded-full font-body font-bold text-sm transition-all border-2 ${
                    time === t
                      ? 'bg-olive text-butter border-olive shadow-md'
                      : 'bg-vanilla text-olive border-yellow/40 hover:border-yellow hover:bg-yellow/20'
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>
          </section>

          <section className="bg-cream rounded-3xl p-6 md:p-8 border border-yellow/30 shadow-sm">
            <h2 className="font-heading text-2xl font-semibold text-olive mb-5 flex items-center gap-2">
              🥗 Dietary preferences
              <span className="font-body text-sm text-olive/40 font-normal">(optional)</span>
            </h2>
            <div className="flex flex-wrap gap-3">
              {DIET_OPTIONS.map(({ id, label, emoji }) => (
                <button
                  key={id}
                  onClick={() => setDiets(toggle(diets, id))}
                  aria-pressed={diets.has(id)}
                  className={`flex items-center gap-2 px-5 py-2.5 rounded-full font-body font-bold text-sm transition-all border-2 ${
                    diets.has(id)
                      ? 'bg-sage text-olive border-sage/80 shadow-sm'
                      : 'bg-vanilla text-olive/70 border-yellow/40 hover:border-sage hover:bg-sage/20'
                  }`}
                >
                  <span>{emoji}</span> {label}
                </button>
              ))}
            </div>
          </section>

          <div className="flex flex-col sm:flex-row gap-4 justify-center pb-8">
            <button
              onClick={() => findMeal(false)}
              disabled={generating}
              className="bg-olive text-butter font-body font-bold px-10 py-4 rounded-2xl text-lg hover:scale-[1.03] active:scale-[0.97] transition-transform shadow-lg"
            >
              Find my meal 🍽️
            </button>
            <button
              onClick={() => findMeal(true)}
              disabled={generating}
              className="bg-yellow text-olive font-body font-bold px-10 py-4 rounded-2xl text-lg hover:scale-[1.03] active:scale-[0.97] transition-transform border-2 border-olive/10 shadow-sm"
            >
              Surprise me! 🎲
            </button>
          </div>
        </div>
      </div>

      {generating && (
        <div className="loading-kitchen" role="status" aria-live="polite">
          <div className="loading-card">
            <div className="cooking-pot" aria-hidden="true">
              <span className="pot-lid">⌒</span>
              <span className="pot-body">◡</span>
              <span className="steam steam-one">♡</span>
              <span className="steam steam-two">〜</span>
            </div>
            <h2 className="font-heading text-3xl font-semibold text-olive">Tiny chefs at work!</h2>
            <div className="loading-phrases font-body font-bold text-tomato">
              <span>Peeking in the fridge…</span>
              <span>Scoring with LightGBM LambdaRank…</span>
              <span>Adding one last sprinkle…</span>
            </div>
            <div className="loading-dots"><i /><i /><i /></div>
          </div>
        </div>
      )}
    </div>
  )
}

