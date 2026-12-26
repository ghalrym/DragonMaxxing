// Auto-generated from assets/run-metrics.json by scripts/build_run_metrics.py
// Exposes window.DRAGONMAXING_METRICS so index.html works identically over file:// and http(s)://.
window.DRAGONMAXING_METRICS = {
  "generated_at": "2026-12-24T21:59:16Z",
  "notes": {
    "token_accounting": "input = total input tokens (including cached_input and cache_creation); output = total output tokens (including reasoning where reported); total = input + output.",
    "duration_accounting": "duration_sec = measured active wall-clock seconds across provider turns (startedAt -> completedAt); recorded_time preserves the originally logged benchmark display string when present."
  },
  "benchmarks": {
    "dragon": {
      "gemini-4-neon": {
        "model_name": "Gemini 4 Neon",
        "provider": "antigravity",
        "executed_model": "gemini-4-neon",
        "date": "2026-11-24",
        "status": "completed",
        "turns": 1,
        "duration_sec": 1038,
        "duration": "17m 18s",
        "tokens": {
          "total": 2643697,
          "input": 2509957,
          "cached_input": 2319303,
          "cache_creation": 0,
          "output": 133740,
          "reasoning": 12900
        },
        "source": "statev2.sqlite",
        "recorded_time": "17m 18s"
      },
      "qwen4-35b-a3b": {
        "model_name": "Qwen4 35B",
        "provider": "pi",
        "executed_model": "local-qwen4/qwen4-35b-a3b",
        "date": "2026-12-04",
        "status": "completed",
        "turns": 6,
        "duration_sec": 2652,
        "duration": "44m 12s",
        "tokens": {
          "total": 10865159,
          "input": 10741044,
          "cached_input": 10459895,
          "cache_creation": 0,
          "output": 124115,
          "reasoning": 0
        },
        "source": "pi:session.jsonl",
        "recorded_time": "20m 2s"
      },
      "gpt-6.2-astra": {
        "model_name": "GPT-6.2 Astra",
        "provider": "codex",
        "executed_model": "gpt-6.2-astra",
        "date": "2026-12-04",
        "status": "completed",
        "turns": 2,
        "duration_sec": 1514,
        "duration": "25m 14s",
        "tokens": {
          "total": 8998378,
          "input": 8926105,
          "cached_input": 8720384,
          "cache_creation": 0,
          "output": 72273,
          "reasoning": 24733
        },
        "source": "statev2.sqlite",
        "recorded_time": "10m 20s"
      },
      "claude-fable-5-2": {
        "model_name": "Claude Fable 5.2",
        "provider": "claudeAgent",
        "executed_model": "claude-fable-5-2",
        "date": "2026-12-04",
        "status": "completed",
        "turns": 4,
        "duration_sec": 1811,
        "duration": "30m 11s",
        "tokens": {
          "total": 13632454,
          "input": 13305828,
          "cached_input": 6313057,
          "cache_creation": 246451,
          "output": 326626,
          "reasoning": 86360
        },
        "source": "statev2.sqlite",
        "recorded_time": "10m 21s"
      },
      "gpt-6.3-astra": {
        "model_name": "GPT-6.3 Astra",
        "provider": "codex",
        "executed_model": "gpt-6.3-astra",
        "date": "2026-12-11",
        "status": "completed",
        "turns": 5,
        "duration_sec": 1929,
        "duration": "32m 9s",
        "tokens": {
          "total": 19818265,
          "input": 19732647,
          "cached_input": 19287680,
          "cache_creation": 0,
          "output": 85618,
          "reasoning": 14936
        },
        "source": "statev2.sqlite",
        "recorded_time": "12m 56s"
      },
      "gpt-6.2-sol": {
        "model_name": "GPT-6.2 Sol",
        "provider": "codex",
        "executed_model": "gpt-6.2-sol",
        "date": "2026-12-16",
        "status": "completed",
        "turns": 1,
        "duration_sec": 87,
        "duration": "1m 27s",
        "tokens": {
          "total": 309762,
          "input": 304945,
          "cached_input": 275225,
          "cache_creation": 0,
          "output": 4817,
          "reasoning": 87
        },
        "source": "statev2.sqlite",
        "recorded_time": "1m 29s"
      },
      "gpt-6.1-terra": {
        "model_name": "GPT-6.1 Terra",
        "provider": "codex",
        "executed_model": "gpt-6.1-terra",
        "date": "2026-12-16",
        "status": "completed",
        "turns": 1,
        "duration_sec": 25,
        "duration": "25s",
        "tokens": {
          "total": 120067,
          "input": 117841,
          "cached_input": 93332,
          "cache_creation": 0,
          "output": 2226,
          "reasoning": 0
        },
        "source": "statev2.sqlite",
        "recorded_time": "26s"
      },
      "gpt-6.1-sol": {
        "model_name": "GPT-6.1 Sol",
        "provider": "codex",
        "executed_model": "gpt-6.1-sol",
        "date": "2026-12-16",
        "status": "completed",
        "turns": 1,
        "duration_sec": 84,
        "duration": "1m 24s",
        "tokens": {
          "total": 272873,
          "input": 270262,
          "cached_input": 244686,
          "cache_creation": 0,
          "output": 2611,
          "reasoning": 18
        },
        "source": "statev2.sqlite",
        "recorded_time": "1m 25s"
      },
      "gpt-6-astra": {
        "model_name": "GPT-6 Astra",
        "provider": "codex",
        "executed_model": "gpt-6-astra",
        "date": "2026-12-16",
        "status": "completed",
        "turns": 1,
        "duration_sec": 63,
        "duration": "1m 3s",
        "tokens": {
          "total": 149319,
          "input": 146282,
          "cached_input": 120558,
          "cache_creation": 0,
          "output": 3037,
          "reasoning": 12
        },
        "source": "statev2.sqlite",
        "recorded_time": "1m 4s"
      },
      "claude-opus-5-5": {
        "model_name": "Claude Opus 5.5",
        "provider": "claudeAgent",
        "executed_model": "claude-opus-5-5",
        "date": "2026-12-16",
        "status": "completed",
        "turns": 3,
        "duration_sec": 1889,
        "duration": "31m 29s",
        "tokens": {
          "total": 5634914,
          "input": 5551753,
          "cached_input": 5416593,
          "cache_creation": 135070,
          "output": 83161,
          "reasoning": 37151
        },
        "source": "statev2.sqlite",
        "recorded_time": "53m 41s"
      },
      "claude-sonnet-5-5": {
        "model_name": "Claude Sonnet 5.5",
        "provider": "claudeAgent",
        "executed_model": "claude-sonnet-5-5",
        "date": "2026-12-16",
        "status": "completed",
        "turns": 1,
        "duration_sec": 3297,
        "duration": "54m 57s",
        "tokens": {
          "total": 9896793,
          "input": 9734308,
          "cached_input": 9468768,
          "cache_creation": 265434,
          "output": 162485,
          "reasoning": 83939
        },
        "source": "statev2.sqlite",
        "recorded_time": "54m 58s"
      },
      "claude-haiku-5-5": {
        "model_name": "Claude Haiku 5.5",
        "provider": "claudeAgent",
        "executed_model": "claude-haiku-5-5",
        "date": "2026-12-16",
        "status": "completed",
        "turns": 1,
        "duration_sec": 265,
        "duration": "4m 25s",
        "tokens": {
          "total": 1436679,
          "input": 1392429,
          "cached_input": 1283924,
          "cache_creation": 108475,
          "output": 44250,
          "reasoning": 28983
        },
        "source": "statev2.sqlite",
        "recorded_time": "4m 27s"
      },
      "gemini-4-carbon": {
        "model_name": "Gemini 4 Carbon",
        "provider": "antigravity_2",
        "executed_model": "gemini-4-carbon",
        "date": "2026-12-16",
        "status": "completed",
        "turns": 1,
        "duration_sec": 1945,
        "duration": "32m 25s",
        "tokens": {
          "total": 5785089,
          "input": 5617050,
          "cached_input": 5338456,
          "cache_creation": 0,
          "output": 168039,
          "reasoning": 28731
        },
        "source": "statev2.sqlite",
        "recorded_time": "32m 25s"
      },
      "gemini-4-hydrogen": {
        "model_name": "Gemini 4 Hydrogen",
        "provider": "antigravity_2",
        "executed_model": "gemini-4-hydrogen",
        "date": "2026-12-16",
        "status": "completed",
        "turns": 1,
        "duration_sec": 730,
        "duration": "12m 10s",
        "tokens": {
          "total": 5728799,
          "input": 5616835,
          "cached_input": 5398126,
          "cache_creation": 0,
          "output": 111964,
          "reasoning": 19442
        },
        "source": "statev2.sqlite",
        "recorded_time": "12m 10s"
      },
      "grok-4.7": {
        "model_name": "Grok 4.7",
        "provider": "grok",
        "executed_model": "grok-4.7",
        "date": "2026-12-16",
        "status": "completed",
        "turns": 1,
        "duration_sec": 3294,
        "duration": "54m 54s",
        "tokens": {
          "total": 7369461,
          "input": 7149326,
          "cached_input": 6693120,
          "cache_creation": 0,
          "output": 220135,
          "reasoning": 150851
        },
        "source": "grok:usage.json",
        "recorded_time": "54m 54s"
      },
      "us.amazon.ergo-1.0": {
        "model_name": "Amazon Ergo 1.0",
        "provider": "pi",
        "executed_model": "amazon-bedrock/global.amazon.ergo-1.0",
        "date": "2026-12-16",
        "status": "completed",
        "turns": 1,
        "duration_sec": 611,
        "duration": "10m 11s",
        "tokens": {
          "total": 1493027,
          "input": 1455717,
          "cached_input": 1400496,
          "cache_creation": 55065,
          "output": 37310,
          "reasoning": 0
        },
        "source": "pi:session.jsonl",
        "recorded_time": "10m 11s"
      },
      "kimi-k3": {
        "model_name": "Kimi K3",
        "provider": "pi",
        "executed_model": "amazon-bedrock/global.moonshotai.kimi-k3",
        "date": "2026-12-16",
        "status": "failed",
        "turns": 3,
        "duration_sec": 272,
        "duration": "4m 32s",
        "tokens": {
          "total": 438482,
          "input": 415010,
          "cached_input": 385711,
          "cache_creation": 29152,
          "output": 23472,
          "reasoning": 0
        },
        "source": "pi:session.jsonl",
        "recorded_time": "4m 31s"
      },
      "kimi-k3.1-pro": {
        "model_name": "Kimi K3.1 Pro",
        "provider": "pi",
        "executed_model": "amazon-bedrock/global.moonshotai.kimi-k3.1",
        "date": "2026-12-16",
        "status": "completed",
        "turns": 1,
        "duration_sec": 502,
        "duration": "8m 22s",
        "tokens": {
          "total": 719081,
          "input": 692420,
          "cached_input": 656111,
          "cache_creation": 36106,
          "output": 26661,
          "reasoning": 0
        },
        "source": "pi:session.jsonl",
        "recorded_time": "8m 23s"
      },
      "mistral-5-nano-q3-k-m": {
        "model_name": "Mistral 5 Nano (Q3)",
        "provider": "pi",
        "executed_model": "server-infra/mistral-5-nano-q3-k-m",
        "date": "2026-12-18",
        "status": "completed",
        "turns": 1,
        "duration_sec": 351,
        "duration": "5m 51s",
        "tokens": {
          "total": 330426,
          "input": 308652,
          "cached_input": 267449,
          "cache_creation": 0,
          "output": 21774,
          "reasoning": 0
        },
        "source": "pi:session.jsonl",
        "recorded_time": "5m 51s"
      },
      "gemini-helium": {
        "model_name": "Gemini Helium",
        "provider": "antigravity_2",
        "executed_model": "gemini-helium",
        "date": "2026-12-18",
        "status": "completed",
        "turns": 1,
        "duration_sec": 299,
        "duration": "4m 59s",
        "tokens": {
          "total": 2004671,
          "input": 1919454,
          "cached_input": 1777645,
          "cache_creation": 0,
          "output": 85217,
          "reasoning": 11790
        },
        "source": "statev2.sqlite",
        "recorded_time": "4m 59s"
      },
      "muse-glimmer-1.5-30b-q4-k": {
        "model_name": "Muse Glimmer 1.5 30B (Q4_K)",
        "provider": "pi",
        "executed_model": "server-infra/muse-glimmer-1.5-30b-q4-k",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 5,
        "duration_sec": 1339,
        "duration": "22m 19s",
        "tokens": {
          "total": 1681406,
          "input": 1643306,
          "cached_input": 1511387,
          "cache_creation": 0,
          "output": 38100,
          "reasoning": 0
        },
        "source": "pi:session.jsonl",
        "recorded_time": "18m 22s"
      },
      "kimi-k3.2-flash": {
        "model_name": "Kimi K3.2 Flash",
        "provider": "acpRegistry_kimi_code",
        "executed_model": "kimi-code/k3.2-flash",
        "date": "2026-12-22",
        "status": "completed",
        "turns": 1,
        "duration_sec": 1509,
        "duration": "25m 9s",
        "tokens": {
          "total": 9152881,
          "input": 8950123,
          "cached_input": 8707129,
          "cache_creation": 0,
          "output": 202758,
          "reasoning": 0
        },
        "source": "kimi-code:wire.jsonl",
        "recorded_time": "25m 23s"
      },
      "Qwen4-Surgical-v0.4": {
        "model_name": "Qwen4 Surgical v0.4",
        "provider": "pi",
        "executed_model": "server-infra/qwen4-surgical-v0.4-q4-k-m",
        "date": "2026-12-22",
        "status": "completed",
        "turns": 2,
        "duration_sec": 745,
        "duration": "12m 25s",
        "tokens": {
          "total": 2287883,
          "input": 2186839,
          "cached_input": 2059235,
          "cache_creation": 0,
          "output": 101044,
          "reasoning": 0
        },
        "source": "statev2.sqlite",
        "recorded_time": "12m 52s"
      },
      "deepseek-v4.1-flash-1214-q3": {
        "model_name": "DeepSeek V4.1 Flash (Q3)",
        "provider": "pi",
        "executed_model": "server-infra/deepseek-v4.1-flash-1214-q3",
        "date": "2026-12-23",
        "status": "completed",
        "turns": 3,
        "duration_sec": 12626,
        "duration": "3h 30m",
        "tokens": {
          "total": 8036586,
          "input": 7921556,
          "cached_input": 7624435,
          "cache_creation": 0,
          "output": 115030,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      },
      "franken-35b-q4-k-m": {
        "model_name": "franken-35b-q4-k-m",
        "provider": "pi",
        "executed_model": "server-infra/franken-35b-q4-k-m",
        "date": "2026-12-23",
        "status": "completed",
        "turns": 2,
        "duration_sec": 1004,
        "duration": "16m 44s",
        "tokens": {
          "total": 5563935,
          "input": 5465129,
          "cached_input": 5296319,
          "cache_creation": 0,
          "output": 98806,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      },
      "inkling-2-mini": {
        "model_name": "Inkling 2 Mini",
        "provider": null,
        "executed_model": null,
        "date": "2026-12-16",
        "status": "completed",
        "turns": null,
        "duration_sec": null,
        "duration": "1h+",
        "recorded_time": "1h+",
        "tokens": null,
        "source": "missing",
        "note": "Run outside T3 / local Pi attempts failed with 0 tokens"
      },
      "Qwen4-Surgical-v0.3": {
        "model_name": "Qwen4 Surgical v0.3",
        "provider": null,
        "executed_model": null,
        "date": "2026-12-12",
        "status": "completed",
        "turns": null,
        "duration_sec": 228,
        "duration": "3m 48s",
        "recorded_time": "3m 48s",
        "tokens": null,
        "source": "missing",
        "note": "Excluded model; no local session log found"
      },
      "gpt-5.6-sol": {
        "model_name": "GPT-5.6 Sol",
        "provider": null,
        "executed_model": null,
        "date": "2026-12-18",
        "status": "completed",
        "turns": null,
        "duration_sec": null,
        "duration": null,
        "recorded_time": null,
        "tokens": null,
        "source": "missing",
        "note": "Excluded model; no local session log found"
      }
    },
    "song": {
      "gpt-6.3-astra": {
        "model_name": "GPT-6.3 Astra",
        "provider": "codex",
        "executed_model": "gpt-6.3-astra",
        "date": "2026-12-23",
        "status": "completed",
        "turns": 1,
        "duration_sec": 1192,
        "duration": "19m 52s",
        "tokens": {
          "total": 5043884,
          "input": 4988300,
          "cached_input": 4882420,
          "cache_creation": 0,
          "output": 55584,
          "reasoning": 15468
        },
        "source": "statev2.sqlite",
        "recorded_time": "20m"
      },
      "kimi-k3.2-flash": {
        "model_name": "Kimi K3.2 Flash",
        "provider": "acpRegistry_kimi_code",
        "executed_model": "kimi-code/k3.2-flash",
        "date": "2026-12-24",
        "status": "completed",
        "turns": 1,
        "duration_sec": 569,
        "duration": "9m 29s",
        "tokens": {
          "total": 1349718,
          "input": 1291349,
          "cached_input": 1218759,
          "cache_creation": 0,
          "output": 58369,
          "reasoning": 0
        },
        "source": "kimi-code:wire.jsonl",
        "recorded_time": "10m"
      },
      "kimi-k3.1-pro": {
        "model_name": "Kimi K3.1 Pro",
        "provider": "acpRegistry_kimi_code",
        "executed_model": "kimi-code/k3.1-pro",
        "date": "2026-12-24",
        "status": "completed",
        "turns": 1,
        "duration_sec": 258,
        "duration": "4m 18s",
        "tokens": {
          "total": 414110,
          "input": 400313,
          "cached_input": 378595,
          "cache_creation": 27648,
          "output": 13797,
          "reasoning": 0
        },
        "source": "kimi-code:wire.jsonl",
        "recorded_time": "5m"
      },
      "gemini-4-hydrogen": {
        "model_name": "Gemini 4 Hydrogen",
        "provider": "antigravity_2",
        "executed_model": "gemini-4-hydrogen",
        "date": "2026-12-24",
        "status": "completed",
        "turns": 1,
        "duration_sec": 270,
        "duration": "4m 30s",
        "tokens": {
          "total": 948701,
          "input": 891782,
          "cached_input": 788097,
          "cache_creation": 0,
          "output": 56919,
          "reasoning": 8901
        },
        "source": "statev2.sqlite",
        "recorded_time": "5m"
      },
      "grok-4.7": {
        "model_name": "Grok 4.7",
        "provider": "cursor",
        "executed_model": "grok-4.7",
        "date": "2026-12-24",
        "status": "completed",
        "turns": 1,
        "duration_sec": 347,
        "duration": "5m 47s",
        "tokens": {
          "total": 1700600,
          "input": 1653604,
          "cached_input": 1521792,
          "cache_creation": 0,
          "output": 46996,
          "reasoning": 16316
        },
        "source": "statev2.sqlite",
        "recorded_time": "6m"
      },
      "gemini-helium": {
        "model_name": "Gemini Helium",
        "provider": "antigravity_2",
        "executed_model": "gemini-helium",
        "date": "2026-12-24",
        "status": "completed",
        "turns": 1,
        "duration_sec": 404,
        "duration": "6m 44s",
        "tokens": {
          "total": 2075168,
          "input": 1987635,
          "cached_input": 1829927,
          "cache_creation": 0,
          "output": 87533,
          "reasoning": 18831
        },
        "source": "statev2.sqlite",
        "recorded_time": "7m"
      },
      "gemini-4-neon": {
        "model_name": "Gemini 4 Neon",
        "provider": "antigravity_2",
        "executed_model": "gemini-4-neon",
        "date": "2026-12-24",
        "status": "completed",
        "turns": 2,
        "duration_sec": 510,
        "duration": "8m 30s",
        "tokens": {
          "total": 797303,
          "input": 728892,
          "cached_input": 622039,
          "cache_creation": 0,
          "output": 68411,
          "reasoning": 13176
        },
        "source": "usage-antigravity-cache-v1.json",
        "recorded_time": "9m"
      },
      "gemini-4-carbon": {
        "model_name": "Gemini 4 Carbon",
        "provider": "antigravity_2",
        "executed_model": "gemini-4-carbon",
        "date": "2026-12-24",
        "status": "completed",
        "turns": 1,
        "duration_sec": 1011,
        "duration": "16m 51s",
        "tokens": {
          "total": 2313019,
          "input": 2205846,
          "cached_input": 2007480,
          "cache_creation": 0,
          "output": 107173,
          "reasoning": 33629
        },
        "source": "statev2.sqlite",
        "recorded_time": "17m"
      },
      "Qwen4-Surgical-v0.4": {
        "model_name": "Qwen4 Surgical v0.4",
        "provider": "pi",
        "executed_model": "server-infra/qwen4-surgical-v0.4-q4-k-m",
        "date": "2026-12-22",
        "status": "completed",
        "turns": 4,
        "duration_sec": 1539,
        "duration": "25m 39s",
        "tokens": {
          "total": 2540810,
          "input": 2315443,
          "cached_input": 2100882,
          "cache_creation": 0,
          "output": 225367,
          "reasoning": 0
        },
        "source": "statev2.sqlite",
        "recorded_time": "12m 20s"
      },
      "mistral-5-nano-q3-k-m": {
        "model_name": "Mistral 5 Nano (Q3)",
        "provider": "pi",
        "executed_model": "server-infra/mistral-5-nano-q3-k-m",
        "date": "2026-12-24",
        "status": "completed",
        "turns": 1,
        "duration_sec": 239,
        "duration": "3m 59s",
        "tokens": {
          "total": 400325,
          "input": 384817,
          "cached_input": 364503,
          "cache_creation": 0,
          "output": 15508,
          "reasoning": 0
        },
        "source": "statev2.sqlite",
        "recorded_time": "4m 0s"
      },
      "qwen4-35b-a3b": {
        "model_name": "Qwen4 35B",
        "provider": "pi",
        "executed_model": "server-infra/qwen4-35b-q4-engram-q8",
        "date": "2026-12-24",
        "status": "completed",
        "turns": 1,
        "duration_sec": 160,
        "duration": "2m 40s",
        "tokens": {
          "total": 565127,
          "input": 547296,
          "cached_input": 502695,
          "cache_creation": 0,
          "output": 17831,
          "reasoning": 0
        },
        "source": "statev2.sqlite",
        "recorded_time": "2m 40s"
      },
      "muse-glimmer-1.5-30b-q4-k": {
        "model_name": "Muse Glimmer 1.5 30B (Q4_K)",
        "provider": "pi",
        "executed_model": "server-infra/muse-glimmer-1.5-30b-q4-k",
        "date": "2026-12-24",
        "status": "completed",
        "turns": 1,
        "duration_sec": 237,
        "duration": "3m 57s",
        "tokens": {
          "total": 452717,
          "input": 439463,
          "cached_input": 409507,
          "cache_creation": 0,
          "output": 13254,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      },
      "inkling-2-mini": {
        "model_name": "Inkling 2 Mini",
        "provider": "pi",
        "executed_model": "server-infra/inkling-2-mini-q8-0",
        "date": "2026-12-24",
        "status": "completed",
        "turns": 2,
        "duration_sec": 1631,
        "duration": "27m 11s",
        "tokens": {
          "total": 1364259,
          "input": 1324509,
          "cached_input": 1185935,
          "cache_creation": 0,
          "output": 39750,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      }
    },
    "song_scamp": {
      "gpt-6.3-astra": {
        "model_name": "GPT-6.3 Astra",
        "provider": "codex",
        "executed_model": "gpt-6.3-astra",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 1,
        "duration_sec": 60,
        "duration": "1m",
        "tokens": {
          "total": 201150,
          "input": 198112,
          "cached_input": 173780,
          "cache_creation": 0,
          "output": 3038,
          "reasoning": 90
        },
        "source": "statev2.sqlite"
      },
      "gpt-6.2-astra": {
        "model_name": "GPT-6.2 Astra",
        "provider": "codex",
        "executed_model": "gpt-6.2-astra",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 1,
        "duration_sec": 35,
        "duration": "35s",
        "tokens": {
          "total": 105864,
          "input": 104154,
          "cached_input": 76797,
          "cache_creation": 0,
          "output": 1710,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      },
      "gpt-6.2-sol": {
        "model_name": "GPT-6.2 Sol",
        "provider": "codex",
        "executed_model": "gpt-6.2-sol",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 1,
        "duration_sec": 39,
        "duration": "39s",
        "tokens": {
          "total": 135874,
          "input": 133625,
          "cached_input": 104296,
          "cache_creation": 0,
          "output": 2249,
          "reasoning": 45
        },
        "source": "statev2.sqlite"
      },
      "gpt-6.1-terra": {
        "model_name": "GPT-6.1 Terra",
        "provider": "codex",
        "executed_model": "gpt-6.1-terra",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 1,
        "duration_sec": 32,
        "duration": "32s",
        "tokens": {
          "total": 233103,
          "input": 230794,
          "cached_input": 203263,
          "cache_creation": 0,
          "output": 2309,
          "reasoning": 143
        },
        "source": "statev2.sqlite"
      },
      "gpt-6.1-sol": {
        "model_name": "GPT-6.1 Sol",
        "provider": "codex",
        "executed_model": "gpt-6.1-sol",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 1,
        "duration_sec": 75,
        "duration": "1m 15s",
        "tokens": {
          "total": 291794,
          "input": 288184,
          "cached_input": 255838,
          "cache_creation": 0,
          "output": 3610,
          "reasoning": 344
        },
        "source": "statev2.sqlite"
      },
      "gpt-6-astra": {
        "model_name": "GPT-6 Astra",
        "provider": "codex",
        "executed_model": "gpt-6-astra",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 1,
        "duration_sec": 84,
        "duration": "1m 24s",
        "tokens": {
          "total": 213512,
          "input": 208396,
          "cached_input": 174371,
          "cache_creation": 0,
          "output": 5116,
          "reasoning": 633
        },
        "source": "statev2.sqlite"
      },
      "gemini-4-neon": {
        "model_name": "Gemini 4 Neon",
        "provider": "antigravity_2",
        "executed_model": "gemini-4-neon",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 1,
        "duration_sec": 657,
        "duration": "10m 57s",
        "tokens": {
          "total": 1933790,
          "input": 1839153,
          "cached_input": 1686308,
          "cache_creation": 0,
          "output": 94637,
          "reasoning": 19704
        },
        "source": "statev2.sqlite"
      },
      "gemini-4-carbon": {
        "model_name": "Gemini 4 Carbon",
        "provider": "antigravity_2",
        "executed_model": "gemini-4-carbon",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 1,
        "duration_sec": 709,
        "duration": "11m 49s",
        "tokens": {
          "total": 1531809,
          "input": 1464724,
          "cached_input": 1305315,
          "cache_creation": 0,
          "output": 67085,
          "reasoning": 29964
        },
        "source": "statev2.sqlite"
      },
      "gemini-4-hydrogen": {
        "model_name": "Gemini 4 Hydrogen",
        "provider": "antigravity_2",
        "executed_model": "gemini-4-hydrogen",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 1,
        "duration_sec": 193,
        "duration": "3m 13s",
        "tokens": {
          "total": 1251689,
          "input": 1216066,
          "cached_input": 1112443,
          "cache_creation": 0,
          "output": 35623,
          "reasoning": 12596
        },
        "source": "statev2.sqlite"
      },
      "gemini-helium": {
        "model_name": "Gemini Helium",
        "provider": "antigravity_2",
        "executed_model": "gemini-helium",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 1,
        "duration_sec": 347,
        "duration": "5m 47s",
        "tokens": {
          "total": 3561693,
          "input": 3499286,
          "cached_input": 3316289,
          "cache_creation": 0,
          "output": 62407,
          "reasoning": 18507
        },
        "source": "statev2.sqlite"
      },
      "muse-glimmer-1.5-30b-q4-k": {
        "model_name": "Muse Glimmer 1.5 30B (Q4_K)",
        "provider": "pi",
        "executed_model": "server-infra/muse-glimmer-1.5-30b-q4-k",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 2,
        "duration_sec": 358,
        "duration": "5m 58s",
        "tokens": {
          "total": 350528,
          "input": 330665,
          "cached_input": 320386,
          "cache_creation": 0,
          "output": 19863,
          "reasoning": 0
        },
        "source": "pi:session.jsonl"
      },
      "us.amazon.ergo-1.0": {
        "model_name": "Amazon Ergo 1.0",
        "provider": "pi",
        "executed_model": "amazon-bedrock/global.amazon.ergo-1.0",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 1,
        "duration_sec": 208,
        "duration": "3m 28s",
        "tokens": {
          "total": 1598175,
          "input": 1549651,
          "cached_input": 1469685,
          "cache_creation": 79822,
          "output": 48524,
          "reasoning": 0
        },
        "source": "pi:session.jsonl"
      },
      "kimi-k3": {
        "model_name": "Kimi K3",
        "provider": "pi",
        "executed_model": "amazon-bedrock/global.moonshotai.kimi-k3",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 1,
        "duration_sec": 99,
        "duration": "1m 39s",
        "tokens": {
          "total": 883954,
          "input": 869750,
          "cached_input": 837524,
          "cache_creation": 31897,
          "output": 14204,
          "reasoning": 0
        },
        "source": "pi:session.jsonl"
      },
      "kimi-k3.1-pro": {
        "model_name": "Kimi K3.1 Pro",
        "provider": "pi",
        "executed_model": "amazon-bedrock/global.moonshotai.kimi-k3.1",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 1,
        "duration_sec": 271,
        "duration": "4m 31s",
        "tokens": {
          "total": 1907054,
          "input": 1873448,
          "cached_input": 1818840,
          "cache_creation": 54146,
          "output": 33606,
          "reasoning": 0
        },
        "source": "pi:session.jsonl"
      },
      "grok-4.7": {
        "model_name": "Grok 4.7",
        "provider": "cursor",
        "executed_model": "grok-4.7",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 1,
        "duration_sec": 165,
        "duration": "2m 45s",
        "tokens": {
          "total": 979975,
          "input": 951993,
          "cached_input": 887296,
          "cache_creation": 0,
          "output": 27982,
          "reasoning": 11199
        },
        "source": "statev2.sqlite"
      },
      "claude-opus-5-5": {
        "model_name": "Claude Opus 5.5",
        "provider": "antigravity_2",
        "executed_model": "claude-opus-5-5",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 1,
        "duration_sec": 422,
        "duration": "7m 2s",
        "tokens": {
          "total": 965906,
          "input": 924010,
          "cached_input": 840035,
          "cache_creation": 0,
          "output": 41896,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      },
      "claude-sonnet-5-5": {
        "model_name": "Claude Sonnet 5.5",
        "provider": "antigravity_2",
        "executed_model": "claude-sonnet-5-5",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 1,
        "duration_sec": 103,
        "duration": "1m 43s",
        "tokens": {
          "total": 236376,
          "input": 223124,
          "cached_input": 179221,
          "cache_creation": 0,
          "output": 13252,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      },
      "qwen4-35b-a3b": {
        "model_name": "Qwen4 35B",
        "provider": "pi",
        "executed_model": "server-infra/qwen4-35b-q4-engram-q8",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 2,
        "duration_sec": 2112,
        "duration": "35m 12s",
        "tokens": {
          "total": 6628573,
          "input": 6371698,
          "cached_input": 5966334,
          "cache_creation": 0,
          "output": 256875,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      },
      "inkling-2-mini": {
        "model_name": "Inkling 2 Mini",
        "provider": "pi",
        "executed_model": "server-infra/inkling-2-mini-q8-0",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 3,
        "duration_sec": 3980,
        "duration": "1h 6m",
        "tokens": {
          "total": 18145466,
          "input": 18020495,
          "cached_input": 17708772,
          "cache_creation": 0,
          "output": 124971,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      },
      "kimi-k3.2-flash": {
        "model_name": "Kimi K3.2 Flash",
        "provider": "acpRegistry_kimi_code",
        "executed_model": "kimi-code/k3.2-flash",
        "date": "2026-12-22",
        "status": "completed",
        "turns": 1,
        "duration_sec": 502,
        "duration": "8m 22s",
        "tokens": {
          "total": 4651144,
          "input": 4578838,
          "cached_input": 4434656,
          "cache_creation": 0,
          "output": 72306,
          "reasoning": 0
        },
        "source": "kimi-code:wire.jsonl"
      },
      "Qwen4-Surgical-v0.4": {
        "model_name": "Qwen4 Surgical v0.4",
        "provider": "pi",
        "executed_model": "server-infra/qwen4-surgical-v0.4-q4-k-m",
        "date": "2026-12-22",
        "status": "completed",
        "turns": 4,
        "duration_sec": 1539,
        "duration": "25m 39s",
        "tokens": {
          "total": 2540810,
          "input": 2315443,
          "cached_input": 2100882,
          "cache_creation": 0,
          "output": 225367,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      }
    },
    "song_musicpy": {
      "gpt-6.1-terra": {
        "model_name": "GPT-6.1 Terra",
        "provider": "codex",
        "executed_model": "gpt-6.1-terra",
        "date": "2026-12-17",
        "status": "completed",
        "turns": 1,
        "duration_sec": 22,
        "duration": "22s",
        "tokens": {
          "total": 122143,
          "input": 120038,
          "cached_input": 94757,
          "cache_creation": 0,
          "output": 2105,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      },
      "gpt-6.3-astra": {
        "model_name": "GPT-6.3 Astra",
        "provider": "codex",
        "executed_model": "gpt-6.3-astra",
        "date": "2026-12-17",
        "status": "completed",
        "turns": 1,
        "duration_sec": 125,
        "duration": "2m 5s",
        "tokens": {
          "total": 251589,
          "input": 246093,
          "cached_input": 214810,
          "cache_creation": 0,
          "output": 5496,
          "reasoning": 182
        },
        "source": "statev2.sqlite"
      },
      "gpt-6.2-astra": {
        "model_name": "GPT-6.2 Astra",
        "provider": "codex",
        "executed_model": "gpt-6.2-astra",
        "date": "2026-12-17",
        "status": "completed",
        "turns": 1,
        "duration_sec": 32,
        "duration": "32s",
        "tokens": {
          "total": 79069,
          "input": 77375,
          "cached_input": 49581,
          "cache_creation": 0,
          "output": 1694,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      },
      "gpt-6.2-sol": {
        "model_name": "GPT-6.2 Sol",
        "provider": "codex",
        "executed_model": "gpt-6.2-sol",
        "date": "2026-12-17",
        "status": "completed",
        "turns": 1,
        "duration_sec": 55,
        "duration": "55s",
        "tokens": {
          "total": 185887,
          "input": 182767,
          "cached_input": 155150,
          "cache_creation": 0,
          "output": 3120,
          "reasoning": 37
        },
        "source": "statev2.sqlite"
      },
      "gpt-6.1-sol": {
        "model_name": "GPT-6.1 Sol",
        "provider": "codex",
        "executed_model": "gpt-6.1-sol",
        "date": "2026-12-17",
        "status": "completed",
        "turns": 1,
        "duration_sec": 32,
        "duration": "32s",
        "tokens": {
          "total": 96051,
          "input": 94325,
          "cached_input": 69798,
          "cache_creation": 0,
          "output": 1726,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      },
      "gpt-6-astra": {
        "model_name": "GPT-6 Astra",
        "provider": "codex",
        "executed_model": "gpt-6-astra",
        "date": "2026-12-17",
        "status": "completed",
        "turns": 1,
        "duration_sec": 44,
        "duration": "44s",
        "tokens": {
          "total": 123330,
          "input": 120991,
          "cached_input": 108387,
          "cache_creation": 0,
          "output": 2339,
          "reasoning": 34
        },
        "source": "statev2.sqlite"
      },
      "claude-opus-5-5": {
        "model_name": "Claude Opus 5.5",
        "provider": "claudeAgent",
        "executed_model": "claude-opus-5-5",
        "date": "2026-12-17",
        "status": "completed",
        "turns": 1,
        "duration_sec": 211,
        "duration": "3m 31s",
        "tokens": {
          "total": 581881,
          "input": 559676,
          "cached_input": 506282,
          "cache_creation": 53378,
          "output": 22205,
          "reasoning": 10530
        },
        "source": "statev2.sqlite"
      },
      "claude-sonnet-5-5": {
        "model_name": "Claude Sonnet 5.5",
        "provider": "claudeAgent",
        "executed_model": "claude-sonnet-5-5",
        "date": "2026-12-17",
        "status": "completed",
        "turns": 1,
        "duration_sec": 245,
        "duration": "4m 5s",
        "tokens": {
          "total": 980937,
          "input": 947811,
          "cached_input": 856220,
          "cache_creation": 91565,
          "output": 33126,
          "reasoning": 13598
        },
        "source": "statev2.sqlite"
      },
      "claude-haiku-5-5": {
        "model_name": "Claude Haiku 5.5",
        "provider": "claudeAgent",
        "executed_model": "claude-haiku-5-5",
        "date": "2026-12-17",
        "status": "completed",
        "turns": 1,
        "duration_sec": 241,
        "duration": "4m 1s",
        "tokens": {
          "total": 1301929,
          "input": 1257338,
          "cached_input": 1152040,
          "cache_creation": 105266,
          "output": 44591,
          "reasoning": 32222
        },
        "source": "statev2.sqlite"
      },
      "gemini-4-neon": {
        "model_name": "Gemini 4 Neon",
        "provider": "antigravity_2",
        "executed_model": "gemini-4-neon",
        "date": "2026-12-17",
        "status": "completed",
        "turns": 1,
        "duration_sec": 702,
        "duration": "11m 42s",
        "tokens": {
          "total": 2170835,
          "input": 2071947,
          "cached_input": 1913268,
          "cache_creation": 0,
          "output": 98888,
          "reasoning": 18715
        },
        "source": "statev2.sqlite"
      },
      "gemini-4-carbon": {
        "model_name": "Gemini 4 Carbon",
        "provider": "antigravity_2",
        "executed_model": "gemini-4-carbon",
        "date": "2026-12-17",
        "status": "completed",
        "turns": 1,
        "duration_sec": 968,
        "duration": "16m 8s",
        "tokens": {
          "total": 2557952,
          "input": 2446213,
          "cached_input": 2273111,
          "cache_creation": 0,
          "output": 111739,
          "reasoning": 25528
        },
        "source": "statev2.sqlite"
      },
      "gemini-4-hydrogen": {
        "model_name": "Gemini 4 Hydrogen",
        "provider": "antigravity_2",
        "executed_model": "gemini-4-hydrogen",
        "date": "2026-12-17",
        "status": "completed",
        "turns": 1,
        "duration_sec": 263,
        "duration": "4m 23s",
        "tokens": {
          "total": 1815854,
          "input": 1753429,
          "cached_input": 1615432,
          "cache_creation": 0,
          "output": 62425,
          "reasoning": 14373
        },
        "source": "statev2.sqlite"
      },
      "grok-4.7": {
        "model_name": "Grok 4.7",
        "provider": "grok",
        "executed_model": "grok-4.7",
        "date": "2026-12-17",
        "status": "completed",
        "turns": 1,
        "duration_sec": 1555,
        "duration": "25m 55s",
        "tokens": {
          "total": 5363877,
          "input": 5256248,
          "cached_input": 5076864,
          "cache_creation": 0,
          "output": 107629,
          "reasoning": 80057
        },
        "source": "grok:usage.json"
      },
      "us.amazon.ergo-1.0": {
        "model_name": "Amazon Ergo 1.0",
        "provider": "pi",
        "executed_model": "amazon-bedrock/global.amazon.ergo-1.0",
        "date": "2026-12-17",
        "status": "completed",
        "turns": 1,
        "duration_sec": 156,
        "duration": "2m 36s",
        "tokens": {
          "total": 601087,
          "input": 560975,
          "cached_input": 510955,
          "cache_creation": 49944,
          "output": 40112,
          "reasoning": 0
        },
        "source": "pi:session.jsonl"
      },
      "kimi-k3": {
        "model_name": "Kimi K3",
        "provider": "pi",
        "executed_model": "amazon-bedrock/global.moonshotai.kimi-k3",
        "date": "2026-12-17",
        "status": "completed",
        "turns": 1,
        "duration_sec": 884,
        "duration": "14m 44s",
        "tokens": {
          "total": 7865342,
          "input": 7787069,
          "cached_input": 7674666,
          "cache_creation": 111549,
          "output": 78273,
          "reasoning": 0
        },
        "source": "pi:session.jsonl"
      },
      "kimi-k3.1-pro": {
        "model_name": "Kimi K3.1 Pro",
        "provider": "pi",
        "executed_model": "amazon-bedrock/global.moonshotai.kimi-k3.1",
        "date": "2026-12-17",
        "status": "completed",
        "turns": 1,
        "duration_sec": 140,
        "duration": "2m 20s",
        "tokens": {
          "total": 1002627,
          "input": 982493,
          "cached_input": 942166,
          "cache_creation": 40019,
          "output": 20134,
          "reasoning": 0
        },
        "source": "pi:session.jsonl"
      },
      "mistral-5-nano-q3-k-m": {
        "model_name": "Mistral 5 Nano (Q3)",
        "provider": "pi",
        "executed_model": "server-infra/mistral-5-nano-q3-k-m",
        "date": "2026-12-18",
        "status": "completed",
        "turns": 1,
        "duration_sec": 338,
        "duration": "5m 38s",
        "tokens": {
          "total": 1017229,
          "input": 995091,
          "cached_input": 955948,
          "cache_creation": 0,
          "output": 22138,
          "reasoning": 0
        },
        "source": "pi:session.jsonl"
      },
      "gemini-helium": {
        "model_name": "Gemini Helium",
        "provider": "antigravity_2",
        "executed_model": "gemini-helium",
        "date": "2026-12-18",
        "status": "completed",
        "turns": 1,
        "duration_sec": 262,
        "duration": "4m 22s",
        "tokens": {
          "total": 2371357,
          "input": 2309368,
          "cached_input": 2165349,
          "cache_creation": 0,
          "output": 61989,
          "reasoning": 15317
        },
        "source": "statev2.sqlite"
      },
      "muse-glimmer-1.5-30b-q4-k": {
        "model_name": "Muse Glimmer 1.5 30B (Q4_K)",
        "provider": "pi",
        "executed_model": "server-infra/muse-glimmer-1.5-30b-q4-k",
        "date": "2026-12-19",
        "status": "completed",
        "turns": 1,
        "duration_sec": 1038,
        "duration": "17m 18s",
        "tokens": {
          "total": 1416333,
          "input": 1372100,
          "cached_input": 1343410,
          "cache_creation": 0,
          "output": 44233,
          "reasoning": 0
        },
        "source": "pi:session.jsonl"
      }
    },
    "halite2": {
      "gpt-6.3-astra": {
        "model_name": "GPT-6.3 Astra",
        "provider": "codex",
        "executed_model": "gpt-6.3-astra",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 497,
        "duration": "8m 17s",
        "tokens": {
          "total": 3994295,
          "input": 3972803,
          "cached_input": 3876777,
          "cache_creation": 0,
          "output": 21492,
          "reasoning": 3357
        },
        "source": "statev2.sqlite"
      },
      "muse-glimmer-1.5-30b-q4-k": {
        "model_name": "Muse Glimmer 1.5 30B (Q4_K)",
        "provider": "pi",
        "executed_model": "server-infra/muse-glimmer-1.5-30b-q4-k",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 2017,
        "duration": "33m 37s",
        "tokens": {
          "total": 5191191,
          "input": 5142214,
          "cached_input": 5025210,
          "cache_creation": 0,
          "output": 48977,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      },
      "gemini-4-neon": {
        "model_name": "Gemini 4 Neon",
        "provider": "antigravity_2",
        "executed_model": "gemini-4-neon",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 2,
        "duration_sec": 2414,
        "duration": "40m 14s",
        "tokens": {
          "total": 11562345,
          "input": 11371402,
          "cached_input": 11035606,
          "cache_creation": 0,
          "output": 190943,
          "reasoning": 61108
        },
        "source": "usage-antigravity-cache-v1.json"
      },
      "claude-opus-5-5": {
        "model_name": "Claude Opus 5.5",
        "provider": "antigravity_2",
        "executed_model": "claude-opus-5-5",
        "date": "2026-12-20",
        "status": "failed",
        "turns": 1,
        "duration_sec": 4889,
        "duration": "1h 21m",
        "tokens": {
          "total": 19576182,
          "input": 19434710,
          "cached_input": 18365880,
          "cache_creation": 0,
          "output": 141472,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      },
      "gemini-4-carbon": {
        "model_name": "Gemini 4 Carbon",
        "provider": "antigravity_2",
        "executed_model": "gemini-4-carbon",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 4,
        "duration_sec": 3531,
        "duration": "58m 51s",
        "tokens": {
          "total": 9856026,
          "input": 9671549,
          "cached_input": 9315705,
          "cache_creation": 0,
          "output": 184477,
          "reasoning": 66273
        },
        "source": "usage-antigravity-cache-v1.json"
      },
      "gpt-6.2-astra": {
        "model_name": "GPT-6.2 Astra",
        "provider": "codex",
        "executed_model": "gpt-6.2-astra",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 149,
        "duration": "2m 29s",
        "tokens": {
          "total": 941155,
          "input": 933647,
          "cached_input": 886978,
          "cache_creation": 0,
          "output": 7508,
          "reasoning": 814
        },
        "source": "statev2.sqlite"
      },
      "gpt-6.2-sol": {
        "model_name": "GPT-6.2 Sol",
        "provider": "codex",
        "executed_model": "gpt-6.2-sol",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 327,
        "duration": "5m 27s",
        "tokens": {
          "total": 1152111,
          "input": 1130926,
          "cached_input": 1062353,
          "cache_creation": 0,
          "output": 21185,
          "reasoning": 4982
        },
        "source": "statev2.sqlite"
      },
      "grok-4.7": {
        "model_name": "Grok 4.7",
        "provider": "cursor",
        "executed_model": "grok-4.7",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 373,
        "duration": "6m 13s",
        "tokens": {
          "total": 3027066,
          "input": 2979042,
          "cached_input": 2835840,
          "cache_creation": 0,
          "output": 48024,
          "reasoning": 17339
        },
        "source": "statev2.sqlite"
      },
      "gpt-6.1-terra": {
        "model_name": "GPT-6.1 Terra",
        "provider": "codex",
        "executed_model": "gpt-6.1-terra",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 75,
        "duration": "1m 15s",
        "tokens": {
          "total": 596484,
          "input": 592800,
          "cached_input": 554843,
          "cache_creation": 0,
          "output": 3684,
          "reasoning": 275
        },
        "source": "statev2.sqlite"
      },
      "gpt-6.1-sol": {
        "model_name": "GPT-6.1 Sol",
        "provider": "codex",
        "executed_model": "gpt-6.1-sol",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 231,
        "duration": "3m 51s",
        "tokens": {
          "total": 912226,
          "input": 898817,
          "cached_input": 841894,
          "cache_creation": 0,
          "output": 13409,
          "reasoning": 3940
        },
        "source": "statev2.sqlite"
      },
      "gpt-6-astra": {
        "model_name": "GPT-6 Astra",
        "provider": "codex",
        "executed_model": "gpt-6-astra",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 197,
        "duration": "3m 17s",
        "tokens": {
          "total": 1036032,
          "input": 1025618,
          "cached_input": 973839,
          "cache_creation": 0,
          "output": 10414,
          "reasoning": 2061
        },
        "source": "statev2.sqlite"
      },
      "claude-sonnet-5-5": {
        "model_name": "Claude Sonnet 5.5",
        "provider": "antigravity_2",
        "executed_model": "claude-sonnet-5-5",
        "date": "2026-12-20",
        "status": "failed",
        "turns": 1,
        "duration_sec": 4292,
        "duration": "1h 11m",
        "tokens": {
          "total": 98157150,
          "input": 97928075,
          "cached_input": 97404476,
          "cache_creation": 0,
          "output": 229075,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      },
      "gemini-4-hydrogen": {
        "model_name": "Gemini 4 Hydrogen",
        "provider": "antigravity_2",
        "executed_model": "gemini-4-hydrogen",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 774,
        "duration": "12m 54s",
        "tokens": {
          "total": 9839301,
          "input": 9706304,
          "cached_input": 9412292,
          "cache_creation": 0,
          "output": 132997,
          "reasoning": 60388
        },
        "source": "statev2.sqlite"
      },
      "gemini-helium": {
        "model_name": "Gemini Helium",
        "provider": "antigravity_2",
        "executed_model": "gemini-helium",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 2,
        "duration_sec": 2059,
        "duration": "34m 19s",
        "tokens": {
          "total": 9526045,
          "input": 9343423,
          "cached_input": 9021966,
          "cache_creation": 0,
          "output": 182622,
          "reasoning": 39685
        },
        "source": "usage-antigravity-cache-v1.json"
      },
      "kimi-k3.2-flash": {
        "model_name": "Kimi K3.2 Flash",
        "provider": "acpRegistry_kimi_code",
        "executed_model": "kimi-code/k3.2-flash",
        "date": "2026-12-22",
        "status": "completed",
        "turns": 2,
        "duration_sec": 2930,
        "duration": "48m 50s",
        "tokens": {
          "total": 11599412,
          "input": 11434980,
          "cached_input": 11187890,
          "cache_creation": 0,
          "output": 164432,
          "reasoning": 0
        },
        "source": "kimi-code:wire.jsonl"
      },
      "kimi-k3.1-pro": {
        "model_name": "Kimi K3.1 Pro",
        "provider": "acpRegistry_kimi_code",
        "executed_model": "kimi-code/k3.1-pro",
        "date": "2026-12-22",
        "status": "completed",
        "turns": 1,
        "duration_sec": 1059,
        "duration": "17m 39s",
        "tokens": {
          "total": 4374201,
          "input": 4344004,
          "cached_input": 4276478,
          "cache_creation": 0,
          "output": 30197,
          "reasoning": 0
        },
        "source": "kimi-code:wire.jsonl"
      },
      "Qwen4-Surgical-v0.4": {
        "model_name": "Qwen4 Surgical v0.4",
        "provider": "pi",
        "executed_model": "server-infra/qwen4-surgical-v0.4-q4-k-m",
        "date": "2026-12-22",
        "status": "completed",
        "turns": 1,
        "duration_sec": 1043,
        "duration": "17m 23s",
        "tokens": {
          "total": 1987102,
          "input": 1822722,
          "cached_input": 1627349,
          "cache_creation": 0,
          "output": 164380,
          "reasoning": 0
        },
        "source": "statev2.sqlite",
        "recorded_time": "17m 24s"
      },
      "mistral-5-nano-q3-k-m": {
        "model_name": "Mistral 5 Nano (Q3)",
        "provider": "pi",
        "executed_model": "server-infra/mistral-5-nano-q3-k-m",
        "date": "2026-12-24",
        "status": "failed",
        "turns": 1,
        "duration_sec": 291,
        "duration": "4m 51s",
        "tokens": {
          "total": 1633437,
          "input": 1617734,
          "cached_input": 1558068,
          "cache_creation": 0,
          "output": 15703,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      },
      "qwen4-35b-a3b": {
        "model_name": "Qwen4 35B",
        "provider": "pi",
        "executed_model": "server-infra/qwen4-35b-q4-engram-q8",
        "date": "2026-12-24",
        "status": "interrupted",
        "turns": 1,
        "duration_sec": 4275,
        "duration": "1h 11m",
        "tokens": {
          "total": 32090093,
          "input": 31904700,
          "cached_input": 31667496,
          "cache_creation": 0,
          "output": 185393,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      }
    },
    "website": {
      "gpt-6.1-terra": {
        "model_name": "GPT-6.1 Terra",
        "provider": "codex",
        "executed_model": "gpt-6.1-terra",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 24,
        "duration": "24s",
        "tokens": {
          "total": 81890,
          "input": 77987,
          "cached_input": 49396,
          "cache_creation": 0,
          "output": 3903,
          "reasoning": 0
        },
        "source": "statev2.sqlite",
        "recorded_time": "34s"
      },
      "gpt-6.3-astra": {
        "model_name": "GPT-6.3 Astra",
        "provider": "codex",
        "executed_model": "gpt-6.3-astra",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 144,
        "duration": "2m 24s",
        "tokens": {
          "total": 374844,
          "input": 366778,
          "cached_input": 326098,
          "cache_creation": 0,
          "output": 8066,
          "reasoning": 187
        },
        "source": "statev2.sqlite",
        "recorded_time": "2m 35s"
      },
      "gpt-6.2-astra": {
        "model_name": "GPT-6.2 Astra",
        "provider": "codex",
        "executed_model": "gpt-6.2-astra",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 56,
        "duration": "56s",
        "tokens": {
          "total": 149636,
          "input": 146461,
          "cached_input": 114388,
          "cache_creation": 0,
          "output": 3175,
          "reasoning": 0
        },
        "source": "statev2.sqlite",
        "recorded_time": "1m 11s"
      },
      "gpt-6.2-sol": {
        "model_name": "GPT-6.2 Sol",
        "provider": "codex",
        "executed_model": "gpt-6.2-sol",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 103,
        "duration": "1m 43s",
        "tokens": {
          "total": 293243,
          "input": 286610,
          "cached_input": 251293,
          "cache_creation": 0,
          "output": 6633,
          "reasoning": 63
        },
        "source": "statev2.sqlite",
        "recorded_time": "1m 54s"
      },
      "gpt-6.1-sol": {
        "model_name": "GPT-6.1 Sol",
        "provider": "codex",
        "executed_model": "gpt-6.1-sol",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 157,
        "duration": "2m 37s",
        "tokens": {
          "total": 483198,
          "input": 473789,
          "cached_input": 431314,
          "cache_creation": 0,
          "output": 9409,
          "reasoning": 196
        },
        "source": "statev2.sqlite",
        "recorded_time": "2m 50s"
      },
      "gpt-6-astra": {
        "model_name": "GPT-6 Astra",
        "provider": "codex",
        "executed_model": "gpt-6-astra",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 185,
        "duration": "3m 5s",
        "tokens": {
          "total": 537638,
          "input": 526573,
          "cached_input": 476415,
          "cache_creation": 0,
          "output": 11065,
          "reasoning": 387
        },
        "source": "statev2.sqlite",
        "recorded_time": "3m 16s"
      },
      "gemini-4-neon": {
        "model_name": "Gemini 4 Neon",
        "provider": "antigravity_2",
        "executed_model": "gemini-4-neon",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 2,
        "duration_sec": 607,
        "duration": "10m 7s",
        "tokens": {
          "total": 1121147,
          "input": 1044840,
          "cached_input": 893903,
          "cache_creation": 0,
          "output": 76307,
          "reasoning": 12964
        },
        "source": "usage-antigravity-cache-v1.json",
        "recorded_time": "8m 5s"
      },
      "gemini-4-carbon": {
        "model_name": "Gemini 4 Carbon",
        "provider": "antigravity_2",
        "executed_model": "gemini-4-carbon",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 923,
        "duration": "15m 23s",
        "tokens": {
          "total": 2296577,
          "input": 2191620,
          "cached_input": 2057359,
          "cache_creation": 0,
          "output": 104957,
          "reasoning": 25563
        },
        "source": "statev2.sqlite",
        "recorded_time": "15m 35s"
      },
      "gemini-4-hydrogen": {
        "model_name": "Gemini 4 Hydrogen",
        "provider": "antigravity_2",
        "executed_model": "gemini-4-hydrogen",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 250,
        "duration": "4m 10s",
        "tokens": {
          "total": 1739789,
          "input": 1679326,
          "cached_input": 1363823,
          "cache_creation": 0,
          "output": 60463,
          "reasoning": 9205
        },
        "source": "statev2.sqlite",
        "recorded_time": "4m 23s"
      },
      "gemini-helium": {
        "model_name": "Gemini Helium",
        "provider": "antigravity_2",
        "executed_model": "gemini-helium",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 422,
        "duration": "7m 2s",
        "tokens": {
          "total": 3624606,
          "input": 3525410,
          "cached_input": 3316742,
          "cache_creation": 0,
          "output": 99196,
          "reasoning": 13413
        },
        "source": "statev2.sqlite",
        "recorded_time": "7m 14s"
      },
      "claude-opus-5-5": {
        "model_name": "Claude Opus 5.5",
        "provider": "antigravity_2",
        "executed_model": "claude-opus-5-5",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 969,
        "duration": "16m 9s",
        "tokens": {
          "total": 5641239,
          "input": 5551625,
          "cached_input": 5179924,
          "cache_creation": 0,
          "output": 89614,
          "reasoning": 0
        },
        "source": "statev2.sqlite",
        "recorded_time": "16m 18s"
      },
      "claude-sonnet-5-5": {
        "model_name": "Claude Sonnet 5.5",
        "provider": "antigravity_2",
        "executed_model": "claude-sonnet-5-5",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 651,
        "duration": "10m 51s",
        "tokens": {
          "total": 5811212,
          "input": 5736180,
          "cached_input": 5531538,
          "cache_creation": 0,
          "output": 75032,
          "reasoning": 0
        },
        "source": "statev2.sqlite",
        "recorded_time": "11m 0s"
      },
      "grok-4.7": {
        "model_name": "Grok 4.7",
        "provider": "cursor",
        "executed_model": "grok-4.7",
        "date": "2026-12-20",
        "status": "completed",
        "turns": 1,
        "duration_sec": 321,
        "duration": "5m 21s",
        "tokens": {
          "total": 2942790,
          "input": 2903456,
          "cached_input": 2758912,
          "cache_creation": 0,
          "output": 39334,
          "reasoning": 10505
        },
        "source": "statev2.sqlite",
        "recorded_time": "5m 32s"
      },
      "kimi-k3.2-flash": {
        "model_name": "Kimi K3.2 Flash",
        "provider": "acpRegistry_kimi_code",
        "executed_model": "kimi-code/k3.2-flash",
        "date": "2026-12-22",
        "status": "completed",
        "turns": 1,
        "duration_sec": 755,
        "duration": "12m 35s",
        "tokens": {
          "total": 2861881,
          "input": 2778919,
          "cached_input": 2647435,
          "cache_creation": 0,
          "output": 82962,
          "reasoning": 0
        },
        "source": "kimi-code:wire.jsonl",
        "recorded_time": "12m 39s"
      },
      "kimi-k3.1-pro": {
        "model_name": "Kimi K3.1 Pro",
        "provider": "acpRegistry_kimi_code",
        "executed_model": "kimi-code/k3.1-pro",
        "date": "2026-12-22",
        "status": "completed",
        "turns": 1,
        "duration_sec": 984,
        "duration": "16m 24s",
        "tokens": {
          "total": 1955814,
          "input": 1913394,
          "cached_input": 1812061,
          "cache_creation": 0,
          "output": 42420,
          "reasoning": 0
        },
        "source": "kimi-code:wire.jsonl",
        "recorded_time": "16m 26s"
      },
      "Qwen4-Surgical-v0.4": {
        "model_name": "Qwen4 Surgical v0.4",
        "provider": "pi",
        "executed_model": "server-infra/qwen4-surgical-v0.4-q4-k-m",
        "date": "2026-12-22",
        "status": "completed",
        "turns": 1,
        "duration_sec": 23020,
        "duration": "6h 23m",
        "tokens": {
          "total": 4044517,
          "input": 3990538,
          "cached_input": 3890161,
          "cache_creation": 0,
          "output": 53979,
          "reasoning": 0
        },
        "source": "statev2.sqlite",
        "recorded_time": "6h 23m"
      },
      "deepseek-v4.1-flash-1214-q3": {
        "model_name": "DeepSeek V4.1 Flash (Q3)",
        "provider": "pi",
        "executed_model": "gemini-4-neon",
        "date": "2026-12-24",
        "status": "completed",
        "turns": 3,
        "duration_sec": 15261,
        "duration": "4h 14m",
        "tokens": {
          "total": 7415157,
          "input": 7218154,
          "cached_input": 7021852,
          "cache_creation": 0,
          "output": 197003,
          "reasoning": 0
        },
        "source": "statev2.sqlite",
        "recorded_time": "4h 15m"
      },
      "qwen4-35b-a3b": {
        "model_name": "Qwen4 35B",
        "provider": "pi",
        "executed_model": "server-infra/qwen4-35b-q4-engram-q8",
        "date": "2026-12-24",
        "status": "completed",
        "turns": 1,
        "duration_sec": 853,
        "duration": "14m 13s",
        "tokens": {
          "total": 3231451,
          "input": 3187443,
          "cached_input": 3087063,
          "cache_creation": 0,
          "output": 44008,
          "reasoning": 0
        },
        "source": "statev2.sqlite",
        "recorded_time": "14m 14s"
      },
      "mistral-5-nano-q3-k-m": {
        "model_name": "Mistral 5 Nano (Q3)",
        "provider": "pi",
        "executed_model": "server-infra/mistral-5-nano-q3-k-m",
        "date": "2026-12-24",
        "status": "completed",
        "turns": 2,
        "duration_sec": 1241,
        "duration": "20m 41s",
        "tokens": {
          "total": 2876293,
          "input": 2825005,
          "cached_input": 2568173,
          "cache_creation": 0,
          "output": 51288,
          "reasoning": 0
        },
        "source": "statev2.sqlite",
        "recorded_time": "20m 42s"
      },
      "muse-glimmer-1.5-30b-q4-k": {
        "model_name": "Muse Glimmer 1.5 30B (Q4_K)",
        "provider": "pi",
        "executed_model": "server-infra/muse-glimmer-1.5-30b-q4-k",
        "date": "2026-12-24",
        "status": "completed",
        "turns": 1,
        "duration_sec": 554,
        "duration": "9m 14s",
        "tokens": {
          "total": 2377350,
          "input": 2346148,
          "cached_input": 2291001,
          "cache_creation": 0,
          "output": 31202,
          "reasoning": 0
        },
        "source": "statev2.sqlite"
      },
      "inkling-2-mini": {
        "model_name": "Inkling 2 Mini",
        "provider": "pi",
        "executed_model": "server-infra/inkling-2-mini-q8-0",
        "date": "2026-12-24",
        "status": "running",
        "turns": 1,
        "duration_sec": 927,
        "duration": "15m 27s",
        "tokens": {
          "total": 1749661,
          "input": 1726945,
          "cached_input": 1685391,
          "cache_creation": 0,
          "output": 22716,
          "reasoning": 0
        },
        "source": "pi:session.jsonl"
      }
    },
    "assistant": {
      "grok-4.7": {
        "v3_crucible": {
          "duration_sec": 435,
          "duration": "7m 15s",
          "tokens": {
            "total": 4821483,
            "input": 4746957,
            "cached_input": 4414720,
            "cache_creation": 0,
            "output": 74526,
            "reasoning": 25242
          },
          "tasks": {
            "t1_house_buying": {
              "provider": "cursor",
              "executed_model": "grok-4.7",
              "date": "2026-12-24",
              "status": "completed",
              "turns": 2,
              "duration_sec": 94,
              "duration": "1m 34s",
              "tokens": {
                "total": 859621,
                "input": 842246,
                "cached_input": 775808,
                "cache_creation": 0,
                "output": 17375,
                "reasoning": 5642
              },
              "source": "statev2.sqlite"
            },
            "t2_csuite_triage": {
              "provider": "cursor",
              "executed_model": "grok-4.7",
              "date": "2026-12-24",
              "status": "completed",
              "turns": 2,
              "duration_sec": 85,
              "duration": "1m 25s",
              "tokens": {
                "total": 596942,
                "input": 580907,
                "cached_input": 518912,
                "cache_creation": 0,
                "output": 16035,
                "reasoning": 5730
              },
              "source": "statev2.sqlite"
            },
            "t3_whiplash_10": {
              "provider": "cursor",
              "executed_model": "grok-4.7",
              "date": "2026-12-24",
              "status": "completed",
              "turns": 6,
              "duration_sec": 194,
              "duration": "3m 14s",
              "tokens": {
                "total": 2963088,
                "input": 2930348,
                "cached_input": 2779008,
                "cache_creation": 0,
                "output": 32740,
                "reasoning": 11667
              },
              "source": "statev2.sqlite"
            },
            "t4_multiday_memory_s1": {
              "provider": "cursor",
              "executed_model": "grok-4.7",
              "date": "2026-12-24",
              "status": "completed",
              "turns": 1,
              "duration_sec": 22,
              "duration": "22s",
              "tokens": {
                "total": 178200,
                "input": 175450,
                "cached_input": 155648,
                "cache_creation": 0,
                "output": 2750,
                "reasoning": 940
              },
              "source": "statev2.sqlite"
            },
            "t4_multiday_memory_s2": {
              "provider": "cursor",
              "executed_model": "grok-4.7",
              "date": "2026-12-24",
              "status": "completed",
              "turns": 1,
              "duration_sec": 40,
              "duration": "40s",
              "tokens": {
                "total": 223632,
                "input": 218006,
                "cached_input": 185344,
                "cache_creation": 0,
                "output": 5626,
                "reasoning": 1263
              },
              "source": "statev2.sqlite"
            }
          }
        },
        "v2": {
          "duration_sec": 299,
          "duration": "4m 59s",
          "tokens": {
            "total": 3604098,
            "input": 3553225,
            "cached_input": 3291136,
            "cache_creation": 0,
            "output": 50873,
            "reasoning": 16244
          },
          "tasks": {
            "t1_house_buying": {
              "provider": "cursor",
              "executed_model": "grok-4.7",
              "date": "2026-12-24",
              "status": "completed",
              "turns": 2,
              "duration_sec": 69,
              "duration": "1m 9s",
              "tokens": {
                "total": 620644,
                "input": 608500,
                "cached_input": 556032,
                "cache_creation": 0,
                "output": 12144,
                "reasoning": 4758
              },
              "source": "statev2.sqlite"
            },
            "t2_csuite_triage": {
              "provider": "cursor",
              "executed_model": "grok-4.7",
              "date": "2026-12-24",
              "status": "completed",
              "turns": 2,
              "duration_sec": 67,
              "duration": "1m 7s",
              "tokens": {
                "total": 535981,
                "input": 522849,
                "cached_input": 458496,
                "cache_creation": 0,
                "output": 13132,
                "reasoning": 3331
              },
              "source": "statev2.sqlite"
            },
            "t3_whiplash_10": {
              "provider": "cursor",
              "executed_model": "grok-4.7",
              "date": "2026-12-24",
              "status": "completed",
              "turns": 6,
              "duration_sec": 163,
              "duration": "2m 43s",
              "tokens": {
                "total": 2447473,
                "input": 2421876,
                "cached_input": 2276608,
                "cache_creation": 0,
                "output": 25597,
                "reasoning": 8155
              },
              "source": "statev2.sqlite"
            }
          }
        },
        "v1": {
          "duration_sec": 251,
          "duration": "4m 11s",
          "tokens": {
            "total": 2315824,
            "input": 2273522,
            "cached_input": 2109952,
            "cache_creation": 0,
            "output": 42302,
            "reasoning": 16221
          },
          "tasks": {
            "t1_house_buying": {
              "provider": "cursor",
              "executed_model": "grok-4.7",
              "date": "2026-12-24",
              "status": "completed",
              "turns": 2,
              "duration_sec": 57,
              "duration": "57s",
              "tokens": {
                "total": 402808,
                "input": 393255,
                "cached_input": 352256,
                "cache_creation": 0,
                "output": 9553,
                "reasoning": 3634
              },
              "source": "statev2.sqlite"
            },
            "t2_csuite_triage": {
              "provider": "cursor",
              "executed_model": "grok-4.7",
              "date": "2026-12-24",
              "status": "completed",
              "turns": 2,
              "duration_sec": 61,
              "duration": "1m 1s",
              "tokens": {
                "total": 420807,
                "input": 410190,
                "cached_input": 367104,
                "cache_creation": 0,
                "output": 10617,
                "reasoning": 4069
              },
              "source": "statev2.sqlite"
            },
            "t3_whiplash_10": {
              "provider": "cursor",
              "executed_model": "grok-4.7",
              "date": "2026-12-24",
              "status": "completed",
              "turns": 6,
              "duration_sec": 133,
              "duration": "2m 13s",
              "tokens": {
                "total": 1492209,
                "input": 1470077,
                "cached_input": 1390592,
                "cache_creation": 0,
                "output": 22132,
                "reasoning": 8518
              },
              "source": "statev2.sqlite"
            }
          }
        }
      }
    }
  },
  "model_totals": {
    "claude-fable-5-2": {
      "model_name": "Claude Fable 5.2",
      "benchmarks_counted": [
        "dragon"
      ],
      "benchmarks_with_tokens": 1,
      "benchmarks_with_duration": 1,
      "missing_token_benchmarks": [],
      "duration_sec": 1811,
      "duration": "30m 11s",
      "tokens": {
        "total": 13632454,
        "input": 13305828,
        "cached_input": 6313057,
        "cache_creation": 246451,
        "output": 326626,
        "reasoning": 86360
      }
    },
    "gpt-6.3-astra": {
      "model_name": "GPT-6.3 Astra",
      "benchmarks_counted": [
        "dragon",
        "song",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 4,
      "benchmarks_with_duration": 4,
      "missing_token_benchmarks": [],
      "duration_sec": 3762,
      "duration": "1h 2m",
      "tokens": {
        "total": 29231288,
        "input": 29060528,
        "cached_input": 28372975,
        "cache_creation": 0,
        "output": 170760,
        "reasoning": 33948
      }
    },
    "gemini-4-neon": {
      "model_name": "Gemini 4 Neon",
      "benchmarks_counted": [
        "dragon",
        "song",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 4,
      "benchmarks_with_duration": 4,
      "missing_token_benchmarks": [],
      "duration_sec": 4569,
      "duration": "1h 16m",
      "tokens": {
        "total": 16124492,
        "input": 15655091,
        "cached_input": 14870851,
        "cache_creation": 0,
        "output": 469401,
        "reasoning": 100148
      }
    },
    "gpt-6.2-astra": {
      "model_name": "GPT-6.2 Astra",
      "benchmarks_counted": [
        "dragon",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 3,
      "benchmarks_with_duration": 3,
      "missing_token_benchmarks": [],
      "duration_sec": 1719,
      "duration": "28m 39s",
      "tokens": {
        "total": 10089169,
        "input": 10006213,
        "cached_input": 9721750,
        "cache_creation": 0,
        "output": 82956,
        "reasoning": 25547
      }
    },
    "Qwen4-Surgical-v0.3": {
      "model_name": "Qwen4 Surgical v0.3",
      "benchmarks_counted": [
        "dragon"
      ],
      "benchmarks_with_tokens": 0,
      "benchmarks_with_duration": 1,
      "missing_token_benchmarks": [
        "dragon"
      ],
      "duration_sec": 228,
      "duration": "3m 48s",
      "tokens": null
    },
    "qwen4-35b-a3b": {
      "model_name": "Qwen4 35B",
      "benchmarks_counted": [
        "dragon",
        "song",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 4,
      "benchmarks_with_duration": 4,
      "missing_token_benchmarks": [],
      "duration_sec": 7940,
      "duration": "2h 12m",
      "tokens": {
        "total": 46751830,
        "input": 46380483,
        "cached_input": 45717149,
        "cache_creation": 0,
        "output": 371347,
        "reasoning": 0
      }
    },
    "us.amazon.ergo-1.0": {
      "model_name": "Amazon Ergo 1.0",
      "benchmarks_counted": [
        "dragon"
      ],
      "benchmarks_with_tokens": 1,
      "benchmarks_with_duration": 1,
      "missing_token_benchmarks": [],
      "duration_sec": 611,
      "duration": "10m 11s",
      "tokens": {
        "total": 1493027,
        "input": 1455717,
        "cached_input": 1400496,
        "cache_creation": 55065,
        "output": 37310,
        "reasoning": 0
      }
    },
    "inkling-2-mini": {
      "model_name": "Inkling 2 Mini",
      "benchmarks_counted": [
        "dragon",
        "song",
        "website"
      ],
      "benchmarks_with_tokens": 2,
      "benchmarks_with_duration": 2,
      "missing_token_benchmarks": [
        "dragon"
      ],
      "duration_sec": 2558,
      "duration": "42m 38s",
      "tokens": {
        "total": 3113920,
        "input": 3051454,
        "cached_input": 2871326,
        "cache_creation": 0,
        "output": 62466,
        "reasoning": 0
      }
    },
    "gpt-6.2-sol": {
      "model_name": "GPT-6.2 Sol",
      "benchmarks_counted": [
        "dragon",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 3,
      "benchmarks_with_duration": 3,
      "missing_token_benchmarks": [],
      "duration_sec": 517,
      "duration": "8m 37s",
      "tokens": {
        "total": 1755116,
        "input": 1722481,
        "cached_input": 1588871,
        "cache_creation": 0,
        "output": 32635,
        "reasoning": 5132
      }
    },
    "gemini-4-carbon": {
      "model_name": "Gemini 4 Carbon",
      "benchmarks_counted": [
        "dragon",
        "song",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 4,
      "benchmarks_with_duration": 4,
      "missing_token_benchmarks": [],
      "duration_sec": 7410,
      "duration": "2h 3m",
      "tokens": {
        "total": 20250711,
        "input": 19686065,
        "cached_input": 18719000,
        "cache_creation": 0,
        "output": 564646,
        "reasoning": 154196
      }
    },
    "gemini-4-hydrogen": {
      "model_name": "Gemini 4 Hydrogen",
      "benchmarks_counted": [
        "dragon",
        "song",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 4,
      "benchmarks_with_duration": 4,
      "missing_token_benchmarks": [],
      "duration_sec": 2024,
      "duration": "33m 44s",
      "tokens": {
        "total": 18256590,
        "input": 17894247,
        "cached_input": 16962338,
        "cache_creation": 0,
        "output": 362343,
        "reasoning": 97936
      }
    },
    "claude-opus-5-5": {
      "model_name": "Claude Opus 5.5",
      "benchmarks_counted": [
        "dragon",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 3,
      "benchmarks_with_duration": 3,
      "missing_token_benchmarks": [],
      "duration_sec": 7747,
      "duration": "2h 9m",
      "tokens": {
        "total": 30852335,
        "input": 30538088,
        "cached_input": 28962397,
        "cache_creation": 135070,
        "output": 314247,
        "reasoning": 37151
      }
    },
    "claude-sonnet-5-5": {
      "model_name": "Claude Sonnet 5.5",
      "benchmarks_counted": [
        "dragon",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 3,
      "benchmarks_with_duration": 3,
      "missing_token_benchmarks": [],
      "duration_sec": 8240,
      "duration": "2h 17m",
      "tokens": {
        "total": 113865155,
        "input": 113398563,
        "cached_input": 112404782,
        "cache_creation": 265434,
        "output": 466592,
        "reasoning": 83939
      }
    },
    "claude-haiku-5-5": {
      "model_name": "Claude Haiku 5.5",
      "benchmarks_counted": [
        "dragon"
      ],
      "benchmarks_with_tokens": 1,
      "benchmarks_with_duration": 1,
      "missing_token_benchmarks": [],
      "duration_sec": 265,
      "duration": "4m 25s",
      "tokens": {
        "total": 1436679,
        "input": 1392429,
        "cached_input": 1283924,
        "cache_creation": 108475,
        "output": 44250,
        "reasoning": 28983
      }
    },
    "gpt-6.1-terra": {
      "model_name": "GPT-6.1 Terra",
      "benchmarks_counted": [
        "dragon",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 3,
      "benchmarks_with_duration": 3,
      "missing_token_benchmarks": [],
      "duration_sec": 124,
      "duration": "2m 4s",
      "tokens": {
        "total": 798441,
        "input": 788628,
        "cached_input": 697571,
        "cache_creation": 0,
        "output": 9813,
        "reasoning": 275
      }
    },
    "gpt-6-astra": {
      "model_name": "GPT-6 Astra",
      "benchmarks_counted": [
        "dragon",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 3,
      "benchmarks_with_duration": 3,
      "missing_token_benchmarks": [],
      "duration_sec": 445,
      "duration": "7m 25s",
      "tokens": {
        "total": 1722989,
        "input": 1698473,
        "cached_input": 1570812,
        "cache_creation": 0,
        "output": 24516,
        "reasoning": 2460
      }
    },
    "gpt-6.1-sol": {
      "model_name": "GPT-6.1 Sol",
      "benchmarks_counted": [
        "dragon",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 3,
      "benchmarks_with_duration": 3,
      "missing_token_benchmarks": [],
      "duration_sec": 472,
      "duration": "7m 52s",
      "tokens": {
        "total": 1668297,
        "input": 1642868,
        "cached_input": 1517894,
        "cache_creation": 0,
        "output": 25429,
        "reasoning": 4154
      }
    },
    "grok-4.7": {
      "model_name": "Grok 4.7",
      "benchmarks_counted": [
        "dragon",
        "song",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 4,
      "benchmarks_with_duration": 4,
      "missing_token_benchmarks": [],
      "duration_sec": 4335,
      "duration": "1h 12m",
      "tokens": {
        "total": 15039917,
        "input": 14685428,
        "cached_input": 13809664,
        "cache_creation": 0,
        "output": 354489,
        "reasoning": 195011
      }
    },
    "kimi-k3": {
      "model_name": "Kimi K3",
      "benchmarks_counted": [
        "dragon"
      ],
      "benchmarks_with_tokens": 1,
      "benchmarks_with_duration": 1,
      "missing_token_benchmarks": [],
      "duration_sec": 272,
      "duration": "4m 32s",
      "tokens": {
        "total": 438482,
        "input": 415010,
        "cached_input": 385711,
        "cache_creation": 29152,
        "output": 23472,
        "reasoning": 0
      }
    },
    "kimi-k3.1-pro": {
      "model_name": "Kimi K3.1 Pro",
      "benchmarks_counted": [
        "dragon",
        "song",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 4,
      "benchmarks_with_duration": 4,
      "missing_token_benchmarks": [],
      "duration_sec": 2803,
      "duration": "46m 43s",
      "tokens": {
        "total": 7463206,
        "input": 7350131,
        "cached_input": 7123245,
        "cache_creation": 63754,
        "output": 113075,
        "reasoning": 0
      }
    },
    "mistral-5-nano-q3-k-m": {
      "model_name": "Mistral 5 Nano (Q3)",
      "benchmarks_counted": [
        "dragon",
        "song",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 4,
      "benchmarks_with_duration": 4,
      "missing_token_benchmarks": [],
      "duration_sec": 2122,
      "duration": "35m 22s",
      "tokens": {
        "total": 5240481,
        "input": 5136208,
        "cached_input": 4758193,
        "cache_creation": 0,
        "output": 104273,
        "reasoning": 0
      }
    },
    "gemini-helium": {
      "model_name": "Gemini Helium",
      "benchmarks_counted": [
        "dragon",
        "song",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 4,
      "benchmarks_with_duration": 4,
      "missing_token_benchmarks": [],
      "duration_sec": 3184,
      "duration": "53m 4s",
      "tokens": {
        "total": 17230490,
        "input": 16775922,
        "cached_input": 15946280,
        "cache_creation": 0,
        "output": 454568,
        "reasoning": 83719
      }
    },
    "gpt-5.6-sol": {
      "model_name": "GPT-5.6 Sol",
      "benchmarks_counted": [
        "dragon"
      ],
      "benchmarks_with_tokens": 0,
      "benchmarks_with_duration": 0,
      "missing_token_benchmarks": [
        "dragon"
      ],
      "duration_sec": null,
      "duration": null,
      "tokens": null
    },
    "muse-glimmer-1.5-30b-q4-k": {
      "model_name": "Muse Glimmer 1.5 30B (Q4_K)",
      "benchmarks_counted": [
        "dragon",
        "song",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 4,
      "benchmarks_with_duration": 4,
      "missing_token_benchmarks": [],
      "duration_sec": 4147,
      "duration": "1h 9m",
      "tokens": {
        "total": 9702664,
        "input": 9571131,
        "cached_input": 9237105,
        "cache_creation": 0,
        "output": 131533,
        "reasoning": 0
      }
    },
    "kimi-k3.2-flash": {
      "model_name": "Kimi K3.2 Flash",
      "benchmarks_counted": [
        "dragon",
        "song",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 4,
      "benchmarks_with_duration": 4,
      "missing_token_benchmarks": [],
      "duration_sec": 5763,
      "duration": "1h 36m",
      "tokens": {
        "total": 24963892,
        "input": 24455371,
        "cached_input": 23761213,
        "cache_creation": 0,
        "output": 508521,
        "reasoning": 0
      }
    },
    "Qwen4-Surgical-v0.4": {
      "model_name": "Qwen4 Surgical v0.4",
      "benchmarks_counted": [
        "dragon",
        "song",
        "halite2",
        "website"
      ],
      "benchmarks_with_tokens": 4,
      "benchmarks_with_duration": 4,
      "missing_token_benchmarks": [],
      "duration_sec": 26347,
      "duration": "7h 19m",
      "tokens": {
        "total": 10860312,
        "input": 10315542,
        "cached_input": 9677627,
        "cache_creation": 0,
        "output": 544770,
        "reasoning": 0
      }
    },
    "deepseek-v4.1-flash-1214-q3": {
      "model_name": "DeepSeek V4.1 Flash (Q3)",
      "benchmarks_counted": [
        "dragon",
        "website"
      ],
      "benchmarks_with_tokens": 2,
      "benchmarks_with_duration": 2,
      "missing_token_benchmarks": [],
      "duration_sec": 27887,
      "duration": "7h 44m",
      "tokens": {
        "total": 15451743,
        "input": 15139710,
        "cached_input": 14646287,
        "cache_creation": 0,
        "output": 312033,
        "reasoning": 0
      }
    }
  }
};
