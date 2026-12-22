"""Lists of the skills that remain after each step of the selection of the study population (Table I).

The steps and thresholds are those of preprocess.py (Section A.3). Steps 1 to 6 work on unique skills (one row per
SKILL.md text); steps 7 to 11 work on skill locations (one row per SKILL.md in a repository), since the repository
filters remove locations. The check that a SKILL.md was found in the file archive (step 3) is approximated by the
availability of its features, because the list of archive paths is not kept; the step counts are compared with
filtering_funnel.csv.

Outputs (OUT)
    step01_all.csv.gz ... step11_not_outlier.csv.gz, step_counts.csv

Usage
    python preprocessing/make_funnel_lists.py --data data --results preprocessing/results \\
        --archived-status data/repo_archived_status.csv --out <folder>
"""
import argparse
import csv
import pathlib

import duckdb

MIN_WORDS = 20
MIN_LANG_CONF = 0.50
MIN_STARS = 10
COLLECTION_RE = r"(^|[^a-z0-9])(awesome|collections?)([^a-z0-9]|$)"
AGENT_RE = (r"(^|[^a-z0-9])(skills?|agents?|subagents?|prompts?|plugins?|mcps?|commands?|rules|"
            r"claude|copilot|codex|cursor)([^a-z0-9]|$)")


def csv_src(path):
    return f"read_csv('{path}', header=true, delim=',', quote='\"', escape='\"', sample_size=-1, all_varchar=true)"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", type=pathlib.Path, required=True, help="folder with skills.csv and repo_metadata.csv")
    ap.add_argument("--results", type=pathlib.Path, required=True, help="preprocessing/results")
    ap.add_argument("--archived-status", type=pathlib.Path, required=True, help="repo_archived_status.csv")
    ap.add_argument("--out", type=pathlib.Path, required=True, help="output folder")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"CREATE TABLE skills AS SELECT file_sha, repo, skill_path, status FROM {csv_src(args.data / 'skills.csv')}")
    con.execute(f"CREATE TABLE features AS SELECT * FROM {csv_src(args.results / 'skill_features.csv')}")
    con.execute(f"CREATE TABLE meta AS SELECT full_name, is_fork, stars, description FROM {csv_src(args.data / 'repo_metadata.csv')}")
    con.execute(f"CREATE TABLE archived AS SELECT repo, lower(archived) AS archived FROM {csv_src(args.archived_status)}")

    ok = "s.status = 'OK'"
    readable = ok + " AND f.file_sha IS NOT NULL"
    valid = (readable + f" AND f.has_name = '1' AND f.has_description = '1' "
             f"AND TRY_CAST(f.word_count AS INT) >= {MIN_WORDS}")
    english = valid + f" AND f.language = 'en' AND TRY_CAST(f.language_confidence AS DOUBLE) >= {MIN_LANG_CONF}"
    unique_steps = [("step01_all", "TRUE"), ("step02_usable", ok), ("step03_readable", readable),
                    ("step04_valid", valid), ("step05_deduplicated", valid), ("step06_english", english)]
    counts = []
    for name, where in unique_steps:
        sql = (f"SELECT s.file_sha AS skill_id, any_value(f.skill_name) AS skill_name, any_value(f.language) AS language, "
               f"count(*) AS skill_files, count(DISTINCT s.repo) AS repositories "
               f"FROM skills s LEFT JOIN features f USING (file_sha) WHERE {where} GROUP BY s.file_sha ORDER BY s.file_sha")
        con.execute(f"COPY ({sql}) TO '{args.out / (name + '.csv.gz')}' (HEADER, DELIMITER ',', COMPRESSION gzip)")
        files, uniq, repos = con.execute(f"SELECT count(*), count(DISTINCT file_sha), count(DISTINCT s.repo) "
                                         f"FROM skills s LEFT JOIN features f USING (file_sha) WHERE {where}").fetchone()
        counts.append((name, "unique skills", files, uniq, repos))

    con.execute(f"""CREATE TABLE loc AS
        SELECT s.file_sha AS skill_id, s.repo, s.skill_path, m.is_fork, TRY_CAST(m.stars AS BIGINT) AS stars,
               m.description
        FROM skills s JOIN features f USING (file_sha) LEFT JOIN meta m ON m.full_name = s.repo WHERE {english}""")
    repo_text = "lower(split_part(repo, '/', 2) || ' ' || coalesce(description, ''))"
    location_steps = [
        ("step07_not_fork", "coalesce(lower(is_fork), '') NOT IN ('1', 'true')"),
        ("step08_min_stars", f"coalesce(stars, 0) >= {MIN_STARS}"),
        ("step09_not_archived", "repo NOT IN (SELECT repo FROM archived WHERE archived = 'true')"),
        ("step10_not_collection", f"NOT (regexp_matches({repo_text}, '{COLLECTION_RE}') AND "
                                  f"regexp_matches({repo_text}, '{AGENT_RE}'))"),
    ]
    for name, keep in location_steps:
        con.execute(f"CREATE OR REPLACE TABLE loc AS SELECT * FROM loc WHERE {keep}")
        counts.append(write_locations(con, args.out, name))
    q1, q3 = con.execute("SELECT quantile_cont(n, 0.25), quantile_cont(n, 0.75) "
                         "FROM (SELECT count(*) AS n FROM loc GROUP BY repo)").fetchone()
    fence = q3 + 1.5 * (q3 - q1)
    con.execute(f"CREATE OR REPLACE TABLE loc AS SELECT * FROM loc WHERE repo IN "
                f"(SELECT repo FROM loc GROUP BY repo HAVING count(*) <= {fence})")
    counts.append(write_locations(con, args.out, "step11_not_outlier"))

    with open(args.out / "step_counts.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["step", "unit_of_the_list", "skill_files_or_locations", "unique_skills", "repositories"])
        w.writerows(counts)
    for c in counts:
        print(f"{c[0]:<24} {c[2]:>10,} rows  {c[3]:>10,} unique skills  {c[4]:>8,} repositories")
    print(f"Tukey fence: Q1 = {q1:g}, Q3 = {q3:g}, fence = {fence:g}")


def write_locations(con, out, name):
    con.execute(f"COPY (SELECT skill_id, repo, skill_path FROM loc ORDER BY skill_id, repo, skill_path) "
                f"TO '{out / (name + '.csv.gz')}' (HEADER, DELIMITER ',', COMPRESSION gzip)")
    n, uniq, repos = con.execute("SELECT count(*), count(DISTINCT skill_id), count(DISTINCT repo) FROM loc").fetchone()
    return (name, "skill locations", n, uniq, repos)


if __name__ == "__main__":
    main()
