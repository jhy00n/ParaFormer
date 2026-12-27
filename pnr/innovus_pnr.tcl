# This script was written and developed by CSDL students at POSTECH.
# However, the underlying commands and reports are copyrighted by Cadence.
# We thank Cadence for granting permission to share our research to help
# promote and foster the next generation of innovators.

set DESIGN_NAME __DESIGN__
set PERIOD __PERIOD__
set TRACK __TRACK__
set UTIL __UTIL__
set MAX_ROUTE __MAX_ROUTE__
set ASPECT_RATIO 1
set PDK_DIR __PDK_DIR__
set OUT_DIR __OUT_DIR__
set netlist __NETLIST__
set sdc __SDC__
file mkdir $OUT_DIR
set best_timing_lib		[glob "${PDK_DIR}/lib/${TRACK}/*.lib"]
set worst_timing_lib    [glob "${PDK_DIR}/lib/${TRACK}/*.lib"]

set lef                 "${PDK_DIR}/asap7_tech.lef \
						 ${PDK_DIR}/asap7_${TRACK}_1x.lef"

set best_captbl			"${PDK_DIR}/tlu_plus_1x"
set worst_captbl		"${PDK_DIR}/tlu_plus_1x"

set init_pwr_net "VDD"
set init_gnd_net "VSS"

set init_verilog "$netlist"
set init_design_netlisttype "Verilog"
set init_design_settop 1
set init_lef_file "$lef"
set init_top_cell "$DESIGN_NAME"

create_library_set -name SS_LIB -timing $worst_timing_lib
create_library_set -name FF_LIB -timing $best_timing_lib

create_rc_corner -name Cmax -cap_table $best_captbl
create_rc_corner -name Cmin -cap_table $worst_captbl

create_delay_corner -name WC -library_set SS_LIB -rc_corner Cmax
create_delay_corner -name WC -library_set SS_LIB

create_delay_corner -name BC -library_set FF_LIB -rc_corner Cmin
create_delay_corner -name BC -library_set FF_LIB

create_constraint_mode -name CON -sdc_file $sdc

create_analysis_view -name WC_VIEW -delay_corner WC -constraint_mode CON
create_analysis_view -name BC_VIEW -delay_corner BC -constraint_mode CON

init_design -setup WC_VIEW -hold BC_VIEW
floorPlan -r $ASPECT_RATIO $UTIL 0 0 0 0

saveDesign $OUT_DIR/floorplan.enc

add_tracks -honor_pitch

clearGlobalNets
globalNetConnect VDD -type pgpin -pin VDD -inst * -module {}
globalNetConnect VSS -type pgpin -pin VSS -inst * -module {}

setAddStripeMode -stacked_via_bottom_layer M1 \
    -stacked_via_top_layer M2

sroute -connect { blockPin padPin padRing corePin floatingStripe } \
    -layerChangeRange { M1 Pad } \
    -blockPinTarget { nearestTarget } \
    -padPinPortConnect { allPort oneGeom } \
    -padPinTarget { nearestTarget } \
    -corePinTarget { firstAfterRowEnd } \
    -floatingStripeTarget { blockring padring ring stripe ringpin blockpin followpin } \
    -allowJogging 1 \
    -crossoverViaLayerRange { M1 Pad } \
    -nets { VDD VSS } \
    -allowLayerChange 1 \
    -blockPin useLef \
    -targetViaLayerRange { M1 }

set var(std_cell_overlay_rail_width) 0.018
set var(std_cell_overlay_rail_layer) M2
set var(insert_std_cell_rail_vias) 1
set var(std_cell_rail_via_step) 0.5

if {$TRACK =="75T"} {
	set var(row_height) 0.270
} elseif {$TRACK == "6T"} {
	set var(row_height) 0.216
}

setAddStripeMode -stacked_via_bottom_layer M1 \
    -stacked_via_top_layer M2 \
    -allow_nonpreferred_dir stripe \

setViaGenMode -ignore_viarule_enclosure true

addStripe \
   -direction horizontal \
   -set_to_set_distance [expr $var(row_height) * 2] \
   -spacing [expr $var(row_height) - $var(std_cell_overlay_rail_width)] \
   -ybottom_offset -[expr $var(std_cell_overlay_rail_width) * 0.5] \
   -ytop_offset -[expr $var(std_cell_overlay_rail_width) * 0.5] \
   -width $var(std_cell_overlay_rail_width) \
   -nets [list VDD VSS] \
   -layer M2

addStripe \
   -direction horizontal \
   -set_to_set_distance [expr $var(row_height) * 2] \
   -spacing [expr $var(row_height) - $var(std_cell_overlay_rail_width)] \
   -ybottom_offset -[expr $var(std_cell_overlay_rail_width) * 0.5] \
   -ytop_offset -[expr $var(std_cell_overlay_rail_width) * 0.5] \
   -width $var(std_cell_overlay_rail_width) \
   -nets [list VDD VSS] \
   -layer M1

setViaGenMode -ignore_viarule_enclosure true

editPowerVia \
   -skip_via_on_pin {Pad Block Cover Standardcell} \
   -skip_via_on_wire_shape {Ring Blockring Corewire Blockwire Iowire Padring Fillwire Noshape} \
   -bottom_layer M1 \
   -add_vias 1 \
   -orthogonal_only 0
setViaGenMode -viarule_preference { M6_M5widePWR1p152 M5_M4widePWR0p864 M4_M3widePWR0p864 }

set m3pwrwidth [expr 0.018 * (5 + (4 * 2))]
set m3pwrset2settracks  220
set m3pwrset2setdist    [expr $m3pwrset2settracks * 0.036]
print "M3 PWR width, temp and set to set distance: $m3pwrwidth $m3pwrset2settracks $m3pwrset2setdist"

set m3pwrspacing [expr 0.018 * 21]

set m3pwrxoffset [expr (0.018 * 26) + 0.009]
print "M3 PWR spacing and offset: $m3pwrspacing $m3pwrxoffset"

addStripe -extend_to design_boundary \
    -skip_via_on_wire_shape Noshape \
    -max_same_layer_jog_length 0.32 \
    -set_to_set_distance $m3pwrset2setdist \
    -skip_via_on_pin Standardcell \
    -stacked_via_top_layer Pad \
    -spacing $m3pwrspacing \
    -xleft_offset $m3pwrxoffset \
    -merge_stripes_value 0.16 \
    -layer M3 \
    -width $m3pwrwidth \
    -nets {VDD VSS} \
    -stacked_via_bottom_layer M2

set m4pwrwidth [expr 0.024 * (5 + (4 * 1))]
set m4pwrset2settracks  320
set m4pwrset2setdist    [expr $m4pwrset2settracks * 0.043]
print "M4 PWR width, temp and set to set distance: $m4pwrwidth $m4pwrset2settracks $m4pwrset2setdist"

set m4pwrspacing [expr 0.024 * 21]

set m4pwrxoffset [expr (0.024 * 26) - 0.009]
print "M4 PWR spacing and offset: $m4pwrspacing $m4pwrxoffset"

setAddStripeMode \
    -max_via_size { Stripe 100 100 100 } \
    -via_using_exact_crossover_size true \
    -stacked_via_bottom_layer M3 \
    -stacked_via_top_layer M4

addStripe -extend_to design_boundary \
    -direction horizontal \
    -skip_via_on_wire_shape Noshape \
    -max_same_layer_jog_length 0.32 \
    -set_to_set_distance $m4pwrset2setdist \
    -skip_via_on_pin Standardcell \
    -spacing $m4pwrspacing \
    -start_offset $m4pwrxoffset \
    -merge_stripes_value 0.16 \
    -layer M4 \
    -width $m4pwrwidth \
    -nets {VDD VSS}

set m5pwrwidth [expr 0.024 * (5 + (4 * 1))]
set m5pwrset2settracks  320
set m5pwrset2setdist    [expr $m5pwrset2settracks * 0.048]
print "M5 PWR width, temp and set to set distance: $m5pwrwidth $m5pwrset2settracks $m5pwrset2setdist"

set m5pwrspacing [expr 0.024 * 21]

set m5pwrxoffset [expr (0.024 * 70) + 0.006 ]
print "M5 PWR spacing and offset: $m5pwrspacing $m5pwrxoffset"

setAddStripeMode -stacked_via_bottom_layer M4 \
    -stacked_via_top_layer M5

setViaGenMode -bar_cut_orientation horizontal

addStripe -extend_to design_boundary \
    -direction vertical \
    -skip_via_on_wire_shape Noshape \
    -max_same_layer_jog_length 0.32 \
    -set_to_set_distance $m5pwrset2setdist \
    -skip_via_on_pin Standardcell \
    -spacing $m5pwrspacing \
    -start_offset $m5pwrxoffset \
    -merge_stripes_value 0.16 \
    -layer M5 \
    -width $m5pwrwidth \
    -nets {VDD VSS}

set m6pwrwidth [expr 0.032 * (5 + (4 * 1))]
set m6pwrset2settracks  220
set m6pwrset2setdist    [expr $m6pwrset2settracks * 0.064]
print "M6 PWR width, temp and set to set distance: $m6pwrwidth $m6pwrset2settracks $m6pwrset2setdist"

set m6pwrspacing [expr 0.032 * 21]

set m6pwrxoffset [expr (0.032 * 50) + 0.002 ]
print "M6 PWR spacing and offset: $m6pwrspacing $m6pwrxoffset"

setAddStripeMode -stacked_via_bottom_layer M5 \
    -stacked_via_top_layer M6

setViaGenMode -bar_cut_orientation vertical

addStripe -extend_to design_boundary \
    -direction horizontal \
    -skip_via_on_wire_shape Noshape \
    -max_same_layer_jog_length 0.32 \
    -set_to_set_distance $m6pwrset2setdist \
    -skip_via_on_pin Standardcell \
    -spacing $m6pwrspacing \
    -start_offset $m6pwrxoffset \
    -merge_stripes_value 0.16 \
    -layer M6 \
    -width $m6pwrwidth \
    -nets {VDD VSS}

timeDesign -prePlace

createBasicPathGroups

report_clocks
setOptMode -usefulSkew false \
    -allEndPoints true \
    -fixHoldAllowSetupTnsDegrade false

setPlaceMode -timingDriven true -doCongOpt false
setPlaceMode -place_global_reorder_scan false
setPlaceMode -place_global_cong_effort medium

setDesignMode -topRoutingLayer ${MAX_ROUTE}

placeDesign -inPlaceOpt

saveDesign $OUT_DIR/placement.enc

saveNetlist $OUT_DIR/$DESIGN_NAME.v
writeTimingCon $OUT_DIR/$DESIGN_NAME.sdc
extractRC
rcOut -spef $OUT_DIR/placement.spef

setOptMode -addInst false\
            -deleteInst false\
            -restruct false\
            -swapPin false\
            -moveInst false\
            -downsizeInst false\
            -fixHoldAllowResizing false

timeDesign -preCTS
optDesign -preCTS

saveDesign $OUT_DIR/placement_opt.enc

set_ccopt_property inverter_cells "CKINV*"

set_ccopt_property use_inverters true

setDesignMode -topRoutingLayer ${MAX_ROUTE}
create_ccopt_clock_tree_spec
ccopt_design -cts -expandedViews

timeDesign -postCTS

setNanoRouteMode -quiet -drouteAllowMergedWireAtPin false
setNanoRouteMode -quiet -drouteFixAntenna true
setNanoRouteMode -quiet -routeWithTimingDriven true
setNanoRouteMode -quiet -routeWithSiDriven true
setNanoRouteMode -quiet -routeSiEffort medium
setNanoRouteMode -quiet -routeWithSiPostRouteFix false
setNanoRouteMode -quiet -drouteAutoStop true
setNanoRouteMode -quiet -routeSelectedNetOnly false
setNanoRouteMode -quiet -drouteStartIteration default
routeDesign

saveDesign $OUT_DIR/route.enc

exit
