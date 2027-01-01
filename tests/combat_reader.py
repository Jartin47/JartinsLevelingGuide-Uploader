"""What a record of combat numbers has to be, for the tests: it is read back here, row by row, and refused whole
when anything in it is not a number, a class word or a "-".

A record is one answer to the form, beside the quest data's codes:
    JLG1.c0bba7.<checksum>.<length>.<rows>
rows joined with "_", the fields of a row with ".". The rows are described at ROWS below. The guide's author reads
the records that players send with a tool of his own, which holds the same rules; the tests of that tool check that
the two agree.
"""
import re

MODULUS = 16777213
CLASSES = ("WARRIOR", "PALADIN", "HUNTER", "ROGUE", "PRIEST", "SHAMAN", "MAGE", "WARLOCK", "DRUID", "OTHER")
MARK = "JLG1.c0bba7."
FIND = re.compile(r"JLG1\.c0bba7\.([0-9a-f]{6})\.(\d{1,5})\.([A-Z0-9._-]{1,32000})")

# the 24 fields of a blow row (M and T), in their order
BLOW = ("hits", "crits", "glancing", "crushing", "miss", "dodge", "parry", "block", "resist", "absorb", "other", "damage", "min", "max",
        "crit_damage", "crit_min", "crit_max", "before_armor", "crit_before_armor", "overkill", "blocked_hits", "blocked", "resisted", "absorbed")
FIGHTS = ("alone", "alone_s", "group", "group_s", "longest_s", "rests", "rest_s", "others")
SELF = ("looks", "attack_power", "spell_power", "armor", "health", "item_level", "deaths")
HEAL = ("heals", "crits", "amount", "too_much", "min", "max")
FOE = ("killed", "health", "armor", "power")
GROUP = ("players", "damage", "hits", "crits", "misses", "healing", "taken", "deaths")
#   what a field may be: a lowest and a highest number, or words
SPELL, NPC, LEVEL, BIG = (0, 99999999), (0, 9999999), (0, 255), (0, 999999999999)
ROWS = {
    "P": [(1, 100), (1, 100), (100, 99999), (1, 255)],                      # part, of how many, program, the log's version
    "D": [(20260901, 20991231), "place", CLASSES],                         # day, continent or dungeon, class of the player
    "F": [BIG] * len(FIGHTS),
    "A": [BIG] * len(SELF),
    "C": [(0, 1), SPELL, BIG],                                              # self or pet, spell, casts
    "M": [(0, 1), SPELL, (0, 4), LEVEL] + [BIG] * len(BLOW),                # self or pet, spell, kind, the creature's level
    "T": [NPC, LEVEL, SPELL, (0, 4)] + [BIG] * len(BLOW),                   # creature, its level, spell, kind
    "H": [(0, 1), SPELL, (0, 1)] + [BIG] * len(HEAL),
    "N": [NPC, LEVEL] + [BIG] * len(FOE),
    "O": [CLASSES + ("PET",)] + [BIG] * len(GROUP),
}
NUMBER = re.compile(r"\d{1,12}")


def checksum(text):
    h = 5381
    for b in text.encode("ascii"):
        h = (h * 33 + b) % MODULUS
    return "%06x" % h


def parse_row(row):
    """(letter, fields), numbers as int, or None: every field has to be what ROWS says and nothing else."""
    f = row.split(".")
    rule = ROWS.get(f[0])
    if not rule or len(f) != len(rule) + 1:
        return None
    out = []
    for value, want in zip(f[1:], rule):
        if want == "place" and value == "-":
            out.append(None)
            continue
        if want and isinstance(want[0], str) and want != "place":
            if value not in want:
                return None
            out.append(value)
            continue
        if not NUMBER.fullmatch(value) or (len(value) > 1 and value[0] == "0"):
            return None
        lo, hi = (0, 99999) if want == "place" else want
        if not lo <= int(value) <= hi:
            return None
        out.append(int(value))
    return f[0], out


def read_record(code):
    """(rows, None), or (None, why)."""
    m = FIND.fullmatch(code)
    if not m:
        return None, "not a record"
    if len(m.group(3)) != int(m.group(2)):
        return None, "cut short"
    if checksum(m.group(3)) != m.group(1):
        return None, "damaged (checksum)"
    rows = [parse_row(r) for r in m.group(3).split("_")]
    if None in rows:
        return None, "a row that is not on the list"
    letters = "".join(r[0] for r in rows)
    if not re.fullmatch(r"P(D[FACMTHNO]+)+", letters):
        return None, "rows in the wrong order"
    if rows[0][1][0] > rows[0][1][1]:
        return None, "part number"
    for k, f in rows:   # numbers that cannot be
        if k in "MT":
            b = dict(zip(BLOW, f[4:]))
            if b["min"] > b["max"] or b["crit_min"] > b["crit_max"] or b["glancing"] + b["crushing"] > b["hits"] + b["crits"] \
                    or b["damage"] < b["max"] or b["crit_damage"] < b["crit_max"]:
                return None, "numbers that contradict each other"
    return rows, None
