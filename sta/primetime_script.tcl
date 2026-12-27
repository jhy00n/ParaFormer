# Portions Copyright © 2022 Synopsys, Inc. All rights reserved. Portions of
# these TCL scripts are proprietary to and owned by Synopsys, Inc. and may only
# be used for internal use by educational institutions (including United States
# government labs, research institutes and federally funded research and
# development centers) on Synopsys tools for non-profit research, development,
# instruction, and other non-commercial uses or as otherwise specifically set forth
# by written agreement with Synopsys. All other use, reproduction, modification, or
# distribution of these TCL scripts is strictly prohibited.

source __USERCMD__

set DESIGN __DESIGN__
set TRACK __TRACK__
set STEP __STEP__
set TARGET_DIR __TARGET_DIR__

set link_library [glob "__LIB_DIR__/${TRACK}/*.db"]
set target_library [glob "__LIB_DIR__/${TRACK}/*.db"]

############################# Extract setting #################################
set timing_save_pin_arrival_and_slack true
set timing_save_pin_arrival_and_required true
set power_enable_analysis true

read_file -format verilog "$TARGET_DIR/${DESIGN}.v"
current_design ${DESIGN}
link
read_sdc "${TARGET_DIR}/${DESIGN}.sdc"
read_parasitics -format spef "${TARGET_DIR}/${STEP}.spef"

####### Power Extract ########
report_power
set internal_power [get_attribute -class design [get_design] internal_power]
set switching_power [get_attribute -class design [get_design] switching_power]
set leakage_power [get_attribute -class design [get_design] leakage_power]
set total_power [get_attribute -class design [get_design] total_power]

set power_file [open "${TARGET_DIR}/${STEP}_power.csv" w]
puts $power_file "internal_power,switching_power,leakage_power,total_power"
puts $power_file "$internal_power,$switching_power,$leakage_power,$total_power"
close $power_file

####### Wire & Cell Delay Extract ########
set netList [netParse]
extractPin $netList $TARGET_DIR $STEP

exit
