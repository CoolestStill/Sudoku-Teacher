create table if not exists public.sudoku_puzzles (
    id bigint generated always as identity primary key,
    puzzle text not null unique check (char_length(puzzle) = 81),
    solution text not null check (char_length(solution) = 81),
    difficulty text not null check (
        difficulty in ('beginner', 'easy', 'medium', 'hard', 'expert', 'master')
    ),
    max_tier smallint not null check (max_tier between 1 and 6),
    clues smallint not null check (clues between 17 and 80),
    techniques_used jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now()
);

create index if not exists sudoku_puzzles_difficulty_idx
    on public.sudoku_puzzles (difficulty);

alter table public.sudoku_puzzles enable row level security;

grant select on table public.sudoku_puzzles to anon, authenticated;

drop policy if exists "Public read sudoku_puzzles" on public.sudoku_puzzles;
create policy "Public read sudoku_puzzles"
    on public.sudoku_puzzles
    for select
    to anon, authenticated
    using (true);
