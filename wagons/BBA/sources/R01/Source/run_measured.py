#!/usr/bin/env python3
"""Run a command and record Linux resource use without changing CAD behaviour.

The sampled process-tree RSS is a conservative sum (shared pages can be counted
more than once), not a memory limit or an exact simultaneous allocator measure.
The kernel child-resource maximum is recorded separately. Native tools do not
depend on this optional execution wrapper.
"""
import argparse,hashlib,json,os,resource,subprocess,sys,time
from pathlib import Path


def tree_rss(pid):
    # Some containers omit /proc/PID/task/PID/children. Read PPid from the
    # process table instead, which is exposed here and covers fresh workers.
    processes={};page_kib=os.sysconf('SC_PAGE_SIZE')/1024
    for base in Path('/proc').iterdir():
        if not base.name.isdigit():continue
        try:
            tail=(base/'stat').read_text().rsplit(')',1)[1].split()
            processes[int(base.name)]={'ppid':int(tail[1]),
              'rss_kib':int((base/'statm').read_text().split()[1])*page_kib}
        except (FileNotFoundError,ProcessLookupError,PermissionError,IndexError,ValueError):pass
    selected={pid};changed=True
    while changed:
        additions={number for number,row in processes.items() if row['ppid'] in selected}-selected
        selected.update(additions);changed=bool(additions)
    return [{'pid':number,'rss_kib':processes[number]['rss_kib']} for number in selected if number in processes]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('command',nargs=argparse.REMAINDER)
    args=parser.parse_args();command=args.command
    if command and command[0]=='--':command=command[1:]
    if not command:parser.error('A command is required after --')
    start=time.time();process=subprocess.Popen(command);peak=0;largest=0;samples=0
    while process.poll() is None:
        rows=tree_rss(process.pid);peak=max(peak,sum(r['rss_kib'] for r in rows))
        largest=max([largest]+[r['rss_kib'] for r in rows]);samples+=1;time.sleep(.25)
    code=process.wait();usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    result={'status':'PASS' if code==0 else 'FAIL','command':command,'exit_code':code,
      'seconds':time.time()-start,'sample_interval_seconds':.25,'samples':samples,
      'sampled_peak_process_tree_rss_kib':peak,'sampled_largest_process_rss_kib':largest,
      'kernel_children_max_rss_kib':usage.ru_maxrss,
      'memory_scope':'Linux /proc PPid process-table traversal, sampled sum over this command and its descendants; shared pages may be counted twice. Kernel RUSAGE_CHILDREN maximum is separate. No process limit or CAD setting is changed.',
      'wrapper_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
      'environment_memory_settings':{k:os.environ.get(k) for k in ['MALLOC_ARENA_MAX','QT_QPA_PLATFORM']}}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    temporary=args.output.with_suffix(args.output.suffix+'.tmp')
    temporary.write_text(json.dumps(result,indent=2)+'\n');os.replace(temporary,args.output)
    print('MEASURED_COMMAND',code,'peak tree RSS KiB',peak,flush=True)
    raise SystemExit(code if code>=0 else 128-code)


if __name__=='__main__':main()
