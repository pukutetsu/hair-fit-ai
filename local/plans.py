"""Select three distinct silhouettes using explicit Japanese concern rules."""
from dataclasses import dataclass
import unicodedata


@dataclass(frozen=True)
class Style:
    name: str
    prompt: str
    reason: str
    tags: tuple[str, ...]


STYLES = (
    Style("耳を出すピクシー", "very short tapered chestnut pixie, both ears exposed, flat sides, textured side-swept top",
          "耳まわりを短くして横幅を抑えます。", ("short", "spread", "easy", "flat")),
    Style("あごラインの丸みボブ", "chin-length chestnut rounded bob, full rounded ends, side part, tucked behind one ear",
          "毛先に厚みを残し、まとまりやすい丸みに整えます。", ("bob", "easy", "thin")),
    Style("前下がりのストレートボブ", "sleek angled asymmetrical chestnut bob, nape short, longer chin-length strands framing cheeks, center part",
          "顔まわりの長さを残しつつ、横の膨らみを抑えます。", ("bob", "spread", "easy")),
    Style("サイドパートのショート", "short chestnut side-part crop, sweeping lifted fringe, tapered temples, visible ears",
          "分け目をずらし、トップと前髪に立ち上がりを出します。", ("short", "flat", "fringe", "thin")),
    Style("鎖骨の低めレイヤー", "collarbone-length chestnut straight layered lob, low layers only, slim flat sides, natural side part",
          "長さと毛先の重さを残しながら、表面の広がりを抑えます。", ("medium", "long", "spread", "easy")),
    Style("肩につくゆるウェーブ", "shoulder-length loose natural waves, diagonal side part, soft movement at ends, chestnut hair",
          "ゆるい動きを毛先に集め、うねりを活かします。", ("medium", "long", "curl", "flat")),
    Style("流し前髪のレイヤーボブ", "chin-length textured chestnut layered bob, long side-swept fringe, airy lifted crown",
          "前髪を斜めに流して、割れやすい分け目を変えます。", ("bob", "fringe", "flat", "thin")),
    Style("ロングの顔まわりレイヤー", "long straight chestnut hair, face-framing layers below chin, sleek crown, center part",
          "長さを残し、あご下に動きを出します。", ("long", "spread", "thin")),
    Style("耳かけウェーブショート", "short soft wavy chestnut crop, one exposed ear, gentle waves on side-swept fringe",
          "クセを前髪の動きに使い、耳まわりをコンパクトにします。", ("short", "curl", "fringe")),
    Style("肩のワンレングス", "shoulder-length blunt one-length haircut, smooth ends, balanced center part, natural hair color",
          "肩までの長さと毛先の重さを残し、まとまりを出します。", ("medium", "easy", "spread")),
)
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

    desired = answers["length"]
    ranked = sorted(STYLES, key=lambda style: (
        20 * (desired in style.tags)
        + 5 * len(lengths.intersection(style.tags))
        + 3 * len(tags.intersection(style.tags))
        + 2 * len(priorities.intersection(style.tags))
        + (reference_length in style.tags) * (3 if desired == "unknown" else 1)
        + (answers["curl"] == "straight" and "curl" not in style.tags)
        + (answers["time"] == "ten" and "easy" not in style.tags)
    ), reverse=True)
    texture = CURL_HINTS.get(answers["curl"], "natural texture")
    return ranked[:3], bool(tags or lengths or not text), texture
