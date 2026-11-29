-- UitjesAgenda: anonieme telling (2026-11-29, overleg 35 in overleg.md / visie.md)
--
-- Plak dit ÉÉN KEER in de Supabase SQL Editor (project ojstbhiklmehshxpgzyb) en klik Run. Veilig om opnieuw te draaien.
--
-- Wat het bewaart: alleen een AANTAL per dag en soort (bezoek, zoek, filter, uitklik, favoriet). Geen cookies, geen
-- bezoeker-ID's, geen IP-adressen, geen zoektermen. De site roept `track()` aan; je leest de aantallen met
-- `python telling_overzicht.py`. De tabel zelf is voor anoniemen niet te lezen of te schrijven (RLS aan, geen policies):
-- alleen via de twee functies hieronder.
--
-- Beperking: iedereen met de publieke sleutel kan `track()` aanroepen, dus de aantallen zijn een indicatie en geen bewijs
-- (ze kunnen opgeblazen worden). Voor een hobbyproject met vrienden is dat bewust acceptabel.

create table if not exists public.telling (
  dag    date    not null default current_date,
  soort  text    not null check (soort in ('bezoek', 'zoek', 'filter', 'uitklik', 'favoriet')),
  aantal integer not null default 0,
  primary key (dag, soort)
);
alter table public.telling enable row level security;

create or replace function public.track(p_soort text) returns void
language plpgsql security definer set search_path = public as $$
begin
  if p_soort not in ('bezoek', 'zoek', 'filter', 'uitklik', 'favoriet') then
    return;
  end if;
  insert into public.telling (dag, soort, aantal) values (current_date, p_soort, 1)
  on conflict (dag, soort) do update set aantal = public.telling.aantal + 1;
end $$;

create or replace function public.telling_overzicht(p_dagen integer default 30)
returns table (dag date, soort text, aantal integer)
language sql security definer set search_path = public as $$
  select t.dag, t.soort, t.aantal from public.telling t where t.dag >= current_date - p_dagen order by t.dag desc, t.soort;
$$;

revoke all on function public.track(text) from public;
revoke all on function public.telling_overzicht(integer) from public;
grant execute on function public.track(text) to anon, authenticated;
grant execute on function public.telling_overzicht(integer) to anon, authenticated;
