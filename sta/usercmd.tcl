# Portions Copyright © 2022 Synopsys, Inc. All rights reserved. Portions of
# these TCL scripts are proprietary to and owned by Synopsys, Inc. and may only
# be used for internal use by educational institutions (including United States
# government labs, research institutes and federally funded research and
# development centers) on Synopsys tools for non-profit research, development,
# instruction, and other non-commercial uses or as otherwise specifically set forth
# by written agreement with Synopsys. All other use, reproduction, modification, or
# distribution of these TCL scripts is strictly prohibited.

proc max { a b } {
    if {$a != "NA" && $b != "NA"} {
        if { $a < $b } {
            return $b
        } else {
            return $a
        }
    } else {
        if {$a == "NA"} {
            return $b
        } else {
            return $a
        }
    }
}

proc min { a b } {
    if { $a < $b } {
        return $a
    } else {
        return $b
    }
}


proc netParse {} {
    set nets [get_nets]
    foreach_in_collection net $nets {
        set netInfo []
        set inPinList []
        set outPin []
        set inPort []
        set outPort []

        set driver [get_object_name [get_attribute -class net $net leaf_drivers]]
        set loads [get_attribute -class net $net leaf_loads]

        if {[regexp {/} $driver]} {set outPin $driver} \
        else {set inPort $driver}

        foreach_in_collection ll $loads {
            set ll [get_object_name $ll]
            if {[regexp {/} $ll]} {lappend inPinList $ll} \
            else {set outPort $ll}
        }

        if { $inPinList == "" && $outPin == "" && $inPort == "" && $outPort == "" } { continue }

        dict append netInfo inPinList $inPinList
        dict append netInfo outPin $outPin
        dict append netInfo inPort $inPort
        dict append netInfo outPort $outPort
        lappend netList $netInfo
    }

    return $netList
}


proc get_pin2pin_attribute { outPin inPin } {
    if { [regexp {/} $outPin] } {
        set fromMaxRise [get_attribute -class pin $outPin max_rise_arrival]
        set fromMaxFall [get_attribute -class pin $outPin max_fall_arrival]

		if { $fromMaxRise == "" || $fromMaxFall == "" } { return "" }

        set fromMaxTran [get_attribute -class pin $outPin actual_transition_max]
    } else { return "" }

    if {[regexp {/} $inPin]} {
        set toMaxRise [get_attribute -class pin $inPin max_rise_arrival]
        set toMaxFall [get_attribute -class pin $inPin max_fall_arrival]

		if { $toMaxRise == "" || $toMaxFall == "" } { return "" }

        set toMaxTran [get_attribute -class pin $inPin actual_transition_max]
    } else { return "" }

    return [list $fromMaxRise $fromMaxFall $fromMaxTran $toMaxRise $toMaxFall $toMaxTran]
}


proc extractPin { netList dir prefix } {
	set wire_delay_file [open "${dir}/${prefix}_wire_delay.csv" w]
	puts $wire_delay_file "fromPinName,toPinName,fromMaxRise,fromMaxFall,fromMaxTran,toMaxRise,toMaxFall,toMaxTran"

    foreach net $netList {
        set fromPinName [dict get $net outPin]
        if {$fromPinName == ""} {continue}
        set toPinNames [dict get $net inPinList]

        foreach toPinName $toPinNames {
            set pathAttr [get_pin2pin_attribute $fromPinName $toPinName]
			if { $pathAttr == "" } { continue }

            set fromMaxRise [lindex $pathAttr 0]
            set fromMaxFall [lindex $pathAttr 1]
            set fromMaxTran [lindex $pathAttr 2]
			
            set toMaxRise [lindex $pathAttr 3]
            set toMaxFall [lindex $pathAttr 4]
            set toMaxTran [lindex $pathAttr 5]


            puts $wire_delay_file "$fromPinName,$toPinName,$fromMaxRise,$fromMaxFall,$fromMaxTran,$toMaxRise,$toMaxFall,$toMaxTran"
        }
    }

	close $wire_delay_file

	set cell_delay_file [open "${dir}/${prefix}_cell_delay.csv" w]
	puts $cell_delay_file "fromPinName,toPinName,fromMaxRise,fromMaxFall,fromMaxTran,toMaxRise,toMaxFall,toMaxTran"


    foreach net $netList {
        set toPinName [dict get $net outPin]
        if {$toPinName == ""} {continue}
	
		set is_flop [get_attribute -class cell [get_cells -of_objects $toPinName] is_sequential]
		if {$is_flop == "true"} {continue}

        set fromPins [get_pins -of_objects [get_cells -of_objects $toPinName]]

        foreach_in_collection fromPin $fromPins {
			if { [get_attribute -class pin $fromPin direction] == "out" } { continue }

			set fromPinName [get_object_name $fromPin]

            set pathAttr [get_pin2pin_attribute $fromPinName $toPinName]
			if { $pathAttr == "" } { continue }

            set fromMaxRise [lindex $pathAttr 0]
            set fromMaxFall [lindex $pathAttr 1]
            set fromMaxTran [lindex $pathAttr 2]
			
            set toMaxRise [lindex $pathAttr 3]
            set toMaxFall [lindex $pathAttr 4]
            set toMaxTran [lindex $pathAttr 5]


            puts $cell_delay_file "$fromPinName,$toPinName,$fromMaxRise,$fromMaxFall,$fromMaxTran,$toMaxRise,$toMaxFall,$toMaxTran"
        }
    }

	close $cell_delay_file
}
