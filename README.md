# Me-Agent (replaced by Me-Agent-pub)

The first version of Me-Agent, a self-hosted agent and its hive that run with
Docker Compose on your own Ollama server. Development moved to
[Me-Agent-pub](https://github.com/bopoadz-del/Me-Agent-pub): use that repository
for anything new.

## Status

**Replaced.** Checked on 1 January 2027 at commit `ea560af` (version 1.1.0).

- **Successor:** Me-Agent-pub began on 15 October 2026 as a single-commit copy
  of this repository at `ea560af`, the current last commit here. Only the
  licence holder line and two record documents differed.
- **Last activity here:** 13 October 2026, "Phase 3: verify-airgap runs in CI
  instead of being skipped (#31)".
- **CI on `main`: the last two code commits have no completed test run.** Their
  two runs, on 13 October 2026, are marked failed because GitHub did not start
  the first job ("Classify the change"); no test ran and none failed. The last
  run on `main` that did run the tests passed the same day, at `89edeaa`. The
  branch of the last code commit, `ea560af`, passed before it was merged. A
  change to this README alone does not run the tests.
- **Deployment:** none. It runs only on your own machine.

### What works in this version

- The agent answers a mission from the documents attached to it, cites the
  lines it used, and refuses when evidence is required and missing. CI's live
  job proved this with a real model (`llama3.2:3b`) on the berth fee missions
  in `tests/live/evidence_missions.json`.
- One domain kit: `domain-kits/sheets/port_ops.yaml` (berth tariff, berth fee,
  maximum dwell).
- Agent login to the hive, session checks, admin token revocation and memory
  sync are covered by `tests/unit` and `tests/integration`.

### What is missing here

Me-Agent-pub has these; this repository does not:

- Lending the agent to someone else, and usage records. Here `POST /lend`,
  `/lend/redeem` and `/billing/*` on the hive answer 501.
- Uploading evidence over the API. Here you copy the file into the container.
- Continuing a mission after a restart. Here a mission that was queued or
  running when the agent stops is not finished.
- Mission priority. Here the field is accepted and ignored.
- A second domain kit, and `make run` (a start with no Ollama on your machine).

## Run it

You need Docker with the compose v2 plugin, `make`, a running Ollama server on
this machine, and Python 3.11 with this repo's requirements (`make up` uses
`httpx` to check Ollama).

```sh
python3.11 -m venv .venv
. .venv/bin/activate
pip install --require-hashes -r requirements.txt
pip install -e . --no-deps

make up      # start hive + agent
make down    # stop them (your data stays)
```

- On first run `make up` writes fresh random credentials to `.env`. That file
  stays on this machine and is never committed.
- It checks Ollama at `http://127.0.0.1:11434` and downloads the model named in
  `config/model.env` if the server doesn't have it yet. This is a download
  only: it never loads or unloads a model, and it never starts a second Ollama.
- It starts the hive (http://localhost:8001) and the agent
  (http://localhost:8000), published on this machine only, and waits until both
  are healthy.
- On Linux the containers must be able to reach your Ollama server, which
  normally listens on the loopback address only. Set Ollama's `OLLAMA_HOST` so
  that it listens on an address they can use.

CI does not run `make up` against an Ollama server on the host; its live job
uses the Ollama container in `docker-compose.yml`.

Data lives on the Docker volumes `hive-data` and `agent-data`. `make down`
keeps them. The model is named in one place: `config/model.env`. If your Ollama
server has another model loaded, missions wait in the queue and report "waiting
for the model server". The agent never evicts another model.

## Give it a mission

```sh
TOKEN=$(sed -n 's/^AGENT_API_TOKEN=//p' .env)
echo "Container type: dry. Dwell hours: 24. Base rate: 10 USD/hr." > tariff.txt
docker compose exec -T agent-instance mkdir -p /data/evidence/my-job
docker compose cp tariff.txt agent-instance:/data/evidence/my-job/tariff.txt
curl -s -X POST http://localhost:8000/mission \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"natural_language": "Calculate berth fee for a dry container using attached tariff evidence",
       "domain_hint": "port_terminal",
       "attached_evidence": [{"type": "txt", "path": "/data/evidence/my-job/tariff.txt"}]}'
```

The reply holds a `mission_id`. Poll `GET /mission/{mission_id}` with the same
header until the body carries `result`.

## Test it

In the same Python environment:

```sh
export TEST_MODE=true PYTHONPATH="$PWD" DATA_DIR="$(mktemp -d)"
mkdir -p "$DATA_DIR/logs"
make test            # stub and secret scan, unit, integration, e2e
make mutation-gate
```

These are the settings CI uses. Without `DATA_DIR` the code writes its logs
under `/data`, which a normal account usually cannot create.

## Layout

`agent/` (the agent), `hive/` (login, sync, kit blocks), `common/` (shared
models, model client, database), `domain-kits/` (kit sheets and compiler),
`scripts/`, `tests/`, `config/`. The specification is `SELF_AGENT_SPEC_V1.md`;
`docs/SHIP_GATE_MEAGENT.md` is a dated record from August 2026.

## Licence

MIT. See `LICENSE`.
