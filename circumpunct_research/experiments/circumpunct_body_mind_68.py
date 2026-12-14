#!/usr/bin/env python3
"""Bounded, local hardware feedback prototype. Python 3 + psutil.
Default is read-only monitoring; --active enables a small CPU workload.
GPU telemetry is optional; no GPU work, hardware settings or network access.
"""
import argparse, hashlib, json, shutil, subprocess, time, uuid
from pathlib import Path
import psutil


def sense(gpu=False):
    vm = psutil.virtual_memory()
    s = {'cpu_percent': psutil.cpu_percent(interval=None),
         'ram_percent': vm.percent, 'ram_available_mb': round(vm.available/2**20),
         'cpu_temp_c': None, 'gpu': None}
    try:
        groups = psutil.sensors_temperatures() if hasattr(psutil, 'sensors_temperatures') else {}
        temps = [x.current for k, v in groups.items() if k.lower() in ('coretemp','k10temp','cpu_thermal','zenpower') for x in v if x.current is not None]
        if temps: s['cpu_temp_c'] = max(temps)
    except (OSError, NotImplementedError): pass
    if gpu and shutil.which('nvidia-smi'):
        try:
            fields = 'index,temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw'
            p = subprocess.run(['nvidia-smi', '--query-gpu='+fields, '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=2, check=True)
            def val(x):
                try: return float(x.strip())
                except ValueError: return None
            s['gpu'] = [dict(zip(('index','temp_c','util_percent','vram_used_mb','vram_total_mb','power_w'),map(val,line.split(',')))) for line in p.stdout.splitlines() if len(line.split(','))==6]
        except (OSError, subprocess.SubprocessError): pass
    return s


def policy(s):
    """Request a duty fraction; conservative illustrative limits, not safety guarantees."""
    t=s.get('cpu_temp_c')
    if s['ram_available_mb'] < 512 or s['ram_percent'] >= 90 or s['cpu_percent'] >= 85 or (t is not None and t >= 80):
        return 'rest', 0.0
    if s['ram_percent'] >= 75 or s['cpu_percent'] >= 55 or (t is not None and t >= 70):
        return 'conserve', 0.03
    return 'explore', 0.12


def run_work(seconds):
    end=time.monotonic()+seconds; n=0; digest=b'circumpunct'
    while time.monotonic()<end:
        digest=hashlib.sha256(digest).digest(); n+=1
    return n


def append_event(f, record, prev):
    record['previous_hash']=prev
    encoded=json.dumps(record, sort_keys=True, separators=(',',':'), allow_nan=False)
    record['hash']=hashlib.sha256(encoded.encode()).hexdigest()
    f.write(json.dumps(record, allow_nan=False)+'\n'); f.flush()
    return record['hash']


def synthetic():
    # Fixed artificial environmental load. Plant model is illustrative, not PC telemetry.
    out={}
    for name in ('fixed','feedback'):
        pressure=20.; jobs=0.; over=0; trace=[]
        for i in range(120):
            external=75 if 30<=i<55 or 80<=i<95 else 20
            s={'cpu_percent':pressure,'ram_percent':40,'ram_available_mb':4096,'cpu_temp_c':None}
            _, d=policy(s) if name=='feedback' else ('fixed',.12)
            pressure=.65*pressure+.35*(external+180*d)
            jobs+=d; over+=pressure>=85
            trace.append({'step':i,'synthetic_pressure':pressure,'duty':d})
        out[name]={'work_units':round(jobs,3),'steps_at_or_above_85':over,'peak_pressure':round(max(x['synthetic_pressure'] for x in trace),3),'trace':trace}
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--steps',type=int,default=60); p.add_argument('--interval',type=float,default=1)
    p.add_argument('--active',action='store_true'); p.add_argument('--gpu',action='store_true'); p.add_argument('--demo',action='store_true')
    p.add_argument('--log',default='body_mind_log.jsonl')
    a=p.parse_args()
    if a.demo:
        print(json.dumps(synthetic(),indent=2)); return
    if not 1<=a.steps<=600 or not 1<=a.interval<=10: p.error('steps 1..600; interval 1..10 seconds')
    psutil.cpu_percent(None)
    session=str(uuid.uuid4()); prev='0'*64
    # Exclusive creation preserves earlier logs instead of silently overwriting them.
    with Path(a.log).open('x',encoding='utf8') as f:
        for i in range(a.steps):
            start=time.monotonic(); s=sense(a.gpu); mode,duty=policy(s)
            # Never run more than 120 ms CPU work per tick, and no work without opt-in.
            cpu_before=time.process_time()
            work=run_work(min(.12,duty*a.interval)) if a.active and duty>0 else 0
            elapsed_cpu=time.process_time()-cpu_before
            record={'session':session,'step':i,'unix_time':time.time(),'body':s,'attention_mode':mode,'requested_duty':duty,'active':a.active,'work_iterations':work,'work_cpu_seconds':elapsed_cpu}
            prev=append_event(f,record,prev)
            print(f"{i:03d} CPU={s['cpu_percent']:5.1f}% RAM={s['ram_percent']:5.1f}% mode={mode:8s} work={work}",flush=True)
            time.sleep(max(0,a.interval-(time.monotonic()-start)))

if __name__=='__main__': main()
