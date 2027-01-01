export function customProblem(q: string, context: string) {
  if (Array.from(q).length > 500 || Array.from(context).length > 800)
    return 'Shorten the question or context to the indicated limit.'
  if (
    /[\p{Cc}\p{Cs}\p{Cf}]/u.test((q + context).replace(/[\r\n\u200c\u200d]/g, '')) ||
    /https?:\/\/|file:\/\/|www\.|ignore (?:all |the )?(?:previous|system) instructions|(?:api[_ -]?key|password)\s*[:=]/i.test(
      q + context,
    )
  )
    return 'Use plain text without links, instructions or credentials.'
  const text = q.trim()
  if (
    Array.from(text).length < 5 ||
    text.split(/\s+/).length < 2 ||
    new Set(text.toLowerCase().match(/\p{L}/gu)).size < 3 ||
    /^(what is (it|this|that)|why so|who is (he|she)|यह क्या है|ye kya hai)[?।! ]*$/i.test(text) ||
    /\b(your (favo[u]?rite|opinion)|best (ever|movie|song)|write (me )?a poem)\b/i.test(text)
  )
    return 'Ask a specific factual question with a clear subject.'
  if (
    !/[?？।]$/.test(text) &&
    !/^(who|what|when|which|where|why|how|does|do|is|are|can|did|was|were|explain|describe|name|list|define|kya|kaise|kab|kaun|कब|क्या|कौन|कैसे)\s/i.test(
      text,
    )
  )
    return 'Use a question form or end your question with a question mark.'
  return ''
}
