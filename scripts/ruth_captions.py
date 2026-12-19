"""Visible, variable details for the selected soccer-season illustrations."""


def _look(hair, outfit, *, front, back, portrait=None, action=None):
    # Only the hair carries over to portraits. Clothes below the crop are unknown.
    body = f"full body, {hair}, {outfit}"
    frames = {
        "FRONT_STANDING": f"{body}, standing, front view, {front}",
        "LOOKBACK_GAZE": f"{body}, from behind, looking back, {back}",
    }
    if portrait:
        frames["CLOSE_UP"] = f"face close-up, {hair}, {portrait}"
    if action:
        pose, movement = action
        frames[pose] = f"{body}, {movement}"
    return frames


_LOOKS = {
    "blooming-confidence": _look(
        "long wavy black hair, braided crown, red ribbon",
        "short flared red dress, red ankle strap heels",
        front="smile, gold heart necklace, rose on strap",
        back="smile, open back, thin ties",
    ),
    "rain-check": _look(
        "short black braids, round glasses",
        "blue raincoat, plaid skirt, scrunched socks, red rain boots",
        front="smile, cream sweater, red hair ties",
        back="smile, hood down",
    ),
    "side-pocket": _look(
        "spiky black updo, pink streaks, hair clip",
        "silver halter top, flared jeans, pink heels",
        front="smile, dangling earrings, star waist chain",
        back="wink, bare back, thin chains",
    ),
    "extra-time": _look(
        "black side braid, bangs",
        "navy cropped jersey, number 16, denim skirt, striped socks, cream sneakers",
        front="smile, red bow, heart on cheek, gold necklace",
        back="smile, red bow, back pockets",
        portrait="open smile, small fang, blush, red heart on cheek, gold hoops, heart necklace",
        action=("YOUR_NUMBER", "walking, trailing heel raised, pointing, offering phone, smile"),
    ),
    "faye-valentine": _look(
        "violet bob, yellow headband",
        "red shirt off shoulders, dark stockings, white boots",
        front="smile, yellow vest, belted yellow shorts",
        back="smile, bare back, yellow halter strap",
        portrait="wink, raised eyebrow, grin, small fang, gold hoops, yellow lapels",
        action=("FLIP_FOR_A_DANCE", "wink, tossing chip, yellow vest and shorts, heel raised"),
    ),
    "raphtalia": _look(
        "wavy brown hair, side braids, round animal ears",
        "burgundy dress, cream sleeves, brown stockings, lace-up boots",
        front="smile, laced bodice, neck bow",
        back="smile, striped fur charm",
        portrait="side glance, blush, open smile, small fang, burgundy bow, raised shoulder",
        action=("ROOM_FOR_TWO", "smile, half heart gesture, hand on hip, bent knee"),
    ),
    "asuna-yuuki": _look(
        "high copper ponytail, red bow",
        "white crop top, pleated red skirt, knee socks, white sneakers",
        front="smile, red armbands, cross motifs",
        back="closed smile, gold straps, red armbands",
        portrait="side braids, wink, toothy smile, stud earrings, white choker, gold straps",
        action=("PICK_ME", "smile, offering ping pong paddle, thumbs up, knees bent"),
    ),
    "akame": _look(
        "long black hair, pointed bangs",
        "black halter dress, red belt, dark stockings, black boots",
        front="closed smile, red tie, red cuffs, waist cutouts",
        back="slight smile, open back, hair swept aside",
        portrait="closed smile, red lips, winged eyeliner, silver stud, striped collar, red tie",
        action=("NEXT_SONG", "smile, stepping forward, reaching out, hand in hair, red tie"),
    ),
    "talia-yang": _look(
        "pink bob, looped forelock, pink braid",
        "face mask, cropped black jacket, loose pants, red gloves, silver boots",
        front="direct gaze, open jacket, metallic arms",
        back="side glance, hood down",
        portrait="lowered mask, grin, small fang, blue earrings, metal hair clip, gloved hand",
        action=("FOUND_YOU", "focused gaze, low lunge, arms crossed overhead"),
    ),
    "lucyna-kushinada": _look(
        "asymmetric white bob, rainbow streak, shaved side",
        "white shrug, shorts, purple bodysuit, lilac tights, tall boots",
        front="smile, red eyeliner, hip pouch",
        back="smile, bare shoulders, hip pouch",
        portrait="slight smile, small fang, red eyeliner, purple high collar",
        action=("LEFT_CHANNEL", "smile, leaning forward, offering earbud, crossed legs"),
    ),
    "yupi": _look(
        "short blonde hair, teal tips, pink visor",
        "violet top, purple skirt, pink belt, sneakers",
        front="smile, cheek stars, dangling earrings, hip pouch",
        back="smile, thin straps, hip pouch",
        portrait="grin, small fang, black cheek stars, long earrings, purple choker",
        action=("DOUBLE_TAKE", "wink, grin, phone selfie, peace sign, one leg raised"),
    ),
    "rosetta-morph-b": _look(
        "red bob, single braid, navy headband",
        "white jacket, black pleated skirt, knee socks, loafers",
        front="smile, head tilt, gold bow, black lapels",
        back="grin, teal hair ties, black collar",
        portrait="raised eyebrow, grin, small fang, teal hair tie, black lapels, gold bow",
        action=("COME_CLOSER", "wink, smile, beckoning, tugging gold bow, heel raised"),
    ),
    "miorine-rembran": _look(
        "silver bob, long back hair, cowlick",
        "teal jacket, shorts, striped tights, black ankle boots",
        front="smile, red tie, red shoulder tabs",
        back="smile, hair swept aside, black yoke",
        portrait="side glance, smile, small fang, sweeping bangs, black collar, red tie",
        action=("FIRST_PICK", "smile, stepping forward, offering tomato, hand on hip"),
    ),
    "chuatury-panlunch": _look(
        "pink hair, oversized twin buns, curled bangs",
        "pink satin jacket, teal shorts, white sneakers",
        front="grin, raised eyebrow, teal crop top, red tie",
        back="grin, wide collar, striped cuffs",
        portrait="raised eyebrow, grin, small fang, pink collar, black high neck, red tie",
        action=("REMATCH", "grin, wide stance, holding two gold tokens, hand on knee"),
    ),
}


def tags(slug: str, pose: str) -> str:
    """Return tags for an exact filename pair, rejecting unreviewed frames."""
    return _LOOKS[slug][pose]
