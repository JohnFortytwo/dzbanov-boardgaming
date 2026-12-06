# Diablo IV — Dread Claws Warlock makro

Jednoduchý Windows overlay: klávesa **`;`** (nebo tlačítko) zapne/vypne makro.

## Co dělá

- **Start:** jednou stiskne `F` (hold-position toggle ve hře), pak opakovaně `3` každých 100–250 ms (náhodný jitter).
- Klávesa `3` je **horní řada číslic** (scan code hlavní klávesnice — u české layoutu stejná fyzická klávesa jako š / digit 3), **ne** numpad.
- **Stop:** (1) přestane mačkat `3`, (2) jednou stiskne `F` (hold-position vypne), (3) skončí.
- Overlay je vždy nahoře (always-on-top). Zavření okna makro bezpečně vypne.

## Spuštění

1. Stáhni artifact **D4-DreadClaws-Macro** z GitHub Actions (nebo sestav přes `build.bat`).
2. Rozbal ZIP. Spusť `D4-DreadClaws-Macro\D4-DreadClaws-Macro.exe` (celou složku nech pohromadě).
3. Ve hře stiskni **`;`** pro start/stop (funguje i když má Diablo fokus).

Admin práva obvykle **nejsou** potřeba. Pokud globální hotkey nefunguje, zkus spustit jako správce.

### Windows SmartScreen / Defender

Build je **nepodepsaný** (bez placeného code-signing certifikátu). Windows proto často ukáže červené varování — to je očekávané a **úplně to neodstraníme** bez podpisu.

Když SmartScreen vyskočí:

1. **Další informace** (More info)
2. **Přesto spustit** (Run anyway)

Balení je **onedir** (složka s `.exe` + DLL), ne jeden self-extracting one-file — one-file rozbalování do `%TEMP%` mívá horší reputaci u SmartScreen. Ani onedir varování nezaručí, že zmizí; jen bývá o něco méně „podezřelý“. Později lze přidat Authenticode podpis.

## Sestavení ze zdroje (Windows)

```bat
cd diablo4-dread-claws-macro
build.bat
```

Výsledek: `dist\D4-DreadClaws-Macro\D4-DreadClaws-Macro.exe`

Požadavky: Python 3.11+ na PATH.

CI (GitHub Actions, `windows-latest`) sestaví stejný onedir balíček — stáhni artifact **D4-DreadClaws-Macro**.

## Poznámka

Používej na vlastní riziko a v souladu s pravidly Blizzardu. Makro jen posílá klávesy z tvého PC.
