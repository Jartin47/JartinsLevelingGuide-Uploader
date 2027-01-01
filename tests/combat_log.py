"""A made-up combat log whose right counts are known, for the tests of the program that counts them.
Every name, realm and id in here is invented."""
import collections, datetime

ME, MATE, TANK, STRANGER, FOE = ("Player-73918-0ABCDEF1", "Player-73918-0ABCDEF2", "Player-73918-0ABCDEF3", "Player-73919-0ABCDEF4", "Player-73919-0ABCDEF5")
PET, TOTEM, MATEPET = "Pet-0-73918-2970-77-1860-0105ABCDEF", "Creature-0-73918-2970-77-2523-0006ABCDEF", "Pet-0-73918-2970-77-417-0107ABCDEF"
WOLF, BOSS, NAMED = ("Creature-0-73918-2970-77-3914-0008ABCDEF", "Creature-0-73918-2970-77-4275-0009ABCDEF", "Creature-0-73918-2970-77-3914-000AABCDEF")
NAMES = {ME: "Testplayer-Testrealm-US", MATE: "\u00dcn\u00efc\u00f6de-O'Testrealm", TANK: "Tankname-Testrealm", STRANGER: "Strangername-Otherrealm",
         FOE: "Enemyname-Otherrealm", PET: "Fluffy Petname", TOTEM: "Totemname IV", MATEPET: "Imp\u00e9name", WOLF: 'Old "Grim", the Testplayer',
         BOSS: "Boss Name, 0x511", NAMED: "Testplayer"}
FLAGS = {ME: "0x511", MATE: "0x512", TANK: "0x10512", STRANGER: "0x518", FOE: "0x548", PET: "0x1111", TOTEM: "0x2111", MATEPET: "0x1112",
         WOLF: "0xa48", BOSS: "0x10a48", NAMED: "0xa28"}
# what must never come out: names, realms, ids and the words of the log itself
SECRET = ("Testplayer", "Testrealm", "\u00dcn\u00efc", "nic\u00f6de", "Tankname", "Strangername", "Otherrealm", "Enemyname", "Petname", "Fluffy", "Totemname", "name",
          "Grim", "Boss", "Spellword", "Zoneword", "Player-", "Creature-", "Pet-0", "0ABCDEF", "ABCDEF", "73918", "73919", "COMBAT_LOG", "SWING_", "SPELL_", "0x5", "WoWCombatLog", "WTF")
SHAMAN, WARRIOR = 17364, 78   # spells only one class has
MISS = ("MISS", "DODGE", "PARRY", "BLOCK", "RESIST", "ABSORB")


class Log:
    """Writes a log line by line and keeps the right counts beside it (they are made from the calls, not from the lines)."""
    def __init__(self, start=None, advanced=True, version=22, project=18, first=True):
        self.t = start or datetime.datetime(2026, 12, 30, 19)   # never the PC's clock: a log then crosses midnight on some runs only
        self.day = self.t.strftime("%Y%m%d")
        self.advanced, self.lines = advanced, []
        self.rows = collections.defaultdict(lambda: [0] * 24)
        self.casts, self.heals, self.killed, self.group = collections.Counter(), collections.defaultdict(lambda: [0] * 6), collections.Counter(), collections.defaultdict(lambda: [0] * 7)
        self.place, self.levels, self.fought = "-", {WOLF: 21, BOSS: 23, NAMED: 21}, set()
        if first:
            self.line("COMBAT_LOG_VERSION,%d,ADVANCED_LOG_ENABLED,%d,BUILD_VERSION,1.60.1,PROJECT_ID,%d" % (version, int(advanced), project))

    def line(self, text):
        self.lines.append("%d/%d/%d %s.%03d-8  %s\r\n" % (self.t.month, self.t.day, self.t.year, self.t.strftime("%H:%M:%S"), self.t.microsecond // 1000, text))

    def wait(self, s):
        self.t += datetime.timedelta(seconds=s)

    def zone(self, place):
        self.place = str(place)
        self.line('ZONE_CHANGE,%d,"Zoneword, the old",1' % place)

    def units(self, a, b):
        q = lambda g: "%s,%s,%s,0x80000000" % (g, '"' + NAMES[g] + '"' if g in NAMES else "nil", FLAGS.get(g, "0x80000000"))
        return q(a) + "," + q(b)

    def adv(self, g):
        if not self.advanced:
            return ""
        level = self.levels.get(g, 34)
        return "%s,0000000000000000,900,%d,%d,20,%d,0,0,0,1|0,5,1000,0,-1.50,22.75,0,1.2500,%d," % (g, 1200 if g in self.levels else 1500, 300, 700, level)

    def row(self, a, b, spell, kind):
        who = {ME: 0, PET: 1, TOTEM: 1}
        level = self.levels if self.advanced else {}
        if a in who and b in self.levels:
            return self.rows[("M", who[a], spell, kind, level.get(b, 0))]
        if b == ME and a in self.levels:
            return self.rows[("T", int(a.split("-")[5]), level.get(a, 0), spell, kind)]
        return None

    def hit(self, a, b, n, spell=0, event="SPELL_DAMAGE", crit=False, glancing=False, crushing=False, over=-1, resisted=0, blocked=0, absorbed=0, before=None):
        before = n if before is None else before
        kind = {"SPELL_PERIODIC_DAMAGE": 1, "RANGE_DAMAGE": 2, "DAMAGE_SHIELD": 3}.get(event, 0) if spell else 0
        f = lambda x: "1" if x else "nil"
        tail = "%d,%d,%d,1,%d,%d,%d,%s,%s,%s" % (n, before, over, resisted, blocked, absorbed, f(crit), f(glancing), f(crushing))
        if spell:
            self.line('%s,%s,%d,"Spellword %d",0x1,%s%s,ST' % (event, self.units(a, b), spell, spell, self.adv(b), tail))
        else:
            self.line("SWING_DAMAGE,%s,%s%s" % (self.units(a, b), self.adv(a), tail))
            self.line("SWING_DAMAGE_LANDED,%s,%s%s" % (self.units(a, b), self.adv(b), tail))
        r = self.row(a, b, spell, kind)
        ours = (ME, PET, TOTEM, MATE, TANK, MATEPET)
        if a in ours and b in self.levels:
            self.fought.add(b)
        if a in (MATE, TANK, MATEPET) and b in self.levels:
            g = self.group["PET" if a == MATEPET else a]
            g[0] += n; g[2 if crit else 1] += 1
        if b in (MATE, TANK) and a in self.levels:
            self.group[b][5] += n
        if r is None:
            return
        i = 14 if crit else 11
        r[1 if crit else 0] += 1; r[2] += glancing; r[3] += crushing; r[i] += n; r[18 if crit else 17] += before
        r[19] += max(0, over); r[20] += blocked > 0; r[21] += blocked; r[22] += max(0, resisted); r[23] += absorbed
        if not (glancing or crushing or blocked or resisted > 0 or absorbed):
            r[i + 1] = min(r[i + 1] or n, n); r[i + 2] = max(r[i + 2], n)

    def miss(self, a, b, how, spell=0, event="SPELL_MISSED", off=False, absorbed=0):
        kind = {"SPELL_PERIODIC_MISSED": 1, "RANGE_MISSED": 2, "DAMAGE_SHIELD_MISSED": 3}.get(event, 0) if spell else 4 if off else 0
        end = "%s,%s%s" % (how, "1" if off else "nil", ",%d,%d,nil" % (absorbed, absorbed) if absorbed else "")
        self.line(('%s,%s,%d,"Spellword",0x1,%s,ST' % (event, self.units(a, b), spell, end)) if spell else "SWING_MISSED,%s,%s" % (self.units(a, b), end))
        r = self.row(a, b, spell, kind)
        if r is not None:
            r[4 + MISS.index(how) if how in MISS else 10] += 1
            r[23] += absorbed
        if a in (MATE, TANK, MATEPET) and b in self.levels:
            self.group["PET" if a == MATEPET else a][3] += 1

    def cast(self, a, b, spell):
        self.line('SPELL_CAST_SUCCESS,%s,%d,"Spellword, (Rank 2)",0x8,%s' % (self.units(a, b), spell, self.adv(a)[:-1]))
        if a in (ME, PET, TOTEM):
            self.casts[(int(a != ME), spell)] += 1

    def heal(self, a, b, n, spell, over=0, crit=False, event="SPELL_HEAL"):
        self.line('%s,%s,%d,"Spellword",0x8,%s%d,%d,%d,0,%s' % (event, self.units(a, b), spell, self.adv(b), n, n, over, "1" if crit else "nil"))
        if a in (ME, PET, TOTEM):
            r = self.heals[(int(a != ME), spell, int("PERIODIC" in event))]
            r[int(crit)] += 1; r[2] += n; r[3] += over
            if not crit:
                r[4] = min(r[4] or n, n); r[5] = max(r[5], n)
        elif a in (MATE, TANK):
            self.group[a][4] += n - over

    def die(self, g):
        self.line("UNIT_DIED,0000000000000000,nil,0x80000000,0x80000000,%s,\"%s\",%s,0x80000000,0" % (g, NAMES[g], FLAGS[g]))
        if g in self.fought:
            self.fought.discard(g)
            self.killed[(int(g.split("-")[5]), self.levels[g] if self.advanced else 0)] += 1

    def noise(self):   # what has to be passed over
        self.line('COMBATANT_INFO,%s,0,12,34,[(73918,1,2)],(0,0,0,0),[(1,2,(),(),())],[]' % ME)
        self.line('SPELL_AURA_APPLIED,%s,324,"Spellword",0x8,BUFF' % self.units(ME, ME))
        self.line("SWING_DAMAGE_LANDED,%s,broken" % self.units(ME, WOLF))
        self.line('EMOTE,%s,"%s",%s,"%s",says a chat word to Testplayer' % (WOLF, NAMES[WOLF], ME, NAMES[ME]))
        self.hit(STRANGER, WOLF, 999, 116)
        self.hit(ME, FOE, 998, SHAMAN)      # a duel or a battleground is not counted
        self.hit(FOE, ME, 997)
        self.cast(STRANGER, ME, 116)
        self.lines.append("not a line of a log at all\r\n")

    def fight(self, scale=1):
        """One fight of ten seconds in which everything happens."""
        for i in range(3):
            self.cast(ME, WOLF, SHAMAN); self.cast(MATE, BOSS, WARRIOR); self.wait(0.5)
        self.hit(ME, WOLF, 50 * scale, before=61 * scale); self.hit(ME, WOLF, 57 * scale, before=70 * scale); self.hit(ME, WOLF, 120 * scale, crit=True, before=66 * scale)
        self.hit(ME, WOLF, 31, glancing=True, before=55); self.hit(ME, BOSS, 40, blocked=9, before=60); self.hit(ME, BOSS, 80, SHAMAN, before=100)
        self.hit(ME, NAMED, 200, 8050, event="SPELL_PERIODIC_DAMAGE", resisted=25); self.hit(ME, NAMED, 70, 5019, event="RANGE_DAMAGE", over=12); self.hit(ME, BOSS, 13, 324, event="DAMAGE_SHIELD", absorbed=4)
        self.wait(1)
        for how in MISS + ("IMMUNE", "EVADE"):
            self.miss(ME, WOLF, how, absorbed=11 if how == "ABSORB" else 0)
            self.miss(ME, BOSS, how, SHAMAN, absorbed=7 if how == "ABSORB" else 0)
        self.miss(ME, WOLF, "DODGE", off=True); self.miss(ME, WOLF, "MISS", 5019, event="RANGE_MISSED"); self.miss(BOSS, ME, "PARRY"); self.miss(BOSS, ME, "RESIST", 9672)
        self.hit(PET, WOLF, 22); self.hit(PET, WOLF, 44, 17253, crit=True); self.cast(PET, WOLF, 17253); self.hit(TOTEM, BOSS, 15, 3606); self.cast(TOTEM, BOSS, 3606)
        self.hit(MATE, BOSS, 300, WARRIOR, crit=True); self.hit(MATE, BOSS, 150); self.miss(MATE, BOSS, "MISS"); self.hit(MATEPET, BOSS, 19); self.hit(TANK, BOSS, 77)
        self.hit(BOSS, ME, 90, before=140); self.hit(BOSS, ME, 160, crushing=True, before=139); self.hit(BOSS, ME, 210, crit=True, before=141); self.hit(BOSS, ME, 33, 9672, absorbed=20); self.hit(WOLF, TANK, 65); self.hit(WOLF, MATEPET, 5)
        self.wait(7.5 - 1)   # over six seconds with no blow, but healing: that ends the fight
        self.heal(ME, ME, 400, 331, over=150); self.heal(ME, TANK, 820, 331, crit=True); self.heal(ME, MATE, 45, 408, event="SPELL_PERIODIC_HEAL"); self.heal(MATE, ME, 60, 746, over=10)
        self.die(WOLF); self.die(NAMED)

    def text(self):
        return "".join(self.lines)


def totals(reader, codes):
    """What the records say, as the log's own counts are kept."""
    rows, casts, heals, killed, group, fights, self_, days = collections.defaultdict(lambda: [0] * 24), collections.Counter(), collections.defaultdict(lambda: [0] * 6), collections.Counter(), {}, [0] * 8, [0] * 7, set()

    def add(into, v, small, large):
        for i, x in enumerate(v):
            into[i] = (min(into[i] or x, x or into[i]) if i in small else max(into[i], x) if i in large else into[i] + x)
    for code in codes:
        got, why = reader.read_record(code)
        assert got, "a record the reading side refuses: %s" % why
        for k, f in got:
            if k == "D": days.add(tuple(f))
            elif k in "MT": add(rows[(k,) + tuple(f[:4])], f[4:], (12, 15), (13, 16))
            elif k == "C": casts[(f[0], f[1])] += f[2]
            elif k == "H": add(heals[tuple(f[:3])], f[3:], (4,), (5,))
            elif k == "N": killed[(f[0], f[1])] += f[2]
            elif k == "F": add(fights, f, (), (4, 7))
            elif k == "A": add(self_, f, (), (4, 5))
            elif k == "O": add(group.setdefault(f[0], [0] * 8), f[1:], (), (0,))
    return rows, casts, heals, killed, group, fights, self_, days


def same(reader, codes, *logs):
    """The records hold exactly what these logs' own counts say."""
    rows, casts, heals, killed, group, fights, self_, days = totals(reader, codes)
    want = collections.defaultdict(lambda: [0] * 24)
    for log in logs:
        for k, v in log.rows.items():
            w = want[k]
            for i, x in enumerate(v):
                w[i] = (min(w[i] or x, x or w[i]) if i in (12, 15) else max(w[i], x) if i in (13, 16) else w[i] + x)
    assert set(rows) == set(want), "rows: too many %s, missing %s" % (sorted(set(rows) - set(want))[:5], sorted(set(want) - set(rows))[:5])
    for k in want:
        assert rows[k] == want[k], "%s:\nsent %s\nlog  %s" % (k, rows[k], want[k])
    assert casts == sum((l.casts for l in logs), collections.Counter()), "casts: %s" % casts
    dead = sum((l.killed for l in logs), collections.Counter())
    assert +killed == dead, "killed: %s, not %s" % (+killed, dead)
    for n in range(4):
        assert sum(h[n] for h in heals.values()) == sum(h[n] for l in logs for h in l.heals.values()), "healing"
    for who, cls in ((MATE, "WARRIOR"), (TANK, "OTHER"), ("PET", "PET")):
        w = [sum(l.group[who][i] for l in logs) for i in range(7)]
        if any(w):
            assert group.get(cls, [0] * 8)[1:] == w, "%s: %s, not %s" % (cls, group.get(cls), w)
    return fights, self_, days
