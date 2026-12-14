import { useEffect, useMemo, useState } from 'react'
import {
  calculateRecipeNutrition,
  getRecipeNutrition,
  logRecipeFeedback,
  lookupSubstitutions,
  substituteRecipeIngredient,
  type Ingredient,
  type NutritionSummary,
  type Preferences,
  type Recipe,
  type RecipeIngredient,
  type SubstitutionOption,
} from '../services/api'
import { IngredientIcon, PageHeader } from '../components/Illustrations'
import { FALLBACK_DISH_IMAGE, formatSecondsMMSS, playKitchenChime, type Screen } from '../utils/kitchen'

interface StepTimerState {
  remaining: number
  running: boolean
  finished: boolean
}

export function RecipeDetailScreen({
  recipe,
  onNavigate,
  pantry,
  preferences,
  onUpdateRecipe,
}: {
  recipe: Recipe
  onNavigate: (screen: Screen) => void
  pantry: Ingredient[]
  preferences: Preferences
  onUpdateRecipe?: (recipe: Recipe) => void
}) {
  const [currentRecipe, setCurrentRecipe] = useState<Recipe>(recipe)
  const [swapModalOpen, setSwapModalOpen] = useState(false)
  const [swapTarget, setSwapTarget] = useState<string>('')
  const [swapOptions, setSwapOptions] = useState<SubstitutionOption[]>([])
  const [loadingSwaps, setLoadingSwaps] = useState(false)
  const [swapToast, setSwapToast] = useState<string | null>(null)
  const [isApplyingSwap, setIsApplyingSwap] = useState(false)
  const [copiedGrocery, setCopiedGrocery] = useState(false)

  useEffect(() => {
    setCurrentRecipe(recipe)
  }, [recipe])

  useEffect(() => {
    if (!swapModalOpen) return
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setSwapModalOpen(false)
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [swapModalOpen])

  const storageKey = `fridgemind-cooking-${currentRecipe.id}`
  const savedCooking = (() => {
    try {
      return JSON.parse(localStorage.getItem(storageKey) ?? '{}') as {
        servings?: number
        checked?: number[]
        activeStep?: number
      }
    } catch {
      return {}
    }
  })()

  const [servings, setServings] = useState(savedCooking.servings ?? currentRecipe.servings)
  const [checked, setChecked] = useState(new Set(savedCooking.checked ?? []))
  const [activeStep, setActiveStep] = useState(savedCooking.activeStep ?? 0)
  const [focusMode, setFocusMode] = useState(false)
  const [completed, setCompleted] = useState(false)
  const [nutrition, setNutrition] = useState<NutritionSummary | null>(null)
  const [loadingNutrition, setLoadingNutrition] = useState(false)

  // Concurrent multi-step timers: each step maintains its own independent countdown!
  const [stepTimersState, setStepTimersState] = useState<Record<number, StepTimerState>>(() => {
    const init: Record<number, StepTimerState> = {}
    currentRecipe.steps.forEach((_, idx) => {
      init[idx] = { remaining: currentRecipe.stepTimers[idx] || 0, running: false, finished: false }
    })
    return init
  })

  // Reset timers when switching to a different recipe ID
  useEffect(() => {
    const init: Record<number, StepTimerState> = {}
    currentRecipe.steps.forEach((_, idx) => {
      init[idx] = { remaining: currentRecipe.stepTimers[idx] || 0, running: false, finished: false }
    })
    setStepTimersState(init)
    setActiveStep(0)
    setCompleted(false)
  }, [currentRecipe.id])

  const anyTimerRunning = Object.values(stepTimersState).some(t => t.running)

  // Single 1s ticker advancing ALL concurrently running step timers independently
  useEffect(() => {
    if (!anyTimerRunning) return
    const interval = window.setInterval(() => {
      setStepTimersState(prev => {
        const next: Record<number, StepTimerState> = { ...prev }
        let chimeTriggered = false
        for (const key of Object.keys(prev)) {
          const idx = Number(key)
          const t = prev[idx]
          if (!t.running) continue
          if (t.remaining <= 1) {
            next[idx] = { remaining: 0, running: false, finished: true }
            chimeTriggered = true
          } else {
            next[idx] = { ...t, remaining: t.remaining - 1 }
          }
        }
        if (chimeTriggered) {
          playKitchenChime('timer')
          if ('vibrate' in navigator) navigator.vibrate([180, 80, 180])
        }
        return next
      })
    }, 1000)
    return () => window.clearInterval(interval)
  }, [anyTimerRunning])

  useEffect(() => {
    let isMounted = true
    setLoadingNutrition(true)
    const baseServings = currentRecipe.servings || 2
    calculateRecipeNutrition(currentRecipe.ingredients, servings, baseServings)
      .then(data => data ?? getRecipeNutrition(currentRecipe.id, servings))
      .then(data => {
        if (!isMounted) return
        if (data) {
          setNutrition(data)
        } else {
          const perServingCal = parseInt(currentRecipe.cal) || 300
          const protein = 18
          const carbs = 25
          const fat = 14
          const totalMacroCal = protein * 4 + carbs * 4 + fat * 9
          setNutrition({
            calories: perServingCal,
            protein_g: protein,
            carbs_g: carbs,
            fat_g: fat,
            total_calories: perServingCal * servings,
            total_protein_g: protein * servings,
            total_carbs_g: carbs * servings,
            total_fat_g: fat * servings,
            servings,
            basis: 'USDA FoodData Central estimate',
            assumptions: `Per-serving estimate (${perServingCal * servings} kcal total for ${servings} servings)`,
            macro_ratios: {
              protein_pct: Math.round(((protein * 4) / totalMacroCal) * 100),
              carbs_pct: Math.round(((carbs * 4) / totalMacroCal) * 100),
              fat_pct: Math.round(((fat * 9) / totalMacroCal) * 100),
            },
          })
        }
      })
      .catch(() => {})
      .finally(() => {
        if (isMounted) setLoadingNutrition(false)
      })
    return () => {
      isMounted = false
    }
  }, [currentRecipe.id, currentRecipe.ingredients, servings, currentRecipe.cal, currentRecipe.servings])

  useEffect(() => {
    localStorage.setItem(storageKey, JSON.stringify({ servings, checked: [...checked], activeStep }))
  }, [activeStep, checked, servings, storageKey])

  useEffect(() => {
    if (!anyTimerRunning) return
    const warnBeforeLeaving = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warnBeforeLeaving)
    return () => window.removeEventListener('beforeunload', warnBeforeLeaving)
  }, [anyTimerRunning])

  useEffect(() => {
    const wakeLockNavigator = navigator as Navigator & {
      wakeLock?: { request: (type: 'screen') => Promise<{ release: () => Promise<void> }> }
    }
    let lock: { release: () => Promise<void> } | undefined
    if (focusMode && wakeLockNavigator.wakeLock)
      wakeLockNavigator.wakeLock
        .request('screen')
        .then(value => {
          lock = value
        })
        .catch(() => undefined)
    return () => {
      lock?.release().catch(() => undefined)
    }
  }, [focusMode])

  function toggleStepTimer(stepIdx: number) {
    setStepTimersState(prev => {
      const cur = prev[stepIdx] ?? { remaining: currentRecipe.stepTimers[stepIdx] || 0, running: false, finished: false }
      if (cur.remaining <= 0 && !cur.running) return prev
      return { ...prev, [stepIdx]: { ...cur, running: !cur.running, finished: false } }
    })
  }

  function resetStepTimer(stepIdx: number) {
    setStepTimersState(prev => ({
      ...prev,
      [stepIdx]: { remaining: currentRecipe.stepTimers[stepIdx] || 0, running: false, finished: false },
    }))
  }

  function formatAmount(ingredient: RecipeIngredient) {
    const scaled = ingredient.amount * (servings / (currentRecipe.servings || 2))
    const amount = Number.isInteger(scaled) ? String(scaled) : String(Math.round(scaled * 10) / 10)
    return `${amount}${ingredient.unit ? ` ${ingredient.unit}` : ''}`
  }

  async function openSwapModal(targetName?: string) {
    const ingredientName = targetName || currentRecipe.ingredients[0]?.name || ''
    setSwapTarget(ingredientName)
    setSwapModalOpen(true)
    setLoadingSwaps(true)
    try {
      const options = await lookupSubstitutions(ingredientName)
      setSwapOptions(options)
    } catch {
      setSwapOptions([])
    } finally {
      setLoadingSwaps(false)
    }
  }

  async function handleSelectSwapTarget(name: string) {
    setSwapTarget(name)
    setLoadingSwaps(true)
    try {
      const options = await lookupSubstitutions(name)
      setSwapOptions(options)
    } catch {
      setSwapOptions([])
    } finally {
      setLoadingSwaps(false)
    }
  }

  async function handleApplySwap(original: string, substituteWith: string) {
    setIsApplyingSwap(true)
    try {
      const res = await substituteRecipeIngredient(currentRecipe, original, substituteWith)
      setCurrentRecipe(res.recipe)
      if (onUpdateRecipe) onUpdateRecipe(res.recipe)
      logRecipeFeedback(currentRecipe.id, 'swap', pantry, preferences)
      playKitchenChime('complete')
      setSwapToast(res.message)
      setSwapModalOpen(false)
      window.setTimeout(() => setSwapToast(null), 5000)
    } catch (err) {
      console.warn('Failed to apply swap:', err)
    } finally {
      setIsApplyingSwap(false)
    }
  }

  const matchedFromBackend = useMemo(
    () => new Set((currentRecipe.matched_ingredients ?? []).map(m => m.toLowerCase())),
    [currentRecipe.matched_ingredients]
  )
  const pantryKeys = useMemo(() => {
    const set = new Set<string>()
    for (const item of pantry) {
      const lower = item.name.trim().toLowerCase()
      set.add(lower)
      if (lower.endsWith('es') && lower.length > 4) set.add(lower.slice(0, -2))
      if (lower.endsWith('s') && lower.length > 3) set.add(lower.slice(0, -1))
    }
    return set
  }, [pantry])

  const isIngredientInPantry = (name: string) => {
    const lower = name.trim().toLowerCase()
    if (matchedFromBackend.has(lower) || pantryKeys.has(lower)) return true
    if (lower.endsWith('es') && pantryKeys.has(lower.slice(0, -2))) return true
    if (lower.endsWith('s') && pantryKeys.has(lower.slice(0, -1))) return true
    return false
  }

  const missingRecipeIngredients = currentRecipe.ingredients.filter(item => !isIngredientInPantry(item.name))
  const availableCount = currentRecipe.ingredients.length - missingRecipeIngredients.length

  async function copyMissingGroceryList() {
    if (missingRecipeIngredients.length === 0) return
    const lines = [
      `Grocery List for ${currentRecipe.name} (${servings} ${servings === 1 ? 'serving' : 'servings'}):`,
      ...missingRecipeIngredients.map(i => `- ${i.name} (${formatAmount(i)})`),
    ]
    try {
      await navigator.clipboard.writeText(lines.join('\n'))
      setCopiedGrocery(true)
      window.setTimeout(() => setCopiedGrocery(false), 2500)
    } catch {
      // Fallback for non-secure contexts
      const ta = document.createElement('textarea')
      ta.value = lines.join('\n')
      document.body.appendChild(ta)
      ta.select()
      document.execCommand('copy')
      document.body.removeChild(ta)
      setCopiedGrocery(true)
      window.setTimeout(() => setCopiedGrocery(false), 2500)
    }
  }

  const activeTimer = stepTimersState[activeStep] ?? {
    remaining: currentRecipe.stepTimers[activeStep] || 0,
    running: false,
    finished: false,
  }
  const runningOtherTimers = Object.entries(stepTimersState)
    .map(([k, v]) => ({ idx: Number(k), ...v }))
    .filter(t => t.idx !== activeStep && (t.running || t.finished))

  return (
    <div className="experience-shell screen-enter min-h-screen bg-butter flex flex-col paper-texture cooking-world">
      <PageHeader
        onBack={() => {
          if (!anyTimerRunning || window.confirm('One or more timers are still running. Leave cooking mode?')) {
            onNavigate('results')
          }
        }}
        label="Cooking mode"
      />

      <main className="flex-1 px-5 md:px-12 lg:px-20 py-8">
        <div className="max-w-6xl mx-auto">
          {swapToast && (
            <div
              className="mb-6 p-4 rounded-2xl bg-sage/40 border border-sage/80 flex items-center justify-between font-body text-sm text-olive shadow-sm animate-fade-in"
              role="status"
            >
              <span className="flex items-center gap-2">
                <span className="text-xl">🎉</span>
                <strong>{swapToast}</strong>
              </span>
              <button onClick={() => setSwapToast(null)} className="text-olive/60 hover:text-olive text-sm font-bold ml-2">
                ✕
              </button>
            </div>
          )}

          <section className="recipe-hero-card">
            <img
              src={currentRecipe.image || FALLBACK_DISH_IMAGE}
              alt={currentRecipe.name}
              onError={e => {
                const img = e.currentTarget
                if (img.src !== FALLBACK_DISH_IMAGE) img.src = FALLBACK_DISH_IMAGE
              }}
            />
            <div className="recipe-hero-copy">
              <span className="font-body font-extrabold text-xs uppercase tracking-[.14em] text-tomato">
                FridgeMind kitchen notebook
              </span>
              <h1 className="font-heading text-4xl md:text-6xl font-semibold text-olive leading-tight">
                {currentRecipe.name}
              </h1>
              <p className="font-body text-olive/60 text-lg">{currentRecipe.desc}</p>
              {currentRecipe.badges && currentRecipe.badges.length > 0 && (
                <div className="flex flex-wrap gap-1.5 my-1">
                  {currentRecipe.badges.map(b => (
                    <span
                      key={b}
                      className={`font-body font-extrabold text-[10px] px-2.5 py-0.5 rounded-full uppercase tracking-wider ${
                        b.startsWith('Swapped')
                          ? 'bg-tomato text-white shadow-2xs'
                          : 'bg-sage/45 text-olive border border-sage/60'
                      }`}
                    >
                      {b.startsWith('Swapped') ? `🔄 ${b}` : b}
                    </span>
                  ))}
                </div>
              )}
              <div className="flex flex-wrap gap-3">
                <span>⏱ {currentRecipe.time}</span>
                <span>🍳 {currentRecipe.difficulty}</span>
                <span>🔥 {nutrition ? `${nutrition.calories} kcal/serving` : currentRecipe.cal}</span>
                <span className="text-tomato font-extrabold">Serving {servings}</span>
              </div>
              <p className="font-body font-extrabold text-sm text-olive/70">
                You already have {availableCount} of {currentRecipe.ingredients.length} ingredients.
              </p>
            </div>
          </section>

          <div className={`recipe-workspace ${focusMode ? 'is-focus-mode' : ''}`}>
            <aside className="ingredient-checklist">
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-heading text-2xl font-semibold">Ingredients</h2>
                <div className="serving-control" aria-label={`${servings} servings`}>
                  <button aria-label="Decrease servings" onClick={() => setServings(value => Math.max(1, value - 1))}>
                    −
                  </button>
                  <strong>{servings}</strong>
                  <button aria-label="Increase servings" onClick={() => setServings(value => Math.min(12, value + 1))}>
                    +
                  </button>
                </div>
              </div>

              {missingRecipeIngredients.length > 0 && (
                <button
                  type="button"
                  onClick={copyMissingGroceryList}
                  className="w-full mb-3 px-3.5 py-2 rounded-xl bg-yellow/45 hover:bg-yellow/70 border border-yellow/70 font-body text-xs font-bold text-olive flex items-center justify-center gap-2 transition-colors"
                >
                  <span>{copiedGrocery ? '✅' : '🛒'}</span>
                  <span>
                    {copiedGrocery
                      ? `Copied ${missingRecipeIngredients.length} missing items!`
                      : `Copy Missing Grocery List (${missingRecipeIngredients.length})`}
                  </span>
                </button>
              )}

              {currentRecipe.ingredients.map((item, index) => {
                const inPantry = isIngredientInPantry(item.name)
                const toggleChecked = () =>
                  setChecked(current => {
                    const next = new Set(current)
                    next.has(index) ? next.delete(index) : next.add(index)
                    return next
                  })
                return (
                  <div
                    key={`${item.name}-${index}`}
                    role="button"
                    tabIndex={0}
                    aria-pressed={checked.has(index)}
                    onClick={toggleChecked}
                    onKeyDown={e => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault()
                        toggleChecked()
                      }
                    }}
                    className={`check-ingredient ${checked.has(index) ? 'is-checked' : ''}`}
                  >
                    <span className="custom-check">{checked.has(index) ? '✓' : ''}</span>
                    <IngredientIcon name={item.name} className="w-8 h-8" />
                    <span>
                      {item.name}
                      <em className={inPantry ? 'pantry-have' : 'pantry-need'}>{inPantry ? 'have' : 'need'}</em>
                    </span>
                    <div className="flex items-center gap-2 ml-auto">
                      <small>{formatAmount(item)}</small>
                      <button
                        type="button"
                        onClick={e => {
                          e.stopPropagation()
                          openSwapModal(item.name)
                        }}
                        title={`Explore culinary swaps for ${item.name}`}
                        className="px-2 py-0.5 rounded-lg text-[10px] font-body font-bold text-olive/80 hover:text-white bg-peach/40 hover:bg-tomato border border-peach/70 transition-all flex items-center gap-1 shadow-2xs"
                      >
                        <span>🔄</span>
                        <span className="hidden sm:inline">Swap</span>
                      </button>
                    </div>
                  </div>
                )
              })}

              <div className="substitution-note group">
                <div className="flex items-center justify-between mb-1.5">
                  <strong className="text-olive flex items-center gap-1">
                    <span>💡</span> Culinary Substitutions
                  </strong>
                  <button
                    type="button"
                    onClick={() => openSwapModal(currentRecipe.ingredients[0]?.name)}
                    className="text-xs font-body font-extrabold text-tomato hover:text-[#b53a29] underline decoration-dotted flex items-center gap-1 hover:scale-105 transition-transform"
                  >
                    <span>✨ 1-Click Swap Mode</span>
                  </button>
                </div>
                <p className="text-olive/75 text-sm">
                  {currentRecipe.substitution || 'Tap Swap on any ingredient to see curated & ML-discovered substitutes.'}
                </p>
              </div>

              <div className="nutrition-card">
                <div className="flex items-center justify-between mb-2">
                  <strong className="font-heading text-sm text-olive flex items-center gap-1.5">
                    <span>🥗</span> Nutrition Analysis
                  </strong>
                  <span className="font-body text-[10px] text-olive/50 font-extrabold uppercase tracking-wider">
                    {loadingNutrition ? 'Calculating…' : 'USDA / Measured'}
                  </span>
                </div>
                <div className="flex items-baseline justify-between mb-1">
                  <span className="font-body text-xs text-olive/60">Per Serving:</span>
                  <strong className="font-heading text-xl text-tomato">
                    {nutrition ? `${nutrition.calories} kcal` : currentRecipe.cal}
                  </strong>
                </div>
                {nutrition && (
                  <div className="flex items-baseline justify-between mb-1.5">
                    <span className="font-body text-[11px] text-olive/50">
                      Total ({servings} {servings === 1 ? 'serving' : 'servings'}):
                    </span>
                    <span className="font-body text-xs font-bold text-olive/75">
                      {nutrition.total_calories ?? nutrition.calories * servings} kcal
                    </span>
                  </div>
                )}
                {nutrition?.macro_ratios && (
                  <div>
                    <div
                      className="macro-bar-container"
                      title={`Protein: ${nutrition.macro_ratios.protein_pct}%, Carbs: ${nutrition.macro_ratios.carbs_pct}%, Fat: ${nutrition.macro_ratios.fat_pct}%`}
                    >
                      <div className="macro-bar-protein" style={{ width: `${nutrition.macro_ratios.protein_pct}%` }} />
                      <div className="macro-bar-carbs" style={{ width: `${nutrition.macro_ratios.carbs_pct}%` }} />
                      <div className="macro-bar-fat" style={{ width: `${nutrition.macro_ratios.fat_pct}%` }} />
                    </div>
                    <div className="grid grid-cols-3 gap-1.5 text-center font-body text-[11px] mt-2">
                      <div className="bg-[#C9DCC5]/45 rounded-xl py-1.5 px-1 border border-[#C9DCC5]/80">
                        <span className="block font-black text-olive">{nutrition.protein_g}g</span>
                        <span className="text-olive/60 font-bold text-[9px] uppercase">Protein</span>
                      </div>
                      <div className="bg-[#F5D66F]/45 rounded-xl py-1.5 px-1 border border-[#F5D66F]/80">
                        <span className="block font-black text-olive">{nutrition.carbs_g}g</span>
                        <span className="text-olive/60 font-bold text-[9px] uppercase">Carbs</span>
                      </div>
                      <div className="bg-[#FFD5C2]/45 rounded-xl py-1.5 px-1 border border-[#FFD5C2]/80">
                        <span className="block font-black text-olive">{nutrition.fat_g}g</span>
                        <span className="text-olive/60 font-bold text-[9px] uppercase">Fat</span>
                      </div>
                    </div>
                  </div>
                )}
                <p className="font-body text-[10px] text-olive/45 mt-2 italic text-center">
                  {nutrition?.assumptions || 'Standard USDA FoodData Central portion weights'}
                </p>
              </div>
            </aside>

            <section className="cooking-steps">
              <div className="cooking-toolbar">
                <div>
                  <span>
                    Step {activeStep + 1} of {currentRecipe.steps.length}
                  </span>
                  <div className="step-progress">
                    <i style={{ width: `${((activeStep + 1) / currentRecipe.steps.length) * 100}%` }} />
                  </div>
                </div>
                <button aria-pressed={focusMode} onClick={() => setFocusMode(value => !value)}>
                  {focusMode ? 'Show full recipe' : 'Focus mode'}
                </button>
              </div>

              {/* Active Step Timer */}
              <div className="timer-card">
                <div>
                  <small>
                    {currentRecipe.stepTimers[activeStep]
                      ? `Step ${activeStep + 1} countdown`
                      : 'No timer needed for this step'}
                  </small>
                  <strong>{formatSecondsMMSS(activeTimer.remaining)}</strong>
                </div>
                <button
                  disabled={activeTimer.remaining === 0 && !activeTimer.running}
                  onClick={() => toggleStepTimer(activeStep)}
                >
                  {activeTimer.running ? 'Pause' : 'Start timer'}
                </button>
                <button onClick={() => resetStepTimer(activeStep)}>Reset</button>
              </div>

              {/* Concurrent Background Step Timers Strip */}
              {runningOtherTimers.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {runningOtherTimers.map(t => (
                    <button
                      key={t.idx}
                      type="button"
                      onClick={() => setActiveStep(t.idx)}
                      className={`px-3 py-1.5 rounded-full font-body text-xs font-bold flex items-center gap-1.5 border transition-all ${
                        t.finished
                          ? 'bg-tomato text-white border-tomato animate-pulse'
                          : 'bg-yellow/55 text-olive border-yellow hover:bg-yellow/80'
                      }`}
                    >
                      <span>{t.finished ? '🔔' : '⏱'}</span>
                      <span>
                        Step {t.idx + 1}: {t.finished ? 'Done!' : formatSecondsMMSS(t.remaining)}
                      </span>
                    </button>
                  ))}
                </div>
              )}

              {activeTimer.finished && (
                <div className="timer-alert" role="alert">
                  Time’s up for Step {activeStep + 1}! Your next delicious move is ready.
                </div>
              )}

              <h2 className="font-heading text-3xl font-semibold mt-7 mb-4">Let’s cook</h2>
              {currentRecipe.steps.map((step, index) => {
                const st = stepTimersState[index]
                const hasTimer = (currentRecipe.stepTimers[index] || 0) > 0
                return (
                  <button
                    key={`${index}-${step.slice(0, 24)}`}
                    aria-pressed={activeStep === index}
                    onClick={() => setActiveStep(index)}
                    className={`cooking-step ${activeStep === index ? 'is-active' : ''}`}
                  >
                    <span>{index + 1}</span>
                    <p>{step}</p>
                    <div className="flex items-center gap-1.5 ml-auto shrink-0">
                      {st?.running && (
                        <span className="px-2 py-0.5 rounded-full bg-tomato text-white font-body text-[10px] font-extrabold">
                          ⏱ {formatSecondsMMSS(st.remaining)}
                        </span>
                      )}
                      {st?.finished && (
                        <span className="px-2 py-0.5 rounded-full bg-sage text-olive font-body text-[10px] font-extrabold">
                          ✓ Done
                        </span>
                      )}
                      {!st?.running && !st?.finished && hasTimer && (
                        <span className="px-2 py-0.5 rounded-full bg-yellow/40 text-olive/70 font-body text-[10px] font-bold">
                          {formatSecondsMMSS(st?.remaining ?? currentRecipe.stepTimers[index])}
                        </span>
                      )}
                      {activeStep === index && <i>Now cooking</i>}
                    </div>
                  </button>
                )
              })}

              <div className="step-navigation">
                <button disabled={activeStep === 0} onClick={() => setActiveStep(s => Math.max(0, s - 1))}>
                  ← Previous
                </button>
                {activeStep < currentRecipe.steps.length - 1 ? (
                  <button onClick={() => setActiveStep(s => Math.min(currentRecipe.steps.length - 1, s + 1))}>
                    Next step →
                  </button>
                ) : (
                  <button
                    onClick={() => {
                      setCompleted(true)
                      setStepTimersState(prev => {
                        const stopped: Record<number, StepTimerState> = {}
                        for (const k of Object.keys(prev)) {
                          stopped[Number(k)] = { ...prev[Number(k)], running: false }
                        }
                        return stopped
                      })
                      playKitchenChime('complete')
                      logRecipeFeedback(currentRecipe.id, 'cook_complete', pantry, preferences)
                      localStorage.removeItem(storageKey)
                    }}
                  >
                    Finish cooking
                  </button>
                )}
              </div>

              {completed && (
                <div className="completion-card" role="status">
                  <span aria-hidden="true">✦</span>
                  <h2 className="font-heading text-3xl font-semibold">You made something wonderful!</h2>
                  <p>Take a breath, plate it proudly, and enjoy your {currentRecipe.name.toLowerCase()}.</p>
                  <button
                    className="bg-olive text-butter font-body font-extrabold px-8 py-4 rounded-2xl mt-4"
                    onClick={() => onNavigate('results')}
                  >
                    Back to my recipes
                  </button>
                </div>
              )}
            </section>
          </div>
        </div>
      </main>

      {swapModalOpen && (
        <div
          onClick={e => {
            if (e.target === e.currentTarget) setSwapModalOpen(false)
          }}
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-olive/50 backdrop-blur-sm animate-fade-in"
          role="dialog"
          aria-modal="true"
        >
          <div className="bg-cream rounded-3xl p-6 md:p-8 max-w-xl w-full border-2 border-yellow/40 shadow-2xl space-y-5 max-h-[90vh] flex flex-col paper-texture">
            <div className="flex items-center justify-between border-b border-yellow/30 pb-3">
              <div>
                <h3 className="font-heading text-2xl font-semibold text-olive flex items-center gap-2">
                  <span>🔄</span> 1-Click Culinary Swaps
                </h3>
                <p className="font-body text-xs text-olive/60 mt-0.5">
                  Curated kitchen ratios + ML-discovered substitutes from 37,000+ recipes
                </p>
              </div>
              <button
                onClick={() => setSwapModalOpen(false)}
                className="w-8 h-8 rounded-full bg-peach/40 hover:bg-peach text-olive flex items-center justify-center font-bold text-sm transition-colors"
                aria-label="Close substitutions dialog"
              >
                ✕
              </button>
            </div>

            <div>
              <label className="block font-body font-extrabold text-xs text-olive/70 uppercase tracking-wider mb-2">
                Select ingredient to replace:
              </label>
              <div className="flex flex-wrap gap-2">
                {currentRecipe.ingredients.map((ing, idx) => (
                  <button
                    key={`${ing.name}-${idx}`}
                    type="button"
                    onClick={() => handleSelectSwapTarget(ing.name)}
                    className={`px-3 py-1.5 rounded-xl font-body text-xs font-bold transition-all border ${
                      swapTarget.toLowerCase() === ing.name.toLowerCase()
                        ? 'bg-olive text-butter border-olive shadow-xs scale-105'
                        : 'bg-white/80 text-olive border-yellow/40 hover:border-yellow'
                    }`}
                  >
                    {ing.name}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex-1 overflow-y-auto space-y-3 pr-1">
              {loadingSwaps ? (
                <div className="text-center py-8">
                  <span className="text-3xl animate-spin inline-block mb-2">🍳</span>
                  <p className="font-body text-xs text-olive/60 font-bold">Scanning ML substitution embeddings…</p>
                </div>
              ) : swapOptions.length === 0 ? (
                <div className="text-center py-8 bg-white/50 rounded-2xl p-4 border border-yellow/30">
                  <span className="text-3xl block mb-2">🌿</span>
                  <p className="font-body text-sm font-bold text-olive">No direct swaps found for {swapTarget}</p>
                  <p className="font-body text-xs text-olive/50 mt-1">
                    Try selecting another ingredient above, or use any tender greens or staple grains you have on hand.
                  </p>
                </div>
              ) : (
                swapOptions.map((opt, idx) => {
                  const inPantry = pantry.some(
                    p =>
                      p.name.toLowerCase().includes(opt.substitute.toLowerCase()) ||
                      opt.substitute.toLowerCase().includes(p.name.toLowerCase())
                  )
                  return (
                    <div
                      key={idx}
                      className={`p-4 rounded-2xl border transition-all ${
                        inPantry ? 'bg-[#C9DCC5]/30 border-[#A3C29E]' : 'bg-white/70 border-yellow/30'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-3 mb-1.5">
                        <div>
                          <div className="flex items-center gap-2 flex-wrap">
                            <strong className="font-heading text-lg text-olive">{opt.substitute}</strong>
                            <span className="bg-yellow/40 text-olive text-[11px] font-body font-bold px-2 py-0.5 rounded-full border border-yellow/50">
                              Ratio: {opt.ratio}
                            </span>
                            {inPantry && (
                              <span className="bg-emerald-600 text-white text-[10px] font-body font-extrabold px-2 py-0.5 rounded-full shadow-2xs">
                                ⭐ In your pantry!
                              </span>
                            )}
                          </div>
                          <p className="font-body text-xs text-olive/70 italic mt-0.5">
                            Flavor impact: {opt.flavor_impact}
                          </p>
                        </div>
                        <button
                          disabled={isApplyingSwap}
                          onClick={() => handleApplySwap(swapTarget, opt.substitute)}
                          className="shrink-0 bg-tomato hover:bg-[#d04332] text-white font-body font-bold text-xs px-3.5 py-2 rounded-xl transition-all shadow-xs hover:scale-105 active:scale-95 disabled:opacity-50"
                        >
                          {isApplyingSwap ? 'Adapting…' : 'Apply Swap →'}
                        </button>
                      </div>
                      <p className="font-body text-xs text-olive/60 mt-1">{opt.notes}</p>
                      {opt.dietary_tags && opt.dietary_tags.length > 0 && (
                        <div className="flex flex-wrap gap-1 mt-2">
                          {opt.dietary_tags.map(tag => (
                            <span
                              key={tag}
                              className="text-[10px] font-body font-semibold px-2 py-0.5 rounded-md bg-olive/10 text-olive/70"
                            >
                              {tag}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  )
                })
              )}
            </div>

            <div className="pt-2 border-t border-yellow/30 text-right">
              <button
                onClick={() => setSwapModalOpen(false)}
                className="bg-vanilla hover:bg-cream text-olive font-body font-bold text-xs px-5 py-2.5 rounded-xl border border-yellow/50 transition-all"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

