#pragma once

#include <cstdlib>
#include <iostream>

#include "log.hpp"
#include "hlt_in.hpp"
#include "hlt_out.hpp"

namespace hlt {
    struct Metadata {
        const PlayerId player_id;
        const Map initial_map;
    };

    /// Initialize our bot with the given name, getting back some metadata.
    static Metadata initialize(const std::string& bot_name) {
        std::cout.sync_with_stdio(false);

        std::stringstream iss1(in::get_string());
        int player_id;
        iss1 >> player_id;

        std::stringstream iss2(in::get_string());
        int map_width;
        int map_height;
        iss2 >> map_width >> map_height;

        const char* bot_dir = std::getenv("HALITE_BOT_DIR");
        std::string log_path = std::to_string(player_id) + "_" + bot_name + ".log";
        if (bot_dir != nullptr && bot_dir[0] != '\0') {
            log_path = std::string(bot_dir) + "/logs/" + log_path;
        }
        Log::open(log_path);

        in::setup(bot_name, map_width, map_height);

        return {
                static_cast<PlayerId>(player_id),
                hlt::in::get_map()
        };
    }
}
