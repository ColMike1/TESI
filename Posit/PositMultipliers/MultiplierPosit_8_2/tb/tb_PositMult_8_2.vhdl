library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;
use ieee.std_logic_textio.all;

entity tb_PositMult is
end entity;

architecture sim of tb_PositMult is
    component PositMult is
        port (
            X : in  std_logic_vector(7 downto 0);
            Y : in  std_logic_vector(7 downto 0);
            R : out std_logic_vector(7 downto 0)
        );
    end component;

    signal s_X : std_logic_vector(7 downto 0) := (others => '0');
    signal s_Y : std_logic_vector(7 downto 0) := (others => '0');
    signal s_R : std_logic_vector(7 downto 0);
begin

    uut : PositMult
        port map (
            X => s_X,
            Y => s_Y,
            R => s_R
        );

    stim_proc : process
        file out_file : text open write_mode is "results/multiplier_results.txt";
        variable row_line    : line;
        variable plus_str    : string(1 to 3) := " + ";
        variable eq_str      : string(1 to 3) := " = ";
    begin
        for i in 0 to 255 loop
            for j in 0 to 255 loop
                s_X <= std_logic_vector(to_unsigned(i, 8));
                s_Y <= std_logic_vector(to_unsigned(j, 8));

                wait for 10 ns;

                write(row_line, s_X);
                write(row_line, plus_str);
                write(row_line, s_Y);
                write(row_line, eq_str);
                write(row_line, s_R);
                writeline(out_file, row_line);
            end loop;
        end loop;

        file_close(out_file);
        report "Simulazione completata: 65536 combinazioni salvate in sum_results.txt" severity note;
        wait;
    end process;

end architecture;