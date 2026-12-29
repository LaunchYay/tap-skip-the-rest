# tap-skip-the-rest

A [Singer](https://www.singer.io) tap for Meltano and every other Singer runner. It writes down what the online software your team uses costs for your number of people, each day you run it, and what changed. Each price comes with the maker's own page and the day it was last seen there.

The data is that of [Skip The Rest](https://skiptherest.com), by its [free API](https://skiptherest.com/api): no key, no account.

## What you can do with it

- Put what your tools cost by their makers' own prices beside what you really pay.
- See what the bill becomes when the team grows from 8 to 12: ask the same tool twice.
- Keep a history: a daily run adds one row per tool and team size.
- Get a message when a price goes up: watch `software_changes`.

It covers the kinds of software on [this page](https://skiptherest.com/kinds): booking, CRM, help desks, invoicing, newsletters, time tracking and others that small teams use. A tool that isn't there stops the sync and is named in the log.

## Install

```bash
meltano add extractor tap-skip-the-rest --from-ref https://raw.githubusercontent.com/LaunchYay/tap-skip-the-rest/main/plugin.yml
# or without Meltano
pipx install tap-skip-the-rest
```

## Settings

| Setting | Needed | What it is |
|---|---|---|
| `software` | yes | A list of `tool` (its name, or the address of its site) and `people` |
| `pay` | no | `year`: whatever costs least over a year, paid at once. `month`: only what can be stopped any month |
| `start_date` | no | From which day on changes are read. Without it: the last 30 days |
| `api_url` | no | Only for tests |

```yaml
config:
  software:
  - {tool: calendly, people: 7}
  - {tool: acuity-scheduling, people: 7}
```

## Streams

**`software_costs`**, one row per tool, team size and day of the sync (`tool`, `people`, `read_on`): the price in words, `a_month`, `a_year`, `currency`, `plan`, `how` the sum is made, what a year at once saves, and `source_url`, `source_words` and `source_seen`.

**`software_changes`**, one row per change (`tool`, `day`, `what`, `says`), read on from the last day of the run before.

Good to know:

- A price stands in the money that its maker asks. Nothing is converted.
- `a_month` is empty where a maker names no price, or where it couldn't be worked out. `says` and `how` tell which of the two.
- Prices are looked at again every 30 days, so read `source_seen` with the price.
- The API takes 120 questions a minute. One row of `software_costs` is one question.

## What it sends

The names of the tools you list and the numbers of people, to skiptherest.com, and nothing else. See its [privacy page](https://skiptherest.com/privacy).

## Work on it

```bash
pip install -e . pytest requests-mock
pytest -m "not live"   # without the network
pytest -m live         # asks the real server once
```

Made by the people of Skip The Rest, with the help of an AI agent. MIT licence.
