-- Execute no SQL Editor do mesmo Supabase usado pelo mural.
create table if not exists public.ptp_events (
  id text primary key,
  record_key text not null unique,
  data jsonb not null,
  version integer not null default 1 check (version > 0),
  updated_at timestamptz not null default now()
);
alter table public.ptp_events enable row level security;
revoke all on public.ptp_events from anon, authenticated;
grant select on public.ptp_events to service_role;

-- A versão é conferida dentro da transação, evitando sobrescritas concorrentes.
create or replace function public.ptp_save(p_id text, p_key text, p_data jsonb, p_version integer)
returns jsonb language plpgsql security definer set search_path = public as $$
declare saved public.ptp_events;
begin
  if p_version is null then
    insert into public.ptp_events(id,record_key,data) values(p_id,p_key,p_data) returning * into saved;
  else
    update public.ptp_events set record_key=p_key, data=p_data, version=version+1, updated_at=now()
      where id=p_id and version=p_version returning * into saved;
    if not found then
      return jsonb_build_object('error','O serviço foi alterado ou removido por outro usuário. Atualize antes de editar.','conflict',true);
    end if;
  end if;
  return jsonb_build_object('event', saved.data || jsonb_build_object('id',saved.id,'version',saved.version));
exception when unique_violation then
  return jsonb_build_object('error','OSE já cadastrada, ou equipe sem OSE repetida neste dia.','conflict',true);
end $$;

create or replace function public.ptp_delete(p_id text, p_version integer)
returns jsonb language plpgsql security definer set search_path = public as $$
begin
  delete from public.ptp_events where id=p_id and version=p_version;
  if not found then
    return jsonb_build_object('error','O serviço foi alterado ou removido por outro usuário. Atualize antes de excluir.','conflict',true);
  end if;
  return jsonb_build_object('ok',true);
end $$;

-- Lotes são idempotentes: conflitos nunca substituem registros existentes.
create or replace function public.ptp_import(p_records jsonb, p_mode text)
returns jsonb language plpgsql security definer set search_path = public as $$
declare item jsonb; prior public.ptp_events; inserted_count integer := 0; duplicate_count integer := 0;
  conflicts jsonb := '[]'::jsonb; added integer;
begin
  if jsonb_typeof(p_records) <> 'array' or jsonb_array_length(p_records)>100 or p_mode not in ('local','backup','spreadsheet') then
    raise exception 'Lote inválido';
  end if;
  for item in select value from jsonb_array_elements(p_records) loop
    insert into public.ptp_events(id,record_key,data) values(item->>'id',item->>'record_key',item->'data') on conflict do nothing;
    get diagnostics added = row_count;
    if added=1 then
      inserted_count := inserted_count+1;
    else
      select * into prior from public.ptp_events where record_key=item->>'record_key' or id=item->>'id' order by (record_key=item->>'record_key') desc limit 1;
      if (prior.record_key=item->>'record_key') and
        ((p_mode <> 'spreadsheet' and prior.data=item->'data') or
         (p_mode='spreadsheet' and prior.data->>'day'=item->'data'->>'day' and prior.data->>'team'=item->'data'->>'team' and prior.data->>'substation'=item->'data'->>'substation')) then
        duplicate_count := duplicate_count+1;
      else
        conflicts := conflicts || jsonb_build_array(jsonb_build_object('ose',item->'data'->>'ose','team',item->'data'->>'team','day',item->'data'->>'day'));
      end if;
    end if;
  end loop;
  return jsonb_build_object('inserted',inserted_count,'duplicates',duplicate_count,'conflicts',conflicts);
end $$;

revoke all on function public.ptp_save(text,text,jsonb,integer) from public, anon, authenticated;
revoke all on function public.ptp_delete(text,integer) from public, anon, authenticated;
revoke all on function public.ptp_import(jsonb,text) from public, anon, authenticated;
grant execute on function public.ptp_save(text,text,jsonb,integer) to service_role;
grant execute on function public.ptp_delete(text,integer) to service_role;
grant execute on function public.ptp_import(jsonb,text) to service_role;
