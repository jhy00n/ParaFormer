# Portions Copyright © 2022 Synopsys, Inc. All rights reserved. Portions of
# these TCL scripts are proprietary to and owned by Synopsys, Inc. and may only
# be used for internal use by educational institutions (including United States
# government labs, research institutes and federally funded research and
# development centers) on Synopsys tools for non-profit research, development,
# instruction, and other non-commercial uses or as otherwise specifically set forth
# by written agreement with Synopsys. All other use, reproduction, modification, or
# distribution of these TCL scripts is strictly prohibited.

"""Timing and power analysis with PrimeTime for every P&R result and every SPEF.

For each <data_dir>/<design>/<option>/<step>.spef it writes <step>_power.csv, <step>_wire_delay.csv
and <step>_cell_delay.csv next to the SPEF. "route" is the post-route SPEF written by extract/main.py,
the other steps are the SPEF files written by spef/get_spef_predict.py.
"""
import os
import sys
import argparse
import subprocess
from multiprocessing.pool import ThreadPool

STA_DIR = os.path.dirname(os.path.abspath(__file__))


def run_primetime(task):
    run_dir, script = task
    os.makedirs(run_dir, exist_ok=True)
    with open(os.path.join(run_dir, 'primetime_script.tcl'), 'w') as f:
        f.write(script)

    print(run_dir, 'starts.')
    returncode = subprocess.call('pt_shell -file primetime_script.tcl > pt_shell.log', shell=True, cwd=run_dir)
    if returncode != 0:
        print(run_dir, f'failed with exit code {returncode}, see pt_shell.log there.')
    return returncode


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data_dir", type=str, required=True, help="directory of the extracted features")
    parser.add_argument("--lib_dir", type=str, required=True, help="directory that has 6T/*.db and 75T/*.db")
    parser.add_argument("--steps", nargs='+', required=True, help="SPEF names, e.g. route paraformer_grad")
    parser.add_argument("--designs", nargs='+', help="designs to analyze (default: all)")
    parser.add_argument("--work_dir", type=str, default='./run', help="directory for the PrimeTime runs")
    parser.add_argument("--num_workers", type=int, default=4, help="number of PrimeTime runs (licenses) at once")
    args = parser.parse_args()

    with open(os.path.join(STA_DIR, 'primetime_script.tcl')) as f:
        template = f.read().replace('__USERCMD__', os.path.join(STA_DIR, 'usercmd.tcl')) \
                           .replace('__LIB_DIR__', os.path.abspath(args.lib_dir))

    tasks = []
    for design in args.designs or sorted(os.listdir(args.data_dir)):
        for option in sorted(os.listdir(os.path.join(args.data_dir, design))):
            target_dir = os.path.abspath(os.path.join(args.data_dir, design, option))
            track = "6T" if "6T" in option else "75T"

            for step in args.steps:
                outputs = [f'{target_dir}/{step}_{name}.csv' for name in ('power', 'wire_delay', 'cell_delay')]
                if all(os.path.isfile(output) for output in outputs):
                    print(f"{target_dir} {step} already exists.")
                    continue
                if not os.path.isfile(f'{target_dir}/{step}.spef'):
                    print(f"{target_dir}/{step}.spef does not exist.")
                    continue

                script = template.replace('__DESIGN__', design).replace('__TRACK__', track) \
                                 .replace('__STEP__', step).replace('__TARGET_DIR__', target_dir)
                tasks.append((os.path.join(args.work_dir, step, f'{design}_{option}'), script))

    with ThreadPool(args.num_workers) as pool:
        returncodes = pool.map(run_primetime, tasks)
    num_failed = sum(returncode != 0 for returncode in returncodes)
    if num_failed > 0:
        sys.exit(f'{num_failed} of {len(tasks)} runs failed.')
