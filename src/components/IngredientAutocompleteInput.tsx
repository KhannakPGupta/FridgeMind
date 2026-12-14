import { useEffect, useRef, useState } from 'react'
import { suggestIngredients, type IngredientSuggestion } from '../services/api'
import { splitBulkIngredients } from '../utils/kitchen'

interface IngredientAutocompleteInputProps {
  value: string
  onChange: (val: string) => void
  onSubmitItems: (items: string[]) => void
  placeholder?: string
  buttonLabel?: string
  buttonClassName?: string
}

/**
 * Reusable ingredient input with live ML autocomplete (3,849-item vocabulary + regional aliases)
 * and automatic comma/newline bulk paste support.
 */
export function IngredientAutocompleteInput({
  value,
  onChange,
  onSubmitItems,
  placeholder = 'e.g. eggs, paneer, spinach, 2 tomatoes…',
  buttonLabel = 'Add +',
  buttonClassName = 'bg-olive text-butter font-body font-bold px-4 py-3 rounded-xl text-sm hover:bg-[#4A5740] transition-colors whitespace-nowrap',
}: IngredientAutocompleteInputProps) {
  const [suggestions, setSuggestions] = useState<IngredientSuggestion[]>([])
  const [open, setOpen] = useState(false)
  const [activeIndex, setActiveIndex] = useState(-1)
  const containerRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const trimmed = value.trim()
    // Don't show single-item autocomplete when user is typing a comma-separated list
    if (!trimmed || trimmed.includes(',')) {
      setSuggestions([])
      setOpen(false)
      return
    }

    let cancelled = false
    const timer = window.setTimeout(() => {
      suggestIngredients(trimmed, 7).then(res => {
        if (cancelled) return
        setSuggestions(res)
        setOpen(res.length > 0)
        setActiveIndex(-1)
      })
    }, 120)

    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [value])

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', handleOutside)
    return () => document.removeEventListener('mousedown', handleOutside)
  }, [])

  function submitRaw(rawText?: string) {
    const text = (rawText ?? value).trim()
    if (!text) return
    const items = splitBulkIngredients(text)
    if (items.length > 0) {
      onSubmitItems(items)
    }
    onChange('')
    setSuggestions([])
    setOpen(false)
  }

  function handleSelectSuggestion(s: IngredientSuggestion) {
    // Preserve any leading quantity the user typed (e.g. '200g pan' -> '200g Paneer')
    const qtyPrefix = value.match(/^((?:[½¼¾⅓⅔⅛]|\d+(?:[./]\d+)?)\s*(?:g|kg|ml|l|cloves?|slices?|bunch|cups?|tbsp|tsp|loaf|can|pcs?|pieces?)?)\s+/i)
    const finalText = qtyPrefix ? `${qtyPrefix[1].trim()} ${s.name}` : s.name
    submitRaw(finalText)
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (open && suggestions.length > 0) {
      if (e.key === 'ArrowDown') {
        e.preventDefault()
        setActiveIndex(prev => (prev + 1) % suggestions.length)
        return
      }
      if (e.key === 'ArrowUp') {
        e.preventDefault()
        setActiveIndex(prev => (prev <= 0 ? suggestions.length - 1 : prev - 1))
        return
      }
      if (e.key === 'Escape') {
        setOpen(false)
        return
      }
      if (e.key === 'Enter' && activeIndex >= 0) {
        e.preventDefault()
        handleSelectSuggestion(suggestions[activeIndex])
        return
      }
    }
    if (e.key === 'Enter') {
      e.preventDefault()
      submitRaw()
    }
  }

  function handlePaste(e: React.ClipboardEvent<HTMLInputElement>) {
    const pasted = e.clipboardData.getData('text')
    if (pasted && (pasted.includes(',') || pasted.includes('\n') || pasted.includes(';'))) {
      e.preventDefault()
      submitRaw(pasted)
    }
  }

  return (
    <div ref={containerRef} className="relative flex-1">
      <div className="flex gap-2">
        <input
          type="text"
          value={value}
          onChange={e => onChange(e.target.value)}
          onKeyDown={handleKeyDown}
          onPaste={handlePaste}
          onFocus={() => suggestions.length > 0 && setOpen(true)}
          placeholder={placeholder}
          aria-autocomplete="list"
          aria-expanded={open}
          className="flex-1 bg-vanilla border border-yellow/50 rounded-xl px-4 py-3 font-body text-olive placeholder-olive/35 text-sm outline-none focus:border-tomato focus:ring-2 focus:ring-tomato/20 transition-all"
        />
        <button
          type="button"
          onClick={() => submitRaw()}
          className={buttonClassName}
        >
          {buttonLabel}
        </button>
      </div>

      {open && suggestions.length > 0 && (
        <ul
          role="listbox"
          className="absolute left-0 right-0 mt-1.5 z-40 bg-cream rounded-2xl border-2 border-yellow/50 shadow-xl overflow-hidden py-1"
        >
          {suggestions.map((s, idx) => (
            <li key={`${s.name}-${idx}`} role="option" aria-selected={idx === activeIndex}>
              <button
                type="button"
                onMouseDown={e => {
                  e.preventDefault()
                  handleSelectSuggestion(s)
                }}
                className={`w-full px-3.5 py-2 text-left flex items-center justify-between gap-2 font-body text-xs transition-colors ${
                  idx === activeIndex ? 'bg-yellow/45 text-olive font-bold' : 'hover:bg-vanilla text-olive/85'
                }`}
              >
                <span className="flex items-center gap-2 truncate">
                  <span className="text-base">{s.emoji}</span>
                  <span className="font-bold text-olive">{s.name}</span>
                  {s.alias && (
                    <span className="text-[10px] text-olive/50">({s.alias})</span>
                  )}
                </span>
                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-white/80 text-olive/60 shrink-0">
                  {s.shelf === 'use_first' ? '⚡ Use First' : '🌱 Staple'}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

