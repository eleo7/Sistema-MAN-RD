-- Execute após ptp.sql. Preserva os serviços e inicia o histórico a partir de agora.
begin;
alter table public.ptp_events add column if not exists deleted_at timestamptz;
alter table public.ptp_events drop constraint if exists ptp_events_record_key_key;
create unique index if not exists ptp_active_key on public.ptp_events(record_key) where deleted_at is null;
create table if not exists public.ptp_history (
 id bigint generated always as identity primary key,
 event_id text not null,
 version integer not null,
 action text not null,
 actor text not null,
 data jsonb not null,
 record_key text not null,
 deleted_at timestamptz,
 created_at timestamptz not null default clock_timestamp(),
 unique(event_id,version)
);
create index if not exists ptp_history_event on public.ptp_history(event_id,id desc);
alter table public.ptp_history enable row level security;
revoke all on public.ptp_history from anon, authenticated;
grant select on public.ptp_history to service_role;
insert into public.ptp_history(event_id,version,action,actor,data,record_key,deleted_at)
 select id,version,'baseline','Sistema — situação inicial',data,record_key,deleted_at from public.ptp_events on conflict(event_id,version) do nothing;
-- Contador transacional: detecta mudanças mesmo quando transações concorrentes
-- confirmam fora da ordem dos IDs do histórico.
create table if not exists public.ptp_revision (singleton boolean primary key default true check(singleton), version bigint not null default 1);
alter table public.ptp_revision enable row level security;
revoke all on public.ptp_revision from anon,authenticated;
grant select on public.ptp_revision to service_role;
insert into public.ptp_revision(singleton,version) values(true,1) on conflict(singleton) do update set version=ptp_revision.version+1;
create or replace function public.ptp_audit() returns trigger language plpgsql security definer set search_path=public as $$
declare label text; who text;
begin
 who=coalesce(nullif(current_setting('ptp.actor',true),''),'Responsável não informado (cliente anterior)');
 if TG_OP='INSERT' then
   label=case when current_setting('ptp.operation',true)='import' then 'imported' else 'created' end;
 elsif current_setting('ptp.operation',true)='restore' then label='restored';
 elsif NEW.deleted_at is not null and OLD.deleted_at is null then label='deleted';
 elsif NEW.data->>'review' is distinct from OLD.data->>'review' then label='validated';
 else label='updated'; end if;
 insert into public.ptp_history(event_id,version,action,actor,data,record_key,deleted_at)
 values(NEW.id,NEW.version,label,who,NEW.data,NEW.record_key,NEW.deleted_at);
 update public.ptp_revision set version=version+1 where singleton=true;
 return NEW;
end $$;
drop trigger if exists ptp_audit on public.ptp_events;
create trigger ptp_audit after insert or update on public.ptp_events for each row execute function public.ptp_audit();
create or replace function public.ptp_save(p_id text, p_key text, p_data jsonb, p_version integer)
returns jsonb language plpgsql security definer set search_path = public as $$
declare saved public.ptp_events;
begin
  if p_version is null then
    insert into public.ptp_events(id,record_key,data) values(p_id,p_key,p_data) returning * into saved;
  else
    update public.ptp_events set record_key=p_key, data=p_data, version=version+1, updated_at=now()
      where id=p_id and version=p_version and deleted_at is null returning * into saved;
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
  update public.ptp_events set deleted_at=now(), version=version+1, updated_at=now() where id=p_id and version=p_version and deleted_at is null;
  if not found then
    return jsonb_build_object('error','O serviço foi alterado ou removido por outro usuário. Atualize antes de excluir.','conflict',true);
  end if;
  return jsonb_build_object('ok',true);
end $$;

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
      select * into prior from public.ptp_events where deleted_at is null and (record_key=item->>'record_key' or id=item->>'id') order by (record_key=item->>'record_key') desc limit 1;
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


create or replace function public.ptp_restore(p_id text,p_history_id bigint,p_version integer)
returns jsonb language plpgsql security definer set search_path=public as $$
declare current_row public.ptp_events; snapshot public.ptp_history;
begin
 select * into current_row from public.ptp_events where id=p_id for update;
 if not found or current_row.version<>p_version then
   return jsonb_build_object('error','O serviço mudou. Atualize o histórico antes de restaurar.','conflict',true);
 end if;
 if p_history_id is not null then
   select * into snapshot from public.ptp_history where id=p_history_id and event_id=p_id;
   if not found then return jsonb_build_object('error','Versão não encontrada.','conflict',true); end if;
   current_row.data=snapshot.data;current_row.record_key=snapshot.record_key;
 elsif current_row.deleted_at is null then
   return jsonb_build_object('error','Este serviço não está na lixeira.','conflict',true);
 end if;
 update public.ptp_events set data=current_row.data,record_key=current_row.record_key,deleted_at=null,version=version+1,updated_at=now() where id=p_id;
 return jsonb_build_object('ok',true);
exception when unique_violation then
 return jsonb_build_object('error','Não foi possível restaurar: outra OSE ou equipe/data ocupa este cadastro. Nenhum serviço foi sobrescrito.','conflict',true);
end $$;
create or replace function public.ptp_mutate(p_operation text,p_args jsonb,p_actor text)
returns jsonb language plpgsql security definer set search_path=public as $$
begin
 if p_actor is null or length(trim(p_actor)) not between 2 and 120 then raise exception 'Informe o responsável'; end if;
 perform set_config('ptp.actor',trim(p_actor),true);
 perform set_config('ptp.operation',p_operation,true);
 case p_operation
 when 'save' then return public.ptp_save(p_args->>'p_id',p_args->>'p_key',p_args->'p_data',(p_args->>'p_version')::integer);
 when 'delete' then return public.ptp_delete(p_args->>'p_id',(p_args->>'p_version')::integer);
 when 'import' then return public.ptp_import(p_args->'p_records',p_args->>'p_mode');
 when 'restore' then return public.ptp_restore(p_args->>'p_id',(p_args->>'p_history_id')::bigint,(p_args->>'p_version')::integer);
 else raise exception 'Operação inválida';
 end case;
end $$;
revoke all on function public.ptp_audit() from public,anon,authenticated;
revoke all on function public.ptp_restore(text,bigint,integer) from public,anon,authenticated;
revoke all on function public.ptp_mutate(text,jsonb,text) from public,anon,authenticated;
grant execute on function public.ptp_mutate(text,jsonb,text) to service_role;
commit;
