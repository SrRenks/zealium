# Moving from 0.1

The 0.1 API wrapped pychrome, injected patches once into the launch tab, and deleted the profile on close. 1.0 replaces all of that. `zealium.legacy` keeps old scripts running for one minor release.

## Before and after

```python
# 0.1
from zealium import Zealium
z = Zealium(browser="chrome", stealth_level="normal")
z.launch()
z.human.type_text("hello")
z.tab.call_method("Page.navigate", url="https://example.com")
z.close()
```

```python
# 1.0
import asyncio
from zealium import Zealium

async def main():
    async with Zealium() as engine:
        browser = await engine.open(engine.profile("default"))
        try:
            page = await browser.new_page("https://example.com")
            await page.type_text("hello")  # via a locator in practice
        finally:
            await browser.close()

asyncio.run(main())
```

The quickest port is the shim:

```python
from zealium.legacy import Zealium
z = Zealium(chrome_path="/usr/bin/google-chrome")
z.launch()
z.tab.call_method("Page.navigate", url="https://example.com")
z.close()
```

## Behaviour changes

- The profile is persistent. It is not deleted on close; pass a throwaway directory if you want that.
- Patches are not applied. 1.0 ships no patches; the doctor proves parity with stock Chrome.
- `close()` stops the browser and the relay. There is no profile wipe.
- `tab.call_method` still exists in the shim, but the supported path is `Page` methods and locators.
- Headless is explicit: `headless=True`. On a machine without a display it is the only option.

## Removed

- `stealth_level` and `stealth_custom_methods`: no patch catalog in 1.0.
- `remote_debugging_port`: the transport is a pipe; a port is a debug-only fallback that is not implemented.
- `speed_threshold`: input timing is part of the models and not a single multiplier exposed to callers.
