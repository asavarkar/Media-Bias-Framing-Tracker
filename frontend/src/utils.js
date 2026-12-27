/**
 * Converts a raw outlet key like "the-guardian" into
 * a display name like "The Guardian".
 */
const OUTLET_DISPLAY_NAMES = {
  'cnn':                      'CNN',
  'bbc-news':                 'BBC News',
  'fox-news':                 'Fox News',
  'npr':                      'NPR',
  'politico':                 'Politico',
  'the-guardian':             'The Guardian',
  'abc-news':                 'ABC News',
}

export function formatOutletName(key) {
  if (!key) return ''
  if (OUTLET_DISPLAY_NAMES[key]) return OUTLET_DISPLAY_NAMES[key]
  // Fallback: capitalise each word and replace dashes with spaces
  return key
    .split('-')
    .map(w => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ')
}
