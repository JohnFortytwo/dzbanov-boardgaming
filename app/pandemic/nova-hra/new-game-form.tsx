"use client";

import Link from "next/link";
import { useState } from "react";
import {
  diseaseFields,
  DiseaseStateControl,
  fieldClassName,
  GameCodeSelect,
  GameField,
  GamePlayerSelect,
  QuickCreate,
  roleOptionLabels,
  sortWithPriority,
  StrainColorControl,
} from "../game-fields";
import { applyDiseaseResultLink, type DiseaseAutoFill } from "@/lib/pandemic/disease-link";
import {
  emptyDraftData,
  emptyPlayer,
  foldCode,
  isAnalystRole,
  modeAllowsPurple,
  modeAllowsVirulentStrain,
  prepareDraft,
  roleChangeOrigin,
  sortGameResults,
  type CodeLabel,
  type DraftData,
  type DraftPlayer,
  type PandemicCatalogs,
  type PlayerOption,
} from "@/lib/pandemic/drafts";
import { announceBadgeFromPayload } from "@/lib/badges-client";
import type { RecentGame } from "@/lib/pandemic/stats";

const PLAYER_PRIORITY = ["Dorian", "Gart", "Usha", "Ruiner", "Thunder", "Zelwa"];
const ROLE_SINK = ["bio", "lokál", "pilot", "rejža", "vir"];
const SETUP_PRESETS = [
  {
    id: "leg-klasika",
    label: "LEG Klasika",
    difficulty: "legendarni",
    mode: "klasika",
    idle: "border-amber-300/60 bg-amber-400/15 text-amber-100 hover:border-amber-200 hover:bg-amber-400/25",
    selected:
      "border-amber-200 bg-amber-400 text-zinc-950 shadow-[0_10px_28px_-12px_rgba(251,191,36,0.95)]",
  },
  {
    id: "vn-zhoubak",
    label: "VN Zhoubák",
    difficulty: "velmi narocna",
    mode: "zhoubny kmen",
    idle: "border-red-400/55 bg-red-500/15 text-red-100 hover:border-red-300 hover:bg-red-500/25",
    selected: "border-red-300 bg-red-500 text-white shadow-[0_10px_28px_-12px_rgba(239,68,68,0.95)]",
  },
  {
    id: "vn-mutace",
    label: "VN Mutace",
    difficulty: "velmi narocna",
    mode: "mutace",
    idle: "border-purple-400/55 bg-purple-500/15 text-purple-100 hover:border-purple-300 hover:bg-purple-500/30",
    selected:
      "border-purple-300 bg-purple-500 text-white shadow-[0_10px_28px_-12px_rgba(168,85,247,0.95)]",
  },
] as const;

function catalogCode(options: CodeLabel[], folded: string) {
  return (
    options.find((option) => foldCode(option.code) === folded || foldCode(option.name_cs) === folded)
      ?.code ?? null
  );
}

const addRowClassName =
  "inline-flex h-10 items-center justify-center rounded-full border border-emerald-200/80 bg-emerald-500 px-5 text-sm font-semibold text-zinc-950 shadow-[0_10px_30px_-12px_rgba(16,185,129,0.95)] transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:border-white/10 disabled:bg-white/10 disabled:text-zinc-500 disabled:shadow-none";

function sortRoles(roles: CodeLabel[]) {
  const rank = new Map(ROLE_SINK.map((code, index) => [foldCode(code), index]));
  return [...roles].sort((left, right) => {
    const leftRank = rank.get(foldCode(left.code));
    const rightRank = rank.get(foldCode(right.code));
    if (leftRank === undefined && rightRank === undefined) {
      return left.name_cs.localeCompare(right.name_cs, "cs");
    }
    if (leftRank === undefined) return -1;
    if (rightRank === undefined) return 1;
    return leftRank - rightRank;
  });
}

function sortPlayers(players: PlayerOption[]) {
  const rank = new Map(PLAYER_PRIORITY.map((name, index) => [foldCode(name), index]));
  return [...players].sort((left, right) => {
    const leftRank = rank.get(foldCode(left.name)) ?? PLAYER_PRIORITY.length;
    const rightRank = rank.get(foldCode(right.name)) ?? PLAYER_PRIORITY.length;
    if (leftRank !== rightRank) return leftRank - rightRank;
    return left.name.localeCompare(right.name, "cs");
  });
}

function pragueToday() {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Europe/Prague",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

function freshForm(): DraftData {
  return {
    ...emptyDraftData(),
    played_at: pragueToday(),
    players: [emptyPlayer(1), emptyPlayer(2)],
  };
}

async function postCatalog(url: string, body: { name: string; catalog: boolean }) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  let payload: { error?: string; player?: PlayerOption; role?: CodeLabel };
  try {
    payload = (await response.json()) as typeof payload;
  } catch {
    throw new Error("Uložení se nezdařilo.");
  }
  if (!response.ok) {
    throw new Error(payload.error ?? "Uložení se nezdařilo.");
  }
  return payload;
}

function playersInGame(form: DraftData, players: PlayerOption[]) {
  const ids = new Set(
    form.players.map((player) => player.matched_player_id).filter((id): id is string => Boolean(id)),
  );
  return players.filter((player) => ids.has(player.id));
}

export function NewGameForm({ catalogs: initialCatalogs }: { catalogs: PandemicCatalogs }) {
  const [catalogs, setCatalogs] = useState(() => ({
    ...initialCatalogs,
    players: sortPlayers(initialCatalogs.players),
    roles: sortRoles(initialCatalogs.roles.filter((role) => !isAnalystRole(role.code, role.name_cs))),
  }));
  const [form, setForm] = useState<DraftData>(freshForm);
  const [diseaseAuto, setDiseaseAuto] = useState<DiseaseAutoFill>({});
  const [diseaseHint, setDiseaseHint] = useState<string | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [savedId, setSavedId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [loadingLineup, setLoadingLineup] = useState(false);

  function updateForm(next: DraftData) {
    const linked = applyDiseaseResultLink({
      previous: form,
      next,
      auto: diseaseAuto,
      diseaseStates: catalogs.diseaseStates,
      gameResults: catalogs.gameResults,
    });
    setForm(linked.form);
    setDiseaseAuto(linked.auto);
    setDiseaseHint(linked.notice);
    setErrors([]);
    setSavedId(null);
  }

  function updatePlayer(playerIndex: number, patch: Partial<DraftPlayer>) {
    updateForm({
      ...form,
      players: form.players.map((player, index) =>
        index === playerIndex ? { ...player, ...patch } : player,
      ),
    });
  }

  async function createPlayer(name: string, catalog: boolean) {
    const payload = await postCatalog("/api/pandemic/players", { name, catalog });
    const player = payload.player;
    if (!player?.id || !player.name) {
      throw new Error("Hráče se nepodařilo uložit.");
    }
    setCatalogs((current) => ({
      ...current,
      players: sortPlayers(
        [...current.players.filter((item) => item.id !== player.id), player],
      ),
    }));
  }

  async function createRole(name: string, catalog: boolean) {
    const payload = await postCatalog("/api/pandemic/roles", { name, catalog });
    const role = payload.role;
    if (!role?.code) {
      throw new Error("Roli se nepodařilo uložit.");
    }
    setCatalogs((current) => ({
      ...current,
      roles: sortRoles(
        [...current.roles.filter((item) => item.code !== role.code), role].filter(
          (item) => !isAnalystRole(item.code, item.name_cs),
        ),
      ),
    }));
  }

  async function submit() {
    if (saving) return;
    const prepared = prepareDraft(form);
    if (prepared.errors.length > 0) {
      setErrors(prepared.errors);
      setSavedId(null);
      return;
    }

    setSaving(true);
    setErrors([]);
    try {
      const response = await fetch("/api/pandemic/games", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ draft_data: prepared.draft }),
      });
      const payload = (await response.json()) as {
        error?: string;
        errors?: string[];
        game_id?: string;
        badge?: unknown;
        earned_at?: unknown;
      };
      if (!response.ok) {
        setErrors(payload.errors?.length ? payload.errors : [payload.error ?? "Uložení se nezdařilo."]);
        return;
      }
      announceBadgeFromPayload(payload.badge, payload.earned_at);
      setSavedId(payload.game_id ?? "saved");
      setForm(freshForm());
      setDiseaseAuto({});
      setDiseaseHint(null);
    } catch {
      setErrors(["Uložení se nepodařilo. Zkuste to znovu."]);
    } finally {
      setSaving(false);
    }
  }

  const seatedPlayers = playersInGame(form, catalogs.players);
  const canLoadLineup = !form.players.some((player) => player.matched_player_id);
  const selectedPreset =
    SETUP_PRESETS.find((preset) => {
      const difficulty = catalogCode(catalogs.difficulties, preset.difficulty);
      const mode = catalogCode(catalogs.gameModes, preset.mode);
      return (
        difficulty != null &&
        mode != null &&
        form.difficulty_code === difficulty &&
        form.game_mode_code === mode
      );
    })?.id ?? null;

  function applyPreset(preset: (typeof SETUP_PRESETS)[number]) {
    const difficulty_code = catalogCode(catalogs.difficulties, preset.difficulty);
    const game_mode_code = catalogCode(catalogs.gameModes, preset.mode);
    if (!difficulty_code || !game_mode_code) {
      setErrors(["Tuhle kombinaci se nepodařilo najít v číselníku."]);
      return;
    }
    updateForm({
      ...form,
      difficulty_code,
      game_mode_code,
      purple_disease: modeAllowsPurple(game_mode_code) ? form.purple_disease : null,
      virulent_strain_color: modeAllowsVirulentStrain(game_mode_code) ? form.virulent_strain_color : null,
    });
  }

  async function loadLastLineup() {
    if (loadingLineup || !canLoadLineup) return;
    setLoadingLineup(true);
    setErrors([]);
    try {
      const response = await fetch("/api/pandemic/games/latest");
      const payload = (await response.json()) as { game?: RecentGame | null; error?: string };
      if (!response.ok) {
        setErrors([payload.error ?? "Hráče z poslední hry se nepodařilo načíst."]);
        return;
      }
      const known = new Set(catalogs.players.map((player) => player.id));
      const seen = new Set<string>();
      const ids: string[] = [];
      for (const player of payload.game?.players ?? []) {
        if (!player.id || !known.has(player.id) || seen.has(player.id)) continue;
        seen.add(player.id);
        ids.push(player.id);
      }
      if (ids.length === 0) {
        setErrors(["Poslední uložená hra nemá hráče, které jde načíst."]);
        return;
      }
      updateForm({
        ...form,
        players: ids.slice(0, 5).map((id, index) => ({
          ...emptyPlayer(index + 1),
          matched_player_id: id,
        })),
      });
    } catch {
      setErrors(["Hráče z poslední hry se nepodařilo načíst."]);
    } finally {
      setLoadingLineup(false);
    }
  }

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col px-6 py-8 sm:py-10">
      <Link
        href="/pandemic"
        className="text-sm font-medium text-emerald-400 transition hover:text-emerald-300"
      >
        Zpět na Pandemic
      </Link>
      <p className="mt-6 text-xs font-medium uppercase tracking-[0.28em] text-emerald-400/85">
        Pandemic
      </p>
      <h1 className="mt-3 text-4xl font-semibold tracking-tight text-white">Nová hra</h1>
      <p className="mt-3 max-w-2xl text-sm leading-6 text-zinc-400">
        Zápis právě odehrané partie. Stejné údaje jako u přepisu skenu, jen bez karty.
      </p>

      <form
        className="mt-8 flex flex-col gap-6"
        onSubmit={(event) => {
          event.preventDefault();
          void submit();
        }}
      >
        <section className="rounded-3xl border border-white/10 bg-white/5 p-4 shadow-[0_24px_80px_-32px_rgba(16,185,129,0.45)] backdrop-blur-xl sm:p-5">
          <h2 className="text-xs font-medium uppercase tracking-[0.22em] text-emerald-400/85">
            Datum, výsledek a režim
          </h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <GameField label="Datum">
              <input
                type="date"
                value={form.played_at ?? ""}
                onChange={(event) => updateForm({ ...form, played_at: event.target.value || null })}
                className={fieldClassName}
              />
            </GameField>
            <GameCodeSelect
              label="Výsledek"
              value={form.result_code}
              options={sortGameResults(catalogs.gameResults)}
              onChange={(result_code) => updateForm({ ...form, result_code })}
            />
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            {SETUP_PRESETS.map((preset) => {
              const selected = selectedPreset === preset.id;
              return (
                <button
                  key={preset.id}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => applyPreset(preset)}
                  className={`inline-grid h-9 place-items-center rounded-full border px-4 text-xs font-semibold transition ${
                    selected ? preset.selected : preset.idle
                  }`}
                >
                  {SETUP_PRESETS.map((item) => (
                    <span
                      key={item.id}
                      aria-hidden={item.id !== preset.id}
                      className={
                        item.id === preset.id
                          ? "col-start-1 row-start-1"
                          : "invisible col-start-1 row-start-1"
                      }
                    >
                      {item.label}
                    </span>
                  ))}
                </button>
              );
            })}
          </div>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <GameCodeSelect
              label="Obtížnost"
              value={form.difficulty_code}
              options={sortWithPriority(catalogs.difficulties, ["Legendární", "Velmi náročná"])}
              onChange={(difficulty_code) => updateForm({ ...form, difficulty_code })}
            />
            <GameCodeSelect
              label="Režim"
              value={form.game_mode_code}
              options={sortWithPriority(catalogs.gameModes, ["Klasika", "Zhoubný kmen", "Mutace"])}
              onChange={(game_mode_code) =>
                updateForm({
                  ...form,
                  game_mode_code,
                  purple_disease: modeAllowsPurple(game_mode_code) ? form.purple_disease : null,
                  virulent_strain_color: modeAllowsVirulentStrain(game_mode_code)
                    ? form.virulent_strain_color
                    : null,
                })
              }
            />
          </div>
        </section>

        <section className="rounded-3xl border border-white/10 bg-white/5 p-4 shadow-[0_24px_80px_-32px_rgba(16,185,129,0.45)] backdrop-blur-xl sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-xs font-medium uppercase tracking-[0.22em] text-emerald-400/85">
              Hráči a role
            </h2>
            {canLoadLineup ? (
              <button
                type="button"
                disabled={loadingLineup}
                onClick={() => void loadLastLineup()}
                className="inline-flex h-10 items-center rounded-full border border-emerald-400/30 px-4 text-sm font-medium text-emerald-300 transition hover:border-emerald-400/60 hover:bg-emerald-500/10 disabled:cursor-wait disabled:opacity-60"
              >
                {loadingLineup ? "Načítám hráče…" : "Načíst hráče z poslední hry"}
              </button>
            ) : null}
          </div>
          <div className="mt-4 space-y-3">
            {form.players.map((player, playerIndex) => (
              <div
                key={`player-${playerIndex}`}
                className="grid gap-3 rounded-2xl border border-white/10 bg-zinc-950/40 p-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end"
              >
                <GamePlayerSelect
                  label={`Hráč ${playerIndex + 1}`}
                  value={player.matched_player_id}
                  players={catalogs.players}
                  onChange={(matched_player_id) => updatePlayer(playerIndex, { matched_player_id })}
                />
                <GameCodeSelect
                  label={`Role ${playerIndex + 1}`}
                  value={player.role_code}
                  options={roleOptionLabels(catalogs.roles)}
                  placeholder="Role"
                  onChange={(role_code) => updatePlayer(playerIndex, { role_code })}
                />
                <button
                  type="button"
                  onClick={() =>
                    updateForm({
                      ...form,
                      players: form.players.filter((_, index) => index !== playerIndex),
                    })
                  }
                  className="h-9 rounded-full border border-white/10 px-3 text-xs font-medium text-zinc-400 transition hover:border-red-400/40 hover:text-red-300"
                >
                  Odebrat
                </button>
              </div>
            ))}
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button
              type="button"
              disabled={form.players.length >= 5}
              onClick={() =>
                updateForm({
                  ...form,
                  players: [...form.players, emptyPlayer(form.players.length + 1)],
                })
              }
              className={addRowClassName}
            >
              Přidat hráče
            </button>
            <QuickCreate
              label="+ Nový hráč"
              placeholder="Jméno hráče"
              prompt="Uložit hráče jen do této hry, nebo ho přidat do číselníku?"
              onCreate={createPlayer}
            />
            <QuickCreate
              label="+ Nová role"
              placeholder="Název role"
              prompt="Uložit roli jen do této hry, nebo ji přidat do číselníku?"
              onCreate={createRole}
            />
          </div>

          <div className="mt-6 space-y-3 border-t border-white/10 pt-4">
            <h3 className="text-sm font-medium text-zinc-300">Změny rolí</h3>
            {form.role_changes.map((change, changeIndex) => (
              <div
                key={`change-${changeIndex}`}
                className="grid gap-3 rounded-2xl border border-white/10 bg-zinc-950/40 p-3 sm:grid-cols-2"
              >
                <GamePlayerSelect
                  value={change.matched_player_id}
                  players={seatedPlayers}
                  onChange={(matched_player_id) =>
                    updateForm({
                      ...form,
                      role_changes: form.role_changes.map((item, index) =>
                        index === changeIndex ? { ...item, matched_player_id } : item,
                      ),
                    })
                  }
                />
                <div title="Načte se podle zvoleného hráče">
                  <GameCodeSelect
                    label="Z role"
                    value={roleChangeOrigin(form.players, form.role_changes, changeIndex)}
                    options={roleOptionLabels(catalogs.roles)}
                    placeholder="Podle hráče"
                    disabled
                    onChange={() => undefined}
                  />
                </div>
                <GameCodeSelect
                  label="Na roli"
                  value={change.to_role_code}
                  options={roleOptionLabels(catalogs.roles)}
                  placeholder="Na roli"
                  onChange={(to_role_code) =>
                    updateForm({
                      ...form,
                      role_changes: form.role_changes.map((item, index) =>
                        index === changeIndex ? { ...item, to_role_code } : item,
                      ),
                    })
                  }
                />
                <button
                  type="button"
                  onClick={() =>
                    updateForm({
                      ...form,
                      role_changes: form.role_changes.filter((_, index) => index !== changeIndex),
                    })
                  }
                  className="h-9 self-end rounded-full border border-white/10 px-3 text-xs font-medium text-zinc-400 transition hover:border-red-400/40 hover:text-red-300"
                >
                  Odebrat změnu
                </button>
              </div>
            ))}
            {form.role_changes.length < 2 ? (
              <button
                type="button"
                onClick={() =>
                  updateForm({
                    ...form,
                    role_changes: [
                      ...form.role_changes,
                      {
                        matched_player_id: null,
                        from_role_code: null,
                        to_role_code: null,
                        change_order: form.role_changes.length + 1,
                      },
                    ],
                  })
                }
                className={addRowClassName}
              >
                Přidat změnu role
              </button>
            ) : null}
          </div>
        </section>

        <section className="rounded-3xl border border-white/10 bg-white/5 p-4 shadow-[0_24px_80px_-32px_rgba(16,185,129,0.45)] backdrop-blur-xl sm:p-5">
          <h2 className="text-xs font-medium uppercase tracking-[0.22em] text-emerald-400/85">
            Stavy nemocí a kmen
          </h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            {diseaseFields.map((disease) => {
              const inactive = disease.key === "purple_disease" && !modeAllowsPurple(form.game_mode_code);
              return (
                <DiseaseStateControl
                  key={disease.key}
                  label={disease.label}
                  swatch={disease.dot}
                  disabled={inactive}
                  value={inactive ? null : form[disease.key]}
                  states={catalogs.diseaseStates}
                  onChange={(value) => updateForm({ ...form, [disease.key]: value })}
                />
              );
            })}
            <StrainColorControl
              disabled={!modeAllowsVirulentStrain(form.game_mode_code)}
              value={modeAllowsVirulentStrain(form.game_mode_code) ? form.virulent_strain_color : null}
              options={catalogs.virulentStrainColors}
              onChange={(virulent_strain_color) => updateForm({ ...form, virulent_strain_color })}
            />
          </div>
          {diseaseHint ? (
            <p role="status" className="mt-3 text-sm text-emerald-200">
              {diseaseHint}
            </p>
          ) : null}
          <div className="mt-4">
            <GameField label="Poznámka">
              <textarea
                value={form.note ?? ""}
                rows={3}
                onChange={(event) => updateForm({ ...form, note: event.target.value || null })}
                className={`${fieldClassName} h-auto min-h-20 py-2`}
              />
            </GameField>
          </div>
        </section>

        {savedId ? (
          <p className="rounded-2xl border border-emerald-400/30 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-200">
            Partie je uložená.{" "}
            <Link href="/pandemic/statistiky" className="font-medium underline underline-offset-2">
              Otevřít statistiky
            </Link>
          </p>
        ) : null}

        {errors.length > 0 ? (
          <div className="rounded-2xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-300">
            <ul className="space-y-1">
              {errors.map((error, index) => (
                <li key={`${index}-${error}`}>{error}</li>
              ))}
            </ul>
          </div>
        ) : null}

        <button
          type="submit"
          disabled={saving}
          className="inline-flex h-12 items-center justify-center rounded-full bg-emerald-500 px-6 text-sm font-semibold text-zinc-950 transition hover:bg-emerald-400 disabled:cursor-wait disabled:opacity-60"
        >
          {saving ? "Ukládám…" : "Uložit partii"}
        </button>
      </form>
    </main>
  );
}
