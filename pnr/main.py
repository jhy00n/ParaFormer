# This script was written and developed by CSDL students at POSTECH.
# However, the underlying commands and reports are copyrighted by Cadence.
# We thank Cadence for granting permission to share our research to help
# promote and foster the next generation of innovators.

"""P&R of the benchmark designs with Innovus (ASAP7), the P&R results that extract/main.py reads.

Expects the synthesized netlist of each design and track and an SDC file per clock period,
    <syn_dir>/<design>/clk_<any>_track_<track>/<design>.v and <design>_<period>.sdc
and the ASAP7 files
    <pdk_dir>/asap7_tech.lef, <pdk_dir>/asap7_<track>_1x.lef, <pdk_dir>/lib/<track>/*.lib, <pdk_dir>/tlu_plus_1x
and writes every option track_<track>_clk_<period>_ar_1_util_<util>_rmax_<rmax> to
    <pnr_dir>/<design>/<option>/placement.enc, route.enc and innovus.log
The default options are those of the dataset of the paper: 2 tracks x 2 utilizations x 4 clock periods,
with routing up to M8, 16 P&R results per design.
"""
import os
import sys
import glob
import shutil
import argparse
import subprocess
from multiprocessing.pool import ThreadPool

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'predict'))
from designs import TRAIN_DESIGNS, TEST_DESIGNS

CLOCK_PERIODS = {
    'spi_top': [500, 1000, 1500, 2000], 'usbf_top': [500, 1000, 1500, 2000],
    'aes_cipher_top': [1300, 1800, 2300, 2800], 'fpu': [1500, 2000, 2500, 3000],
    'wb_conmax_top': [800, 1300, 1800, 2300], 'eth_top': [1500, 2000, 2500, 3000],
    'ldpc_decoder_802_3an': [1500, 2000, 2500, 3000], 'des3': [1500, 2000, 2500, 3000],
    'mpeg2_top': [1300, 1800, 2300, 2800], 'pci_bridge32': [330, 380, 430, 480],
    'keccak': [1500, 2000, 2500, 3000], 'vga_enh_top': [400, 900, 1400, 1900],
    'tate_pairing': [1600, 2100, 2600, 3100],
}


def run_innovus(task):
    run_dir, script, out_dir = task
    os.makedirs(run_dir, exist_ok=True)
    with open(os.path.join(run_dir, 'innovus_pnr.tcl'), 'w') as f:
        f.write(script)

    print(run_dir, 'starts.')
    returncode = subprocess.call('innovus -no_gui -init innovus_pnr.tcl -overwrite -abort_on_error > /dev/null',
                                 shell=True, cwd=run_dir)
    if os.path.exists(os.path.join(run_dir, 'innovus.log')):
        os.makedirs(out_dir, exist_ok=True)
        shutil.copy(os.path.join(run_dir, 'innovus.log'), os.path.join(out_dir, 'innovus.log'))
    if returncode == 0 and not all(os.path.exists(os.path.join(out_dir, f'{step}.enc')) for step in ('placement', 'route')):
        returncode = 1
    if returncode != 0:
        print(run_dir, f'failed with exit code {returncode}, see innovus.log there.')
    return returncode


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--syn_dir", type=str, required=True, help="directory of the synthesized netlists")
    parser.add_argument("--pdk_dir", type=str, required=True, help="directory of the ASAP7 LEF, Liberty and cap table files")
    parser.add_argument("--pnr_dir", type=str, required=True, help="directory for the P&R results")
    parser.add_argument("--designs", nargs='+', default=TRAIN_DESIGNS + TEST_DESIGNS, help="designs to place and route")
    parser.add_argument("--tracks", nargs='+', default=['6T', '75T'], help="cell libraries (track heights)")
    parser.add_argument("--utils", nargs='+', default=['0.70', '0.80'], help="core utilizations")
    parser.add_argument("--periods", nargs='+', help="clock periods in ps (default: CLOCK_PERIODS of each design)")
    parser.add_argument("--rmax", type=str, default='8', help="top routing layer")
    parser.add_argument("--work_dir", type=str, default='./run', help="directory for the Innovus runs")
    parser.add_argument("--num_workers", type=int, default=4, help="number of Innovus runs (licenses) at once")
    args = parser.parse_args()

    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'innovus_pnr.tcl')) as f:
        template = f.read()

    tasks = []
    for design in args.designs:
        for track in args.tracks:
            netlists = glob.glob(os.path.join(os.path.abspath(args.syn_dir), design, f'clk_*_track_{track}', f'{design}.v'))
            if len(netlists) != 1:
                sys.exit(f'{design} {track}: expected one netlist, found {len(netlists)}.')
            for util in args.utils:
                for period in args.periods or CLOCK_PERIODS[design]:
                    option = f'track_{track}_clk_{period}_ar_1_util_{util}_rmax_{args.rmax}'
                    out_dir = os.path.abspath(os.path.join(args.pnr_dir, design, option))
                    if all(os.path.exists(os.path.join(out_dir, f'{step}.enc')) for step in ('placement', 'route')):
                        print(f'{design} {option} already exists.')
                        continue
                    sdc = os.path.join(os.path.dirname(netlists[0]), f'{design}_{period}.sdc')
                    if not os.path.exists(sdc):
                        sys.exit(f'{design} {option}: {sdc} does not exist.')
                    values = {'__DESIGN__': design, '__PERIOD__': str(period), '__TRACK__': track, '__UTIL__': util,
                              '__MAX_ROUTE__': args.rmax, '__PDK_DIR__': os.path.abspath(args.pdk_dir),
                              '__OUT_DIR__': out_dir, '__NETLIST__': netlists[0], '__SDC__': sdc}
                    script = template
                    for key, value in values.items():
                        script = script.replace(key, value)
                    tasks.append((os.path.abspath(os.path.join(args.work_dir, f'{design}_{option}')), script, out_dir))

    with ThreadPool(args.num_workers) as pool:
        returncodes = pool.map(run_innovus, tasks)
    num_failed = sum(returncode != 0 for returncode in returncodes)
    if num_failed > 0:
        sys.exit(f'{num_failed} of {len(tasks)} runs failed.')
