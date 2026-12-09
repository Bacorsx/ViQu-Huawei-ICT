# Reproducing ViQu-Huawei (Huawei ICT Competition 2026-2027, Innovation track)

This guide is for judges and reviewers. Everything below runs from a fresh copy of the branch
`ViQu-Huawei-competencia`. The app lives in the folder `ViQu-Huawei/`. The folder `ViQu/` next to it is the
original version and is not needed.

```
git clone --branch ViQu-Huawei-competencia <repository URL>
cd <repository>/ViQu-Huawei
```

## 1. Offline demo (no install, about 1 minute)

The compiled visualizer (`frontend/dist`) and its demo data are in the repository. Any static file server works:

```
python -m http.server 4180 --bind 127.0.0.1 --directory frontend/dist
```

Open `http://localhost:4180/?demo#/demo`, press **5-min pitch**, and switch the language to English with the
**English** button on the home screen (or in the "⋯" menu).

## 2. Edge model and its validation (Python only, no database, about 10 minutes)

Needs Python 3.12 or newer. The trained edge model and its training data ship with the repository:

| File | What it is |
|---|---|
| `paquete/datos/modelos/borde/borde.npz` | edge model weights (multilayer perceptron, numpy format) |
| `paquete/datos/modelos/borde/borde.mindir` | the same network exported by MindSpore, for MindSpore Lite on Ascend |
| `paquete/datos/modelos/borde/metricas.json` | metrics of the shipped model |
| `paquete/datos/modelos/borde/metricas_anidada.json` | nested-validation metrics used in the competition material |
| `paquete/datos/borde_export/borde_entrenamiento.parquet` | training table: 149,567 rows, 59 event blocks, 3 simulated flood events seen by 2 sensors (6 series) |
| `paquete/registros/` | training and inference logs (2026-12-09): nested validation, MindSpore 2.11 training with MindIR export, MindSpore inference latency and the gateway forecast demo; `LEEME.md` there explains each one |

```
python -m venv .venv
.venv\Scripts\activate            # Linux: source .venv/bin/activate
pip install -r requirements.txt -r requirements-huawei.txt
python -m pytest -q pruebas -p no:cacheprovider
python -m central.modelo_borde --anidada --motor sklearn --datos paquete/datos/borde_export/borde_entrenamiento.parquet
```

Without PostgreSQL the test run gives about 280 passed and 13 skipped: the skipped ones need the database or the
compiled node firmware.

The nested validation writes `datos/modelos/borde/metricas_anidada.json` and **does not touch the shipped model**.
Each outer fold picks its decision threshold using only inner folds of its own training part, so the reported
figures never use the fold they score. Expected result (precision / detection of the RED level):

| Horizon | Precision | Detection |
|---|---|---|
| 15 min | 93.6 % | 98.1 % |
| 30 min | 96.6 % | 94.4 % |
| 60 min | 84.5 % | 97.4 % |
| 120 min | 69.2 % | 84.0 % |

Per flood: there are only 3 simulated flood events, each seen by 2 sensors, so the code counts 6 sensor series.
4 of those 6 series were warned before the red level (median lead time 62.5 min), and no false alarm appeared in the
112 sensor series without red. With so few events the 95 % intervals are very wide (recall at 15 min: 17–100 %):
always quote the number of events with the figure. The water level is simulated from real CEAZA-Met rain (2004–2026); field level data comes with the 2027
rainy season.

With MindSpore installed (Python 3.9–3.11, for example on ModelArts or the Orange Pi AIpro), `--motor mindspore`
runs the same validation with the same network. Running `python -m central.modelo_borde` **without** `--anidada`
retrains and overwrites the model in `datos/modelos/borde/`.

Edge inference without an NPU (numpy backend, same output as Ascend). For each of the 6 sensor series (3 simulated floods × 2 sensors) it
forecasts from 60 minutes before the water reaches red, and prints the forecast, the latency and the explanation
(output in Spanish):

```
python -m herramientas.demo_borde            # --antes 30 for 30 minutes before, --backend ascend on the board
```

This demo uses the shipped model, which was trained on these same rows: it shows how inference works and is not a
score. The score is the nested validation above.

The gateway loads the best backend available: `ascend` → `cpu-mslite` → `numpy` (`VIQU_BACKEND_BORDE` forces one).
Details: [docs/HUAWEI.md](docs/HUAWEI.md).

## 3. Full app (central server, PostgreSQL, launcher)

From the repository root, once:

- Windows 10/11: double-click `Instalar ViQu-Huawei.cmd`, then use `Abrir ViQu-Huawei.exe`.
- Linux: `./instalar_huawei.sh`, then `./abrir_huawei.sh`.

The installer downloads Python and PostgreSQL if missing, creates random credentials (`credenciales.json`, never
committed), the database user `vigia_huawei` and the databases `viqu_huawei` and `viqu_huawei_prueba`, loads the
processed history and copies the trained models. It trains nothing and can be run again safely. It does not touch an
installation of the original ViQu on the same computer. Step-by-step guide and troubleshooting (Spanish):
[INSTALACION.md](INSTALACION.md).

## 4. Huawei technologies used

| Piece | Huawei technology | Without Huawei |
|---|---|---|
| Edge model training | MindSpore → `borde.mindir` | scikit-learn → `borde.npz` |
| Edge inference on the gateway | MindSpore Lite on Ascend (Orange Pi AIpro) | numpy, same result |
| Cloud copy and remote site settings | Huawei Cloud IoTDA | not used |
| Shared cache | DCS for Redis | local files |
| Central database | GaussDB / RDS for PostgreSQL | local PostgreSQL |

Zero-budget cloud deployment: [docs/HUAWEI_CLOUD.md](docs/HUAWEI_CLOUD.md). Not yet tested on real hardware:
`borde.mindir` on an Ascend board (falls back to numpy if it fails).
