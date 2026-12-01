import json
from itertools import combinations

import pandas as pd
import pytest

from common import MANIFEST_COLUMNS
from validate import validate

IDS = [f"id{i:02d}" for i in range(50)]
METHODS = {"baseline": IDS[:20], "proposed": IDS[20:40]}


class Case:
    def __init__(self):
        self.manifest = pd.DataFrame([{c: "x" for c in MANIFEST_COLUMNS} | {
            "sample_id": i, "group_id": "s1", "role": "pool", "rights_status": "allowed",
            "share_allowed": "no", "access_date": "2026-12-01", "rights_checked_on": "2026-12-01",
        } for i in IDS], columns=MANIFEST_COLUMNS)
        self.selected = pd.DataFrame(
            [(m, str(r), i, "true", "README.md", "s1")
             for m, ids in METHODS.items() for r, i in enumerate(ids, 1)],
            columns=["method", "rank", "sample_id", "verified", "reference", "scene_id"])
        self.pairs = pd.DataFrame(
            [(m, a, b, "false", "README.md") for m, ids in METHODS.items() for a, b in combinations(ids, 2)],
            columns=["method", "left_id", "right_id", "near_duplicate", "reference"])
        self.json = {
            "schema": "day16-codex-v1", "group_id": "N1", "track": "C", "status": "completed",
            "protocol": {
                "pool": "p", "evaluation_unit": "image", "baseline": {"name": "b", "seed": 16},
                "proposed": {"name": "p", "seed": 16}, "split_rule": "s", "verification_rule": "v",
                "k": 20, "pair_review_rule": "p", "hard_sample_rule": "h"}}
        self.readme = "# Đề C\n\n## Khung báo cáo nộp bài\n\n### Vấn đề\n\nNội dung thật.\n"

    def write(self, root):
        (root / "evidence").mkdir()
        self.manifest.to_csv(root / "data_manifest.csv", index=False)
        self.selected.to_csv(root / "evidence/selected.csv", index=False)
        self.pairs.to_csv(root / "evidence/pairs.csv", index=False)
        (root / "submission.json").write_text(json.dumps(self.json), "utf-8")
        (root / "README.md").write_text(self.readme, "utf-8")
        return root


def test_valid_passes(tmp_path):
    assert validate(Case().write(tmp_path)) == []


def test_unused_excluded_sample_allowed(tmp_path):
    case = Case()
    case.manifest.loc[45, ["role", "rights_status"]] = ["excluded", "review"]
    assert validate(case.write(tmp_path)) == []


def header(c): c.selected = c.selected.rename(columns={"verified": "checked"})
def rank(c): c.selected.loc[19, "rank"] = "21"
def unknown_id(c): c.selected = c.selected.replace({IDS[3]: "zz"}); c.pairs = c.pairs.replace({IDS[3]: "zz"})
def excluded(c): c.manifest.loc[3, "role"] = "excluded"
def rights(c): c.manifest.loc[3, "rights_status"] = "review"
def repeated_id(c): c.manifest.loc[49, "sample_id"] = IDS[48]
def no_checker(c): c.manifest.loc[3, "rights_checked_by"] = ""
def scene(c): c.selected.loc[2, "scene_id"] = "s9"
def reference(c): c.selected.loc[2, "reference"] = ""
def verified(c): c.selected.loc[2, "verified"] = "TRUE"
def reversed_pair(c): c.pairs.loc[1, ["left_id", "right_id"]] = [IDS[1], IDS[0]]
def cross(c): c.pairs.loc[0, "right_id"] = IDS[25]
def missing_pair(c): c.pairs = c.pairs.iloc[1:]
def pair_flag(c): c.pairs.loc[0, "near_duplicate"] = "TRUE"
def k15(c): c.json["protocol"]["k"] = 15
def group(c): c.json["group_id"] = ""
def draft(c): c.json["status"] = "draft"
def track(c): c.json["track"] = "A"
def rule(c): c.json["protocol"]["hard_sample_rule"] = " "
def seed(c): c.json["protocol"]["baseline"]["seed"] = None
def readme(c): c.readme += "\n[Nêu phạm vi, giả thuyết.]\n"


@pytest.mark.parametrize("change,file", [
    (header, "selected.csv"), (rank, "selected.csv"), (unknown_id, "selected.csv"),
    (excluded, "data_manifest.csv"), (rights, "data_manifest.csv"),
    (repeated_id, "data_manifest.csv"), (no_checker, "data_manifest.csv"),
    (scene, "selected.csv"), (reference, "selected.csv"), (verified, "selected.csv"),
    (reversed_pair, "pairs.csv"), (cross, "pairs.csv"), (missing_pair, "pairs.csv"),
    (pair_flag, "pairs.csv"), (k15, "submission.json"), (group, "submission.json"),
    (draft, "submission.json"), (track, "submission.json"), (rule, "submission.json"),
    (seed, "submission.json"), (readme, "README.md"),
], ids=lambda x: getattr(x, "__name__", ""))
def test_invalid(tmp_path, change, file):
    case = Case()
    change(case)
    errors = validate(case.write(tmp_path))
    assert len(errors) == 1, errors
    assert file in errors[0]


def test_duplicate_selection_reported(tmp_path):
    case = Case()
    case.selected.loc[1, "sample_id"] = IDS[0]
    assert any("selected.csv" in e and IDS[0] in e for e in validate(case.write(tmp_path)))


@pytest.mark.parametrize("name", ["data_manifest.csv", "evidence/selected.csv", "evidence/pairs.csv",
                                  "submission.json", "README.md"])
def test_missing_file_named(tmp_path, name):
    root = Case().write(tmp_path)
    (root / name).unlink()
    errors = validate(root)
    assert any(name.split("/")[-1] in e for e in errors)


def test_broken_json(tmp_path):
    root = Case().write(tmp_path)
    (root / "submission.json").write_text("{", "utf-8")
    assert any("submission.json" in e for e in validate(root))


def test_empty_template_rejected(request):
    errors = validate(request.config.rootpath)
    if (request.config.rootpath / "evidence/selected.csv").read_text("utf-8").count("\n") > 1:
        pytest.skip("bài đã điền")
    assert errors


def test_21_images_rejected(tmp_path):
    case = Case()
    extra = IDS[41]
    case.selected.loc[len(case.selected)] = ["baseline", "21", extra, "true", "README.md", "s1"]
    for i in METHODS["baseline"]:
        case.pairs.loc[len(case.pairs)] = ["baseline", i, extra, "false", "README.md"]
    errors = validate(case.write(tmp_path))
    assert len(errors) == 1 and "rank" in errors[0]


def test_repeated_pair_rejected(tmp_path):
    case = Case()
    case.pairs = pd.concat([case.pairs, case.pairs.iloc[[0]]])
    errors = validate(case.write(tmp_path))
    assert len(errors) == 1 and "lặp 1" in errors[0]
