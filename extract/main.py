# This script was written and developed by CSDL students at POSTECH.
# However, the underlying commands and reports are copyrighted by Cadence.
# We thank Cadence for granting permission to share our research to help
# promote and foster the next generation of innovators.

"""Feature and label extraction with Innovus for every P&R result.

Expects the placed and the routed design of each P&R run as Innovus databases,
    <pnr_dir>/<design>/<option>/placement.enc and route.enc
and writes to <out_dir>/<design>/<option>/
    placement: net_feature.csv, pin_feature.csv, cell_feature.csv, connection.csv,
               <design>.v, <design>.def, <design>.sdc, placement.spef
    route:     net_label.csv, pin_label.csv, cell_label.csv, route.spef
"""
import os
import sys
import argparse
import subprocess
from multiprocessing.pool import ThreadPool

OUTPUTS = {
    'placement': ['cell_feature.csv', 'pin_feature.csv', 'net_feature.csv', 'connection.csv', '{design}.def', '{design}.v'],
    'route': ['cell_label.csv', 'pin_label.csv', 'net_label.csv'],
}


def run_innovus(task):
    run_dir, script = task
    os.makedirs(run_dir, exist_ok=True)
    with open(os.path.join(run_dir, 'innovus_script.tcl'), 'w') as f:
        f.write(script)

    print(run_dir, 'starts.')
    returncode = subprocess.call('innovus -no_gui -init innovus_script.tcl -abort_on_error > /dev/null',
                                 shell=True, cwd=run_dir)
    if returncode != 0:
        print(run_dir, f'failed with exit code {returncode}, see innovus.log there.')
    return returncode


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pnr_dir", type=str, required=True, help="directory of the P&R results")
    parser.add_argument("--out_dir", type=str, required=True, help="directory for the extracted features")
    parser.add_argument("--designs", nargs='+', help="designs to extract (default: all)")
    parser.add_argument("--work_dir", type=str, default='./run', help="directory for the Innovus runs")
    parser.add_argument("--num_workers", type=int, default=4, help="number of Innovus runs (licenses) at once")
    args = parser.parse_args()

    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'innovus_script.tcl')) as f:
        template = f.read()

    tasks = []
    for design in args.designs or sorted(os.listdir(args.pnr_dir)):
        for option in sorted(os.listdir(os.path.join(args.pnr_dir, design))):
            pnr_dir = os.path.abspath(os.path.join(args.pnr_dir, design, option))
            target_dir = os.path.abspath(os.path.join(args.out_dir, design, option))
            if not all(os.path.exists(f'{pnr_dir}/{step}.enc') for step in OUTPUTS):
                continue

            for step, outputs in OUTPUTS.items():
                if all(os.path.exists(os.path.join(target_dir, output.format(design=design))) for output in outputs):
                    print(f"{design} {option} {step} already exists.")
                    continue

                os.makedirs(target_dir, exist_ok=True)
                script = template.replace('__DESIGN__', design).replace('__STEP__', step) \
                                 .replace('__TARGET_DIR__', target_dir).replace('__SRC__', f'{pnr_dir}/{step}.enc')
                tasks.append((os.path.join(args.work_dir, f'{design}_{option}_{step}'), script))

    with ThreadPool(args.num_workers) as pool:
        returncodes = pool.map(run_innovus, tasks)
    num_failed = sum(returncode != 0 for returncode in returncodes)
    if num_failed > 0:
        sys.exit(f'{num_failed} of {len(tasks)} runs failed.')
