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

ROI je vlevo od skill slotu 1, vpravo od červené HP koule. Capture je vždy **čtverec 1:1** (výška ROI určuje stranu — OK i na ultrawide 2560×1080).

- Výchozí kalibrace (UW 2560×1080): ROI **1539,891 · 48×48** → `left=1539/2560 top=891/1080 height=48/1080`
- Jas se bere z **jádra kruhu** (ne z tmavého rámečku). Práh výchozí **60**. Zoom náhledu výchozí **3×**.
- Šipky ROI posouvají o **1 px**; velikost **±2 px**.
- Overlay: velký **READY (zelená) / CD (červená)**, `jas Y vs práh`, zoom **2×/3×/4×** + kříž + kruh vzorku — funguje i když je makro ZASTAVENO.

**Uložit práh/ROI** zapíše `evade_config.json`.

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
