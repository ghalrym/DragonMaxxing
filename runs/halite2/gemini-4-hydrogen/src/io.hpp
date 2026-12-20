#pragma once

#include "types.hpp"

#include <cstdlib>
#include <iostream>
#include <string>

namespace h2 {
namespace io {

class FastScanner {
    const char* p_;
    const char* end_;
public:
    FastScanner(const std::string& s) : p_(s.data()), end_(s.data() + s.size()) {}

    void skip_ws() {
        while (p_ < end_ && (*p_ == ' ' || *p_ == '\t' || *p_ == '\r' || *p_ == '\n')) ++p_;
    }

    int next_int() {
        skip_ws();
        bool neg = false;
        if (p_ < end_ && *p_ == '-') { neg = true; ++p_; }
        int val = 0;
        while (p_ < end_ && *p_ >= '0' && *p_ <= '9') {
            val = val * 10 + (*p_ - '0');
            ++p_;
        }
        return neg ? -val : val;
    }

    double next_double() {
        skip_ws();
        char* next_p = nullptr;
        double v = std::strtod(p_, &next_p);
        p_ = next_p;
        return v;
    }
};

inline bool read_line(std::string& line) {
    if (!std::getline(std::cin, line)) return false;
    return true;
}

inline GameState parse_map(const std::string& line, int my_id, int width, int height, int turn, int num_init_players) {
    GameState st;
    st.my_id = my_id;
    st.width = width;
    st.height = height;
    st.turn = turn;
    st.num_initial_players = num_init_players;

    FastScanner sc(line);
    int num_players = sc.next_int();
    st.alive_players = num_players;
    st.player_ship_counts.assign(4, 0);
    st.player_miner_counts.assign(4, 0);

    for (int i = 0; i < num_players; ++i) {
        int pid = sc.next_int();
        int num_ships = sc.next_int();
        if (pid >= 0 && pid < 4) st.player_ship_counts[pid] = num_ships;

        for (int j = 0; j < num_ships; ++j) {
            Ship s;
            s.id = sc.next_int();
            s.pos.x = sc.next_double();
            s.pos.y = sc.next_double();
            s.health = sc.next_int();
            (void)sc.next_double(); // deprecated vel_x
            (void)sc.next_double(); // deprecated vel_y
            s.docking_status = static_cast<DockingStatus>(sc.next_int());
            s.docked_planet = sc.next_int();
            s.docking_progress = sc.next_int();
            s.weapon_cooldown = sc.next_int();
            s.owner = pid;
            s.is_mine = (pid == my_id);
            s.idx = (int)st.ships.size();

            if (s.is_mine) {
                st.my_ship_indices.push_back(s.idx);
            } else {
                st.enemy_ship_indices.push_back(s.idx);
            }
            if (pid >= 0 && pid < 4 && (s.docking_status == DockingStatus::Docked || s.docking_status == DockingStatus::Docking)) {
                st.player_miner_counts[pid]++;
            }
            st.ships.push_back(s);
        }
    }

    int num_planets = sc.next_int();
    st.planets.reserve(num_planets);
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
        int owner = sc.next_int();
        p.owned = (owned == 1);
        p.owner = p.owned ? owner : -1;
        int n_docked = sc.next_int();
        p.docked_ship_ids.reserve(n_docked);
        for (int k = 0; k < n_docked; ++k) {
            p.docked_ship_ids.push_back(sc.next_int());
        }
        p.idx = i;
        p.occupied_spots = n_docked;
        p.free_spots = std::max(0, p.docking_spots - n_docked);
        if (p.owned) {
            if (p.owner == my_id) p.my_docked = n_docked;
            else p.enemy_docked = n_docked;
        }
        st.planets.push_back(std::move(p));
    }

    return st;
}

inline void send_moves(const std::vector<Move>& moves, std::string& out_buf) {
    out_buf.clear();
    for (const Move& m : moves) {
        switch (m.type) {
            case MoveType::Noop:
                break;
            case MoveType::Undock:
                out_buf += "u ";
                out_buf += std::to_string(m.ship_id);
                out_buf += ' ';
                break;
            case MoveType::Dock:
                out_buf += "d ";
                out_buf += std::to_string(m.ship_id);
                out_buf += ' ';
                out_buf += std::to_string(m.planet_id);
                out_buf += ' ';
                break;
            case MoveType::Thrust:
                out_buf += "t ";
                out_buf += std::to_string(m.ship_id);
                out_buf += ' ';
                out_buf += std::to_string(m.thrust);
                out_buf += ' ';
                out_buf += std::to_string(m.angle_deg);
                out_buf += ' ';
                break;
        }
    }
    out_buf += '\n';
    std::cout.write(out_buf.data(), (std::streamsize)out_buf.size());
    std::cout.flush();
}

} // namespace io
} // namespace h2
