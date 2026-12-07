# External and patched Chromium

The engine does not build, patch or ship a browser. It accepts any Chrome-like executable through `Zealium(executable=...)` or the CLI `--executable`, so a user who maintains a patched build can supply it.

## Inspect a binary

```text
zealium browser check --executable /path/to/chrome
```

The check does not launch a browser. It reports whether the path exists and is executable, the version from `--version`, whether the output looks like Chrome or Chromium, and a note that provenance is the user's responsibility. It exits non-zero when the binary is not Chrome-like.

Python:

```python
from zealium import Zealium

engine = Zealium(executable="/path/to/chrome")
```

## Trust boundary

- Verify the digest yourself. The engine cannot prove a binary was not modified.
- A patched build can change TLS, JavaScript, GPU or update behaviour. The engine's coherence checks describe what it observes; they do not certify the build.
- TLS is still real Chrome TLS as presented by that binary. No MITM or fabricated ClientHello is used.
- The patched build is not a supported platform. Updates, security fixes and codec support are the builder's responsibility.
- The build is not started by this repository or its CI. Do not expect a build recipe here.

## Why supply it externally

A patched browser is the only way to change engine-level behaviour such as the TLS stack or the internal JavaScript surface. Maintaining a Chromium fork is a standing cost; accepting an external binary gives the same control without making that cost part of this project.

## Limits

- The report checks a version string, not protocol compatibility. A binary that passes may still fail at launch or on a specific CDP domain.
- No vendor guarantee follows from a patched build.
