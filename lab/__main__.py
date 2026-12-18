import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
import pandas as pd
from .core import generate, rules, read, validate, analyze, require


def main():
    p=argparse.ArgumentParser(description="Offline rail data pipeline, no real instrument access")
    p.add_argument("action",choices=["generate","import","validate","analyze","report"])
    p.add_argument("input",type=Path)
    p.add_argument("--config",type=Path,default=Path("config/rules.json"))
    p.add_argument("--out", type=Path,default=Path("outputs/work"))
    a=p.parse_args()
    c=rules(a.config)
    if a.action=="generate":
        generated=generate(c).to_csv(index=False,lineterminator="\n").encode("utf-8")
        if a.input.exists():
            require(a.input.read_bytes()==generated,"existing raw file differs, choose another path")
        else:
            a.input.parent.mkdir(parents=True,exist_ok=True)
            a.input.write_bytes(generated)
        print("SYNTHETIC",a.input)
        return
    raw=read(a.input)
    source=raw.source.iat[0]
    digest=hashlib.sha256(a.input.read_bytes()).hexdigest()
    print(source.upper(),len(raw),"rows",a.input,digest)
    if a.action=="import":
        a.out.mkdir(parents=True,exist_ok=True)
        raw.to_csv(a.out/"normalized.csv",index=False)
        return
    if a.action=="validate":
        validate(raw,c)
        print("Schema and sample plan valid")
        return
    tables=analyze(raw,c)
    a.out.mkdir(parents=True,exist_ok=True)
    results={"source":source,"sha256":digest,"rules":c}
    for name,df in tables.items():
        df.to_csv(a.out/(name+".csv"),index=False)
        results[name]=df.to_dict(orient="records")
    if source=="synthetic":
        pairs=tables["Pairs"].query('dut=="A" and attempt==1')
        results["agreement_A"]={"r":pairs.DMM.corr(pairs.ADC),"mean_ADC_minus_DMM_mV":pairs.diff_mV.mean()}
    (a.out/"results.json").write_text(json.dumps(results,indent=2,allow_nan=False),encoding="utf-8")
    print(tables["Summary"].to_string(index=False))
    if a.action=="report":
        from .reporting import report
        report(tables,a.out,c,source,digest)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, pd.errors.ParserError, csv.Error) as exc:
        print("REJECTED",exc,file=sys.stderr)
        sys.exit(2)


