import json
import os
from collections import Counter
from typing import Any, Dict, List, Set, Tuple


RequirementGroup = Dict[str, Any]

GENERIC_GE_ID = "GEREQUIREMENT"
GENERIC_GE_DISPLAY = "GE Requirement"
NON_GE_SUBJECTS = {"CS", "CIS", "MATH", "ECON", "ACCT", "MKTG", "OM"}


# -------------------------
# Paths
# -------------------------
def _project_root() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.abspath(os.path.join(here, ".."))


def _data_dir() -> str:
    return os.path.join(_project_root(), "data")


def _load_json(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_json(path: str, data: Any) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


# -------------------------
# Normalization
# -------------------------
def normalize_course_id(course_id: str) -> str:
    """
    'CS 111' -> 'CS111'
    '  math 160 ' -> 'MATH160'
    'CS Elective' -> 'CSELECTIVE'
    """
    if not course_id:
        return ""
    return course_id.strip().upper().replace(" ", "")


def format_course_id(course_id: str) -> str:
    """
    Convert normalized IDs back to display format.

    Examples:
      'CS111'         -> 'CS 111'
      'CSELECTIVE'    -> 'CS Elective'
      'GEELECTIVE'    -> 'GE Elective'
      'GEREQUIREMENT' -> 'GE Requirement'
    """
    cid = normalize_course_id(course_id)

    special_exact = {
        "CSELECTIVE": "CS Elective",
        "GEELECTIVE": "GE Elective",
        GENERIC_GE_ID: GENERIC_GE_DISPLAY,
    }
    if cid in special_exact:
        return special_exact[cid]

    for prefix in ("LGDE", "LDGE", "UDGE"):
        if cid.startswith(prefix) and len(cid) > len(prefix):
            return f"{prefix} {cid[len(prefix):]}"

    i = 0
    while i < len(cid) and cid[i].isalpha():
        i += 1

    if 0 < i < len(cid):
        return f"{cid[:i]} {cid[i:]}"
    return cid


# -------------------------
# Extract only actual required groups
# -------------------------
def extract_requirement_groups(req_json: Dict[str, Any]) -> List[RequirementGroup]:
    """
    Builds only the actual degree requirement groups.

    Included:
      - preparation_for_major.lower_division_core
      - preparation_for_major.non_computer_science_supporting_courses
      - upper_division_major_requirements
      - top-level required blocks like 'CIS/CS Electives' and 'GE Requirements'

    Excluded:
      - course_catalog_extra
      - prerequisite/corequisite trees
      - reference/catalog-only sections
      - 'CS/CIS Electives (Specific)' because that is an approved option pool,
        not a list of individually required courses
    """
    groups: List[RequirementGroup] = []
    major_name = req_json.get("major", "Requirements")

    def add_course(course_id: str, label: str) -> None:
        cid = normalize_course_id(course_id)
        if cid:
            groups.append({
                "type": "all",
                "courses": [cid],
                "label": label
            })

    def add_choose_one(options: List[Dict[str, Any]], label: str) -> None:
        normalized_options: List[str] = []
        for opt in options:
            cid = normalize_course_id(opt.get("course_id", ""))
            if cid:
                normalized_options.append(cid)

        if normalized_options:
            groups.append({
                "type": "choose_one",
                "options": normalized_options,
                "label": label
            })

    def visit_requirement_list(items: Any, section_label: str) -> None:
        if not isinstance(items, list):
            return

        for item in items:
            if not isinstance(item, dict):
                continue

            if item.get("requirement_type") == "choose_one" and isinstance(item.get("options"), list):
                desc = item.get("description") or "Choose one"
                add_choose_one(
                    item["options"],
                    f"{major_name} - {section_label} - {desc}"
                )
                continue

            if "course_id" in item and "course_name" in item:
                course_id = item.get("course_id", "")

                if section_label == "GE Requirements":
                    course_id = GENERIC_GE_ID

                add_course(
                    course_id,
                    f"{major_name} - {section_label} - {item.get('course_name', '')}"
                )

    prep = req_json.get("preparation_for_major", {}) or {}

    visit_requirement_list(prep.get("lower_division_core", []), "Lower Division Core")
    visit_requirement_list(
        prep.get("non_computer_science_supporting_courses", []),
        "Supporting Courses"
    )
    visit_requirement_list(
        req_json.get("upper_division_major_requirements", []),
        "Upper Division Major Requirements"
    )

    for key, value in req_json.items():
        if key in {
            "major",
            "institution",
            "catalog_term",
            "total_units_required",
            "course_catalog_extra",
            "preparation_for_major",
            "upper_division_major_requirements",
            "CS/CIS Electives (Specific)",
        }:
            continue

        if isinstance(value, list):
            visit_requirement_list(value, key)

    return groups


# -------------------------
# Transcript sets
# -------------------------
def transcript_course_sets(users_data: Dict[str, Any], username: str) -> Tuple[Set[str], Set[str]]:
    """
    Returns:
      completed_courses, current_or_inprogress_courses
    """
    transcript = users_data.get(username, {}).get("transcript", {}) or {}

    completed_rows = transcript.get("courses", []) or []
    current_rows = transcript.get("current", []) or []

    completed: Set[str] = set()
    current: Set[str] = set()

    for row in completed_rows:
        cid = normalize_course_id(row.get("course", ""))
        if cid:
            completed.add(cid)

    for row in current_rows:
        cid = normalize_course_id(row.get("course", ""))
        if cid:
            current.add(cid)

    return completed, current


def get_subject_prefix(course_id: str) -> str:
    cid = normalize_course_id(course_id)
    i = 0
    while i < len(cid) and cid[i].isalpha():
        i += 1
    return cid[:i]


def is_ge_eligible_transcript_course(course_id: str) -> bool:
    cid = normalize_course_id(course_id)
    if not cid:
        return False

    subject = get_subject_prefix(cid)
    return bool(subject) and subject not in NON_GE_SUBJECTS


def count_ge_eligible_courses(completed: Set[str], current: Set[str]) -> int:
    satisfied = completed | current
    return sum(1 for course in satisfied if is_ge_eligible_transcript_course(course))


def get_specific_cs_cis_elective_ids(req_json: Dict[str, Any]) -> List[str]:
    """
    Returns the normalized approved elective course IDs from
    'CS/CIS Electives (Specific)', preserving JSON order.
    """
    elective_ids: List[str] = []

    for item in req_json.get("CS/CIS Electives (Specific)", []) or []:
        if not isinstance(item, dict):
            continue
        cid = normalize_course_id(item.get("course_id", ""))
        if cid and cid not in elective_ids:
            elective_ids.append(cid)

    return elective_ids


def count_completed_specific_cs_cis_electives(
    req_json: Dict[str, Any],
    completed: Set[str],
    current: Set[str]
) -> int:
    """
    Counts transcript courses that match the approved elective list in
    'CS/CIS Electives (Specific)'.
    """
    approved_electives = set(get_specific_cs_cis_elective_ids(req_json))
    satisfied = completed | current
    return sum(1 for course in satisfied if course in approved_electives)


# -------------------------
# Compare
# -------------------------
def compute_missing(
    req_json: Dict[str, Any],
    groups: List[RequirementGroup],
    completed: Set[str],
    current: Set[str]
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """
    Missing should only include unsatisfied required courses.
    Current / in-progress courses do not count as missing.

    Important:
    - preserves repeated placeholder requirements like multiple 'CS Elective' slots
    - preserves repeated GE requirements
    - CS elective slots are satisfied only by transcript courses that match
      'CS/CIS Electives (Specific)'
    - approved elective pool courses are NOT all added to missing_flat;
      only the remaining number of elective slots is added as CSELECTIVE
    """
    satisfied = completed | current
    ge_completed_count = count_ge_eligible_courses(completed, current)
    cs_cis_elective_completed_count = count_completed_specific_cs_cis_electives(
        req_json, completed, current
    )

    missing_groups: List[Dict[str, Any]] = []
    missing_flat: List[str] = []

    ge_required_slots = 0
    cs_cis_elective_required_slots = 0

    for group in groups:
        if group["type"] == "all":
            courses = group["courses"]

            if courses == [GENERIC_GE_ID]:
                ge_required_slots += 1
                continue

            if courses == ["CSELECTIVE"]:
                cs_cis_elective_required_slots += 1
                continue

            unsatisfied = [course for course in courses if course not in satisfied]
            if unsatisfied:
                missing_groups.append(group)
                missing_flat.extend(unsatisfied)

        elif group["type"] == "choose_one":
            options = group["options"]
            if not any(option in satisfied for option in options):
                missing_groups.append(group)
                missing_flat.extend(options)

    ge_missing = max(0, ge_required_slots - ge_completed_count)
    cs_cis_elective_missing = max(
        0,
        cs_cis_elective_required_slots - cs_cis_elective_completed_count
    )

    missing_flat.extend([GENERIC_GE_ID] * ge_missing)
    missing_flat.extend(["CSELECTIVE"] * cs_cis_elective_missing)

    deduped: List[str] = []
    seen: Set[str] = set()
    repeated_counts = Counter()

    def is_repeatable_bucket(course: str) -> bool:
        return (
            course in {"CSELECTIVE", "GEELECTIVE", GENERIC_GE_ID}
            or course.startswith("UDGE")
        )

    for course in missing_flat:
        if is_repeatable_bucket(course):
            repeated_counts[course] += 1
            continue

        if course not in seen:
            seen.add(course)
            deduped.append(course)

    for course, count in repeated_counts.items():
        deduped.extend([course] * count)

    return missing_groups, deduped


# -------------------------
# Planner helpers
# -------------------------
ROADMAP_TEMPLATE = [
    ["CIS 100", "CS 111", "MATH 160", "GE Requirement", "GE Requirement"],
    ["CIS 200", "CS 310", "CS 211", "GE Requirement", "GE Requirement"],
    ["CS 311", "MATH 270", "ACCT 203", "GE Requirement", "GE Requirement"],
    ["CS 436", "CS 443", "ECON 201", "GE Requirement", "GE Requirement"],
    ["CIS 341", "CIS 444", "ECON 202", "GE Requirement", "GE Requirement"],
    ["CIS 470", "CS 452", "MATH 242", "CS Elective", "GE Requirement"],
    ["CS Elective", "CS 370", "MKTG 302", "GE Requirement", "GE Requirement"],
    ["CIS 490", "CS Elective", "OM 302", "GE Requirement", "GE Requirement"],
]

COURSE_UNITS = {
    "CIS 100": 3,
    "CS 100": 3,
    "CS 111": 4,
    "MATH 160": 3,
    "CIS 200": 3,
    "CS 310": 3,
    "CS 211": 4,
    "CS 311": 3,
    "MATH 270": 3,
    "ACCT 203": 4,
    "CS 436": 3,
    "CS 443": 3,
    "ECON 201": 3,
    "CIS 341": 3,
    "CIS 444": 3,
    "ECON 202": 3,
    "CIS 470": 3,
    "CS 452": 3,
    "MATH 242": 3,
    "CS 370": 3,
    "MKTG 302": 3,
    "CIS 490": 3,
    "OM 302": 3,
    "CS 421": 3,
    "CS 435": 3,
    "CS 446": 3,
    "CS 471": 3,
    "CS 481": 3,
    "CS 485": 3,
    "CS Elective": 3,
    "GE Requirement": 3,
}

TERM_ORDER = {"Winter": 0, "Spring": 1, "Summer": 2, "Fall": 3}


def term_sort_key(term_str: str):
    try:
        season, year = term_str.split()
        return (int(year), TERM_ORDER.get(season, 99))
    except Exception:
        return (9999, 99)


def next_term(term_str: str) -> str:
    try:
        season, year = term_str.split()
        year = int(year)
    except Exception:
        return "Fall 2026"

    if season == "Spring":
        return f"Fall {year}"
    if season == "Fall":
        return f"Spring {year + 1}"
    return f"Fall {year}"


def latest_user_term(users_data: Dict[str, Any], username: str) -> str:
    transcript = users_data.get(username, {}).get("transcript", {}) or {}
    terms: List[str] = []

    for row in transcript.get("courses", []) or []:
        term = row.get("term")
        if term:
            terms.append(term)

    for row in transcript.get("current", []) or []:
        term = row.get("term")
        if term:
            terms.append(term)

    if not terms:
        return "Spring 2026"

    return sorted(terms, key=term_sort_key)[-1]


def is_transcript_empty(users_data: Dict[str, Any], username: str) -> bool:
    completed, current = transcript_course_sets(users_data, username)
    return len(completed) == 0 and len(current) == 0


def get_static_roadmap_plan(username: str, users_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Returns the unchanged roadmap template as the default plan
    for users with no transcript data.
    """
    start_term = next_term(latest_user_term(users_data, username))
    current_term = start_term
    plan: List[Dict[str, Any]] = []

    for semester_courses in ROADMAP_TEMPLATE:
        display_courses: List[str] = []
        units = 0

        for course in semester_courses:
            display = format_course_id(course)
            display_courses.append(display)
            units += COURSE_UNITS.get(display, COURSE_UNITS.get(course, 3))

        plan.append({
            "term": current_term,
            "units": units,
            "courses": display_courses
        })

        current_term = next_term(current_term)

    return plan


def roadmap_layers() -> List[List[str]]:
    """
    Normalized roadmap, preserving repeated placeholders like
    GE Requirement and CS Elective.
    """
    return [
        [normalize_course_id(course) for course in semester]
        for semester in ROADMAP_TEMPLATE
    ]


def max_template_units() -> int:
    """
    Uses the largest semester in the static roadmap as the term cap
    for the compressed plan.
    """
    max_units = 0
    for semester in ROADMAP_TEMPLATE:
        semester_units = 0
        for course in semester:
            display = format_course_id(course)
            semester_units += COURSE_UNITS.get(display, COURSE_UNITS.get(course, 3))
        max_units = max(max_units, semester_units)
    return max_units


def display_and_units_from_normalized(course_id: str) -> Tuple[str, int]:
    display = format_course_id(course_id)
    units = COURSE_UNITS.get(display, 3)
    return display, units


def build_recommended_plan(
    username: str,
    users_data: Dict[str, Any],
    req_json: Dict[str, Any],
    missing_flat: List[str]
) -> List[Dict[str, Any]]:
    """
    Two-part planning logic:

    1. If the user has an empty transcript, return the same static roadmap.
    2. If the user has transcript data, create the shortest possible plan
       based on the roadmap order.

    Important:
    - missing_flat is the source of truth
    - if missing_flat contains CSELECTIVE twice, the plan should display
      'CS Elective' twice
    - do NOT replace CSELECTIVE with specific approved elective courses
    """
    if is_transcript_empty(users_data, username):
        return get_static_roadmap_plan(username, users_data)

    completed, current = transcript_course_sets(users_data, username)
    satisfied = completed | current
    missing_counter = Counter(normalize_course_id(c) for c in missing_flat)

    if "CIS100" in satisfied or "CS100" in satisfied:
        missing_counter["CIS100"] = 0
        missing_counter["CS100"] = 0

    layers = roadmap_layers()
    term_unit_cap = max_template_units()

    start_term = next_term(latest_user_term(users_data, username))
    current_term = start_term
    plan: List[Dict[str, Any]] = []

    remaining_layers: List[List[str]] = []

    for layer in layers:
        layer_remaining: List[str] = []

        for course in layer:
            normalized = normalize_course_id(course)

            if normalized == "CSELECTIVE":
                if missing_counter["CSELECTIVE"] > 0:
                    layer_remaining.append("CSELECTIVE")
                    missing_counter["CSELECTIVE"] -= 1
                continue

            if normalized == GENERIC_GE_ID:
                if missing_counter[GENERIC_GE_ID] > 0:
                    layer_remaining.append(GENERIC_GE_ID)
                    missing_counter[GENERIC_GE_ID] -= 1
                continue

            if normalized in satisfied:
                continue

            if missing_counter[normalized] > 0:
                layer_remaining.append(normalized)
                missing_counter[normalized] -= 1

        if layer_remaining:
            remaining_layers.append(layer_remaining)

    # If anything is still left over and not present in the roadmap,
    # append it in extra future terms.
    leftovers: List[str] = []
    for course, count in missing_counter.items():
        if count > 0:
            leftovers.extend([course] * count)

    for course in leftovers:
        remaining_layers.append([course])

    layer_index = 0

    while layer_index < len(remaining_layers):
        term_courses: List[str] = []
        term_units = 0

        while layer_index < len(remaining_layers):
            layer = remaining_layers[layer_index]
            if not layer:
                layer_index += 1
                continue

            next_course = layer[0]
            display, units = display_and_units_from_normalized(next_course)

            if term_units + units <= term_unit_cap or not term_courses:
                term_courses.append(display)
                term_units += units
                layer.pop(0)
            else:
                break

        if term_courses:
            plan.append({
                "term": current_term,
                "units": term_units,
                "courses": term_courses
            })
            current_term = next_term(current_term)
        else:
            layer = remaining_layers[layer_index]
            if layer:
                forced = layer.pop(0)
                display, units = display_and_units_from_normalized(forced)
                plan.append({
                    "term": current_term,
                    "units": units,
                    "courses": [display]
                })
                current_term = next_term(current_term)

    return plan


def update_recommended_plan_for_user(username: str) -> Dict[str, Any]:
    """
    Rebuilds only the recommended planner for one user
    and writes it into users_CR.json.
    """
    data_dir = _data_dir()
    users_json_path = os.path.join(data_dir, "users.json")
    users_cr_path = os.path.join(data_dir, "users_CR.json")

    req_candidates = [
        "Course Requirements.json",
        "Course Requirement.json",
        "course Requirements.json",
        "course_requirements.json",
    ]

    req_path = None
    for filename in req_candidates:
        candidate = os.path.join(data_dir, filename)
        if os.path.exists(candidate):
            req_path = candidate
            break

    if not req_path:
        raise FileNotFoundError(
            f"Could not find requirements JSON in {data_dir}. Tried: {req_candidates}"
        )

    req_data = _load_json(req_path)
    users_data = _load_json(users_json_path)

    if os.path.exists(users_cr_path):
        users_cr = _load_json(users_cr_path)
    else:
        users_cr = {}

    user_record = users_cr.get(username, {
        "username": username,
        "missing": {"flat_courses": []}
    })

    missing_flat = user_record.get("missing", {}).get("flat_courses", []) or []
    recommended_plan = build_recommended_plan(username, users_data, req_data, missing_flat)

    user_record["username"] = username
    user_record["recommended_plan"] = recommended_plan
    users_cr[username] = user_record

    _save_json(users_cr_path, users_cr)
    return user_record


# -------------------------
# Main updater
# -------------------------
def update_users_cr_for_user(username: str) -> Dict[str, Any]:
    """
    Reads users.json and Course Requirement(s).json,
    computes missing required courses for one user,
    builds a recommended plan,
    and writes/updates users_CR.json.
    """
    data_dir = _data_dir()

    users_json_path = os.path.join(data_dir, "users.json")
    req_candidates = [
        "Course Requirements.json",
        "Course Requirement.json",
        "course Requirements.json",
        "course_requirements.json",
    ]

    req_path = None
    for filename in req_candidates:
        candidate = os.path.join(data_dir, filename)
        if os.path.exists(candidate):
            req_path = candidate
            break

    if not req_path:
        raise FileNotFoundError(
            f"Could not find requirements JSON in {data_dir}. Tried: {req_candidates}"
        )

    users_cr_path = os.path.join(data_dir, "users_CR.json")

    users_data = _load_json(users_json_path)
    req_data = _load_json(req_path)

    groups = extract_requirement_groups(req_data)
    completed, current = transcript_course_sets(users_data, username)
    missing_groups, missing_flat = compute_missing(req_data, groups, completed, current)
    recommended_plan = build_recommended_plan(username, users_data, req_data, missing_flat)

    if os.path.exists(users_cr_path):
        users_cr = _load_json(users_cr_path)
    else:
        users_cr = {}

    record = {
        "username": username,
        "missing": {
            "flat_courses": missing_flat
        },
        "recommended_plan": recommended_plan
    }

    users_cr[username] = record
    _save_json(users_cr_path, users_cr)
    return record