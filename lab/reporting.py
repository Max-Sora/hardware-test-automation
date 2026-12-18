"""Export reproducible static snapshots. All statistics live in core.py."""
import html
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.formatting.rule import CellIsRule
from openpyxl.utils import get_column_letter as col
from openpyxl.workbook.properties import CalcProperties
from .core import require


def plot(t, out, title, c):
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(11.4,4.8), layout="constrained")
    fig.suptitle(title, fontsize=15, weight="bold", color="#193549")
    colors = ["#006a75", "#cd5a34", "#49418d"]
    if "Pairs" in t:
        a = t["Pairs"].query('dut == "A" and attempt == 1')
        x,y = a.DMM, a.ADC
        r = x.corr(y)
        bias = a.diff_mV.mean()
        ax.scatter(x, y, s=36, alpha=.7, color=colors[0], zorder=3)
        ax.plot([x.min()-.01,y.max()+.01], [x.min()-.01,y.max()+.01], "--", color="gray",label="Equality")
        ax.set(xlabel="DMM (V)",ylabel="ADC (V)", title=f"A   Same device, r = {r:.5f}")
        ax.legend()
        bx.axhspan(-c["offset_limit_mV"],c["offset_limit_mV"], color="#d6edea", label="Mean offset limit")
        bx.scatter(a.pair_mean_V, a.diff_mV,s=36, alpha=.7, color=colors[1])
        bx.axhline(bias, ls="--", color=colors[1], label=f"Mean {bias:+.2f} mV")
        bx.set(xlabel="Pair mean (V)",ylabel="ADC minus DMM (mV)",title="B   Fixed offset across three loads")
        bx.legend(loc="lower left")
        fig.supxlabel("Synthetic DUT A   /   12 V input   /   0.1, 0.5 and 1.0 A   /   first attempt", fontsize=10)
    else:
        g = t["Conditions"]
        for i,(vin,sub) in enumerate(g.groupby("vin_V")):
            sub=sub.sort_values("iout_A")
            for a,k in [(ax,"mean_V"),(bx,"span_mV")]:
                a.plot(sub.iout_A,sub[k],marker=["o","s","D"][i],markersize=10-i*3,color=colors[i],label=f"{vin:g} V input")
                a.set_xlabel("Load (A)")
                a.ticklabel_format(axis="y", style="plain", useOffset=False)
        ax.set(title="A   Mean by load (traces overlap)",ylabel="Output (V)")
        bx.set(title="B   Sampled peak-to-peak span",ylabel="Sample span (mV)")
        ax.legend()
        fig.supxlabel("Simulation replay   /   Sampled span can miss peaks between timestamps.", fontsize=10)
    for a in (ax,bx):
        a.grid(axis="y",color="#dfebee")
        a.spines[["right","top"]].set_visible(False)
        a.set_axisbelow(True)
    fig.savefig(out,dpi=155)
    plt.close(fig)


def excel(t, out, title, note):
    wb = Workbook()
    wb.remove(wb.active)
    wb.calculation = CalcProperties(calcMode="autoNoTable",iterate=True,iterateCount=100,iterateDelta=.001)
    for name,df in t.items():
        ws=wb.create_sheet(name)
        ws.sheet_view.showGridLines=False
        ws.column_dimensions["A"].width=2.83203125
        ws["B2"]=title
        ws["B3"]=name
        ws["B5"]=note if name!="Retest" or len(df) else "No retests scheduled for this source."
        ws["A6"]="x"
        ws["A6"].font=Font(name="Helvetica Neue",size=10,color="BBC7D0")
        for j,label in enumerate(df.columns,2):
            ws.cell(6,j,label)
            ws.column_dimensions[col(j)].width=max(16,len(label)+6,max((len(str(v))+3 for v in df[label] if isinstance(v,str)),default=0))
            ws.cell(2,j).border=Border(bottom=Side(style="thin",color="ACC2CC"))
            if label in ("decision","initial","latest") and len(df):
                for key,color in [("FAIL","FFE1DD"),("REVIEW","FFF1CE")]:
                    ws.conditional_formatting.add(f"{col(j)}7:{col(j)}{6+len(df)}",
                        CellIsRule(operator="equal",formula=[f'"{key}"'],fill=PatternFill("solid",fgColor=color)))
        for i,row in enumerate(df.itertuples(index=False,name=None),7):
            for j,v in enumerate(row,2):
                cell=ws.cell(i,j,v)
                if isinstance(v,float):
                    cell.number_format="0.000000000" if df.columns[j-2]=="time_s" else "0.000000"
        for row in ws.iter_rows(min_row=2,min_col=2):
            for cell in row:
                r=cell.row
                cell.font=Font(name="Helvetica Neue",size=14 if r==2 else 10,bold=r in [2,6],
                               italic=r==5,color="123144" if r!=5 else "46606A")
                cell.alignment=Alignment(vertical="center", horizontal="center" if r==6 else
                                        "right" if cell.data_type=="n" and cell.value is not None else "left")
                if r==6:
                    cell.fill=PatternFill("solid",fgColor="F2F2F2")
                elif r>=7 and r%2==0:
                    cell.fill=PatternFill("solid",fgColor="F4F8FA")
        for i in range(2,ws.max_row+1):
            ws.row_dimensions[i].height=22 if i==2 else 14
        ws.auto_filter.ref=f"B6:{col(ws.max_column)}{ws.max_row}"
        if name not in ("Summary","Retest"):
            ws.freeze_panes="D7"
            ws.print_title_rows="1:6"
        ws.page_setup.orientation="landscape"
        ws.page_setup.fitToWidth=1
        ws.page_setup.fitToHeight=0
        ws.sheet_properties.pageSetUpPr.fitToPage=True
        for side in ("top","bottom","left","right"):
            setattr(ws.page_margins,side,.25)
    wb.save(out)
    verify(t, out)


def verify(t, path):
    wb=load_workbook(path,data_only=False)
    require(wb.sheetnames==list(t),"sheet mismatch")
    for name,df in t.items():
        ws=wb[name]
        require(ws.max_row==len(df)+6 and ws.max_column==len(df.columns)+1,"shape "+name)
        require(bool(ws.auto_filter.ref),"filter "+name)
        if name in ("Summary","Conditions","Readings"):
            require(len(ws.conditional_formatting)>0,"conditional "+name)
        for i,row in enumerate([list(df.columns),*df.itertuples(index=False,name=None)],6):
            for j,v in enumerate(row,2):
                cell=ws.cell(i,j)
                require(cell.data_type not in ("e","f"),"unexpected formula or error")
                require((np.isclose(cell.value,v,rtol=1e-13,atol=1e-15) if isinstance(v,float)
                         else v==cell.value),f"readback {name} {cell.coordinate}")
    wb.close()


def report(t, out, c, source, digest):
    title=source.upper()+"   /   5 V output screening"
    note=(f"Limits {c['low_V']:.3f} to {c['high_V']:.3f} V. " +
          (f"Guard {1000*c['expanded_U_V']:g} mV. Keep the initial result." if source=="synthetic"
           else "Simulation only. Range 0 means no meter."))
    plot(t,out/"comparison.png",title,c)
    excel(t,out/"screen.xlsx",title,note)
    body=['<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">',
          f'<title>{title}</title><style>body{{font:16px system-ui;color:#193549;max-width:1060px;margin:3em auto;padding:0 1em}}',
          'section{overflow:auto}table{border-collapse:collapse;font-size:14px}tr:nth-child(even){background:#f3f8fa}td,th{padding:.55em;text-align:left;white-space:nowrap}th{background:#dae9ec}img{max-width:100%}small{overflow-wrap:anywhere}strong{color:#aa4621}</style>',
          f'<h1>{title}</h1><p>{note} No hardware readings. Rebuild from CSV with python verify.py.</p>',
          '<p>Bias is the mean error relative to 5 V. SD uses n − 1. Sample counts do not count devices.</p>',
          f'<small>CSV SHA-256 {digest}</small>']
    for name,df in t.items():
        table=df.to_html(index=False,border=0,float_format=lambda v:f"{v:.9g}")
        for d in ["FAIL","REVIEW"]:
            table=table.replace(f"<td>{d}</td>",f"<td><strong>{d}</strong></td>")
        body.append(f'<h2>{name}</h2><section>'+ (table if len(df) else "No pending items.")+'</section>')
        if name=="Summary":
            body.append('<img src="comparison.png" alt="Results by method or load">')
            if "Pairs" in t:
                a=t["Pairs"].query('dut=="A" and attempt==1')
                body.append(f'<p>DUT A has r = {a.DMM.corr(a.ADC):.5f} and a mean paired difference of {a.diff_mV.mean():+.2f} mV. The offset threshold is {c["offset_limit_mV"]} mV.</p>')
    (out/"index.html").write_text("\n".join(body)+"</html>",encoding="utf-8")
    print("Workbook readback OK", {k:len(v) for k,v in t.items()})


