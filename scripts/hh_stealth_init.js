// Init script for HH browser sessions: keeps the JS fingerprint of a normal
// Russian-locale desktop Chrome. Loaded through AGENT_BROWSER_INIT_SCRIPTS.
//
// Why this exists: HH scores the submit request against browser consistency, and
// the captcha statistics (2026-11-13..21) show captcha clusters per *session*,
// not per vacancy. Up to 2026-11-21 every launch advertised headless Chrome:
// navigator.webdriver === true, en-US locale, UTC clock. Those are now fixed at
// the launch layer (AGENT_BROWSER_USER_AGENT / _ARGS / TZ), and this script
// covers the two things Chrome flags cannot reach:
//   - navigator.webdriver (belt and braces on top of --disable-blink-features)
//   - screen.* : headless Chrome hardcodes an 800x600 virtual display no matter
//     what --window-size says, which contradicts a 1440x900 maximized window.
// Verified 2026-11-21 on httpbin.org + hh.ru: language ru-RU, languages
// [ru-RU,ru,en-US,en], webdriver undefined, screen 1440x900, outer 1440x900.
(() => {
  const define = (obj, prop, getter) => {
    try {
      Object.defineProperty(obj, prop, { get: getter, configurable: true });
    } catch (_) {}
  };

  define(Navigator.prototype, 'webdriver', () => undefined);
  define(Navigator.prototype, 'languages', () => ['ru-RU', 'ru', 'en-US', 'en']);
  define(Navigator.prototype, 'language', () => 'ru-RU');

  // Keep screen in step with the 1440x900 window the wrapper requests.
  define(Screen.prototype, 'width', () => 1440);
  define(Screen.prototype, 'height', () => 900);
  define(Screen.prototype, 'availWidth', () => 1440);
  define(Screen.prototype, 'availHeight', () => 860);
  define(Screen.prototype, 'availLeft', () => 0);
  define(Screen.prototype, 'availTop', () => 0);
})();
