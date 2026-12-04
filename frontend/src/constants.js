export const RISK_COLOR = { high: '#ef4444', medium: '#f59e0b', low: '#10b981' }
export const RISK_LABEL = { high: 'CRITICAL', medium: 'WARNING', low: 'STABLE' }
export const RISK_SCORE_FALLBACK = { high: 90, medium: 55, low: 20 }

export const CATEGORY_ICON = { weather: '🌪', war: '⚔️', transport: '🚢', politics: '🏛' }

// Keys match the canonical names the backend returns (see backend/app/services/geo.py)
const FLAG = {
  China: '🇨🇳', Taiwan: '🇹🇼', Japan: '🇯🇵', 'South Korea': '🇰🇷', India: '🇮🇳', Singapore: '🇸🇬',
  Vietnam: '🇻🇳', Indonesia: '🇮🇩', 'Southeast Asia': '🌏', 'Middle East': '🌍', Egypt: '🇪🇬',
  Turkey: '🇹🇷', Africa: '🌍', Germany: '🇩🇪', Netherlands: '🇳🇱', France: '🇫🇷',
  'United Kingdom': '🇬🇧', Ukraine: '🇺🇦', Russia: '🇷🇺', Europe: '🇪🇺', 'United States': '🇺🇸',
  Mexico: '🇲🇽', Brazil: '🇧🇷', 'South America': '🌎', Australia: '🇦🇺', Global: '🌍',
}
export const flagFor = (country) => FLAG[country] || '🌐'
