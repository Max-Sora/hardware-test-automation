"""Validation, generation and analysis, independent of the VISA transport."""
from pathlib import Path
from decimal import Decimal as D
import json
import csv
import numpy as np
import pandas as pd
from scipy.stats import linregress

BASE = "run_id sample_id vin_V vout_V iout_A time_s source".split()
EXTRA = "dut method attempt instrument range_V point unit calibration status".split()
LEVELS = ["PASS", "REVIEW", "FAIL"]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def rules(path=Path("config/rules.json")):
    c = json.loads(Path(path).read_text(encoding="utf-8"))
    require(c["missing"] == "reject", "missing policy must be reject")
    require(0 < c["low_V"] <= c["nominal_V"] <= c["high_V"], "invalid limits")
    require(0 <= 2*c["expanded_U_V"] < c["high_V"]-c["low_V"], "invalid guard")
    require(c["warmup_s"] >= 0 and c["repeats"] >= 5 and c["sim_points"] >= 2, "sample plan")
    require(all(isinstance(c[k], int) for k in ["repeats", "max_retests", "sim_points"]), "integer plan")
    require(0 <= c["max_retests"] <= 1 and set(c["retest_on"]) <= {"FAIL","REVIEW"}, "retest rule")
    for k in ("drift_span_mV", "outlier_mV", "offset_limit_mV"):
        require(c[k] > 0, k)
    return c


def generate(c):
    """One intentionally biased DUT, one intermittent failure and one borderline DUT."""
    rng = np.random.default_rng(c["seed"])
    rows = []
    for dut in c["synthetic_duts"]:
        attempts = 2 if dut == "B" and c["max_retests"] else 1
        for attempt in range(1, attempts+1):
            for j, load in enumerate(c["loads_A"]):
                for rep in range(1, c["repeats"]+1):
                    t = c["warmup_s"] + (attempt-1)*max(100, 4*c["repeats"]) + j*max(20,c["repeats"]) + rep
                    base = 5.04 - .08*load + rng.normal(0, .0005)
                    if dut == "C" and j == 2:
                        base = 4.851
                    for method in ["DMM", "ADC"]:
                        v = base
                        if method == "ADC":
                            v += .012 if dut == "A" else rng.normal(.0005, .0002)
                        if dut == "B" and j == 2 and rep == 3 and attempt == 1 and method == "ADC":
                            v = 4.810
                        rows.append([f"{dut}-{attempt}-{j+1}", rep, 12., round(v, 4), load, t,
                                     "synthetic", dut, method, attempt, "MOCK-"+method,
                                     10., "LOAD", "V", "UNTRIMMED", "OK"])
    return pd.DataFrame(rows, columns=BASE+EXTRA)


def read(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        rows = csv.reader(fh, strict=True)
        header = next(rows, [])
        require(len(set(header)) == len(header), "duplicate column")
        for idx,row in enumerate(rows,2):
            require(len(row)==len(header), f"row width at {idx}")
    r = pd.read_csv(path, dtype=str, keep_default_na=False, index_col=False)
    require(set(r.columns) in (set(BASE), set(BASE+EXTRA)), "schema or units")
    require(len(r) and r.source.nunique()==1, "empty or mixed sources")
    if set(r.columns) == set(BASE):
        require(r.source.eq("simulation").all(), "seven-column input must be simulation")
        for k,v in zip(EXTRA, ["MODEL", "SPICE", 1, "NUMERICAL", 0., "LOAD", "V", "N/A", "OK"]):
            r[k] = v
    else:
        require(r.source.eq("synthetic").all(), "unsupported source")
    for k in "sample_id vin_V vout_V iout_A time_s attempt range_V".split():
        r[k] = pd.to_numeric(r[k], errors="raise")
    return r[BASE+EXTRA]


def validate(r, c):
    require(len(r) and r.source.nunique()==1, "empty or mixed sources")
    require(r.status.eq("OK").all(), "timeout or instrument error")
    require(r.unit.eq("V").all(), "voltage unit")
    require(r.run_id.str.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.:+-]*").all(), "run_id")
    require(r.point.eq("LOAD").all(), "probe")
    require(not r.isna().any().any() and np.isfinite(r.select_dtypes("number")).all().all(), "missing or non-finite")
    require(not r.duplicated(["run_id","sample_id","method"]).any(), "duplicate")
    sim = r.source.iat[0] == "simulation"
    if sim:
        expected = {("MODEL", v, i) for v in c["sim_inputs_V"] for i in c["loads_A"]}
        methods, n = {"SPICE"}, c["sim_points"]
    else:
        require(r.source.eq("synthetic").all(), "unsupported source")
        expected = {(d,12.,i) for d in c["synthetic_duts"] for i in c["loads_A"]}
        methods, n = {"DMM","ADC"}, c["repeats"]
        require(r.instrument.eq("MOCK-"+r.method).all() and r.calibration.eq("UNTRIMMED").all(), "metadata")
        require(r.range_V.eq(10).all() and r.vout_V.abs().le(r.range_V).all(), "range")
        require(r.time_s.ge(c["warmup_s"]).all(), "warmup")
    require(r.time_s.ge(0).all(), "negative time")
    require(r.attempt.isin([1] if sim else range(1,2+c["max_retests"])).all(), "attempt")
    first = r[r.attempt==1]
    key = ["dut","vin_V","iout_A"]
    require(set(first[key].itertuples(index=False,name=None)) == expected, "missing or extra condition")
    require(r.groupby(key+["attempt"]).run_id.nunique().eq(1).all(), "split condition")
    for dut, block in r.groupby("dut"):
        if block.attempt.max()>1:
            require(block[block.attempt==2].time_s.min()>block[block.attempt==1].time_s.max(),"retest order")
    for (dut,attempt), block in r.groupby(["dut","attempt"]):
        require(set(block[key].itertuples(index=False,name=None)) == {x for x in expected if x[0]==dut},
                "incomplete load sweep")
    for run,g in r.groupby("run_id"):
        require(len(g[key+["attempt"]].drop_duplicates()) == 1, run+" mixed")
        require(set(g.method)==methods and len(g)==n*len(methods), run+" missing rows")
        require(set(g.sample_id)==set(range(1,n+1)), run+" sample_id")
        paired = g.pivot(index="sample_id", columns="method", values="time_s")
        require(paired.nunique(axis=1).eq(1).all() and paired.diff().iloc[1:].gt(0).all().all(), run+" timing")
    return r


def decide(v, c, sim=False):
    value, lo, hi = (D(str(x)) for x in (v,c["low_V"],c["high_V"]))
    u = D("0") if sim else D(str(c["expanded_U_V"]))
    if value < lo or value > hi:
        return "FAIL"
    return "REVIEW" if value-u < lo or value+u > hi else "PASS"


def worst(s):
    return max(s, key=LEVELS.index)


def analyze(r, c):
    validate(r, c)
    sim = r.source.iat[0] == "simulation"
    obs = r.assign(error_mV=(r.vout_V-c["nominal_V"])*1000,
                   decision=r.vout_V.map(lambda x: decide(x,c,sim)))
    groups, pairs = [], []
    for run, g in obs.groupby("run_id", sort=False):
        g = g.sort_values("sample_id")
        delta = 0
        if not sim:
            p = g.pivot(index="sample_id", columns="method", values="vout_V")
            p["diff_mV"] = (p.ADC-p.DMM)*1000
            p["pair_mean_V"] = (p.ADC+p.DMM)/2
            delta = abs(p.diff_mV.mean())
            pairs.append(p.reset_index().assign(run_id=run, dut=g.dut.iat[0], attempt=g.attempt.iat[0],
                                                iout_A=g.iout_A.iat[0]))
        for method, m in g.groupby("method"):
            y = m.vout_V
            flags = []
            slope = linregress(m.time_s, y).slope
            if not sim:
                if delta > c["offset_limit_mV"] + 1e-9:
                    flags.append("pair offset")
                if abs(slope) * np.ptp(m.time_s) * 1000 > c["drift_span_mV"] + 1e-9:
                    flags.append("drift")
                if (y-y.median()).abs().max()*1000 > c["outlier_mV"] + 1e-9:
                    flags.append("outlier")
            d = worst(m.decision)
            if flags and d == "PASS":
                d = "REVIEW"
            groups.append(dict(run_id=run,method=method,decision=d,flags=", ".join(flags) or "none",
                               dut=m.dut.iat[0],attempt=m.attempt.iat[0],vin_V=m.vin_V.iat[0],
                               iout_A=m.iout_A.iat[0],n=len(m),mean_V=y.mean(),sd_mV=y.std(ddof=1)*1000,
                               bias_mV=m.error_mV.mean(),min_V=y.min(),max_V=y.max(),
                               span_mV=(y.max()-y.min())*1000,slope_mV_s=slope*1000))
    groups = pd.DataFrame(groups)
    if sim:
        # Subsampled switching phases alias into low frequencies. Do not report a drift.
        groups = groups.drop(columns="slope_mV_s")
    history = groups.groupby(["dut","attempt"], as_index=False).decision.agg(worst)
    tasks = []
    for dut, block in history.groupby("dut"):
        initial, latest = block.decision.iat[0], block.decision.iat[-1]
        allowed = initial in c["retest_on"] and c["max_retests"] and not sim
        if len(block)>1:
            require(allowed, "unauthorized retest")
            action = "Retest complete. Investigate initial failure."
        elif allowed:
            action = "Check fixture and repeat all loads once."
        elif initial != "PASS":
            action = "Investigate. No automatic retest."
        else:
            action = "None"
        tasks.append([dut,initial,latest,len(block)-1,action])
    summary = pd.DataFrame(tasks,columns=["dut","initial","latest","retests","action"])
    return {"Summary":summary, "Retest":summary[summary.action!="None"], "Conditions":groups,
            "Readings":obs, **({"Pairs":pd.concat(pairs, ignore_index=True)} if pairs else {})}





