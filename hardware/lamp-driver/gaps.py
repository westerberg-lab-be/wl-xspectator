"""The least gap between two nets of the lamp's board, for the program that lays the thin tracks. WELFARE.

KiCad's check judges by lamp-driver.kicad_dru, which was written by hand; this only keeps the router from proposing what that would refuse."""

FEED = {"P1", "N1", "ND", "NL", "N2"}  # the 24 V ahead of limit 2
LEDS = {"VC", "LA1", "LA2", "LB11", "LB12", "LB21", "LB22", "LD1", "LD2"}
REGULATED = {"N3A", "N3B"}
SOURCES = FEED | {"EN", "V5", "V52", "T1", "T2", "P3", "N24"}  # what can drive a row's level past the marks
MARKS = {f"S{n}_4" for n in range(1, 7)} | {m + row for m in ("MT", "MIT", "MIR", "MHT", "MLT", "MHR", "MLR") for row in "12"}  # the line through the units' marks and what is divided from it: volts, too
CHAIN = [["EN", "QA1", "QB1", "QC1", "ON1", "REF"], ["EN", "QA2", "QB2", "QC2", "ON2", "REF2"]]  # Q7, Q9, Q8, Q10 (+ 200) stand between them, then R11


def bridges(a: str, b: str) -> bool:
    """Joined, a and b let a row light with a mark missing (they skip Q7 and Q8) or with one shorted (they skip Q9 and Q10)."""
    for row, other in (CHAIN, CHAIN[::-1]):
        for x, y in ((a, b), (b, a)):
            if y in row[3:] and (x in SOURCES | MARKS or x in other[1:]) or y in row[4:] and x == row[1]:
                return True
    return False


def need(a: str, b: str) -> float:
    """In mm."""
    pair = {a, b}
    if pair & FEED and pair & LEDS:
        return 3.0
    if bridges(a, b):
        return 1.0
    if pair & REGULATED and "N2" in pair:
        return 0.88
    if pair & REGULATED and "VC" in pair:
        return 0.9
    if pair & {"LG", "SRC1", "SRC2"} and pair & {"LB11", "LB12", "LB21", "LB22", "LD1", "LD2"}:
        return 0.9
    if pair & (FEED | LEDS | REGULATED) or pair & {"G1", "G2", "GO1", "GO2"} and pair & SOURCES:
        return 0.6
    return 0.2
