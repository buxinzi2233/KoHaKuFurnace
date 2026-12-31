import { shallowRef } from 'vue'
import en from './en'

export type LangCode = 'cn' | 'en' | 'ja' | 'ko'

export const LANGUAGE_NAMES: Record<LangCode, string> = {
  cn: '简体中文',
  en: 'English',
  ja: '日本語',
  ko: '한국어',
}

export const EN_LOCALE: Record<string, string> = en

const dynamicLoaders: Record<LangCode, () => Promise<{ default: Record<string, string> }>> = {
  en: async () => ({ default: en }),
  cn: () => import('./cn'),
  ja: () => import('./ja'),
  ko: () => import('./ko'),
}

const inflight: Partial<Record<LangCode, Promise<Record<string, string>>>> = {}

export const loadedLocales = shallowRef<Partial<Record<LangCode, Record<string, string>>>>({ en })

export function seedLocales(all: Partial<Record<LangCode, Record<string, string>>>) {
  loadedLocales.value = { ...loadedLocales.value, ...all }
}

export async function ensureLocale(code: LangCode): Promise<Record<string, string>> {
  const existing = loadedLocales.value[code]
  if (existing) return existing
  if (!inflight[code]) {
    inflight[code] = dynamicLoaders[code]()
      .then(mod => {
        const dict = mod.default
        loadedLocales.value = { ...loadedLocales.value, [code]: dict }
        return dict
      })
      .finally(() => {
        delete inflight[code]
      })
  }
  return inflight[code]!
}
