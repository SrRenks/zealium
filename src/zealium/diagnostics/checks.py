"""The signals the doctor reads from a page.

Every value here is something a site can read. The doctor compares them with
what the engine claims the browser is: host, identity, and headless tier.
"""

from __future__ import annotations

from typing import Any

CHECKS_SCRIPT = r"""
(() => {
  const ua = navigator.userAgent;
  const canvas = document.createElement('canvas');
  const context = canvas.getContext('2d');
  const paint = () => {
    context.fillStyle = '#f60';
    context.fillRect(0, 0, 50, 20);
    context.fillStyle = '#069';
    context.fillText('zealium', 2, 15);
    return canvas.toDataURL();
  };
  const first = paint();
  const second = paint();
  let renderer = null;
  let vendor = null;
  const glCanvas = document.createElement('canvas');
  const gl = glCanvas.getContext('webgl');
  if (gl) {
    const extension = gl.getExtension('WEBGL_debug_renderer_info');
    if (extension) {
      vendor = gl.getParameter(extension.UNMASKED_VENDOR_WEBGL);
      renderer = gl.getParameter(extension.UNMASKED_RENDERER_WEBGL);
    }
  }
  const brands = (navigator.userAgentData && navigator.userAgentData.brands || []).map(
    (entry) => entry.brand
  );
  return {
    user_agent: ua,
    headless_hint: /Headless/.test(ua),
    webdriver: navigator.webdriver === true,
    engine_globals: ['__zealium', '__playwright', '__pwInitScripts', 'cdc_adoQpoasnfa76pfcZLmcfl_'].filter(
      (name) => name in window
    ),
    chrome_object: !!window.chrome,
    chrome_keys: window.chrome ? Object.keys(window.chrome) : [],
    plugins_length: navigator.plugins ? navigator.plugins.length : 0,
    plugins_named: !!(navigator.plugins && typeof navigator.plugins.item === 'function'),
    languages: Array.from(navigator.languages || []),
    language: navigator.language,
    platform: navigator.platform,
    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
    hardware_concurrency: navigator.hardwareConcurrency || 0,
    screen: [screen.width, screen.height],
    window: [window.outerWidth, window.outerHeight, window.innerWidth, window.innerHeight],
    dpr: window.devicePixelRatio || 1,
    webgl_vendor: vendor,
    webgl_renderer: renderer,
    canvas_stable: first === second,
    focus: document.hasFocus(),
    notification_permission:
      typeof Notification === 'undefined' ? null : Notification.permission,
    permissions_api: !!(navigator.permissions && typeof navigator.permissions.query === 'function'),
    media_devices: !!(navigator.mediaDevices && typeof navigator.mediaDevices.enumerateDevices === 'function'),
    brands: brands,
    pdf_viewer: navigator.pdfViewerEnabled === true
  };
})()
"""


async def read_signals(page: Any) -> Any:
    """Read the check script from a page."""

    return await page.evaluate(CHECKS_SCRIPT)
