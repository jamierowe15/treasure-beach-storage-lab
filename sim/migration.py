# SPDX-License-Identifier: MIT
"""TDMF (volume-level) and zDMF (data-set-level) migration simulators.

TDMF: copy an online source volume to a new-array target while the
application keeps writing. Changed tracks are tracked in a bitmap and
re-copied in shrinking passes; when the delta is small, I/O is quiesced for
a moment, the last tracks are copied, the volumes are swapped (the target
takes over the source's device address) and every track is verified.

zDMF: move individual data sets to new volumes while they stay open,
consolidating extents on the way, then redirect I/O to the new copy.
"""
import hashlib
import random
from common import Lab

TRACKS = 3_000


def tdmf(lab, rnd):
    src = [hashlib.md5(f"t{i}".encode()).hexdigest() for i in range(TRACKS)]
    tgt = [None] * TRACKS
    dirty = set(range(TRACKS))
    passes, writes_during = 0, 0
    while True:
        passes += 1
        copy_now, dirty = dirty, set()
        for t in copy_now:
            tgt[t] = src[t]
        # application keeps writing during the pass; fewer writes as passes get shorter
        nwrites = max(3, int(len(copy_now) * 0.08))
        for _ in range(nwrites):
            t = rnd.randrange(TRACKS)
            src[t] = hashlib.md5(f"{t}-{rnd.random()}".encode()).hexdigest()
            dirty.add(t)
            writes_during += 1
        lab.log(f"  TDMF pass {passes}: copied {len(copy_now):5} tracks, {len(dirty):4} changed during the pass")
        if len(dirty) <= 25 or passes >= 12:
            break
    lab.log(f"  QUIESCE I/O, copy the final {len(dirty)} tracks, SWAP device addresses, RESUME I/O")
    for t in dirty:
        tgt[t] = src[t]
    mismatched = sum(a != b for a, b in zip(src, tgt))
    lab.log(f"  VERIFY: {TRACKS - mismatched}/{TRACKS} tracks identical")
    return passes, writes_during, mismatched, len(dirty)


def zdmf(lab, rnd):
    datasets = [dict(name=f"PROD.PAY.HIST{i:02d}", extents=rnd.randint(6, 16),
                     tracks=rnd.randint(150, 600)) for i in range(6)]
    results = []
    for d in datasets:
        data = [rnd.random() for _ in range(d["tracks"])]
        new = list(data)                      # copy while open
        upd = rnd.randrange(d["tracks"])      # one update arrives mid-copy, mirrored
        data[upd] = new[upd] = -1.0
        new_ext = 1 if d["tracks"] < 400 else 2
        results.append((d["name"], d["extents"], new_ext, data == new))
        lab.log(f"  zDMF {d['name']}: {d['tracks']} tracks, extents {d['extents']} -> {new_ext}, "
                f"{'in sync' if data == new else 'OUT OF SYNC'}, I/O redirected to new copy")
    return results


def run(out, seed=11):
    lab = Lab(out, "migration_tdmf_zdmf")
    rnd = random.Random(seed)
    lab.log("TDMF volume migration PRD004 (old array 3390-27) -> NEW004 (new array), application online")
    passes, w, bad, final = tdmf(lab, rnd)
    lab.check("sim.tdmf_converge", "TDMF copy passes shrink until the remaining delta is small",
              final <= 25, f"{passes} passes, {w} application writes absorbed, {final} tracks at swap")
    lab.check("sim.tdmf_verify", "After the swap every track on the target matches the source", bad == 0,
              f"{TRACKS} tracks verified, {bad} mismatches")
    lab.log("\nzDMF data set migration with extent consolidation")
    res = zdmf(lab, rnd)
    lab.check("sim.zdmf", "zDMF moves open data sets, consolidates extents and keeps them in sync",
              all(r[3] and r[2] < r[1] for r in res),
              f"{len(res)} data sets, extents {sum(r[1] for r in res)} -> {sum(r[2] for r in res)}")
    return lab.save()
