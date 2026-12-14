import { useEffect, useState } from 'react'
import {
  getRecipeRecommendations,
  logRecipeFeedback,
  type Ingredient,
  type Preferences,
  type Recipe,
} from './services/api'
import { AmbientKitchen, PersistentFridge, SceneWipe } from './components/Illustrations'
import { HomeScreen } from './screens/HomeScreen'
import { InputScreen } from './screens/InputScreen'
import { IngredientsScreen } from './screens/IngredientsScreen'
import { VibeScreen } from './screens/VibeScreen'
import { ResultsScreen } from './screens/ResultsScreen'
import { RecipeDetailScreen } from './screens/RecipeDetailScreen'
import {
  DEFAULT_PREFERENCES,
  FALLBACK_RECIPES,
  INITIAL_INGREDIENTS,
  type Screen,
  type VibeTheme,
} from './utils/kitchen'

const VALID_SCREENS: Screen[] = ['home', 'input', 'ingredients', 'vibe', 'results', 'recipe']

function readSaved<T>(key: string, fallback: T): T {
  try {
    return JSON.parse(localStorage.getItem(key) ?? '') as T
  } catch {
    return fallback
  }
}

export default function App() {
  const initialHash = window.location.hash.replace('#/', '') as Screen
  const [screen, setScreen] = useState<Screen>(VALID_SCREENS.includes(initialHash) ? initialHash : 'home')
  const [ingredients, setIngredients] = useState<Ingredient[]>(() =>
    readSaved('fridgemind-ingredients', INITIAL_INGREDIENTS)
  )
  const [theme, setTheme] = useState<VibeTheme>(() => readSaved('fridgemind-theme', 'cozy'))
  const [preferences, setPreferences] = useState<Preferences>(() =>
    readSaved('fridgemind-preferences', DEFAULT_PREFERENCES)
  )
  const [recipesList, setRecipesList] = useState<Recipe[]>(FALLBACK_RECIPES)
  const [selectedRecipe, setSelectedRecipe] = useState<Recipe>(() => {
    const id = readSaved('fridgemind-recipe', FALLBACK_RECIPES[0].id)
    return FALLBACK_RECIPES.find(recipe => recipe.id === id) ?? FALLBACK_RECIPES[0]
  })

  useEffect(() => {
    const handleHash = () => {
      const next = window.location.hash.replace('#/', '') as Screen
      setScreen(VALID_SCREENS.includes(next) ? next : 'home')
    }
    window.addEventListener('hashchange', handleHash)
    return () => window.removeEventListener('hashchange', handleHash)
  }, [])

  useEffect(() => {
    localStorage.setItem('fridgemind-ingredients', JSON.stringify(ingredients))
    localStorage.setItem('fridgemind-theme', JSON.stringify(theme))
    localStorage.setItem('fridgemind-preferences', JSON.stringify(preferences))
    localStorage.setItem('fridgemind-recipe', JSON.stringify(selectedRecipe.id))
  }, [ingredients, preferences, selectedRecipe.id, theme])

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'instant' })
    document.title =
      screen === 'home'
        ? 'FridgeMind — Your next meal'
        : `${screen === 'recipe' ? selectedRecipe.name : screen[0].toUpperCase() + screen.slice(1)} | FridgeMind`
    window.setTimeout(() => {
      const heading = document.querySelector('h1')
      if (heading instanceof HTMLElement) {
        heading.tabIndex = -1
        heading.focus({ preventScroll: true })
      }
    }, 50)
  }, [screen, selectedRecipe.name])

  function navigate(to: Screen) {
    window.scrollTo({
      top: 0,
      behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth',
    })
    if (window.location.hash === `#/${to}`) setScreen(to)
    else window.location.hash = `/${to}`
  }

  async function handleHomeSurprise() {
    const res = await getRecipeRecommendations(ingredients, preferences, theme, true)
    const nextTheme = (['cozy', 'spicy', 'fresh', 'chef'].includes(res.theme) ? res.theme : theme) as VibeTheme
    setTheme(nextTheme)
    if (res.source !== 'offline_fallback') {
      setRecipesList(res.recipes)
    }
    navigate('results')
  }

  return (
    <div className="min-h-screen overflow-x-hidden">
      <AmbientKitchen />
      <SceneWipe screen={screen} />
      <PersistentFridge screen={screen} ingredientCount={ingredients.length} />
      {screen === 'home' && <HomeScreen onNavigate={navigate} onSurpriseMe={handleHomeSurprise} />}
      {screen === 'input' && (
        <InputScreen
          onNavigate={navigate}
          onContinue={items => {
            setIngredients(items)
            navigate('ingredients')
          }}
        />
      )}
      {screen === 'ingredients' && (
        <IngredientsScreen onNavigate={navigate} ingredients={ingredients} setIngredients={setIngredients} />
      )}
      {screen === 'vibe' && (
        <VibeScreen
          onNavigate={navigate}
          ingredients={ingredients}
          initialPreferences={preferences}
          onFind={(nextTheme, nextPreferences, nextRecipes) => {
            setTheme(nextTheme)
            setPreferences(nextPreferences)
            if (nextRecipes !== undefined) setRecipesList(nextRecipes)
            navigate('results')
          }}
        />
      )}
      {screen === 'results' && (
        <ResultsScreen
          onNavigate={navigate}
          recipes={recipesList}
          preferences={preferences}
          theme={theme}
          ingredients={ingredients}
          onStartOver={() => {
            if (window.confirm('Start fresh and clear your ingredients and preferences?')) {
              setIngredients(INITIAL_INGREDIENTS)
              setPreferences(DEFAULT_PREFERENCES)
              setTheme('cozy')
              setRecipesList(FALLBACK_RECIPES)
              localStorage.removeItem('fridgemind-saved')
              navigate('home')
            }
          }}
          onViewRecipe={recipe => {
            setSelectedRecipe(recipe)
            logRecipeFeedback(recipe.id, 'view', ingredients, preferences)
            navigate('recipe')
          }}
        />
      )}
      {screen === 'recipe' && (
        <RecipeDetailScreen
          recipe={selectedRecipe}
          pantry={ingredients}
          preferences={preferences}
          onNavigate={navigate}
          onUpdateRecipe={updated => {
            setSelectedRecipe(updated)
            setRecipesList(prev => prev.map(r => (r.id === updated.id ? updated : r)))
          }}
        />
      )}
    </div>
  )
}
