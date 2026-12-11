import '@testing-library/jest-dom/vitest'

// jsdom lacks SVGSVGElement.createSVGRect, which Leaflet uses to detect SVG support (evaluated at import time).
if (typeof SVGSVGElement !== 'undefined' && !SVGSVGElement.prototype.createSVGRect) {
  SVGSVGElement.prototype.createSVGRect = () => ({})
}
