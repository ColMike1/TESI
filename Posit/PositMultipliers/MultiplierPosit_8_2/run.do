quit -sim

vlib work
vmap work work

vcom -2008 src/PositMult_8_2.vhdl
vcom -2008 tb/tb_PositMult_8_2.vhdl

vsim -t 1ns work.tb_PositMult

# add wave -r /*
run -all