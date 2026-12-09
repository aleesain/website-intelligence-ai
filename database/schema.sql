-- Run this script in Supabase Dashboard > SQL Editor.
-- This schema isolates all records by the authenticated owner (agency user).
create extension if not exists pgcrypto;

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text,
  agency_name text,
  created_at timestamptz not null default now()
);

create table if not exists public.clients (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  name text not null,
  company_name text,
  email text,
  phone text,
  notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.websites (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  client_id uuid not null references public.clients(id) on delete cascade,
  url text not null,
  label text default 'Website',
  created_at timestamptz not null default now()
);

create table if not exists public.audits (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  website_id uuid references public.websites(id) on delete set null,
  status text not null default 'completed',
  seo_score integer check (seo_score between 0 and 100),
  report jsonb not null default '{}'::jsonb,
  seo jsonb not null default '{}'::jsonb,
  contacts jsonb not null default '{}'::jsonb,
  technologies jsonb not null default '[]'::jsonb,
  pages jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists clients_owner_id_idx on public.clients(owner_id);
create index if not exists websites_owner_id_idx on public.websites(owner_id);
create index if not exists websites_client_id_idx on public.websites(client_id);
create index if not exists audits_owner_id_idx on public.audits(owner_id);
create index if not exists audits_website_id_idx on public.audits(website_id);

alter table public.profiles enable row level security;
alter table public.clients enable row level security;
alter table public.websites enable row level security;
alter table public.audits enable row level security;

create policy "Users can view own profile" on public.profiles for select using (id = auth.uid());
create policy "Users can insert own profile" on public.profiles for insert with check (id = auth.uid());
create policy "Users can update own profile" on public.profiles for update using (id = auth.uid()) with check (id = auth.uid());

create policy "Owners manage own clients" on public.clients
for all using (owner_id = auth.uid()) with check (owner_id = auth.uid());

create policy "Owners manage own websites" on public.websites
for all using (owner_id = auth.uid() and exists (
  select 1 from public.clients c where c.id = client_id and c.owner_id = auth.uid()
))
with check (owner_id = auth.uid() and exists (
  select 1 from public.clients c where c.id = client_id and c.owner_id = auth.uid()
));

create policy "Owners manage own audits" on public.audits
for all using (owner_id = auth.uid()) with check (owner_id = auth.uid());

-- Automatically create a profile for new signups.
create or replace function public.handle_new_user()
returns trigger language plpgsql security definer set search_path = public
as $$
begin
  insert into public.profiles (id, full_name, agency_name)
  values (
    new.id,
    new.raw_user_meta_data ->> 'full_name',
    new.raw_user_meta_data ->> 'agency_name'
  );
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
after insert on auth.users
for each row execute procedure public.handle_new_user();
