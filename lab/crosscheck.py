"""Optional independent comparison to the buck converter's full-window statistics."""
import hashlib
from pathlib import Path
import pandas as pd
from .core import require

source=Path("data")
export=source/"simulation.csv"
require(hashlib.sha256(export.read_bytes()).hexdigest()=="d8abe5981f5056382c0fbaf01d9353bd811a82d1577cb24fed452e7016a358cd","simulation snapshot changed")
print("Exact replay match",hashlib.sha256(export.read_bytes()).hexdigest())
full=pd.read_csv(source/"steady.csv").query('variant=="A"')
full=full[full.run_id.str.startswith("A_")]  # separate fine_load is a convergence check, absent from the replay
replay=pd.read_csv("outputs/simulation/Conditions.csv")
fields=["run_id","vin_V","iout_A"]
merged=full.merge(replay,on=fields,suffixes=("_full","_replay"),validate="one_to_one")
require(len(merged)==len(full)==len(replay)==9,"nine nominal points")
delta=merged[fields].copy()
delta["mean_difference_uV"]=(merged.mean_V_replay-merged.mean_V_full)*1e6
delta["full_minus_sampled_mV"]=merged.ripple_mVpp-merged.span_mV
print(delta.to_string(index=False))
require(delta.mean_difference_uV.abs().max()<=100,"mean discrepancy > 100 uV")
require(delta.full_minus_sampled_mV.min()>=-1e-6,"sample span > full window plus CSV rounding")
delta.to_csv("outputs/simulation/window-check.csv",index=False)


