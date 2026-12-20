#include "protocol.hpp"
#include "strategy.hpp"

int main() {
    hyp::GameState gs;
    if (!gs.init("Hyperion")) {
        return 0;
    }

    hyp::Strategy strategy;
    while (gs.read_turn_map()) {
        std::vector<hyp::Move> moves = strategy.step(gs);
        if (!hyp::GameState::send_moves(moves)) {
            break;
        }
    }
    return 0;
}
