"""Check package: small samples of RQ1, RQ2 and RQ3 with their files, for a reader who wants to check the results.

Samples (seed 2027)
    RQ1  5 unique skills whose own files declare a license, drawn at random by where the license is found: 2 from the
         license field of SKILL.md, 2 from a license file in the skill folder, 1 from a README or package manifest in
         the skill folder. Only skills in a subfolder of the repository are drawn, so that the skill folder and the
         repository root differ.
    RQ2  5 locations drawn at random from the conflicts confirmed in the manual validation (at most one per
         repository), and 3 locations confirmed
         as not conflicting (one identical, one different but compatible, one of either).
    RQ3  5 skills drawn at random from the skills that lose their license in some copies, and 3 skills that keep it
         in every copy.

Outputs (OUT)
    RQ1/rq1_skills.csv, RQ1/rq1_skills.zip
    RQ2/rq2_locations.csv, RQ2/rq2_locations.zip
    RQ3/rq3_skills.csv, RQ3/rq3_copies.csv, RQ3/rq3_skills.zip
    Each zip holds one folder per item and, inside it, one folder per repository (owner__repository) with the files
    at their paths in the repository. The RQ2 zip also holds the repository's files outside the skill folder.

Usage
    python licensing/results/make_check_package.py --results licensing/results \\
        --archive population_archive/population_archive.tar.gz --out <folder> [--only rq1 rq2 rq3]

Each RQ is drawn with its own generator, seeded with 2027, so that one RQ can be redrawn without changing the others.
"""
import argparse
import csv
import pathlib
import random
import re
import tarfile
import zipfile

import duckdb

OWN = ("the skill itself", "skill folder", "inside the skill folder")
REPOSITORY = ("repository root", "folder above")
SEED = 2027


def csv_src(path):
    return f"read_csv('{path}', header=true, delim=',', quote='\"', escape='\"', all_varchar=true, sample_size=-1)"


def safe(text, n=50):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text or "skill")[:n]


def rows(con, sql, params=()):
    cur = con.execute(sql, list(params))
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


def write_csv(path, records, extra=()):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(records[0].keys()) + list(extra))
        w.writeheader()
        for r in records:
            w.writerow({**r, **{e: "" for e in extra}})


RQ1_STRATA = (("SKILL.md license field", 2), ("skill folder license file", 2),
              ("skill folder README or package manifest", 1))


def rq1(con, rng):
    out = []
    for found_in, n in RQ1_STRATA:
        locs = rows(con, "SELECT * FROM loc WHERE license_found_in = ? AND skill_at_repository_root = 'no' "
                         "ORDER BY skill_id, repo, skill_path", [found_in])
        by_skill = {}
        for l in locs:
            by_skill.setdefault(l["skill_id"], []).append(l)
        for sid in rng.sample(sorted(by_skill), n):
            out.append((sid, rng.choice(by_skill[sid])))
    records = []
    for i, (sid, l) in enumerate(out, 1):
        name = con.execute("SELECT skill_name FROM skill WHERE skill_id = ?", [sid]).fetchone()[0]
        records.append({"no": i, "folder_in_zip": f"{i:02d}_{safe(name)}", "skill_name": name, "repo": l["repo"],
                    "skill_path": l["skill_path"], "detected_coverage_level": l["coverage_level"],
                    "detected_license": l["license"], "detected_license_found_in": l["license_found_in"],
                    "detected_license_file": l["license_file"], "detected_all_licenses": l["all_licenses_found"],
                    "skill_id": sid})
    return records


def rq2(con, rng, validation):
    comp = rows(con, f"SELECT * FROM {csv_src(validation / 'comparison_rq2.csv')} WHERE agree = 'True' "
                     "ORDER BY CAST(sample_no AS INT)")
    conflicts = [r for r in comp if r["final_label"] == "conflicting"]
    identical = [r for r in comp if r["final_label"] == "identical"]
    compatible = [r for r in comp if r["final_label"] == "different but compatible"]
    shuffled, seen, picked = rng.sample(conflicts, len(conflicts)), set(), []
    for c in shuffled:  # at most one conflict per repository
        if c["repo"] not in seen and len(picked) < 5:
            seen.add(c["repo"])
            picked.append(c)
    picked += [rng.choice(identical), rng.choice(compatible)]
    picked.append(rng.choice([r for r in identical + compatible if r not in picked]))
    out = []
    for i, r in enumerate(picked, 1):
        sid = con.execute("SELECT skill_id FROM rq2 WHERE repo = ? AND skill_path = ?",
                          [r["repo"], r["skill_path"]]).fetchone()[0]
        d = rows(con, "SELECT * FROM rq2 WHERE skill_id = ? AND repo = ? AND skill_path = ?",
                 [sid, r["repo"], r["skill_path"]])[0]
        name = con.execute("SELECT skill_name FROM skill WHERE skill_id = ?", [sid]).fetchone()[0]
        out.append({"no": i, "folder_in_zip": f"{i:02d}_{safe(name)}", "skill_name": name, "repo": d["repo"],
                    "skill_path": d["skill_path"], "detected_skill_license": d["skill_license"],
                    "detected_skill_license_file": d["skill_license_file"],
                    "detected_repo_licenses_by_source": d["repo_licenses_by_source"],
                    "detected_comparison_label": d["comparison_label"],
                    "detected_conflicting_repo_licenses": d["conflicting_repo_licenses"],
                    "compatibility_basis": d["compatibility_basis"], "skill_id": sid})
    return out


def rq3(con, rng):
    lost = [r[0] for r in con.execute("SELECT skill_id FROM rq3s WHERE license_label = 'license missing in some copies' "
                                      "ORDER BY skill_id").fetchall()]
    kept = [r[0] for r in con.execute("SELECT skill_id FROM rq3s WHERE license_label = 'same license in every copy' "
                                      "ORDER BY skill_id").fetchall()]
    skills, copies = [], []
    for i, sid in enumerate(rng.sample(lost, 5) + rng.sample(kept, 3), 1):
        s = rows(con, "SELECT * FROM rq3s WHERE skill_id = ?", [sid])[0]
        folder = f"{i:02d}_{safe(s['skill_name'])}"
        skills.append({"no": i, "folder_in_zip": folder, "skill_name": s["skill_name"],
                       "number_of_copies": s["number_of_copies"], "detected_license_label": s["license_label"],
                       "detected_licenses": s["licenses"], "copies_with_license": s["copies_with_license"],
                       "copies_without_license": s["copies_without_license"],
                       "detected_causes_of_missing_license": s["causes_of_missing_license"],
                       "detected_files_label": s["files_label"], "skill_id": sid})
        for c in rows(con, "SELECT * FROM rq3c WHERE skill_id = ? ORDER BY repo, skill_path", [sid]):
            copies.append({"no": i, "folder_in_zip": f"{folder}/{c['repo'].replace('/', '__')}",
                           "skill_name": s["skill_name"], "repo": c["repo"], "skill_path": c["skill_path"],
                           "detected_license": c["license"], "detected_license_file": c["license_file"],
                           "detected_license_status": c["license_status"],
                           "detected_cause_of_missing_license": c["cause_of_missing_license"]})
    return skills, copies


def plan(con, items, locations):
    """{path_in_archive: [name in the zip]} for the files of the given (folder, skill_id, repo, skill_path)."""
    want = {}
    for folder, sid, repo, path in items:
        for member, fpath in con.execute(
                f"SELECT DISTINCT path_in_archive, file_path FROM files WHERE skill_id = ? AND repo = ? AND skill_path = ? "
                f"AND file_location IN {locations} AND path_in_archive IS NOT NULL", [sid, repo, path]).fetchall():
            name = f"{folder}/{repo.replace('/', '__')}/{fpath}"
            if name not in want.setdefault(member, []):
                want[member].append(name)
    return want


def write_zips(archive, jobs):
    """jobs: {zip path: {path_in_archive: [names]}}; the archive is read once."""
    zips = {p: zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) for p in jobs}
    counts = {p: 0 for p in jobs}
    try:
        with tarfile.open(archive, "r|gz") as tar:
            for member in tar:
                if not member.isfile():
                    continue
                hits = [(p, n) for p, want in jobs.items() for n in want.get(member.name, [])]
                if not hits:
                    continue
                content = tar.extractfile(member).read()
                for p, n in hits:
                    zips[p].writestr(n, content)
                    counts[p] += 1
    finally:
        for z in zips.values():
            z.close()
    return counts


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--results", type=pathlib.Path, required=True, help="licensing/results")
    ap.add_argument("--archive", type=pathlib.Path, required=True, help="population_archive.tar.gz")
    ap.add_argument("--out", type=pathlib.Path, required=True, help="output folder")
    ap.add_argument("--only", nargs="+", choices=("rq1", "rq2", "rq3"), default=["rq1", "rq2", "rq3"],
                    help="research questions to draw (default: all)")
    args = ap.parse_args()
    r = args.results
    con = duckdb.connect()
    con.execute(f"CREATE TABLE skill AS SELECT * FROM {csv_src(r / 'rq1' / 'rq1_all_skills_license_status.csv')}")
    con.execute(f"CREATE TABLE loc AS SELECT * FROM {csv_src(r / 'rq1' / 'rq1_all_skill_locations_license_status.csv')}")
    con.execute(f"CREATE TABLE rq2 AS SELECT * FROM {csv_src(r / 'rq2' / 'rq2_all_skill_locations_comparison.csv')}")
    con.execute(f"CREATE TABLE rq3s AS SELECT * FROM {csv_src(r / 'rq3' / 'rq3_all_copied_skills.csv')}")
    con.execute(f"CREATE TABLE rq3c AS SELECT * FROM {csv_src(r / 'rq3' / 'rq3_all_copies.csv')}")
    con.execute(f"CREATE TABLE files AS SELECT * FROM read_parquet('{r / 'license_detection' / 'all_skill_files_with_licenses.parquet'}')")

    jobs = {}
    if "rq1" in args.only:
        s1 = rq1(con, random.Random(SEED))
        (args.out / "RQ1").mkdir(parents=True, exist_ok=True)
        write_csv(args.out / "RQ1" / "rq1_skills.csv", s1,
                  ["your_license", "your_license_file", "agrees_with_detected (yes/no)", "your_notes"])
        jobs[args.out / "RQ1" / "rq1_skills.zip"] = plan(
            con, [(x["folder_in_zip"], x["skill_id"], x["repo"], x["skill_path"]) for x in s1], OWN)
        print(f"RQ1: {len(s1)} skills")
    if "rq2" in args.only:
        s2 = rq2(con, random.Random(SEED), r / "validation")
        (args.out / "RQ2").mkdir(parents=True, exist_ok=True)
        write_csv(args.out / "RQ2" / "rq2_locations.csv", s2,
                  ["your_skill_license", "your_repository_licenses", "your_label", "agrees_with_detected (yes/no)",
                   "your_notes"])
        jobs[args.out / "RQ2" / "rq2_locations.zip"] = plan(
            con, [(x["folder_in_zip"], x["skill_id"], x["repo"], x["skill_path"]) for x in s2], OWN + REPOSITORY)
        print(f"RQ2: {len(s2)} locations")
    if "rq3" in args.only:
        s3, c3 = rq3(con, random.Random(SEED))
        (args.out / "RQ3").mkdir(parents=True, exist_ok=True)
        write_csv(args.out / "RQ3" / "rq3_skills.csv", s3, ["your_license_label", "agrees_with_detected (yes/no)",
                                                            "your_notes"])
        write_csv(args.out / "RQ3" / "rq3_copies.csv", c3, ["your_license_of_this_copy", "your_notes"])
        jobs[args.out / "RQ3" / "rq3_skills.zip"] = plan(
            con, [(c["folder_in_zip"].split("/")[0], next(s["skill_id"] for s in s3 if s["no"] == c["no"]),
                   c["repo"], c["skill_path"]) for c in c3], OWN)
        print(f"RQ3: {len(s3)} skills, {len(c3)} copies")
    counts = write_zips(args.archive, jobs)
    for p, n in counts.items():
        print(f"{p.name}: {n} files")


if __name__ == "__main__":
    main()
