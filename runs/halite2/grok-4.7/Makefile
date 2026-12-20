CXX ?= g++
CXXFLAGS ?= -std=c++17 -O3 -DNDEBUG -Wall -Wno-unused-function -I.

SRCS = bot.cpp hlt/hlt_in.cpp hlt/location.cpp hlt/map.cpp

.PHONY: all clean

all: MyBot

MyBot: $(SRCS) hlt/*.hpp
	$(CXX) $(CXXFLAGS) -o $@ $(SRCS)

clean:
	rm -f MyBot
