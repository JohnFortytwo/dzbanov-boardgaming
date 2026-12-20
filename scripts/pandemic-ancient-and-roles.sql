-- Pradávné partie a sjednocení role Konťák / Analytik.
-- Spustit jednou v Supabase SQL editoru (service role / postgres).
-- Skript je idempotentní: tabulku založí, součty doplní jen když je prázdná,
-- a role přepíše na kanonické kódy.

-- ---------------------------------------------------------------------------
-- A) Pradávné hry: jen součty podle obtížnosti. Žádné jednotlivé partie.
-- ---------------------------------------------------------------------------

create table if not exists public.pandemic_ancient_totals (
  difficulty_code text primary key,
  game_mode_code text not null default 'Klasika',
  wins integer not null check (wins >= 0),
  losses integer not null check (losses >= 0),
  constraint pandemic_ancient_totals_mode_klasika
    check (game_mode_code = 'Klasika')
);

comment on table public.pandemic_ancient_totals is
  'Součty 287 partií odehraných před podrobnými záznamy. Známá je jen obtížnost a výhra/prohra. Mód je vždy Klasika. Hry nemají datum, hráče, role ani nemoci.';

insert into public.pandemic_ancient_totals (difficulty_code, game_mode_code, wins, losses)
select *
from (
  values
    ('Jednoduchá', 'Klasika', 14, 3),
    ('Středně náročná', 'Klasika', 93, 66),
    ('Velmi náročná', 'Klasika', 52, 59)
) as seed(difficulty_code, game_mode_code, wins, losses)
where not exists (select 1 from public.pandemic_ancient_totals);

alter table public.pandemic_ancient_totals enable row level security;

drop policy if exists pandemic_ancient_totals_read on public.pandemic_ancient_totals;
create policy pandemic_ancient_totals_read
  on public.pandemic_ancient_totals
  for select
  to anon, authenticated
  using (true);

grant select on public.pandemic_ancient_totals to anon, authenticated, service_role;

-- ---------------------------------------------------------------------------
-- B) Role: plán / Planovač / kontak → cont (Konťák). anal → Analytik.
-- ---------------------------------------------------------------------------

insert into public.roles (code, name_cs)
select 'cont', 'Konťák'
where not exists (select 1 from public.roles where code = 'cont');

update public.roles
set name_cs = 'Konťák'
where code = 'cont';

insert into public.roles (code, name_cs)
select 'anal', 'Analytik'
where not exists (select 1 from public.roles where code = 'anal');

update public.roles
set name_cs = 'Analytik'
where code = 'anal'
   or lower(btrim(code)) in ('anal', 'analytik');

-- Očekávané zásahy v živé DB před spuštěním (ověřeno čtením):
--   pandemic_game_players.role_code = plán: 82
--   pandemic_game_role_changes.to_role_code = plán: 6
--   a4_draft_games s přesným kódem plán v players.role_code: 49
--   a4_draft_games s přesným kódem plán v role_changes: 10
--   roles: plán / Plánovač se smaže; anal / ANAL se přejmenuje na Analytik

update public.pandemic_game_players
set role_code = 'cont'
where lower(btrim(role_code)) in (
  'plán', 'plan', 'plánovač', 'planovac', 'planovač',
  'cont', 'kontak', 'konťák', 'konták', 'kontakt'
)
and role_code is distinct from 'cont';

update public.pandemic_game_role_changes
set to_role_code = 'cont'
where lower(btrim(to_role_code)) in (
  'plán', 'plan', 'plánovač', 'planovac', 'planovač',
  'cont', 'kontak', 'konťák', 'konták', 'kontakt'
)
and to_role_code is distinct from 'cont';

do $$
declare
  draft record;
  payload jsonb;
  players jsonb;
  changes jsonb;
  player jsonb;
  change jsonb;
  next_players jsonb;
  next_changes jsonb;
  changed boolean;
  raw text;
  canon text;
begin
  for draft in
    select id, draft_data
    from public.a4_draft_games
  loop
    payload := coalesce(draft.draft_data, '{}'::jsonb);
    if jsonb_typeof(payload) = 'string' then
      payload := (payload #>> '{}')::jsonb;
    end if;

    players := coalesce(payload -> 'players', '[]'::jsonb);
    changes := coalesce(payload -> 'role_changes', '[]'::jsonb);
    next_players := '[]'::jsonb;
    next_changes := '[]'::jsonb;
    changed := false;

    if jsonb_typeof(players) = 'array' then
      for player in select value from jsonb_array_elements(players)
      loop
        raw := player ->> 'role_code';
        canon := raw;
        if raw is not null and lower(btrim(raw)) in (
          'plán', 'plan', 'plánovač', 'planovac', 'planovač',
          'cont', 'kontak', 'konťák', 'konták', 'kontakt',
          '~plán', '~plan', '~cont', '~kontak'
        ) then
          canon := case when left(btrim(raw), 1) = '~' then '~cont' else 'cont' end;
        end if;
        if canon is distinct from raw then
          player := jsonb_set(player, '{role_code}', to_jsonb(canon), true);
          changed := true;
        end if;
        next_players := next_players || jsonb_build_array(player);
      end loop;
    else
      next_players := players;
    end if;

    if jsonb_typeof(changes) = 'array' then
      for change in select value from jsonb_array_elements(changes)
      loop
        raw := change ->> 'from_role_code';
        if raw is not null and lower(btrim(raw)) in (
          'plán', 'plan', 'plánovač', 'planovac', 'planovač',
          'cont', 'kontak', 'konťák', 'konták', 'kontakt',
          '~plán', '~plan', '~cont', '~kontak'
        ) then
          canon := case when left(btrim(raw), 1) = '~' then '~cont' else 'cont' end;
          if canon is distinct from raw then
            change := jsonb_set(change, '{from_role_code}', to_jsonb(canon), true);
            changed := true;
          end if;
        end if;

        raw := change ->> 'to_role_code';
        if raw is not null and lower(btrim(raw)) in (
          'plán', 'plan', 'plánovač', 'planovac', 'planovač',
          'cont', 'kontak', 'konťák', 'konták', 'kontakt',
          '~plán', '~plan', '~cont', '~kontak'
        ) then
          canon := case when left(btrim(raw), 1) = '~' then '~cont' else 'cont' end;
          if canon is distinct from raw then
            change := jsonb_set(change, '{to_role_code}', to_jsonb(canon), true);
            changed := true;
          end if;
        end if;

        raw := change ->> 'from_role';
        if raw is not null and lower(btrim(raw)) in (
          'plán', 'plan', 'plánovač', 'planovac', 'planovač',
          'cont', 'kontak', 'konťák', 'konták', 'kontakt'
        ) then
          change := jsonb_set(change, '{from_role}', to_jsonb('cont'::text), true);
          changed := true;
        end if;

        raw := change ->> 'to_role';
        if raw is not null and lower(btrim(raw)) in (
          'plán', 'plan', 'plánovač', 'planovac', 'planovač',
          'cont', 'kontak', 'konťák', 'konták', 'kontakt'
        ) then
          change := jsonb_set(change, '{to_role}', to_jsonb('cont'::text), true);
          changed := true;
        end if;

        next_changes := next_changes || jsonb_build_array(change);
      end loop;
    else
      next_changes := changes;
    end if;

    if changed then
      payload := jsonb_set(payload, '{players}', next_players, true);
      payload := jsonb_set(payload, '{role_changes}', next_changes, true);
      update public.a4_draft_games
      set draft_data = payload
      where id = draft.id;
    end if;
  end loop;
end $$;

delete from public.roles
where lower(btrim(code)) in (
  'plán', 'plan', 'plánovač', 'planovac', 'planovač',
  'kontak', 'konťák', 'konták'
)
and code is distinct from 'cont';

notify pgrst, 'reload schema';
