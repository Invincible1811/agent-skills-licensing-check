# Licensing of agent skills: material for checking the results

This repository holds small samples of the three research questions with the files of the skills, a guide for
checking each sample, the scripts of the study, and the lists of skills that remain after each step of the
selection of the study population.

| Folder | Content |
|---|---|
| `RQ1/` | 5 skills that declare a license in their own files, drawn at random by where the license is found: 2 in the `license:` field of SKILL.md, 2 in a license file in the skill folder, 1 in a README or package manifest in the skill folder. All 5 sit in a subfolder of their repository, so the zip holds only the skill's own files. CSV, zip of the skill files, guide |
| `RQ2/` | 8 skill locations: 5 conflicts between the skill and its repository (one per repository) and 3 that do not conflict (identical or different but compatible); all 8 were confirmed in the manual validation. CSV, zip of the skill and repository files, guide, and `license_compatibility/` with the OSADL matrix and the Creative Commons charts used for the labels (sources and licenses in `SOURCES.txt`) |
| `RQ3/` | 8 skills found in two or more repositories: 5 that lose their license in some copies and 3 that keep it in every copy. CSVs of the skills and of their copies, zip of all copies, guide |
| `scripts/` | the scripts of the study: preprocessing, RQ1, RQ2, RQ3, and the script that drew these samples |
| `population/` | one list per step of the selection of the study population |
| `paper/` | the current draft of the paper (PDF) |
| `second_annotator/` | material for the second annotator: for each research question, a blank annotation sheet, the annotation guide and a zip of the items (25 RQ1 skills, 31 RQ2 locations, 11 RQ3 skills, a random 10% of each validation sample drawn within each label). The sheets hold neither the first annotator's labels nor the tool's |

## How to check a sample

1. Open the guide of the folder (`rq1_check_guide.pdf`, `rq2_check_guide.pdf` or `rq3_check_guide.pdf`).
2. Unzip the zip file and open the folder in VS Code or another editor. Folders starting with a dot (`.claude`,
   `.agents`) are hidden in Finder and Windows Explorer but visible in an editor.
3. For every row of the CSV file, check the files as the guide describes and fill in the columns starting with
   `your_`. The columns starting with `detected_` give the result of the study.

The samples were drawn with the random seed 2027 by `scripts/check_package/make_check_package.py`. RQ1 was redrawn with the current version (`--only rq1`), in which each research question has its own generator; the RQ2 and RQ3 samples come from the first version, in which the three draws shared one generator, and are not reproduced by a full run of the current version.

## Lists of the selection steps (`population/`)

`filtering_funnel.csv` is Table I of the study. Each `stepNN_*.csv.gz` lists what remains after that step:

| File | Step | One row per |
|---|---|---|
| `step01_all` | all skill files of the dataset | unique skill |
| `step02_usable` | file available (not missing or quarantined) | unique skill |
| `step03_readable` | skill file found and read | unique skill |
| `step04_valid` | valid header (name and description) and at least 20 words | unique skill |
| `step05_deduplicated` | one row per unique skill text | unique skill |
| `step06_english` | English, language confidence at least 0.5 | unique skill |
| `step07_not_fork` | repository is not a fork | skill location |
| `step08_min_stars` | repository has at least 10 stars | skill location |
| `step09_not_archived` | repository is not archived | skill location |
| `step10_not_collection` | repository is not a skill collection | skill location |
| `step11_not_outlier` | repository has at most 16 skills (Tukey's upper fence) | skill location |

A unique skill is identified by `skill_id`, the Git blob hash of its skill file. A skill location is a skill file
in one repository (`skill_id`, `repo`, `skill_path`); steps 7 to 11 remove repositories, so their lists hold
locations. `step_counts.csv` gives the size of every list and was produced by
`scripts/preprocessing/make_funnel_lists.py`.

The numbers of unique skills match Table I at every step. The check that a skill file was found in the file archive
(step 3) can only be approximated here, as the list of archive paths is not kept. Hence steps 3 to 7 count three to
four more repositories than Table I, and the last list holds one more location than the study population
(83,194 against 83,193): `neynarxyz/neynar-deploy`, `skill.md`, whose file was not found in the archive.
