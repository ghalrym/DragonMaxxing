#include "strategy.hpp"

#include <iostream>
#include <string>
#include <cstdlib>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    const std::string BOT_NAME = "Hyperion";

    // Pre-initialize trig lookup table during init
    (void)hyperion::trig();

    hyperion::GameState state;
    hyperion::Strategy strategy;

    // Halite II Init Handshake:
    // Line 1: player_id
    // Line 2: map_width map_height
    // Line 3: initial map state (turn 0 pre-game)
    // Bot responds with BOT_NAME\n, then receives turn 1, 2, ...
    std::string line1, line2, init_map;
    if (!std::getline(std::cin, line1)) return 0;
    if (!std::getline(std::cin, line2)) return 0;
    if (!std::getline(std::cin, init_map)) return 0;

    {
        hyperion::FastParser fp1(line1.c_str());
        state.my_id = fp1.next_int();
        hyperion::FastParser fp2(line2.c_str());
        state.width = fp2.next_int();
        state.height = fp2.next_int();
    }

    // Parse initial pre-game frame (turn 0 metadata)
    state.turn = 0;
    state.parse_frame(init_map);

    // Send bot name (flushed)
    std::fwrite(BOT_NAME.data(), 1, BOT_NAME.size(), stdout);
    std::fputc('\n', stdout);
    std::fflush(stdout);

    // Main game loop
    std::string frame_line;
    while (std::getline(std::cin, frame_line)) {
        if (frame_line.empty()) continue;
        state.parse_frame(frame_line);
        auto moves = strategy.compute_turn(state);
        hyperion::send_moves(moves);
        state.turn++;
    }

    return 0;
}
