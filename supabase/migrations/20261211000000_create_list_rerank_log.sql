create table public.list_rerank_log (
  id          bigserial primary key,
  checked_at  timestamptz not null default now(),
  list_name   text not null check (list_name in ('raw', 'slab')),
  changed     boolean not null,
  source      text,
  note        text
);

create index list_rerank_log_list_checked_idx
  on public.list_rerank_log (list_name, checked_at desc);

alter table public.list_rerank_log enable row level security;
