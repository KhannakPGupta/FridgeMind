import type { Ingredient, Preferences, Recipe } from '../services/api'

export type Screen = 'home' | 'input' | 'ingredients' | 'vibe' | 'results' | 'recipe'
export type VibeTheme = 'cozy' | 'spicy' | 'fresh' | 'chef'

export const DEFAULT_PREFERENCES: Preferences = { tastes: [], effort: null, time: null, diets: [] }

export const FALLBACK_DISH_IMAGE =
  'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=600&h=380&fit=crop&auto=format'

export const CHIP_COLORS = ['#FFD5C2', '#F6C8D0', '#C9DCC5', '#F5D66F']

export const QUICK_ADDS = [
  { name: 'Butter', emoji: '🧈' }, { name: 'Carrots', emoji: '🥕' },
  { name: 'Mushrooms', emoji: '🍄' }, { name: 'Bell Pepper', emoji: '🫑' },
  { name: 'Avocado', emoji: '🥑' }, { name: 'Lemon', emoji: '🍋' },
  { name: 'Olive Oil', emoji: '🫒' }, { name: 'Pasta', emoji: '🍝' },
]

export const TASTE_OPTIONS = [
  { id: 'spicy',   label: 'Spicy',         emoji: '🌶️', bg: '#FFD5C2' },
  { id: 'savory',  label: 'Savory',        emoji: '🧄', bg: '#C9DCC5' },
  { id: 'sweet',   label: 'Sweet',         emoji: '🍯', bg: '#F5D66F' },
  { id: 'tangy',   label: 'Tangy',         emoji: '🍋', bg: '#F6C8D0' },
  { id: 'creamy',  label: 'Creamy',        emoji: '🥛', bg: '#F6C8D0' },
  { id: 'fresh',   label: 'Fresh & Light', emoji: '🌿', bg: '#C9DCC5' },
  { id: 'comfort', label: 'Comfort Food',  emoji: '🫕', bg: '#FFD5C2' },
]

export const EFFORT_OPTIONS = [
  { id: 'lazy', label: 'Couch Potato Mode', emoji: '🛋️', desc: 'Zero effort. Maximum chill.' },
  { id: 'easy', label: 'Easy Does It',      emoji: '😊', desc: 'Simple steps, quick wins!' },
  { id: 'chef', label: 'Chef Era!',          emoji: '👨‍🍳', desc: "Let's impress everyone." },
]

export const TIME_OPTIONS = ['10 min', '20 min', '30 min', '45 min', 'Any time ⏰']

export const DIET_OPTIONS = [
  { id: 'veg',   label: 'Vegetarian',   emoji: '🥦' },
  { id: 'vegan', label: 'Vegan',        emoji: '🌱' },
  { id: 'df',    label: 'Dairy-free',   emoji: '🚫🥛' },
  { id: 'ef',    label: 'Egg-free',     emoji: '🚫🥚' },
  { id: 'gf',    label: 'Gluten-free',  emoji: '🌾' },
  { id: 'hp',    label: 'High-protein', emoji: '💪' },
]

export const INITIAL_INGREDIENTS: Ingredient[] = [
  { id: 1, name: 'Eggs', qty: '6', emoji: '🥚', shelf: 'use_first', category: 'dairy_eggs' },
  { id: 2, name: 'Milk', qty: '500ml', emoji: '🥛', shelf: 'use_first', category: 'dairy_eggs' },
  { id: 3, name: 'Cheese', qty: '200g', emoji: '🧀', shelf: 'use_first', category: 'dairy_eggs' },
  { id: 4, name: 'Tomatoes', qty: '3', emoji: '🍅', shelf: 'use_first', category: 'produce' },
  { id: 5, name: 'Spinach', qty: '1 bunch', emoji: '🥬', shelf: 'use_first', category: 'produce' },
  { id: 6, name: 'Garlic', qty: '4 cloves', emoji: '🧄', shelf: 'fresh_finds', category: 'aromatics' },
  { id: 7, name: 'Onion', qty: '1', emoji: '🧅', shelf: 'fresh_finds', category: 'aromatics' },
  { id: 8, name: 'Bread', qty: '½ loaf', emoji: '🍞', shelf: 'fresh_finds', category: 'bakery' },
]

export const FALLBACK_RECIPES: Recipe[] = [
  {
    id: 1,
    name: 'Creamy Tomato Scrambled Eggs',
    cuisine: 'Continental',
    time: '12 min', difficulty: 'Easy',
    tags: ['Vegetarian', 'High-protein'],
    desc: 'Silky eggs with burst cherry tomatoes, fresh spinach & gooey melted cheese.',
    image: 'https://images.unsplash.com/photo-1525351484163-7529414344d8?w=600&h=380&fit=crop&auto=format',
    cal: '320 cal', rating: 4.8, match: 98, accent: '#FFD5C2',
    servings: 2,
    badges: ['Zero Waste', 'High-protein', 'Quick & Easy'],
    matched_ingredients: ['Eggs', 'Tomatoes', 'Spinach', 'Cheese', 'Garlic', 'Milk'],
    missing_ingredients: [],
    ingredients: [
      { name: 'Eggs', amount: 3, unit: '' }, { name: 'Tomatoes', amount: 150, unit: 'g' },
      { name: 'Spinach', amount: 60, unit: 'g' }, { name: 'Cheese', amount: 50, unit: 'g' },
      { name: 'Garlic', amount: 1, unit: 'clove' }, { name: 'Milk', amount: 30, unit: 'ml' },
    ],
    steps: [
      'Whisk the eggs with the milk, a pinch of salt, and plenty of black pepper.',
      'Warm a skillet over medium-low heat. Add the garlic and tomatoes; cook until juicy.',
      'Wilt in the spinach, then pour in the eggs and fold slowly until soft and glossy.',
      'Scatter over the cheese, fold once more, and serve immediately.',
    ],
    stepTimers: [0, 180, 240, 60],
    substitution: 'No spinach? Kale or frozen peas work beautifully here.',
  },
  {
    id: 2,
    name: 'Cheesy Garlic Bruschetta',
    cuisine: 'Italian',
    time: '15 min', difficulty: 'Easy',
    tags: ['Vegetarian'],
    desc: 'Crispy toast with golden garlic butter, melted cheese & vine-ripened tomatoes.',
    image: 'https://images.unsplash.com/photo-1572695157366-5e585ab2b69f?w=600&h=380&fit=crop&auto=format',
    cal: '280 cal', rating: 4.6, match: 94, accent: '#F5D66F',
    servings: 2,
    badges: ['Quick & Easy', 'Italian'],
    matched_ingredients: ['Bread', 'Tomatoes', 'Cheese', 'Garlic', 'Butter'],
    missing_ingredients: ['Basil'],
    ingredients: [
      { name: 'Bread', amount: 4, unit: 'slices' }, { name: 'Tomatoes', amount: 180, unit: 'g' },
      { name: 'Cheese', amount: 80, unit: 'g' }, { name: 'Garlic', amount: 2, unit: 'cloves' },
      { name: 'Butter', amount: 25, unit: 'g' }, { name: 'Basil', amount: 8, unit: 'leaves' },
    ],
    steps: [
      'Heat the oven grill and line a tray. Mix softened butter with the crushed garlic.',
      'Spread the garlic butter over the bread and toast until the edges turn golden.',
      'Top with chopped tomatoes and cheese, then grill until bubbling.',
      'Finish with torn basil, black pepper, and a tiny pinch of salt.',
    ],
    stepTimers: [0, 240, 300, 0],
    substitution: 'No fresh basil? Parsley, oregano, or a spoonful of pesto all work.',
  },
]

const PERISHABLE_KEYWORDS = [
  'spinach', 'kale', 'lettuce', 'herb', 'basil', 'cilantro', 'coriander', 'parsley',
  'mint', 'milk', 'cheese', 'paneer', 'yogurt', 'curd', 'cream', 'tomato', 'egg',
  'mushroom', 'berries', 'strawberry', 'avocado', 'fish', 'salmon', 'prawn', 'chicken',
  'beef', 'pork', 'meat', 'tofu', 'shrimp',
]

export function isPerishable(name: string): boolean {
  const lower = name.toLowerCase()
  return PERISHABLE_KEYWORDS.some(k => lower.includes(k))
}

const EMOJI_MAP: [string, string][] = [
  ['egg', '🥚'], ['milk', '🥛'], ['cheese', '🧀'], ['paneer', '🧀'], ['tomato', '🍅'],
  ['spinach', '🥬'], ['garlic', '🧄'], ['onion', '🧅'], ['bread', '🍞'],
  ['butter', '🧈'], ['carrot', '🥕'], ['broccoli', '🥦'], ['mushroom', '🍄'],
  ['lemon', '🍋'], ['lime', '🍋'], ['apple', '🍎'], ['banana', '🍌'], ['avocado', '🥑'],
  ['pepper', '🫑'], ['cucumber', '🥒'], ['chicken', '🍗'], ['beef', '🥩'],
  ['pasta', '🍝'], ['rice', '🍚'], ['potato', '🥔'], ['salmon', '🐟'],
  ['shrimp', '🍤'], ['prawn', '🍤'], ['corn', '🌽'], ['pea', '🫛'], ['bean', '🫘'],
  ['olive', '🫒'], ['herb', '🌿'], ['basil', '🌿'], ['parsley', '🌿'],
  ['flour', '🌾'], ['sugar', '🍬'], ['chocolate', '🍫'], ['yogurt', '🥣'],
]

export function getEmoji(name: string): string {
  const lower = name.toLowerCase()
  for (const [key, emoji] of EMOJI_MAP) {
    if (lower.includes(key)) return emoji
  }
  return '🥗'
}

export function parseRecipeMinutes(timeStr: string): number {
  const m = timeStr.match(/(\d+)/)
  return m ? Number(m[1]) : 25
}

/** Split comma, semicolon, or newline-separated ingredient strings for fast bulk entry. */
export function splitBulkIngredients(rawInput: string): string[] {
  return rawInput
    .split(/[,;\n]+/)
    .map(part => part.trim())
    .filter(Boolean)
}

export function formatSecondsMMSS(totalSeconds: number): string {
  const safe = Math.max(0, Math.floor(totalSeconds))
  const mins = String(Math.floor(safe / 60)).padStart(2, '0')
  const secs = String(safe % 60).padStart(2, '0')
  return `${mins}:${secs}`
}

export function playKitchenChime(type: 'timer' | 'complete' = 'timer') {
  try {
    const AudioContextClass =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext
    if (!AudioContextClass) return
    const ctx = new AudioContextClass()
    const now = ctx.currentTime

    if (type === 'timer') {
      const osc1 = ctx.createOscillator()
      const gain1 = ctx.createGain()
      osc1.type = 'sine'
      osc1.frequency.setValueAtTime(659.25, now)
      gain1.gain.setValueAtTime(0.12, now)
      gain1.gain.exponentialRampToValueAtTime(0.001, now + 0.35)
      osc1.connect(gain1)
      gain1.connect(ctx.destination)
      osc1.start(now)
      osc1.stop(now + 0.35)

      const osc2 = ctx.createOscillator()
      const gain2 = ctx.createGain()
      osc2.type = 'sine'
      osc2.frequency.setValueAtTime(830.61, now + 0.15)
      gain2.gain.setValueAtTime(0.15, now + 0.15)
      gain2.gain.exponentialRampToValueAtTime(0.001, now + 0.6)
      osc2.connect(gain2)
      gain2.connect(ctx.destination)
      osc2.start(now + 0.15)
      osc2.stop(now + 0.6)
    } else if (type === 'complete') {
      const notes = [523.25, 659.25, 783.99, 1046.5]
      notes.forEach((freq, idx) => {
        const osc = ctx.createOscillator()
        const gain = ctx.createGain()
        osc.type = 'triangle'
        osc.frequency.setValueAtTime(freq, now + idx * 0.1)
        gain.gain.setValueAtTime(0.14, now + idx * 0.1)
        gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.1 + 0.45)
        osc.connect(gain)
        gain.connect(ctx.destination)
        osc.start(now + idx * 0.1)
        osc.stop(now + idx * 0.1 + 0.5)
      })
    }
  } catch {
    // Graceful silent fallback if AudioContext cannot start
  }
}

