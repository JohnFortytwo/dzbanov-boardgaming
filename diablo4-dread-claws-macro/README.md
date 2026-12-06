# Diablo IV — Dread Claws Warlock makro

Jednoduchý Windows overlay: klávesa **`;`** (nebo tlačítko) zapne/vypne makro.

## Co dělá

- **Start:** jednou stiskne `F` (hold-position toggle ve hře), pak opakovaně `3` každých 100–250 ms (náhodný jitter).
- **Stop:** přestane mačkat `3`. `F` znovu nestiskne.
- Overlay je vždy nahoře (always-on-top). Zavření okna makro bezpečně vypne.

## Spuštění (.exe)

1. Stáhni `D4-DreadClaws-Macro.exe` z release / složky `dist` (po sestavení na Windows).
2. Dvojklikni na `.exe` — Python ani AutoHotkey nepotřebuješ.
3. Ve hře stiskni **`;`** pro start/stop (funguje i když má Diablo fokus).

Admin práva obvykle **nejsou** potřeba. Pokud globální hotkey nefunguje (vzácné u některých anti-cheats / oprávnění), spusť `.exe` jako správce.

## Sestavení ze zdroje (Windows)

```bat
cd diablo4-dread-claws-macro
build.bat
```

Výsledek: `dist\D4-DreadClaws-Macro.exe`

Požadavky: Python 3.11+ na PATH.

CI (GitHub Actions, `windows-latest`) také sestaví `.exe` při změně této složky — stáhni artifact **D4-DreadClaws-Macro** z běhu workflow.

## Poznámka

Používej na vlastní riziko a v souladu s pravidly Blizzardu. Makro jen posílá klávesy z tvého PC.
