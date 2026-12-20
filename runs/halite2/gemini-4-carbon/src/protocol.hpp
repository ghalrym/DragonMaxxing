#pragma once

#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <fcntl.h>
#include <iostream>
#include <sstream>
#include <string>
#include <unistd.h>
#include <unordered_map>
#include <unordered_set>
#include <vector>

#include "types.hpp"

namespace hyp {

struct GameState {
    int my_id = 0;
    int num_players = 2;
    int map_width = 240;
    int map_height = 160;
    int max_turns = 295;
    int turn = -1; // -1 on initial pre-game map, 0 on first turn, ...

    Vec2 map_center;
    Vec2 my_corner;
    std::unordered_map<int, Vec2> initial_spawn;
    std::unordered_map<int, Vec2> prev_ship_pos;
    std::unordered_map<int, std::unordered_set<int>> seen_ships_by_player;

    // Current turn entities
    std::vector<Ship> my_ships;
    std::vector<Ship> enemy_ships;
    std::vector<Ship> all_ships;
    std::unordered_map<int, int> ship_idx_by_id;
    std::unordered_map<int, int> player_ship_count;
    std::unordered_map<int, int> player_undocked_count;
    std::unordered_map<int, int> player_planet_count;
    std::unordered_map<int, int> player_total_produced;

    std::vector<Planet> planets;
    std::unordered_map<int, int> planet_idx_by_id;

    std::chrono::steady_clock::time_point turn_start;

    double elapsed_ms() const {
        auto now = std::chrono::steady_clock::now();
        return std::chrono::duration<double, std::milli>(now - turn_start).count();
    }

    bool init(const std::string& bot_name) {
#ifdef F_SETPIPE_SZ
        // Ensure stdin/stdout kernel pipe buffers are maximized up to /proc/sys/fs/pipe-max-size (1 MB)
        // so large 4-player 1000+ ship maps (>64 KB) never overflow default 64 KB Linux pipes!
        for (int sz : {1048576, 524288, 262144, 131072}) {
            if (::fcntl(STDIN_FILENO, F_SETPIPE_SZ, sz) >= 0) break;
        }
        for (int sz : {524288, 262144, 131072}) {
            if (::fcntl(STDOUT_FILENO, F_SETPIPE_SZ, sz) >= 0) break;
        }
#endif
        std::ios::sync_with_stdio(false);
        std::cin.tie(nullptr);

        (void)trig();

        std::string line;
        if (!std::getline(std::cin, line)) return false;
        {
            std::istringstream iss(line);
            iss >> my_id;
        }
        if (!std::getline(std::cin, line)) return false;
        {
            std::istringstream iss(line);
            iss >> map_width >> map_height;
        }
        map_center = {map_width * 0.5, map_height * 0.5};
        max_turns = std::min(300, 100 + static_cast<int>(std::sqrt(static_cast<double>(map_width * map_height))));

        if (!read_turn_map()) return false;

        std::unordered_map<int, int> cnt;
        for (const auto& s : all_ships) {
            initial_spawn[s.owner] += s.pos;
            cnt[s.owner] += 1;
        }
        for (auto& kv : initial_spawn) {
            if (cnt[kv.first] > 0) {
                kv.second = kv.second * (1.0 / cnt[kv.first]);
            }
        }
        Vec2 sp = initial_spawn[my_id];
        my_corner = {
            sp.x < map_width * 0.5 ? 0.0 : static_cast<double>(map_width),
            sp.y < map_height * 0.5 ? 0.0 : static_cast<double>(map_height)
        };

        std::cout << bot_name << '\n' << std::flush;
        return std::cout.good();
    }

    bool read_turn_map() {
        std::string line;
        bool got_any = false;
        while (std::getline(std::cin, line)) {
            bool non_ws = false;
            for (char c : line) {
                if (c > ' ') { non_ws = true; break; }
            }
            if (non_ws) {
                got_any = true;
                break;
            }
        }
        if (!got_any) return false;

        turn_start = std::chrono::steady_clock::now();
        turn += 1;

        const char* p = line.c_str();
        char* endp = nullptr;

        auto next_int = [&]() -> int {
            long v = std::strtol(p, &endp, 10);
            p = endp;
            return static_cast<int>(v);
        };
        auto next_double = [&]() -> double {
            double v = std::strtod(p, &endp);
            p = endp;
            return v;
        };

        int np = next_int();
        if (turn == 0) {
            num_players = np;
        }

        my_ships.clear();
        enemy_ships.clear();
        all_ships.clear();
        ship_idx_by_id.clear();
        player_ship_count.clear();
        player_undocked_count.clear();
        player_planet_count.clear();

        for (int i = 0; i < np; ++i) {
            int pid = next_int();
            int nships = next_int();
            player_ship_count[pid] = nships;
            int undocked_c = 0;

            for (int j = 0; j < nships; ++j) {
                Ship s;
                s.owner = pid;
                s.id = next_int();
                s.pos.x = next_double();
                s.pos.y = next_double();
                s.health = next_int();
                (void)next_double();
                (void)next_double();
                s.dock_status = static_cast<DockStatus>(next_int());
                s.docked_planet = next_int();
                s.dock_progress = next_int();
                s.cooldown = next_int();

                auto it = prev_ship_pos.find(s.id);
                if (it != prev_ship_pos.end()) {
                    s.inferred_vel = s.pos - it->second;
                } else {
                    s.inferred_vel = {0.0, 0.0};
                }
                if (s.is_undocked()) undocked_c++;
                seen_ships_by_player[pid].insert(s.id);

                int idx = static_cast<int>(all_ships.size());
                all_ships.push_back(s);
                ship_idx_by_id[s.id] = idx;
                if (pid == my_id) {
                    my_ships.push_back(s);
                } else {
                    enemy_ships.push_back(s);
                }
            }
            player_undocked_count[pid] = undocked_c;
            player_total_produced[pid] = std::max(0, static_cast<int>(seen_ships_by_player[pid].size()) - 3);
        }

        prev_ship_pos.clear();
        prev_ship_pos.reserve(all_ships.size() * 2 + 8);
        for (const auto& s : all_ships) {
            prev_ship_pos[s.id] = s.pos;
        }

        int nplanets = next_int();
        planets.clear();
        planets.reserve(nplanets);
        planet_idx_by_id.clear();

        for (int i = 0; i < nplanets; ++i) {
            Planet pl;
            pl.id = next_int();
            pl.pos.x = next_double();
            pl.pos.y = next_double();
            pl.health = next_int();
            pl.radius = next_double();
            pl.docking_spots = next_int();
            pl.current_production = next_int();
            pl.remaining_production = next_int();
            int owned_flag = next_int();
            int owner_raw = next_int();
            if (owned_flag == 1) {
                pl.owned = true;
                pl.owner = owner_raw;
                player_planet_count[pl.owner] += 1;
            } else {
                pl.owned = false;
                pl.owner = -1;
            }
            int ndocked = next_int();
            pl.docked_ships.resize(ndocked);
            for (int k = 0; k < ndocked; ++k) {
                pl.docked_ships[k] = next_int();
            }
            int idx = static_cast<int>(planets.size());
            planets.push_back(std::move(pl));
            planet_idx_by_id[planets.back().id] = idx;
        }

        return true;
    }

    static bool send_moves(const std::vector<Move>& moves) {
        std::ostringstream oss;
        for (const Move& m : moves) {
            switch (m.kind) {
                case MoveKind::Noop:
                    break;
                case MoveKind::Thrust:
                    if (m.thrust > 0) {
                        oss << "t " << m.ship_id << ' ' << m.thrust << ' ' << clip_deg(m.angle_deg) << ' ';
                    }
                    break;
                case MoveKind::Dock:
                    oss << "d " << m.ship_id << ' ' << m.planet_id << ' ';
                    break;
                case MoveKind::Undock:
                    oss << "u " << m.ship_id << ' ';
                    break;
            }
        }
        std::cout << oss.str() << '\n' << std::flush;
        return std::cout.good();
    }
};

} // namespace hyp
