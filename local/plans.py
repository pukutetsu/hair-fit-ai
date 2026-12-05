"""Select three distinct silhouettes using explicit Japanese concern rules."""
from dataclasses import dataclass
import unicodedata
import json
from random import sample
from pathlib import Path


@dataclass(frozen=True)
class Style:
    id: str
    name: str
    prompt: str
    reason: str
    tags: tuple[str, ...]
    sources: tuple[str, ...]
    audience: str


CATALOG = json.loads(
    (Path(__file__).resolve().parents[1] / "docs" / "catalog.json").read_text(encoding="utf-8")
)
STYLES = tuple(Style(**row) for row in CATALOG["styles"])
GUIDE = {
    "spread": ("広が", "膨ら", "ボリュームを抑", "毛量が多", "横幅"),
    "easy": ("朝", "セット", "時短", "手入れ", "分以内", "楽に"),
    "flat": ("ぺた", "ペタ", "トップ", "立ち上が", "ボリュームが出"),
    "thin": ("毛量が少", "細い", "細毛", "毛先が薄"),
    "curl": ("うねり", "くせ", "クセ", "カール", "湿気"),
    "fringe": ("前髪", "分け目"),
}
LENGTHS = {
    "short": ("ショート", "短髪", "短く"),
    "bob": ("ボブ", "あご", "顎"),
    "medium": ("鎖骨", "ミディアム", "肩"),
    "long": ("ロング", "伸ば", "長さを残", "切りたくない"),
}


FACE_TAGS = {
    "round": {"spread", "flat"}, "long": {"fringe", "bob"}, "square": {"curl"},
    "heart": {"bob", "curl"},
}
CURL_HINTS = {"straight": "naturally straight texture", "wave": "subtle natural waves",
              "strong": "visible natural curl texture"}


def pick_styles(concern, answers, reference_length):
    gender = answers.get("gender", "unknown")
    age = answers.get("age", "unknown")
    if gender == age == "unknown":
        return sample(STYLES, 3), True, CURL_HINTS.get(answers["curl"], "natural texture"), {}
    pool = [style for style in STYLES if style.audience == gender] if gender in {"woman", "man"} else STYLES
    text = unicodedata.normalize("NFKC", concern).strip()
    tags = {tag for tag, terms in GUIDE.items() if any(term in text for term in terms)}
    lengths = {tag for tag, terms in LENGTHS.items() if any(term in text for term in terms)}
    priorities = set(FACE_TAGS.get(answers["face"], ()))
    if answers["texture"] == "fine" or answers["volume"] == "low":
        priorities.add("thin")
    if answers["texture"] == "thick" or answers["volume"] == "high":
        priorities.add("spread")
    if answers["curl"] in ("wave", "strong"):
        priorities.add("curl")
    if answers["time"] in ("three", "five"):
        priorities.add("easy")

    matching_cases = {}
    for item in CATALOG["cases"]:
        keyword = any(term in text for term in item["terms"])
        selected = any(answers[key] in values for key, values in item["answers"].items())
        if keyword or selected:
            for name in item["styles"]:
                matching_cases.setdefault(name, []).append((5 if keyword else 2, item))

    desired = answers["length"]
    ranked = sorted(pool, key=lambda style: (
        20 * (desired in style.tags)
        + sum(weight for weight, _ in matching_cases.get(style.name, ()))
        + 5 * len(lengths.intersection(style.tags))
        + 3 * len(tags.intersection(style.tags))
        + 2 * len(priorities.intersection(style.tags))
        + sum(weights.get(answers.get(key), {}).get(style.id, 0)
              for key, weights in CATALOG.get("profileWeights", {}).items())
        + (reference_length in style.tags) * (3 if desired == "unknown" else 1)
        + (answers["curl"] == "straight" and "curl" not in style.tags)
        + (answers["time"] == "ten" and "easy" not in style.tags)
    ), reverse=True)
    texture = CURL_HINTS.get(answers["curl"], "natural texture")
    focus = {
        "spread": "controlled side volume",
        "flat": "lift at the crown",
        "thin": "fuller-looking silhouette",
        "fringe": "carefully shaped fringe",
        "curl": "defined natural texture",
    }
    texture += "".join(f", {hint}" for tag, hint in focus.items() if tag in tags)
    best_cases = {
        style.name: max(matching_cases[style.name], key=lambda match: match[0])[1]
        for style in ranked[:3] if style.name in matching_cases
    }
    return ranked[:3], bool(tags or lengths or not text or any(
        term in text for item in CATALOG["cases"] for term in item["terms"]
    )), texture, best_cases
