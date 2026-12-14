import { useState } from 'react'
import {
  normalizeManualIngredients,
  recognizeFridgePhoto,
  type Ingredient,
} from '../services/api'
import { PageHeader, SmallFridgeSVG, BowlSVG } from '../components/Illustrations'
import { IngredientAutocompleteInput } from '../components/IngredientAutocompleteInput'
import { getEmoji, INITIAL_INGREDIENTS, splitBulkIngredients, type Screen } from '../utils/kitchen'

export function InputScreen({
  onNavigate,
  onContinue,
}: {
  onNavigate: (s: Screen) => void
  onContinue: (items: Ingredient[]) => void
}) {
  const [method, setMethod] = useState<'scan' | 'type' | null>(null)
  const [newItem, setNewItem] = useState('')
  const [typed, setTyped] = useState<string[]>([])
  const [dragging, setDragging] = useState(false)
  const [uploaded, setUploaded] = useState(false)
  const [scanning, setScanning] = useState(false)
  const [normalizing, setNormalizing] = useState(false)
  const [scannedItems, setScannedItems] = useState<Ingredient[] | null>(null)
  const [duplicateWarning, setDuplicateWarning] = useState<string | null>(null)

  function addItems(rawList: string[]) {
    const existingLower = new Set(typed.map(i => i.toLowerCase()))
    const added: string[] = []
    let skippedDup: string | null = null

    for (const raw of rawList) {
      const clean = raw.trim()
      if (!clean) continue
      if (existingLower.has(clean.toLowerCase())) {
        skippedDup = clean
        continue
      }
      existingLower.add(clean.toLowerCase())
      added.push(clean)
    }

    if (added.length > 0) {
      setTyped(p => [...p, ...added])
      setMethod('type')
      setDuplicateWarning(null)
    } else if (skippedDup) {
      setDuplicateWarning(`"${skippedDup}" is already on your list!`)
      window.setTimeout(() => setDuplicateWarning(null), 2500)
    }
  }

  async function handleFileScan(file: File) {
    setMethod('scan')
    setScanning(true)
    try {
      const res = await recognizeFridgePhoto(file)
      setScannedItems(res.ingredients)
    } finally {
      setScanning(false)
      setUploaded(true)
    }
  }

  async function continueToIngredients() {
    let currentTyped = [...typed]
    if (newItem.trim()) {
      const extra = splitBulkIngredients(newItem)
      const lowerSet = new Set(currentTyped.map(i => i.toLowerCase()))
      for (const item of extra) {
        if (!lowerSet.has(item.toLowerCase())) {
          currentTyped.push(item)
          lowerSet.add(item.toLowerCase())
        }
      }
      setTyped(currentTyped)
      setNewItem('')
    }

    if (method === 'type' && currentTyped.length) {
      setNormalizing(true)
      try {
        const normalized = await normalizeManualIngredients(currentTyped)
        onContinue(normalized)
      } finally {
        setNormalizing(false)
      }
      return
    }
    if (method === 'scan' && uploaded) {
      onContinue(
        scannedItems || [
          ...INITIAL_INGREDIENTS,
          { id: 9, name: 'Carrots', qty: '3', emoji: '🥕', shelf: 'fresh_finds' },
          { id: 10, name: 'Mushrooms', qty: '200g', emoji: '🍄', shelf: 'use_first' },
          { id: 11, name: 'Lemon', qty: '1', emoji: '🍋', shelf: 'fresh_finds' },
          { id: 12, name: 'Butter', qty: '100g', emoji: '🧈', shelf: 'fresh_finds' },
        ]
      )
    }
  }

  const canContinue =
    method === 'type' ? typed.length > 0 || newItem.trim().length > 0 : method === 'scan' && uploaded

  return (
    <div className="experience-shell screen-enter min-h-screen bg-butter flex flex-col paper-texture">
      <PageHeader onBack={() => onNavigate('home')} label="Step 1 of 4" />

      <div className="flex-1 px-6 md:px-12 lg:px-20 py-10">
        <div className="max-w-5xl mx-auto">
          <div className="screen-title text-center mb-10">
            <h1 className="font-heading text-4xl md:text-5xl font-semibold text-olive mb-3">
              What's hiding in your kitchen? 🔍
            </h1>
            <p className="font-body text-olive/60 text-lg">Choose how you'd like to share your ingredients with us!</p>
          </div>

          <div className="grid md:grid-cols-2 gap-6">
            {/* Card A — Scan */}
            <div
              onClick={() => setMethod('scan')}
              className={`polaroid-card bg-cream rounded-3xl p-7 border-2 cursor-pointer transition-all hover:shadow-lg ${
                method === 'scan'
                  ? 'border-tomato shadow-lg shadow-tomato/10 ring-2 ring-tomato/20'
                  : 'border-yellow/40 hover:border-peach'
              }`}
            >
              <div className="flex justify-center mb-4">
                <SmallFridgeSVG />
              </div>
              <h2 className="font-heading text-2xl font-semibold text-olive mb-1.5">Scan my kitchen</h2>
              <p className="font-body text-olive/55 text-sm mb-5">Got a fridge pic? Let's take a peek!</p>

              <div
                className={`fridge-drop border-2 border-dashed rounded-2xl p-8 text-center transition-all ${
                  dragging
                    ? 'border-tomato bg-peach/30 is-open'
                    : 'border-yellow/55 bg-vanilla/70 hover:border-yellow hover:bg-vanilla'
                }`}
                onDragEnter={() => {
                  setDragging(true)
                  setMethod('scan')
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={e => {
                  e.preventDefault()
                  setDragging(false)
                  const file = e.dataTransfer.files?.[0]
                  if (file) handleFileScan(file)
                  else {
                    setUploaded(true)
                    setMethod('scan')
                  }
                }}
                onDragOver={e => e.preventDefault()}
              >
                {uploaded ? (
                  <div className="space-y-2">
                    <div className="text-4xl success-pop">✨</div>
                    <p className="font-body font-bold text-olive text-sm">
                      Your fridge is looking fabulous. We spotted {scannedItems ? scannedItems.length : 12} ingredients!
                    </p>
                  </div>
                ) : scanning ? (
                  <div className="space-y-2">
                    <div className="text-4xl animate-bounce">🔍</div>
                    <p className="font-body font-bold text-olive text-sm">
                      Consulting the tiny chefs… Scanning your kitchen!
                    </p>
                  </div>
                ) : (
                  <>
                    <div className="text-4xl mb-2.5">📸</div>
                    <p className="font-body text-olive/50 text-sm mb-3">Drag &amp; drop your fridge photo here</p>
                    <label className="inline-block bg-tomato text-white font-body font-bold px-5 py-2.5 rounded-xl text-sm hover:bg-[#D4614F] transition-colors cursor-pointer">
                      Upload a photo 📸
                      <input
                        type="file"
                        accept="image/*"
                        className="hidden"
                        onChange={e => {
                          const file = e.target.files?.[0]
                          if (file) handleFileScan(file)
                          else {
                            setUploaded(true)
                            setMethod('scan')
                          }
                        }}
                      />
                    </label>
                    <p className="font-body text-olive/30 text-xs mt-2.5">PNG, JPG, WEBP up to 10 MB</p>
                  </>
                )}
              </div>
            </div>

            {/* Card B — Type with ML Autocomplete & Comma-Separated Bulk Paste */}
            <div
              onClick={() => setMethod('type')}
              className={`scrap-card bg-cream rounded-3xl p-7 border-2 cursor-pointer transition-all hover:shadow-lg ${
                method === 'type'
                  ? 'border-tomato shadow-lg shadow-tomato/10 ring-2 ring-tomato/20'
                  : 'border-yellow/40 hover:border-peach'
              }`}
            >
              <div className="flex justify-center mb-4">
                <BowlSVG />
              </div>
              <h2 className="font-heading text-2xl font-semibold text-olive mb-1.5">I'll type it!</h2>
              <p className="font-body text-olive/55 text-sm mb-5">Type with autocomplete or paste comma-separated items!</p>

              <div className="space-y-3" onClick={e => e.stopPropagation()}>
                <IngredientAutocompleteInput
                  value={newItem}
                  onChange={val => {
                    setNewItem(val)
                    setMethod('type')
                  }}
                  onSubmitItems={addItems}
                  placeholder="e.g. 3 eggs, paneer, palak, garlic…"
                  buttonLabel="Add +"
                />
                {duplicateWarning && (
                  <p className="font-body text-xs text-tomato font-bold animate-pulse">{duplicateWarning}</p>
                )}
                {typed.length > 0 && (
                  <div className="flex flex-wrap gap-2">
                    {typed.map((item, i) => (
                      <span
                        key={i}
                        className="ingredient-pop inline-flex items-center gap-1.5 bg-yellow/55 text-olive font-body font-semibold text-xs px-3 py-1.5 rounded-full border border-yellow/60"
                      >
                        {getEmoji(item)} {item}
                        <button
                          onClick={e => {
                            e.stopPropagation()
                            setTyped(p => p.filter((_, j) => j !== i))
                          }}
                          aria-label={`Remove ${item}`}
                          className="text-olive/55 hover:text-tomato transition-colors font-bold"
                        >
                          ×
                        </button>
                      </span>
                    ))}
                  </div>
                )}
                <p className="font-body text-olive/40 text-xs">
                  Tip: Paste comma-separated lists like <em>"chicken, broccoli, garlic, soy sauce"</em>
                </p>
              </div>
            </div>
          </div>

          <div className="mt-8 text-center">
            <button
              onClick={continueToIngredients}
              disabled={!canContinue || normalizing}
              className="bg-olive text-butter font-body font-bold px-10 py-4 rounded-2xl text-lg hover:scale-[1.03] active:scale-[0.97] transition-transform shadow-lg disabled:opacity-40 disabled:cursor-not-allowed disabled:hover:transform-none"
            >
              {normalizing ? 'Normalizing ingredients… 🥬' : 'Looks good, continue →'}
            </button>
            <p className="font-body text-olive/50 text-xs mt-3" aria-live="polite">
              {normalizing
                ? 'Matching ingredients to ML vocabulary & perishability shelves…'
                : canContinue
                ? 'You can edit your ingredient list in the next step'
                : 'Add an ingredient or upload a photo to continue'}
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}

