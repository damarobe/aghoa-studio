# REST API

The app is a FastAPI server. While it runs, <http://localhost:8017/docs> shows every call with its parameters and lets you try it (that page loads its viewer from the internet).

| Call | Result |
|---|---|
| `GET /api/meta` | test problems, methods, state of the engine |
| `POST /api/simulate` | one recorded run |
| `POST /api/theory/contraction` | sampled values of the contraction law |
| `POST /api/race` | starts a race, returns a job |
| `POST /api/replicate` | starts a replication, returns a job |
| `POST /api/neural` | starts the training of both networks, returns a job |
| `GET /api/jobs/{id}/events` | progress of a job as server-sent events |
| `GET /api/jobs/{id}/csv` | final errors of a job |
| `DELETE /api/jobs/{id}` | stops a job |
| `GET /api/study`, `/api/study/{d}`, `/api/study/{d}/{f}` | stored results |
| `GET /api/study/{d}/csv` | all final errors in one dimension |

Suites: `0` classical, `1` classical shifted and rotated, `2` partitioned hybrids, `17` CEC 2017. Methods: `aghoa2`, `aghoa2c`, `lsrtde`, `jso`, `lshade`, `ipop`, `de`, `abc`, `pso`, `gwo`, `aghoa1`.

## One run

```sh
curl -X POST localhost:8017/api/simulate -H "content-type: application/json" \
     -d '{"suite": 17, "fid": 5, "d": 10, "budget": 100000, "method": "aghoa2", "seed": 1}'
```

The answer holds the final error (`best`), the point (`xbest`), the evaluations at the hand-over (`tau`), the measurements of every generation (`rows`) and the positions of the agents. Positions and the surface are `float32` arrays in base64.

`"formula": "sum(x**2)"` with `lo`, `hi` and `d` runs your own function. `"study_run": 0` repeats the first stored run of a CEC 2017 function.

## A race

```python
import json
import urllib.request

URL = "http://localhost:8017"

def post(path, body):
    q = urllib.request.Request(URL + path, json.dumps(body).encode(), {"content-type": "application/json"})
    return json.load(urllib.request.urlopen(q))

job = post("/api/race", dict(algs=["aghoa2", "ipop"], suite=17, fid=10, d=10, budget=100_000, runs=10))["job"]
event = None
for line in urllib.request.urlopen(f"{URL}/api/jobs/{job}/events"):
    line = line.decode().strip()
    if line.startswith("event:"):
        event = line[7:]
    elif line.startswith("data:") and event == "stats":
        for row in json.loads(line[6:])["rows"]:
            print(row["alg"], row["median"], row.get("q"))
```

| Event | When |
|---|---|
| `start` | with the number of runs |
| `run` | race: after each run, with its error and curve |
| `progress`, `cell` | replication: after each run, and after each method and function |
| `step` | neural lab: loss, accuracy and decision map |
| `stats` | the statistics at the end |
| `end` | `done`, `stopped` or `failed` |
