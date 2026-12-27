# This script was written and developed by CSDL students at POSTECH.
# However, the underlying commands and reports are copyrighted by Cadence.
# We thank Cadence for granting permission to share our research to help
# promote and foster the next generation of innovators.

#### Design Setting ####

setMultiCpuUsage -localCpu 8
set restore_db_file_check 0

set DESIGN __DESIGN__
set STEP __STEP__
set TARGET_DIR __TARGET_DIR__
source __SRC__

#### get_nets and get_cells see only the top level of a hierarchical netlist.
if { [llength [dbGet -e top.hInst.treeHInsts.insts]] > 0 } {
	puts stderr "**ERROR: ${DESIGN} has a hierarchical netlist. Flatten it before the extraction."
	exit 1
}

if { $STEP == "placement" } {
	if {![file exists "${TARGET_DIR}/${DESIGN}.v"]} {
		saveNetlist -flat "${TARGET_DIR}/${DESIGN}.v" 
	}
	if {![file exists "${TARGET_DIR}/${DESIGN}.def"]} {
		defOut "${TARGET_DIR}/${DESIGN}.def"
	}
	if {![file exists "${TARGET_DIR}/${DESIGN}.sdc"]} {
		writeTimingCon "${TARGET_DIR}/${DESIGN}.sdc"
	}
}

#### Extraction Setting ####
array unset output_feature
array set output_feature {}

### Feature extraction step. ###
if { $STEP == "placement" } {
    set output_feature(pin_position) 1
    set output_feature(pin_direction) 1
    set output_feature(pin_capacitance) 1  ;### Moved to net features.
#   set output_feature(pin_num_fanout) 1   ;### Moved to net features.
#   set output_feature(pin_is_special) 1   ;### deleted.
    set output_feature(pin_slack) 1
    set output_feature(pin_arrival) 1
    set output_feature(pin_slew) 1


    set output_feature(net_BB) 1
    set output_feature(net_driving_pin) 1
    set output_feature(net_num_fanout) 1
    set output_feature(net_pin_capacitance) 1
    set output_feature(net_wire_capacitance) 1
    set output_feature(net_resistance) 1
    set output_feature(net_length) 1
#   set output_feature(net_num_pins) 1
#   set output_feature(net_num_nets) 1

    set output_feature(cell_area) 1
    set output_feature(cell_num_pins) 1
    set output_feature(cell_is_flop) 1
    set output_feature(cell_leakage) 1
    set output_feature(cell_switching) 1
    set output_feature(cell_internal) 1

    set has_pin_feature_file [file exists "${TARGET_DIR}/pin_feature.csv"]
    if { $has_pin_feature_file == 0 } {
        set pin_feature_file [open "${TARGET_DIR}/pin_feature.csv" "w"]
    }

    set has_net_feature_file [file exists "${TARGET_DIR}/net_feature.csv"]
    if { $has_net_feature_file == 0 } {
        set net_feature_file [open "${TARGET_DIR}/net_feature.csv" "w"]
    }

    set has_cell_feature_file [file exists "${TARGET_DIR}/cell_feature.csv"]
    if { $has_cell_feature_file == 0 } {
        set cell_feature_file [open "${TARGET_DIR}/cell_feature.csv" "w"]
    }

    #### inclued pin-net connection information.
    set has_connection_file [file exists "${TARGET_DIR}/connection.csv"]
    if { $has_connection_file == 0 } {
        set connection_file [open "${TARGET_DIR}/connection.csv" "w"]
    }


### Label extraction step. ###
} else {
    set output_feature(pin_position) 1
    set output_feature(pin_direction) 1
    set output_feature(pin_capacitance) 1  ;### Moved to net features.
#   set output_feature(pin_num_fanout) 1   ;### Moved to net features.
#   set output_feature(pin_is_special) 1   ;### deleted.
    set output_feature(pin_slack) 1
    set output_feature(pin_arrival) 1
    set output_feature(pin_slew) 1

    set output_feature(net_BB) 1
    set output_feature(net_driving_pin) 1
    set output_feature(net_num_fanout) 1
    set output_feature(net_pin_capacitance) 1
    set output_feature(net_wire_capacitance) 1
    set output_feature(net_resistance) 1
    set output_feature(net_length) 1
#   set output_feature(net_num_pins) 1
#   set output_feature(net_num_nets) 1

    set output_feature(cell_area) 1
    set output_feature(cell_num_pins) 1
    set output_feature(cell_is_flop) 1
    set output_feature(cell_leakage) 1
    set output_feature(cell_switching) 1
    set output_feature(cell_internal) 1

    set has_pin_feature_file [file exists "${TARGET_DIR}/pin_label.csv"]
    if { $has_pin_feature_file == 0 } {
        set pin_feature_file [open "${TARGET_DIR}/pin_label.csv" "w"]
    }

    set has_net_feature_file [file exists "${TARGET_DIR}/net_label.csv"]
    if { $has_net_feature_file == 0 } {
        set net_feature_file [open "${TARGET_DIR}/net_label.csv" "w"]
    }

    set has_cell_feature_file [file exists "${TARGET_DIR}/cell_label.csv"]
    if { $has_cell_feature_file == 0 } {
        set cell_feature_file [open "${TARGET_DIR}/cell_label.csv" "w"]
    }
}



if { [info exists pin_feature_file] } {
    set pin_header "name"

    if { [info exists output_feature(pin_direction)] } { set pin_header "$pin_header,direction"}
    if { [info exists output_feature(pin_position)] } { set pin_header "$pin_header,x,y"}
    if { [info exists output_feature(pin_capacitance)] } { set pin_header "$pin_header,max_cap_rise,max_cap_fall,min_cap_rise,min_cap_fall"}
    if { [info exists output_feature(pin_num_fanout)] } { set pin_header "$pin_header,num_fanout"}
    if { [info exists output_feature(pin_is_special)] } { set pin_header "$pin_header,is_special"}
    if { [info exists output_feature(pin_slack)] } { set pin_header "$pin_header,slack_max_rise,slack_max_fall,slack_min_rise,slack_min_fall"}
    if { [info exists output_feature(pin_arrival)] } { set pin_header "$pin_header,arrival_max_rise,arrival_max_fall,arrival_min_rise,arrival_min_fall"}
    if { [info exists output_feature(pin_slew)] } { set pin_header "$pin_header,slew_max_rise,slew_max_fall,slew_min_rise,slew_min_fall"}

    puts $pin_feature_file $pin_header
}


if { [info exists net_feature_file] } {
    set net_header "name"
    if { [info exists output_feature(net_BB)] } { set net_header "$net_header,lx,ly,ux,uy,area"}
    if { [info exists output_feature(net_driving_pin)] } { set net_header "$net_header,pin_lx,pin_ly"}
    if { [info exists output_feature(net_num_fanout)] } { set net_header "$net_header,num_fanout"}
    if { [info exists output_feature(net_pin_capacitance)] } { set net_header "$net_header,pin_max_cap_rise,pin_max_cap_fall,pin_min_cap_rise,pin_min_cap_fall"}
    if { [info exists output_feature(net_wire_capacitance)] } { set net_header "$net_header,wire_max_cap_rise,wire_max_cap_fall,wire_min_cap_rise,wire_min_cap_fall"}
    if { [info exists output_feature(net_resistance)] } { set net_header "$net_header,wire_max_resistance,wire_min_resistance"}
    if { [info exists output_feature(net_length)] } { set net_header "$net_header,wire_length"}
    if { [info exists output_feature(net_num_pins)] } { set net_header "$net_header,num_pins"}
    if { [info exists output_feature(net_num_nets)] } { set net_header "$net_header,num_nets"}

    puts $net_feature_file $net_header
}


if { [info exists cell_feature_file] } {
    set cell_header "name"
    if { [info exists output_feature(cell_num_pins)] } { set cell_header "$cell_header,num_pins"}
    if { [info exists output_feature(cell_is_flop)] } { set cell_header "$cell_header,is_flop"}
    if { [info exists output_feature(cell_area)] } { set cell_header "$cell_header,area"}
    if { [info exists output_feature(cell_leakage)] } { set cell_header "$cell_header,leakage"}
    if { [info exists output_feature(cell_switching)] } { set cell_header "$cell_header,switching"}
    if { [info exists output_feature(cell_internal)] } { set cell_header "$cell_header,internal"}

    puts $cell_feature_file $cell_header
}



if {[info exists connection_file]} { puts $connection_file "pin,direction,net" }


if { $has_pin_feature_file == "0" || $has_net_feature_file == "0" || $has_cell_feature_file == "0" } {
	setExtractRCMode -engine preRoute -coupled false
	extractRC
	rcOut -spef "${TARGET_DIR}/${STEP}.spef"
} else {
	if { $has_connection_file == 1 } { exit }
}

#### Innovus setting ####
set timing_path_based_enable_infinite_depth_mode true
set_pba_mode -epba_bounded_mode true
set timing_enable_simultaneous_setup_hold_mode true

set design_clock [lindex [get_db [get_clocks] .period] 0]

array set is_pin_done {}

if { $has_pin_feature_file == "0" || $has_connection_file == "0" } {
	set nets [get_nets]
	set output_pins [get_db $nets .driver_pins.name]
	set input_pins [get_db $nets .load_pins.name]

	set pins "$output_pins $input_pins"

	foreach pin $pins {
		set pin [get_pins $pin]
		set obj_type [get_db $pin .obj_type]

		if {$obj_type == "pin"} {
			set term_name [get_db $pin .name]
			set pin_features "$term_name"

			## If you have done the pin/port, continue ##
			if { [info exists is_pin_done($term_name)] } {
				continue
			} else {
				set is_pin_done($term_name) 1
			}

			set is_port [get_db [get_pins $pin] .net.is_external]
			if { $is_port == "true" } {
				continue
			}

			set pin_max_slack_rise [get_db $pin .slack_max_rise]
			set pin_max_slack_fall [get_db $pin .slack_max_fall]
			set pin_min_slack_rise [get_db $pin .slack_min_rise]
			set pin_min_slack_fall [get_db $pin .slack_min_fall]


			if { [info exists connection_file] } {
				set pin_name $term_name
				set net_name [get_db $pin .net.name]
				set pin_direction [get_db $pin .direction]

				puts $connection_file "$pin_name,$pin_direction,$net_name"

				if { $has_pin_feature_file == "1" } {
					continue
				}
			}

			if { [info exists output_feature(pin_direction)] } { 
				set direction [get_db $pin .direction]

				if { $direction == "in" } {
					set direction 1
				} elseif { $direction == "out" } {
					#### If this pin is out pin, then skip
					continue
					set direction 0
				} else {
					set direction 2
				}
				set pin_features "$pin_features,$direction"
			}

			if { [info exists output_feature(pin_position)] } { 
				set pin_x_axis [get_db $pin .location.x]
				set pin_y_axis [get_db $pin .location.y]

				set pin_features "$pin_features,$pin_x_axis,$pin_y_axis"
			}

			if { [info exists output_feature(pin_capacitance)] } {
				set pin_max_cap_rise [get_db $pin .capacitance_max_rise]
				set pin_max_cap_fall [get_db $pin .capacitance_max_fall]
				set pin_min_cap_rise [get_db $pin .capacitance_min_rise]
				set pin_min_cap_fall [get_db $pin .capacitance_min_fall]

				set pin_features "$pin_features,$pin_max_cap_rise,$pin_max_cap_fall,$pin_min_cap_rise,$pin_min_cap_fall"
			}

			if { [info exists output_feature(pin_num_fanout)] } {
				set pin_num_fanout [get_db $pin .fanout]

				set pin_features "$pin_features,$pin_num_fanout"
			}

			if { [info exists output_feature(pin_is_special)] } {
				set pin_is_special [get_db $pin .is_special]

				set pin_features "$pin_features,$pin_is_special"
			}

			if { [info exists output_feature(pin_slack)] } {
				if {$pin_min_slack_rise == "inf" && $pin_min_slack_fall == "inf"} {
					set pin_min_slack_rise 0.0
					set pin_min_slack_fall 0.0
				}

				set pin_features "$pin_features,$pin_max_slack_rise,$pin_max_slack_fall,$pin_min_slack_rise,$pin_min_slack_fall"
			}

			if { [info exists output_feature(pin_arrival)] } {
				set pin_max_arrival_rise [get_db $pin .arrival_max_rise]
				set pin_max_arrival_fall [get_db $pin .arrival_max_fall]
				set pin_min_arrival_rise [get_db $pin .arrival_min_rise]
				set pin_min_arrival_fall [get_db $pin .arrival_min_fall]

				if {$pin_min_arrival_rise == "no_value" && $pin_min_arrival_fall == "no_value"} {
					set pin_min_arrival_rise 0.0
					set pin_min_arrival_fall 0.0
				}   	
				
				set pin_features "$pin_features,$pin_max_arrival_rise,$pin_max_arrival_fall,$pin_min_arrival_rise,$pin_min_arrival_fall"
			}

			if { [info exists output_feature(pin_slew)] } {
				set pin_max_slew_rise [get_db $pin .slew_max_rise]
				set pin_max_slew_fall [get_db $pin .slew_max_fall]
				set pin_min_slew_rise [get_db $pin .slew_min_rise]
				set pin_min_slew_fall [get_db $pin .slew_min_fall]

				set pin_features "$pin_features,$pin_max_slew_rise,$pin_max_slew_fall,$pin_min_slew_rise,$pin_min_slew_fall"
			}

			if {[ info exists pin_feature_file ]} {
				puts $pin_feature_file $pin_features
			}
		}
	}
}


array set is_net_done {}

if { $has_net_feature_file == "0" } {
	foreach_in_collection net [get_nets] {
		set net_name [get_db $net .name]		

		set is_driving_port [get_db $net .is_external]

		if { $is_driving_port == true } { continue }

		#### If this pin is port.

		## If you have done the net, continue ##
		if { [info exists is_net_done($net_name)] } {
			continue
		} else {
			set is_net_done($net_name) 1
		}
		set net_features "$net_name"
		
		if { [info exists output_feature(net_BB)] } {
			set net_lx [get_db $net .bbox.ll.x]
			set net_ly [get_db $net .bbox.ll.y]
			set net_ux [get_db $net .bbox.ur.x]
			set net_uy [get_db $net .bbox.ur.y]

			set area [expr ($net_ux-$net_lx)*($net_uy-$net_ly)]

			set net_features "$net_features,$net_lx,$net_ly,$net_ux,$net_uy,$area"
		}

		if { [info exists output_feature(net_driving_pin)] } {
			set net_driving_pin_x [get_db $net .driver_pins.location.x]
			set net_driving_pin_y [get_db $net .driver_pins.location.y]

			
			set net_features "$net_features,$net_driving_pin_x,$net_driving_pin_y"
		}

		if { [info exists output_feature(net_num_fanout)] } {
			set net_num_fanout [get_db $net .num_loads]

			set net_features "$net_features,$net_num_fanout"
		}


		if { [info exists output_feature(net_pin_capacitance)] } {
			set net_pin_max_cap_rise [get_db $net .pin_capacitance_max_rise]
			set net_pin_max_cap_fall [get_db $net .pin_capacitance_max_fall]
			set net_pin_min_cap_rise [get_db $net .pin_capacitance_min_rise]
			set net_pin_min_cap_fall [get_db $net .pin_capacitance_min_fall]

			set net_features "$net_features,$net_pin_max_cap_rise,$net_pin_max_cap_fall,$net_pin_min_cap_rise,$net_pin_min_cap_fall"
		}

		if { [info exists output_feature(net_wire_capacitance)] } {
			set net_wire_max_cap_rise [get_db $net .wire_capacitance_max_rise]
			set net_wire_max_cap_fall [get_db $net .wire_capacitance_max_fall]
			set net_wire_min_cap_rise [get_db $net .wire_capacitance_min_rise]
			set net_wire_min_cap_fall [get_db $net .wire_capacitance_min_fall]

			set net_features "$net_features,$net_wire_max_cap_rise,$net_wire_max_cap_fall,$net_wire_min_cap_rise,$net_wire_min_cap_fall"
		}

		if { [info exists output_feature(net_resistance)] } {
			set net_wire_resistance_max [get_db $net .resistance_max]	
			set net_wire_resistance_min [get_db $net .resistance_min]

			set net_features "$net_features,$net_wire_resistance_max,$net_wire_resistance_min"
		}

		if { [info exists output_feature(net_length)] } {
			set net_wire_length 0
			set net_wire_lengths [get_db $net .wires.length]
			
			foreach length $net_wire_lengths {
				set net_wire_length [expr $net_wire_length+$length]
			}

			set net_features "$net_features,$net_wire_length"
		}

		if { [info exists output_feature(net_num_pins)] } {
			set net_num_pins [llength [dbQuery -objType instTerm  -areas "$net_lx $net_ly $net_ux $net_uy"]]

			set net_features "$net_features,$net_num_pins"
		}

		if { [info exists output_feature(net_num_nets)] } {
			set net_num_nets [llength [dbQuery -objType net -areas "$net_lx $net_ly $net_ux $net_uy"]]

			set net_features "$net_features,$net_num_nets"
		}

		if { [info exists net_feature_file] } {
			puts $net_feature_file $net_features
		}
	}
}

array set is_cell_done {}

if { $has_cell_feature_file == "0" } {
	foreach_in_collection cell [get_cells] {
		set cell_name [get_db $cell .name]		
		set obj_type [get_db [get_cells $cell] .obj_type]

		if { $obj_type == "inst" } { 
			if { [info exists is_cell_done($cell_name)] } {
				continue
			} else {
				set is_cell_done($cell_name) 1
			}
			set cell_features "$cell_name"
			
			if { [info exists output_feature(cell_num_pins)] } {
				set cell_num_pins [llength [get_db [get_cells $cell] .pins]]
				
				set cell_features "$cell_features,$cell_num_pins"
			}
			if { [info exists output_feature(cell_is_flop)] } {
				set cell_is_flop [get_db [get_cells $cell] .is_flop]
				
				if { $cell_is_flop == "false" } { set cell_is_flop 0} \
				elseif { $cell_is_flop == "true" } { set cell_is_flop 1}

				set cell_features "$cell_features,$cell_is_flop"
			}
			if { [info exists output_feature(cell_area)] } {
				set cell_area [get_db [get_cells $cell] .area]
				
				set cell_features "$cell_features,$cell_area"
			}
			if { [info exists output_feature(cell_leakage)] } {
				set cell_leakage [get_db [get_cells $cell] .power_leakage]
				
				set cell_features "$cell_features,$cell_leakage"
			}
			if { [info exists output_feature(cell_switching)] } {
				set cell_switching [get_db [get_cells $cell] .power_switching]
				
				set cell_features "$cell_features,$cell_switching"
			}
			if { [info exists output_feature(cell_internal)] } {
				set cell_internal [get_db [get_cells $cell] .power_internal]
				
				set cell_features "$cell_features,$cell_internal"
			}
			if { [info exists cell_feature_file] } {
				puts $cell_feature_file $cell_features
			}
		}
	}
}


if { [info exists pin_feature_file] } { 
	close $pin_feature_file 
	unset pin_feature_file
}
if { [info exists net_feature_file] } { 
	close $net_feature_file 
	unset net_feature_file
}
if { [info exists cell_feature_file] } { 
	close $cell_feature_file 
	unset cell_feature_file
}
if { [info exists connection_file] } { 
	close $connection_file
	unset connection_file
}

array unset is_pin_done
array unset is_net_done
array unset is_cell_done

exit
