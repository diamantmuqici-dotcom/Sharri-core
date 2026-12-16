# Build and release status

## Desktop packaging added in this PR

The desktop shell wraps the existing local Node/SQLite application in Electron. The embedded HTTP server binds only to `127.0.0.1` on an ephemeral port; the renderer has Node integration disabled and context isolation/sandbox enabled. This packages the current prototype—it does not turn its incomplete modules into production ERP features.

Install Node.js 22.12+ and Python 3, then run:

```sh
npm ci
npm test
npm run dist:linux  # Linux .deb + .tar.gz; build on Linux
npm run dist:win    # Windows NSIS .exe; build on Windows
npm run dist:mac    # creates the ICNS file with sips and builds the DMG; run on macOS
```

`npm ci` downloads the Electron runtime using the package's install step. `scripts/create_icons.py` generates the PNG and ICO marks. A GitHub Actions workflow builds Windows x64, Linux x64 DEB/TAR.GZ, and macOS x64/arm64 DMG artifacts on platform-native runners for pull requests and manual dispatch. A pushed `v*` tag additionally creates a GitHub Release with desktop artifacts and SHA-256 checksums. Manual dispatch builds downloadable workflow artifacts but does not publish a GitHub Release.

**Signing status:** packages from this workflow are unsigned. Windows code signing, macOS Developer ID signing and notarization require organization-owned certificates/secrets and are not configured. Do not distribute the resulting packages as trusted production releases. No actual desktop build has been completed in this sandbox: local electron-builder execution failed while downloading a required artifact with `unable to verify the first certificate`. The CI workflow must pass on GitHub-hosted runners before artifacts can be called tested.

## Mobile release status — blocked / not implemented

There is no Android or iOS client project, no shared mobile business API, no mobile offline synchronization, no barcode camera implementation and no mobile platform test suite. Consequently this repository cannot produce a working APK, AAB, iOS app or IPA. Android release requires Android SDK/build tools and signing configuration. iOS distribution requires macOS/Xcode, Apple developer signing and App Store/TestFlight provisioning; an IPA cannot be generated as an Android-style package. No mobile release is claimed by the desktop workflow.

## Fiscal/legal status

No Kosovo ATK EFS integration or certification exists. Desktop installers are not equivalent to certified fiscal software or a legally compliant accounting platform. See [RESEARCH.md](RESEARCH.md), [SECURITY.md](SECURITY.md), and [ASSESSMENT.md](ASSESSMENT.md).
