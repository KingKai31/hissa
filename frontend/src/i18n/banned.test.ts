import { expect, it } from 'vitest'
import { en } from './en'
import { kn } from './kn'
import { mr } from './mr'

/* The word list of the backend gate (backend/ci/banned_words.py), which this branch does not carry. */
const BANNED = /\b(verified|confirmed|official|clear|heir|share|owner)s?\b/i

it.each(Object.entries({ en, kn, mr }))('%s shows no banned word', (_, table) => {
  expect(Object.values(table).filter((text) => BANNED.test(text))).toEqual([])
})
