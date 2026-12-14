import { useRef, useState } from 'react'
import { normalizeManualIngredients, type Ingredient } from '../services/api'
import { IngredientIcon, PageHeader } from '../components/Illustrations'
import { IngredientAutocompleteInput } from '../components/IngredientAutocompleteInput'
import { CHIP_COLORS, getEmoji, isPerishable, QUICK_ADDS, type Screen } from '../utils/kitchen'

export function IngredientsScreen({
  onNavigate,
  ingredients,
  setIngredients,
}: {
  onNavigate: (s: Screen) => void
  ingredients: Ingredient[]
  setIngredients: React.Dispatch<React.SetStateAction<Ingredient[]>>
}) {
  const [newName, setNewName] = useState('')
  const [editingId, setEditingId] = useState<number | null>(null)
  const [departingId, setDepartingId] = useState<number | null>(null)
  const [draggingId, setDraggingId] = useState<number | null>(null)
  const nextId = useRef(Math.max(0, ...ingredients.map(item => item.id)) + 1)

  async function addMany(rawItems: string[]) {
    const cleaned = rawItems.map(s => s.trim()).filter(Boolean)
    if (!cleaned.length) return

    let normalizedList: Ingredient[] = []
    try {
      normalizedList = await normalizeManualIngredients(cleaned)
    } catch {
      normalizedList = []
    }

    const toInsert: Ingredient[] =
      normalizedList.length > 0
        ? normalizedList.map(item => ({ ...item, id: nextId.current++ }))
        : cleaned.map(n => ({
            id: nextId.current++,
            name: n,
            qty: '1',
            emoji: getEmoji(n),
            shelf: isPerishable(n) ? 'use_first' : 'fresh_finds',
          }))

    setIngredients(prev => {
      const existing = new Set(prev.map(i => i.name.toLowerCase()))
      const fresh = toInsert.filter(item => {
        const key = item.name.toLowerCase()
        if (existing.has(key)) return false
        existing.add(key)
        return true
      })
      return [...prev, ...fresh]
    })
  }

  function addQuick(name: string, emoji: string) {
    setIngredients(prev => {
      if (prev.some(i => i.name.toLowerCase() === name.toLowerCase())) return prev
      return [
        ...prev,
        {
          id: nextId.current++,
          name,
          qty: '1',
          emoji,
          shelf: isPerishable(name) ? 'use_first' : 'fresh_finds',
        },
      ]
    })
  }

  function toggleShelf(id: number, e?: React.MouseEvent) {
    if (e) e.stopPropagation()
    setIngredients(p =>
      p.map(i => {
        if (i.id !== id) return i
        const currentShelf = i.shelf ?? (isPerishable(i.name) ? 'use_first' : 'fresh_finds')
        const nextShelf: 'use_first' | 'fresh_finds' = currentShelf === 'use_first' ? 'fresh_finds' : 'use_first'
        return { ...i, shelf: nextShelf }
      })
    )
  }

  function moveToShelf(id: number, targetShelf: 'use_first' | 'fresh_finds') {
    setIngredients(p => p.map(i => (i.id === id ? { ...i, shelf: targetShelf } : i)))
  }

  function remove(id: number) {
    setDepartingId(id)
    window.setTimeout(() => {
      setIngredients(p => p.filter(i => i.id !== id))
      setDepartingId(null)
    }, 260)
  }

  function setQty(id: number, qty: string) {
    setIngredients(p => p.map(i => (i.id === id ? { ...i, qty } : i)))
  }

  return (
    <div className="experience-shell screen-enter min-h-screen bg-butter flex flex-col paper-texture">
      <PageHeader onBack={() => onNavigate('input')} label="Step 2 of 4" />

      <div className="flex-1 px-6 md:px-12 lg:px-20 py-10">
        <div className="max-w-4xl mx-auto">
          <div className="screen-title text-center mb-8">
            <h1 className="font-heading text-4xl md:text-5xl font-semibold text-olive mb-3">
              Look at all this yummy potential! 😍
            </h1>
            <p className="font-body text-olive/60 text-lg">
              We found <strong className="text-tomato">{ingredients.length} ingredients</strong> — sorted into{' '}
              <strong className="text-tomato">use first</strong> and <strong className="text-olive">fresh finds</strong>!
            </p>
          </div>

          <div className="fridge-board bg-cream rounded-3xl p-6 md:p-8 border border-yellow/30 shadow-sm mb-5">
            <div className="fridge-interior mb-6">
              {ingredients.length === 0 && (
                <div className="w-full text-center py-5">
                  <div className="text-5xl mb-2">🍽️</div>
                  <p className="font-body text-olive/45 text-sm font-bold">My shelves are feeling a little empty.</p>
                  <p className="font-body text-olive/35 text-xs">Add a snack-sized idea below!</p>
                </div>
              )}
              {[0, 1].map(shelf => {
                const shelfType: 'use_first' | 'fresh_finds' = shelf === 0 ? 'use_first' : 'fresh_finds'
                const shelfItems = ingredients.filter(item => {
                  const itemShelf = item.shelf ?? (isPerishable(item.name) ? 'use_first' : 'fresh_finds')
                  return itemShelf === shelfType
                })

                return (
                  <div
                    className="fridge-shelf"
                    key={shelf}
                    onDragOver={e => e.preventDefault()}
                    onDrop={() => {
                      if (draggingId !== null) {
                        moveToShelf(draggingId, shelfType)
                        setDraggingId(null)
                      }
                    }}
                  >
                    <span className="shelf-label">
                      {shelf === 0 ? '⚡ use first (perishable)' : '🌱 fresh finds (pantry)'}
                    </span>
                    <div className="flex flex-wrap gap-3">
                      {shelfItems.length === 0 ? (
                        <p className="font-body text-olive/35 text-xs py-2 italic">
                          {shelf === 0
                            ? 'No urgent items! Drag or tap items to move here.'
                            : 'No pantry staples here. Drag or tap items to move here.'}
                        </p>
                      ) : (
                        shelfItems.map((ing, i) => (
                          <div
                            key={ing.id}
                            draggable
                            onDragStart={() => setDraggingId(ing.id)}
                            onDragEnd={() => setDraggingId(null)}
                            className={`ingredient-magnet flex items-center gap-2 rounded-2xl px-3 py-2 border-2 border-white/50 shadow-sm group transition-all hover:shadow-md hover:scale-[1.04] ${
                              departingId === ing.id ? 'to-compost' : ''
                            } ${draggingId === ing.id ? 'is-dragging' : ''}`}
                            style={
                              {
                                backgroundColor: CHIP_COLORS[(i + shelf) % CHIP_COLORS.length],
                                '--tilt': `${[-1.5, 1, -0.5, 1.5][i % 4]}deg`,
                              } as React.CSSProperties
                            }
                          >
                            <IngredientIcon name={ing.name} className="w-8 h-8 shrink-0" />
                            <div>
                              <div className="flex items-center gap-1.5">
                                <span className="block font-body font-extrabold text-olive text-xs">{ing.name}</span>
                                <button
                                  type="button"
                                  onClick={e => toggleShelf(ing.id, e)}
                                  title={shelf === 0 ? 'Move to Fresh Finds shelf' : 'Move to Use First shelf'}
                                  className="shelf-pill-btn bg-white/70 hover:bg-white text-olive/80"
                                >
                                  {shelf === 0 ? '⏳ urgent' : '🌱 staple'}
                                </button>
                              </div>
                              {editingId === ing.id ? (
                                <input
                                  autoFocus
                                  value={ing.qty}
                                  onChange={e => setQty(ing.id, e.target.value)}
                                  onBlur={() => setEditingId(null)}
                                  onKeyDown={e => e.key === 'Enter' && setEditingId(null)}
                                  className="w-16 bg-white/60 rounded-lg px-2 py-0.5 font-body text-olive text-xs outline-none border border-yellow text-center"
                                />
                              ) : (
                                <button
                                  onClick={() => setEditingId(ing.id)}
                                  title="Click to edit quantity"
                                  className="font-body text-olive/55 text-[10px] bg-white/40 hover:bg-white/70 px-2 py-0.5 rounded-lg transition-colors"
                                >
                                  {ing.qty}
                                </button>
                              )}
                            </div>
                            {/* Always subtly visible on mobile/touchscreens, brighter on desktop hover */}
                            <button
                              onClick={() => remove(ing.id)}
                              aria-label={`Remove ${ing.name}`}
                              className="text-olive/55 sm:text-olive/30 hover:text-tomato transition-colors opacity-85 sm:opacity-40 sm:group-hover:opacity-100 text-xl leading-none font-light px-1"
                            >
                              ×
                            </button>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                )
              })}
            </div>

            <div
              className={`compost-drop ${draggingId ? 'is-ready' : ''}`}
              onDragOver={event => event.preventDefault()}
              onDrop={() => {
                if (draggingId) remove(draggingId)
                setDraggingId(null)
              }}
            >
              <span aria-hidden="true">♻</span>
              <strong>Drop to compost</strong>
            </div>

            <div className="border-t border-yellow/25 pt-5 relative">
              <span className="absolute -top-4 right-1 font-body text-[10px] text-olive/35 font-bold">tiny compost bin ↘</span>
              <IngredientAutocompleteInput
                value={newName}
                onChange={setNewName}
                onSubmitItems={addMany}
                placeholder="Add more ingredients (or paste comma-separated list)…"
                buttonLabel="+ Add"
                buttonClassName="bg-tomato text-white font-body font-bold px-5 py-3 rounded-xl text-sm hover:bg-[#D4614F] transition-colors whitespace-nowrap"
              />
            </div>
          </div>

          <div className="mb-8">
            <p className="font-body text-olive/40 text-xs font-bold uppercase tracking-wider mb-3">Quick add:</p>
            <div className="flex flex-wrap gap-2">
              {QUICK_ADDS.filter(q => !ingredients.find(i => i.name.toLowerCase() === q.name.toLowerCase())).map(
                ({ name, emoji }) => (
                  <button
                    key={name}
                    onClick={() => addQuick(name, emoji)}
                    className="font-body text-sm text-olive/70 bg-vanilla hover:bg-peach border border-yellow/40 hover:border-peach px-3 py-1.5 rounded-full transition-colors font-semibold"
                  >
                    + {emoji} {name}
                  </button>
                )
              )}
            </div>
          </div>

          <div className="text-center">
            <button
              onClick={() => onNavigate('vibe')}
              disabled={ingredients.length === 0}
              className="bg-olive text-butter font-body font-bold px-10 py-4 rounded-2xl text-lg hover:scale-[1.03] active:scale-[0.97] transition-transform shadow-lg disabled:opacity-40 disabled:cursor-not-allowed"
            >
              Looks good! Let's pick a vibe →
            </button>
            {ingredients.length === 0 && (
              <p className="font-body text-olive/60 text-xs mt-3" role="status">
                Add at least one ingredient to continue.
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

