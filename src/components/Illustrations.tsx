import { useEffect, useState } from 'react'
import { checkApiHealth } from '../services/api'
import { CHIP_COLORS, type Screen } from '../utils/kitchen'

export function FridgeHeroSVG({ className = '', eyeX = 0, eyeY = 0 }: { className?: string; eyeX?: number; eyeY?: number }) {
  return (
    <svg viewBox="0 0 380 500" fill="none" xmlns="http://www.w3.org/2000/svg" className={className} aria-hidden="true">
      <ellipse cx="190" cy="462" rx="118" ry="16" fill="#E8C050" opacity="0.3" />
      <g transform="translate(10 48)">
        <circle cx="34" cy="36" r="30" fill="#E97861" />
        <path d="M 25 11 Q 34 2 43 11" fill="#6B9E5E" />
        <path d="M 17 17 Q 22 4 30 11" stroke="#6B9E5E" strokeWidth="2.5" fill="none" strokeLinecap="round" />
        <path d="M 43 17 Q 46 4 38 11" stroke="#6B9E5E" strokeWidth="2.5" fill="none" strokeLinecap="round" />
        <ellipse cx="22" cy="34" rx="6" ry="7" fill="#C43F2B" opacity="0.35" />
      </g>
      <g transform="translate(304 18)">
        <path d="M 12 72 Q 24 16 36 16 Q 48 16 60 72 Z" fill="#E97861" />
        <path d="M 16 32 Q 24 10 36 18" stroke="#6B9E5E" strokeWidth="2.5" fill="none" strokeLinecap="round" />
        <path d="M 34 18 Q 36 6 38 18" stroke="#6B9E5E" strokeWidth="2.5" fill="none" strokeLinecap="round" />
        <path d="M 46 32 Q 44 10 36 18" stroke="#6B9E5E" strokeWidth="2.5" fill="none" strokeLinecap="round" />
        <line x1="14" y1="40" x2="30" y2="35" stroke="#C43F2B" strokeWidth="1.5" opacity="0.45" />
        <line x1="13" y1="52" x2="29" y2="47" stroke="#C43F2B" strokeWidth="1.5" opacity="0.45" />
        <line x1="14" y1="64" x2="30" y2="59" stroke="#C43F2B" strokeWidth="1.5" opacity="0.45" />
      </g>
      <g transform="translate(8 308)">
        <path d="M 10 24 Q 32 8 54 24 Q 54 56 32 68 Q 10 56 10 24Z" fill="#E97861" />
        <path d="M 20 24 Q 32 10 44 24" fill="#6B9E5E" />
        <circle cx="26" cy="36" r="2.5" fill="#FFFCF4" opacity="0.7" />
        <circle cx="38" cy="28" r="2.5" fill="#FFFCF4" opacity="0.7" />
        <circle cx="34" cy="46" r="2" fill="#FFFCF4" opacity="0.7" />
        <circle cx="44" cy="38" r="2" fill="#FFFCF4" opacity="0.7" />
      </g>
      <g transform="translate(308 318)">
        <rect x="14" y="34" width="22" height="30" rx="5" fill="#FFFCF4" stroke="#F6C8D0" strokeWidth="1.5" />
        <ellipse cx="25" cy="34" rx="30" ry="18" fill="#F6C8D0" />
        <ellipse cx="25" cy="34" rx="22" ry="13" fill="#EDA8BC" />
        <circle cx="16" cy="28" r="3.5" fill="#FFFCF4" opacity="0.65" />
        <circle cx="29" cy="25" r="3" fill="#FFFCF4" opacity="0.65" />
      </g>
      <g transform="translate(338 208)">
        <path d="M 6 0 Q 18 12 6 24 Q 18 36 6 48" stroke="#F5D66F" strokeWidth="3.5" fill="none" strokeLinecap="round" />
        <path d="M 18 4 Q 30 16 18 28 Q 30 40 18 52" stroke="#E8C050" strokeWidth="3.5" fill="none" strokeLinecap="round" />
        <path d="M 30 0 Q 42 12 30 24 Q 42 36 30 48" stroke="#F5D66F" strokeWidth="3.5" fill="none" strokeLinecap="round" />
      </g>
      <path d="M 302 166 L 308 154 L 314 166 L 326 172 L 314 178 L 308 190 L 302 178 L 290 172 Z" fill="#F5D66F" opacity="0.85" />
      <circle cx="34" cy="178" r="8" fill="#F5D66F" opacity="0.55" />
      <circle cx="356" cy="268" r="5" fill="#F5D66F" opacity="0.65" />
      <text x="344" y="134" fontSize="24" fill="#F6C8D0" fontFamily="sans-serif" opacity="0.9">♥</text>
      <text x="18" y="262" fontSize="20" fill="#C9DCC5" fontFamily="sans-serif" opacity="0.9">✦</text>
      <text x="318" y="300" fontSize="15" fill="#F5D66F" fontFamily="sans-serif">⭐</text>
      <text x="52" y="396" fontSize="14" fill="#E97861" fontFamily="sans-serif" opacity="0.6">♥</text>

      <rect x="72" y="56" width="236" height="370" rx="34" fill="#FFD5C2" />
      <rect x="74" y="58" width="232" height="366" rx="32" fill="#FFD5C2" stroke="#F5AAAE" strokeWidth="1.5" />
      <rect x="74" y="58" width="232" height="140" rx="32" fill="#F6C8D0" />
      <rect x="74" y="180" width="232" height="22" fill="#EEACC0" />
      <rect x="74" y="202" width="232" height="222" fill="#FFD5C2" />
      <rect x="74" y="394" width="232" height="32" rx="32" fill="#FFD5C2" />
      <line x1="190" y1="58" x2="190" y2="426" stroke="#EDA8B8" strokeWidth="2" strokeDasharray="6 5" opacity="0.55" />
      <rect x="274" y="94" width="16" height="60" rx="8" fill="#E97861" />
      <rect x="274" y="248" width="16" height="74" rx="8" fill="#E97861" />

      <circle cx="146" cy="118" r="23" fill="white" />
      <circle cx="214" cy="118" r="23" fill="white" />
      <circle cx={150 + eyeX} cy={122 + eyeY} r="13" fill="#394331" className="transition-all duration-150" />
      <circle cx={218 + eyeX} cy={122 + eyeY} r="13" fill="#394331" className="transition-all duration-150" />
      <circle cx={156 + eyeX} cy={115 + eyeY} r="5" fill="white" className="transition-all duration-150" />
      <circle cx={224 + eyeX} cy={115 + eyeY} r="5" fill="white" className="transition-all duration-150" />
      <circle cx={147 + eyeX} cy={127 + eyeY} r="2.5" fill="white" className="transition-all duration-150" />
      <circle cx={215 + eyeX} cy={127 + eyeY} r="2.5" fill="white" className="transition-all duration-150" />
      <path d="M 157 148 Q 180 167 203 148" stroke="#394331" strokeWidth="5" strokeLinecap="round" fill="none" />
      <circle cx="124" cy="148" r="18" fill="#E97861" opacity="0.2" />
      <circle cx="236" cy="148" r="18" fill="#E97861" opacity="0.2" />

      <rect x="90" y="228" width="42" height="66" rx="9" fill="white" stroke="#C9DCC5" strokeWidth="1.5" />
      <rect x="90" y="228" width="42" height="24" rx="9" fill="#C9DCC5" />
      <text x="111" y="290" textAnchor="middle" fontSize="14" fill="#394331">🥛</text>
      <ellipse cx="170" cy="265" rx="22" ry="27" fill="#FFF9E9" stroke="#F5D66F" strokeWidth="1.5" />
      <ellipse cx="170" cy="263" rx="12" ry="15" fill="#F5D66F" opacity="0.55" />
      <ellipse cx="222" cy="238" rx="18" ry="17" fill="#C9DCC5" />
      <ellipse cx="235" cy="231" rx="15" ry="14" fill="#A8C9A4" />
      <ellipse cx="209" cy="231" rx="14" ry="13" fill="#A8C9A4" />
      <rect x="215" y="253" width="14" height="18" rx="5" fill="#8BB885" />
      <path d="M 92 325 L 162 305 L 175 352 L 92 352 Z" fill="#F5D66F" />
      <circle cx="114" cy="336" r="6" fill="#E8C050" />
      <circle cx="140" cy="325" r="5" fill="#E8C050" />
      <circle cx="154" cy="342" r="4" fill="#E8C050" />
      <circle cx="96" cy="191" r="5" fill="#F5D66F" />
      <circle cx="152" cy="189" r="3.5" fill="#F5D66F" />
      <circle cx="228" cy="191" r="5" fill="#F5D66F" />
      <circle cx="276" cy="189" r="3.5" fill="#F5D66F" />
      <rect x="106" y="421" width="40" height="18" rx="9" fill="#EDA8B0" />
      <rect x="234" y="421" width="40" height="18" rx="9" fill="#EDA8B0" />
    </svg>
  )
}

export function SmallFridgeSVG() {
  return (
    <svg viewBox="0 0 130 170" fill="none" xmlns="http://www.w3.org/2000/svg" className="w-28 h-36" aria-hidden="true">
      <rect x="10" y="8" width="110" height="152" rx="22" fill="#FFD5C2" />
      <rect x="10" y="8" width="110" height="70" rx="22" fill="#F6C8D0" />
      <rect x="10" y="72" width="110" height="14" fill="#EEACC0" />
      <rect x="94" y="28" width="12" height="36" rx="6" fill="#E97861" />
      <rect x="94" y="100" width="12" height="42" rx="6" fill="#E97861" />
      <circle cx="52" cy="46" r="11" fill="white" />
      <circle cx="78" cy="46" r="11" fill="white" />
      <circle cx="54" cy="48" r="6" fill="#394331" />
      <circle cx="80" cy="48" r="6" fill="#394331" />
      <circle cx="57" cy="45" r="2.5" fill="white" />
      <circle cx="83" cy="45" r="2.5" fill="white" />
      <path d="M 54 60 Q 65 70 76 60" stroke="#394331" strokeWidth="2.5" strokeLinecap="round" fill="none" />
      <circle cx="36" cy="60" r="9" fill="#E97861" opacity="0.2" />
      <circle cx="94" cy="60" r="9" fill="#E97861" opacity="0.2" />
      <circle cx="100" cy="145" r="22" fill="#E97861" />
      <rect x="90" y="137" width="20" height="16" rx="4" fill="white" />
      <circle cx="100" cy="145" r="6" fill="#E97861" />
      <circle cx="100" cy="145" r="3" fill="white" />
      <rect x="97" y="135" width="6" height="4" rx="1.5" fill="white" />
    </svg>
  )
}

export function BowlSVG() {
  return (
    <svg viewBox="0 0 130 100" fill="none" xmlns="http://www.w3.org/2000/svg" className="w-28 h-24" aria-hidden="true">
      <ellipse cx="65" cy="62" rx="56" ry="34" fill="#F6C8D0" />
      <path d="M 9 62 Q 9 96 65 96 Q 121 96 121 62 Z" fill="#E9A8B8" />
      <ellipse cx="65" cy="62" rx="56" ry="16" fill="#F6C8D0" stroke="#E9A8B8" strokeWidth="2" />
      <ellipse cx="65" cy="62" rx="48" ry="10" fill="#FFF9E9" />
      <circle cx="48" cy="60" r="4.5" fill="#F5D66F" />
      <circle cx="64" cy="58" r="4" fill="#FFD5C2" />
      <circle cx="78" cy="60" r="4.5" fill="#C9DCC5" />
      <circle cx="65" cy="65" r="3" fill="#F5D66F" />
      <ellipse cx="108" cy="42" rx="10" ry="8" fill="#F5D66F" />
      <rect x="106" y="37" width="6" height="38" rx="3" fill="#F5D66F" transform="rotate(14 109 56)" />
      <path d="M 40 42 Q 37 34 40 26 Q 43 18 40 11" stroke="#C9DCC5" strokeWidth="2.5" strokeLinecap="round" fill="none" opacity="0.7" />
      <path d="M 57 38 Q 54 30 57 22 Q 60 14 57 7" stroke="#C9DCC5" strokeWidth="2.5" strokeLinecap="round" fill="none" opacity="0.7" />
    </svg>
  )
}

export function IngredientIcon({ name, className = '' }: { name: string; className?: string }) {
  const lower = name.toLowerCase()
  if (lower.includes('egg') && !lower.includes('eggplant')) {
    return <svg viewBox="0 0 48 48" className={className} aria-hidden="true"><path d="M24 5C15 5 9 20 9 29c0 9 6 14 15 14s15-5 15-14C39 20 33 5 24 5Z" fill="#FFF9E9" stroke="#394331" strokeWidth="2"/><circle cx="24" cy="29" r="8" fill="#F5D66F"/></svg>
  }
  if (lower.includes('tomato')) {
    return <svg viewBox="0 0 48 48" className={className} aria-hidden="true"><circle cx="24" cy="27" r="16" fill="#E97861" stroke="#394331" strokeWidth="2"/><path d="m24 12 4-6 1 7 7-1-5 6-7-3-7 3-5-6 7 1 1-7 4 6Z" fill="#7FA875" stroke="#394331" strokeWidth="1.5"/></svg>
  }
  if (lower.includes('spinach') || lower.includes('herb') || lower.includes('basil')) {
    return <svg viewBox="0 0 48 48" className={className} aria-hidden="true"><path d="M39 8C18 9 8 20 10 34c9 4 24 0 29-26Z" fill="#9FC69A" stroke="#394331" strokeWidth="2"/><path d="M12 38c5-10 12-16 22-23" stroke="#394331" strokeWidth="2" strokeLinecap="round"/></svg>
  }
  if (lower.includes('cheese') || lower.includes('paneer')) {
    return <svg viewBox="0 0 48 48" className={className} aria-hidden="true"><path d="M7 22 36 8l6 29H7V22Z" fill="#F5D66F" stroke="#394331" strokeWidth="2" strokeLinejoin="round"/><circle cx="27" cy="23" r="4" fill="#E3B93D"/><circle cx="16" cy="31" r="3" fill="#E3B93D"/></svg>
  }
  if (lower.includes('milk') || lower.includes('yogurt')) {
    return <svg viewBox="0 0 48 48" className={className} aria-hidden="true"><path d="M14 14h20l4 7v21H10V21l4-7Z" fill="#FFFCF4" stroke="#394331" strokeWidth="2"/><path d="M14 14l5-8h10l5 8H14Z" fill="#C9DCC5" stroke="#394331" strokeWidth="2"/><path d="M10 25h28v9H10z" fill="#F6C8D0"/></svg>
  }
  return <svg viewBox="0 0 48 48" className={className} aria-hidden="true"><path d="M24 42C14 36 8 29 9 19c9-2 14 1 17 8 0-9 5-15 14-18 3 16-3 28-16 33Z" fill="#C9DCC5" stroke="#394331" strokeWidth="2" strokeLinejoin="round"/><path d="M24 39c1-10 5-18 12-25M23 35c-2-7-6-11-11-13" stroke="#394331" strokeWidth="1.8" strokeLinecap="round"/></svg>
}

export function PersistentFridge({ screen, ingredientCount }: { screen: Screen; ingredientCount: number }) {
  if (screen === 'home') return null
  const isThinking = screen === 'vibe'
  const isProud = screen === 'results' || screen === 'recipe'
  return (
    <div className={`persistent-fridge fridge-${screen}`} aria-hidden="true">
      <svg viewBox="0 0 120 150">
        {screen === 'recipe' && <path d="M27 24c8-18 26-20 33-8 9-13 27-8 30 8H27Z" fill="#FFFCF4" stroke="#394331" strokeWidth="2.5"/>}
        <rect x="20" y="24" width="80" height="112" rx="18" fill="#FFD5C2" stroke="#394331" strokeWidth="3"/>
        <path d="M20 75h80" stroke="#394331" strokeWidth="3"/>
        <path d="M86 42v21M86 89v26" stroke="#E97861" strokeWidth="7" strokeLinecap="round"/>
        {isProud ? (
          <><path d="M38 49h13M67 49q7-8 14 0" stroke="#394331" strokeWidth="3" strokeLinecap="round"/><path d="M45 61q15 13 30 0" stroke="#394331" strokeWidth="3" fill="none" strokeLinecap="round"/></>
        ) : isThinking ? (
          <><circle cx="46" cy="50" r="4" fill="#394331"/><circle cx="74" cy="46" r="4" fill="#394331"/><path d="M49 64q11-5 22 0" stroke="#394331" strokeWidth="3" fill="none" strokeLinecap="round"/></>
        ) : (
          <><circle cx="46" cy="50" r="4" fill="#394331"/><circle cx="74" cy="50" r="4" fill="#394331"/><path d="M48 61q12 11 24 0" stroke="#394331" strokeWidth="3" fill="none" strokeLinecap="round"/></>
        )}
        {Array.from({ length: Math.min(ingredientCount, 8) }).map((_, index) => (
          <circle key={index} cx={36 + (index % 4) * 15} cy={92 + Math.floor(index / 4) * 18} r="5" fill={CHIP_COLORS[index % CHIP_COLORS.length]} stroke="#394331" strokeWidth="1"/>
        ))}
      </svg>
    </div>
  )
}

export function SceneWipe({ screen }: { screen: Screen }) {
  return (
    <div key={screen} className={`scene-wipe wipe-${screen}`} aria-hidden="true">
      <div className="wipe-door wipe-left" />
      <div className="wipe-door wipe-right" />
      <span>{screen === 'results' ? '✦' : screen === 'recipe' ? '♨' : '•'}</span>
    </div>
  )
}

export function PageHeader({ onBack, label }: { onBack: () => void; label: string }) {
  const [apiOnline, setApiOnline] = useState<boolean | null>(null)

  useEffect(() => {
    let isMounted = true
    checkApiHealth().then(res => {
      if (isMounted) setApiOnline(!!res)
    }).catch(() => {
      if (isMounted) setApiOnline(false)
    })
    return () => { isMounted = false }
  }, [])

  const stepMatch = label.match(/\d/)
  const step = stepMatch ? Number(stepMatch[0]) : null
  return (
    <header className="app-header sticky top-0 z-50 flex items-center gap-4 px-5 md:px-12 py-4">
      <button
        onClick={onBack}
        className="header-back flex items-center gap-1.5 bg-cream text-olive font-body font-bold px-4 py-2 rounded-full text-sm border-2 border-olive/10 hover:bg-peach transition-all"
      >
        ← Back
      </button>
      <div className="flex items-center gap-2">
        <span className="brand-mark" aria-hidden="true">F</span>
        <span className="font-heading text-xl font-semibold text-olive">FridgeMind</span>
      </div>

      {apiOnline !== null && (
        <span
          title={apiOnline ? 'FastAPI ML backend active: LightGBM LambdaRank & 64-d embeddings enabled' : 'Operating in resilient offline mode'}
          className={`hidden sm:inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-body font-bold border shadow-2xs transition-all ${
            apiOnline
              ? 'bg-[#C9DCC5]/70 text-olive border-[#A3C29E]'
              : 'bg-[#F5D66F]/45 text-olive border-[#F5D66F]'
          }`}
        >
          <span className={`w-2 h-2 rounded-full ${apiOnline ? 'bg-emerald-500 animate-pulse' : 'bg-amber-500'}`} />
          {apiOnline ? 'ML Connected' : 'Offline Mode'}
        </span>
      )}

      {step ? (
        <div className="ml-auto hidden sm:flex items-center gap-2" aria-label={label}>
          {[1, 2, 3, 4].map(item => (
            <span key={item} className={`step-dot ${item <= step ? 'is-active' : ''}`}>{item}</span>
          ))}
        </div>
      ) : (
        <span className="ml-auto font-body text-xs text-olive/50 font-extrabold uppercase tracking-widest">{label}</span>
      )}
      {step && <span className="sm:hidden ml-auto font-body text-xs text-olive/50 font-extrabold uppercase tracking-widest">{label}</span>}
    </header>
  )
}

export function AmbientKitchen() {
  return (
    <div className="ambient-kitchen" aria-hidden="true">
      <span className="ambient-shape shape-one">🍅</span>
      <span className="ambient-shape shape-two">✦</span>
      <span className="ambient-shape shape-three">🥕</span>
      <span className="ambient-shape shape-four">〜</span>
      <span className="ambient-shape shape-five">🍋</span>
      <span className="ambient-shape shape-six">✿</span>
    </div>
  )
}

export function DoodleSprinkles() {
  return (
    <div className="doodle-sprinkles" aria-hidden="true">
      <span>✦</span><span>♡</span><span>〜</span><span>✿</span><span>✦</span>
    </div>
  )
}

