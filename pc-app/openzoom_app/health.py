# SPDX-License-Identifier: GPL-3.0-or-later
"""Switch health: what the counts of the keyboard (zd_health.c) say about each key. Counts per key only, never what was typed."""

UNUSED, GOOD, WATCH, WORN = "unused", "good", "watch", "worn"
# What counts is the share, not one bad moment: on a keyboard in good order 10 of 81 keys had typed double once or twice in 38 000 presses.
# Long bounces in the last presses (of 255), and doubles: at least so many, and at least one in so many presses.
MIN_PRESSES = 100
WATCH_RECENT, WATCH_DOUBLES, WATCH_ONE_IN = 64, 3, 500
WORN_RECENT, WORN_DOUBLES, WORN_ONE_IN = 128, 5, 100


def key(cells, raw):
    """One drawn key (it may cover several places in the matrix) from the raw 8 bytes of each: zh_pack in zd_health_core.h."""
    n = [raw.get(tuple(c), bytes(8)) for c in cells]
    k = {"presses": sum(b[0] | b[1] << 8 | b[2] << 16 for b in n), "slow": sum(b[3] | b[4] << 8 for b in n), "doubles": sum(b[5] for b in n),
         "recent": max(b[6] for b in n), "filter": max(b[7] for b in n)}
    d, p, sure = k["doubles"], k["presses"], k["presses"] >= MIN_PRESSES
    if (d >= WORN_DOUBLES and d * WORN_ONE_IN >= p) or (sure and k["recent"] >= WORN_RECENT):
        k["state"] = WORN
    elif (d >= WATCH_DOUBLES and d * WATCH_ONE_IN >= p) or (sure and k["recent"] >= WATCH_RECENT):
        k["state"] = WATCH
    else:
        k["state"] = GOOD if k["presses"] else UNUSED
    return k


def count(n):
    return "{:,}".format(n).replace(",", " ")


def describe(name, k):
    if k["state"] == UNUSED:
        return "%s: never pressed since counting began." % name
    s = "%s: %s press%s" % (name, count(k["presses"]), "" if k["presses"] == 1 else "es")
    if k["doubles"]:
        s += ", typed double %d time%s" % (k["doubles"], "" if k["doubles"] == 1 else "s")
    s += ", long bounce in %d %% of the last presses." % round(k["recent"] * 100 / 255)
    if k["filter"]:
        s += " The keyboard now filters it (%d ms on the release, none on the press)." % k["filter"]
    return s + {GOOD: " The switch is fine: that happens now and then." if k["doubles"] else " The switch is fine.", WATCH: " The contact is getting dirty or worn: keep an eye on it.",
                WORN: " The contact often breaks while the key is down: clean or replace this switch."}[k["state"]]
