# Diablo IV — Dread Claws Warlock makro

Windows overlay + evade detekce z obrazovky.

## Ovládání

| Akce | Klávesa |
|------|---------|
| Zapnout / vypnout | **`;`** nebo **`` ` ``** (stejná fyzická klávesa CZ/EN) |
| Spam skill (běží makro) | automaticky **3 / š** (horní řada, ne numpad) |
| Skill 4 / evade | stiskni **4 / č** → když je evade READY, pošle **Space**; když CD, pošle skill **4/č** |

Žádné F / hold-position.

## Evade ROI

Makro hledá okno **Diablo IV** (client area). Fallback: pravý monitor.

ROI je vlevo od skill slotu 1, vpravo od červené HP koule. Výchozí odhad (zlomky client velikosti):

- `left=0.455 top=0.905 width=0.026 height=0.042` (~1920×1080)
- Práh jasu výchozí **115** (jasný = READY, tmavý = CD)

V overlay uvidíš **živý výřez**, stav **READY/CD**, práh (posuvník) a posun ROI šipkami. **Uložit práh/ROI** zapíše `evade_config.json`.

## Spuštění

1. Stáhni artifact **D4-DreadClaws-Macro** z GitHub Actions.
2. Rozbal → `D4-DreadClaws-Macro\D4-DreadClaws-Macro.exe` (celou složku nech pohromadě).
3. SmartScreen (nepodepsané): **Další informace → Přesto spustit**.

## Sestavení (Windows)

```bat
cd diablo4-dread-claws-macro
build.bat
```

## Poznámka

Vlastní riziko / pravidla Blizzardu. Makro čte jas ikony evade a posílá klávesy.
