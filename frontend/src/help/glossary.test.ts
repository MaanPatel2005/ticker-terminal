import { describe, expect, it } from 'vitest'

import { GLOSSARY } from './glossary'

describe('glossary', () => {
  it('explains what every term is and why it matters', () => {
    for (const [key, entry] of Object.entries(GLOSSARY)) {
      expect(entry.title, key).toBeTruthy()
      expect(entry.what.length, key).toBeGreaterThan(20)
      expect(entry.why.length, key).toBeGreaterThan(20)
    }
  })
})
