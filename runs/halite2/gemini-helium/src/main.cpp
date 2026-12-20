#include "io.hpp"
#include "bot.hpp"
#include <string>

int main(int argc, char** argv) {
    bot::Params params;
    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--params" && i + 1 < argc) {
            params.apply_overrides(argv[++i]);
        }
    }

    bot::io::Client client;
    bot::GameState state;
    if (!client.init("HeliumNova", state)) {
        return 0;
    }

    bot::HeliumBot brain;
    brain.P = params;
    brain.init(state);

    for (;;) {
        if (!client.next_turn(state)) break;
        std::vector<bot::Move> moves = brain.play_turn(state);
        if (!client.send_moves(moves)) break;
    }
    return 0;
}
