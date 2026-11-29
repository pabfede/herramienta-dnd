# Building the Desktop App (Tauri)

Herramienta DnD can be packaged as a native desktop application using **Tauri**.

## Prerequisites

- **Node.js** 18+ (already required for web development)
- **Rust** toolchain (1.60+) — [Install Rust](https://rustup.rs/)

### Platform-Specific Requirements

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get install libgtk-3-dev libwebkit2gtk-4.0-dev libappindicator3-dev librsvg2-dev patchelf
```

**macOS:** No additional dependencies (Xcode Command Line Tools recommended)

**Windows:** Visual Studio 2022 Build Tools (Rust installer can help set this up)

## Development Build

```bash
# Install Tauri CLI globally
npm install -g @tauri-apps/cli

# Run dev server + native window
tauri dev
```

This opens Herramienta DnD in a native window, with hot-reload support.

## Production Build

```bash
# Build frontend
cd frontend
npm run build
cd ..

# Build native installers for current platform
tauri build
```

Output installers will be in `src-tauri/target/release/bundle/`:
- **Linux:** `.AppImage` file
- **macOS:** `.dmg` package
- **Windows:** `.msi` installer

## CI/CD Builds

Multi-platform builds are automated via GitHub Actions (`.github/workflows/tauri-build.yml`):
1. Tag a release: `git tag v0.8.0`
2. Push tag: `git push origin v0.8.0`
3. CI/CD builds installers for all platforms
4. Draft release created with installers attached

## Notes

- Desktop app includes service worker support (offline mode works)
- Campaigns are stored locally in app config directory
- Export/import features work as normal
- No backend required (fully offline-capable)

---

For issues or questions, see [GitHub Issues](https://github.com/pabfede/herramienta-dnd/issues).
