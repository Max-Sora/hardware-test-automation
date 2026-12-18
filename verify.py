from pathlib import Path
import subprocess
import sys
import json

for name, count in [('synthetic', 120), ('simulation', 180)]:
    dest = Path('outputs', name)
    subprocess.run([sys.executable, '-m', 'lab', 'report', f'data/{name}.csv',
                    '--out', str(dest)], check=True)
    table = json.loads((dest/'results.json').read_text(encoding='utf8'))['Readings']
    assert len(table)==count
    assert all((dest/f).stat().st_size for f in ['index.html', 'screen.xlsx'])
    if name=='synthetic':
        assert any(r['run_id']=='B-1-3' and r['sample_id']==3 and r['method']=='ADC'
                   and r['vout_V']==4.81 and r['decision']=='FAIL' for r in table)
    else:
        assert abs(table[0]['vout_V']-5.009064489)<1e-8
print('PASS: both reports, including the expected ADC failure')
subprocess.run([sys.executable, "-m", "lab.crosscheck"], check=True)
