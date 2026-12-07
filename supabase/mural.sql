-- Execute uma vez no SQL Editor do projeto Supabase.
create table if not exists public.home_posts (
  id uuid primary key,
  title text not null check (length(title) between 1 and 120),
  text text not null default '' check (length(text) <= 3000),
  link text not null default '' check (length(link) <= 2000),
  image text not null default '' check (length(image) <= 1800000),
  has_image boolean generated always as (image <> '') stored,
  created_at timestamptz not null default now()
);
alter table public.home_posts enable row level security;
revoke all on public.home_posts from anon, authenticated;
grant select, insert, delete on public.home_posts to service_role;
