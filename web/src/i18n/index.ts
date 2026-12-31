import cn from './cn'
import en from './en'
import ja from './ja'
import ko from './ko'
import { LANGUAGE_NAMES, seedLocales, type LangCode } from './loader'

export type { LangCode }
export { LANGUAGE_NAMES }

export const WEB_I18N: Record<LangCode, Record<string, string>> = { cn, en, ja, ko }

seedLocales(WEB_I18N)
