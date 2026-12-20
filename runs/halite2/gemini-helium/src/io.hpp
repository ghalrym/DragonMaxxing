#pragma once

#include "types.hpp"
#include <iostream>
#include <string>
#include <cstdlib>
#include <cstdio>
#include <vector>

namespace bot {
namespace io {

class FastScanner {
public:
    void load_line(const std::string& line) {
        ptr_ = line.c_str();
        end_ = ptr_ + line.size();
    }

    int next_int() {
        skip_ws();
        int sign = 1;
        if (ptr_ < end_ && *ptr_ == '-') { sign = -1; ++ptr_; }
        int val = 0;
        while (ptr_ < end_ && *ptr_ >= '0' && *ptr_ <= '9') {
            val = val * 10 + (*ptr_ - '0');
            ++ptr_;
        }
        return val * sign;
    }

    double next_double() {
        skip_ws();
        char* next = nullptr;
        double val = std::strtod(ptr_, &next);
        ptr_ = next ? next : end_;
        return val;
    }

private:
    void skip_ws() {
        while (ptr_ < end_ && (*ptr_ == ' ' || *ptr_ == '\t' || *ptr_ == '\r' || *ptr_ == '\n')) {
            ++ptr_;
        }
    }
    const char* ptr_ = nullptr;
    const char* end_ = nullptr;
};

struct Client {
    int my_id = 0;
    int width = 240;
    int height = 160;
    int turn = 0;
    std::string bot_name;
    std::string line_buf;
    std::string out_buf;

    bool init(const std::string& name, GameState& initial_state) {
        std::ios::sync_with_stdio(false);
        std::cin.tie(nullptr);
        bot_name = name;
        line_buf.reserve(65536);
        out_buf.reserve(8192);

        if (!std::getline(std::cin, line_buf)) return false;
        FastScanner s1;
        s1.load_line(line_buf);
        my_id = s1.next_int();

        if (!std::getline(std::cin, line_buf)) return false;
        FastScanner s2;
        s2.load_line(line_buf);
        width = s2.next_int();
        height = s2.next_int();

        turn = 0;
        return read_map(initial_state);
    }

    bool next_turn(GameState& state) {
        if (turn == 1) {
            // Send bot name after reading initial map (pre-game), right before reading turn 1 map.
            std::cout << bot_name << '\n' << std::flush;
            if (!std::cout.good()) return false;
        }
        return read_map(state);
    }

    bool read_map(GameState& state) {
        if (!std::getline(std::cin, line_buf)) return false;
        FastScanner sc;
        sc.load_line(line_buf);

        state.width = width;
        state.height = height;
        state.my_id = my_id;
        state.turn = turn;
        state.my_ships.clear();
        state.enemy_ships.clear();
        state.planets.clear();
        state.player_ship_counts.fill(0);
        state.player_undocked_counts.fill(0);
        state.player_docked_counts.fill(0);

        int num_players = sc.next_int();
        if (turn == 0) state.num_players_total = num_players;
        for (int i = 0; i < num_players; ++i) {
            int pid = sc.next_int();
            int nships = sc.next_int();
            if (pid >= 0 && pid < MAX_PLAYERS) {
                state.player_ship_counts[pid] = nships;
            }
            for (int j = 0; j < nships; ++j) {
                Ship sh;
                sh.id = sc.next_int();
                sh.pos.x = sc.next_double();
                sh.pos.y = sc.next_double();
                sh.health = sc.next_int();
                (void)sc.next_double(); // deprecated vx
                (void)sc.next_double(); // deprecated vy
                sh.status = static_cast<DockStatus>(sc.next_int());
                sh.docked_planet = sc.next_int();
                sh.docking_progress = sc.next_int();
                sh.weapon_cooldown = sc.next_int();
                sh.owner = pid;

                if (pid >= 0 && pid < MAX_PLAYERS) {
                    if (sh.is_undocked()) state.player_undocked_counts[pid]++;
                    else state.player_docked_counts[pid]++;
                }
                if (pid == my_id) state.my_ships.push_back(sh);
                else state.enemy_ships.push_back(sh);
            }
        }

        int num_planets = sc.next_int();
        state.planets.reserve(num_planets);
        for (int i = 0; i < num_planets; ++i) {
            Planet p;
            p.id = sc.next_int();
            p.pos.x = sc.next_double();
            p.pos.y = sc.next_double();
            p.health = sc.next_int();
            p.radius = sc.next_double();
            p.docking_spots = sc.next_int();
            p.current_production = sc.next_int();
            p.remaining_production = sc.next_int();
            int owned = sc.next_int();
            int owner_raw = sc.next_int();
            if (owned == 1) {
                p.owned = true;
                p.owner = owner_raw;
            } else {
                p.owned = false;
                p.owner = -1;
            }
            int ndocked = sc.next_int();
            p.docked_ships.reserve(ndocked);
            for (int j = 0; j < ndocked; ++j) {
                p.docked_ships.push_back(sc.next_int());
            }
            state.planets.push_back(std::move(p));
        }

        ++turn;
        return true;
    }

    bool send_moves(const std::vector<Move>& moves) {
        out_buf.clear();
        char tmp[64];
        for (const auto& m : moves) {
            int n = 0;
            switch (m.type) {
                case MoveType::Noop:
                    continue;
                case MoveType::Undock:
                    n = std::snprintf(tmp, sizeof(tmp), "u %d ", m.ship_id);
                    break;
                case MoveType::Dock:
                    n = std::snprintf(tmp, sizeof(tmp), "d %d %d ", m.ship_id, m.dock_to);
                    break;
                case MoveType::Thrust:
                    n = std::snprintf(tmp, sizeof(tmp), "t %d %d %d ", m.ship_id, m.thrust, m.angle_deg);
                    break;
            }
            if (n > 0) out_buf.append(tmp, static_cast<size_t>(n));
        }
        out_buf.push_back('\n');
        std::cout.write(out_buf.data(), static_cast<std::streamsize>(out_buf.size()));
        std::cout.flush();
        return std::cout.good();
    }
};

} // namespace io
} // namespace bot
