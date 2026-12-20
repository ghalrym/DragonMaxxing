#include "io.hpp"
#include "micro.hpp"
#include "strategy.hpp"
#include "types.hpp"

#include <iostream>
#include <string>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    const std::string bot_name = "Hydrogen";

    std::string line;
    if (!h2::io::read_line(line)) return 0;
    int my_id = std::stoi(line);

    if (!h2::io::read_line(line)) return 0;
    h2::io::FastScanner dim_sc(line);
    int width = dim_sc.next_int();
    int height = dim_sc.next_int();

    // Initial map (Turn 0, up to 60s allowed)
    if (!h2::io::read_line(line)) return 0;
    h2::GameState init_state = h2::io::parse_map(line, my_id, width, height, 0, 2);
    int num_init_players = init_state.alive_players;

    // Send bot name to start Turn 1
    std::cout << bot_name << '\n' << std::flush;

    h2::StrategyMemory mem;
    std::string out_buf;
    out_buf.reserve(4096);

    for (int turn = 1;; ++turn) {
        if (!h2::io::read_line(line)) break;
        if (line.empty()) continue;

        h2::GameState st = h2::io::parse_map(line, my_id, width, height, turn, num_init_players);
        h2::StrategicPlan plan = h2::plan_strategy(st, mem);
        std::vector<h2::Move> moves = h2::micro::solve_moves(st, plan);
        h2::io::send_moves(moves, out_buf);
    }

    return 0;
}
