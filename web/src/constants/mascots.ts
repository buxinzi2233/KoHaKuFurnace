import type { MascotMood } from '@/stores/daemon'

export interface MascotDef {
  id: string
  nameKey: string
  gem: string
  poses: Record<MascotMood, string>
}

export const MASCOTS: Record<string, MascotDef> = {
  kohaku: {
    id: 'kohaku',
    nameKey: 'mascot.kohaku',
    gem: 'amber',
    poses: { idle: 'idle', running: 'work', queued: 'wait', done: 'heart', error: 'cry', empty: 'sleep' },
  },
  kt: {
    id: 'kt',
    nameKey: 'mascot.kt',
    gem: 'amber',
    poses: { idle: 'idle', running: 'work', queued: 'wait', done: 'puzzle', error: 'flop', empty: 'sleep' },
  },
  iolite: {
    id: 'iolite',
    nameKey: 'mascot.iolite',
    gem: 'iolite',
    poses: { idle: 'work', running: 'busy', queued: 'work', done: 'ball', error: 'sleep', empty: 'work' },
  },
  aquamarine: {
    id: 'aquamarine',
    nameKey: 'mascot.aquamarine',
    gem: 'aquamarine',
    poses: { idle: 'wait', running: 'work', queued: 'busy', done: 'float', error: 'rain', empty: 'wait' },
  },
  celestite: {
    id: 'celestite',
    nameKey: 'mascot.celestite',
    gem: 'sapphire',
    poses: { idle: 'work', running: 'busy', queued: 'work', done: 'kotatsu', error: 'cold', empty: 'work' },
  },
  fluorite: {
    id: 'fluorite',
    nameKey: 'mascot.fluorite',
    gem: 'taaffeite',
    poses: { idle: 'work', running: 'busy', queued: 'work', done: 'hammer', error: 'steal', empty: 'work' },
  },
  taaffeite: {
    id: 'taaffeite',
    nameKey: 'mascot.taaffeite',
    gem: 'taaffeite',
    poses: { idle: 'wait', running: 'work', queued: 'busy', done: 'cheer', error: 'shades', empty: 'wait' },
  },
  opal: {
    id: 'opal',
    nameKey: 'mascot.opal',
    gem: 'iolite',
    poses: { idle: 'work', running: 'busy', queued: 'work', done: 'wonder', error: 'tears', empty: 'work' },
  },
  'moss-agate': {
    id: 'moss-agate',
    nameKey: 'mascot.moss-agate',
    gem: 'sage',
    poses: { idle: 'wait', running: 'work', queued: 'busy', done: 'water', error: 'stack', empty: 'wait' },
  },
  jade: {
    id: 'jade',
    nameKey: 'mascot.jade',
    gem: 'sage',
    poses: { idle: 'work', running: 'busy', queued: 'work', done: 'serve', error: 'comfort', empty: 'work' },
  },
  sunstone: {
    id: 'sunstone',
    nameKey: 'mascot.sunstone',
    gem: 'amber',
    poses: { idle: 'work', running: 'busy', queued: 'work', done: 'thumb', error: 'cocoa', empty: 'work' },
  },
  lapis: {
    id: 'lapis',
    nameKey: 'mascot.lapis',
    gem: 'sapphire',
    poses: { idle: 'work', running: 'busy', queued: 'work', done: 'music', error: 'blanket', empty: 'work' },
  },
  sapphire: {
    id: 'sapphire',
    nameKey: 'mascot.sapphire',
    gem: 'sapphire',
    poses: { idle: 'work', running: 'busy', queued: 'work', done: 'cheer', error: 'search', empty: 'work' },
  },
  obsidian: {
    id: 'obsidian',
    nameKey: 'mascot.obsidian',
    gem: 'coral',
    poses: { idle: 'wait', running: 'work', queued: 'busy', done: 'sleep', error: 'rage', empty: 'wait' },
  },
  'black-jade': {
    id: 'black-jade',
    nameKey: 'mascot.blackJade',
    gem: 'sage',
    poses: { idle: 'work', running: 'busy', queued: 'work', done: 'tea', error: 'melon', empty: 'work' },
  },
  coral: {
    id: 'coral',
    nameKey: 'mascot.coral',
    gem: 'coral',
    poses: { idle: 'work', running: 'busy', queued: 'work', done: 'hearts', error: 'burger', empty: 'work' },
  },
  rubellite: {
    id: 'rubellite',
    nameKey: 'mascot.rubellite',
    gem: 'coral',
    poses: { idle: 'work', running: 'busy', queued: 'work', done: 'sleep', error: 'huff', empty: 'work' },
  },
  onyx: {
    id: 'onyx',
    nameKey: 'mascot.onyx',
    gem: 'iolite',
    poses: { idle: 'wait', running: 'work', queued: 'wait', done: 'ghost', error: 'melt', empty: 'wait' },
  },
  shell: {
    id: 'shell',
    nameKey: 'mascot.shell',
    gem: 'aquamarine',
    poses: { idle: 'wait', running: 'work', queued: 'wait', done: 'plead', error: 'hide', empty: 'wait' },
  },
}

export const MASCOT_LIST = Object.values(MASCOTS)

export const LINE_DEFAULT_MASCOTS: Record<'anima' | 'moss' | 'qwen', string> = {
  anima: 'kohaku',
  moss: 'moss-agate',
  qwen: 'sapphire',
}

export const PAGE_DEFAULT_MASCOTS: Record<string, string> = {
  home: 'kohaku',
  home_moss: 'moss-agate',
  home_qwen: 'sapphire',
  train: 'iolite',
  preprocess: 'aquamarine',
  test: 'opal',
  curation: 'celestite',
  merge: 'fluorite',
  experimental: 'taaffeite',
  easycontrol: 'opal',
  moss_train: 'moss-agate',
  moss_preprocess: 'jade',
  moss_test: 'rubellite',
  moss_i2i: 'shell',
  qwen_train: 'sapphire',
  qwen_preprocess: 'onyx',
  qwen_test: 'kt',
  queue: 'sunstone',
  tensorboard: 'lapis',
  models: 'sapphire',
  kernels: 'obsidian',
  guidebook: 'black-jade',
  settings: 'coral',
}

export function resolveMascotSrc(girlId: string, mood: MascotMood): string {
  const def = MASCOTS[girlId] || MASCOTS.kohaku
  const pose = def.poses[mood] || def.poses.idle || 'still'
  return `/mascots/${def.id}/${pose}.webp`
}
