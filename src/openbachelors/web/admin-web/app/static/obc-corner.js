// Reserves the launcher's top-right corner (P5): sets html.obc-corner and --obc-corner-width/height.
;(function () {
  var host = window.OBCAdminChrome
  if (typeof host !== 'object' || host === null || typeof host.corner !== 'function') return
  var width = 108
  var height = 52
  try {
    var raw = host.corner()
    var body = typeof raw === 'string' ? JSON.parse(raw) : null
    if (typeof body === 'object' && body !== null && !Array.isArray(body)) {
      var w = body.width
      var h = body.height
      if (Number.isInteger(w) && Number.isInteger(h) && w >= 0 && w <= 160 && h >= 0 && h <= 64) {
        width = w
        height = h
      }
    }
  } catch {
    // P5: a throwing corner() or a body that does not parse keeps 108 x 52
  }
  var root = document.documentElement
  root.classList.add('obc-corner')
  root.style.setProperty('--obc-corner-width', width + 'px')
  root.style.setProperty('--obc-corner-height', height + 'px')
})()
