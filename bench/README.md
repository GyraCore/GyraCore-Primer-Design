# bench/ — PrimerBank benchmark scripts

Results and discussion: `docs/BENCHMARK.md` (Polish: `docs/BENCHMARK.pl.md`).
The scripts are not part of the program; they need Linux or WSL with BLAST+ and the
program's Python packages (like the computation side of the program).

Run everything in an empty working folder outside the repository; paths below are relative
to that folder, `$B` is this `bench/` folder.

1. Mouse reference data (RefSeq GRCm39, transcript index and BLAST database, about 2 min
   after download):

       python3 $B/prep_mouse.py

   Creates `mouse/` and `mouse_org.json`.

2. PrimerBank pairs for the gene sample (about one request per second; PrimerBank allows
   automated queries at a low rate — please keep it that way):

       python3 $B/pb_fetch.py $B/sample300.txt pb_pairs.jsonl

3. Check PrimerBank pairs, then design for the first 50 genes (sequential — running BLAST
   jobs in parallel needs a lot of memory):

       bash $B/run_all.sh

4. Optional control run with the Primer3-like 3′-end rule (≤ 3 nt, Watson–Crick):

       python3 $B/bench_relax.py relax_results.jsonl

5. Analysis:

       python3 $B/analyze_chk.py chk_results.jsonl
       python3 $B/analyze_des.py des_results.jsonl

`runs/` holds the results of the run described in `docs/BENCHMARK.md` parts 1 and 2
(program 1.37.0): pair labels, GyraCore warnings and measures, and the pairs GyraCore
designed. `runs/v2/` holds the repeat run after the methodology change (part 3, program
2.8.0 / methodology 2.0.0) — same sample, same reference data. PrimerBank primer sequences
are not included in either; `pb_fetch.py` downloads them.
