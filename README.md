# ViQu · Ravine Watch — Huawei ICT Competition 2026–2027 (Innovation)

Team ViQu, INACAP La Serena (Coquimbo Region, Chile). Explainable edge AI for debris-flow early warning in small
ravines, designed for an Ascend gateway and Huawei Cloud.

This repository holds everything the team submits to the competition: the program, its installers, the documents
sent at each stage, and nothing else. Spanish guide for the team: [LEEME.md](LEEME.md).

## Contents

| Path | What it is |
|---|---|
| [`ViQu-Huawei/`](ViQu-Huawei/) | The program: edge gateway (critical layer + edge forecast), central server, web app, firmware, simulator, tests and technical documents |
| [`ViQu-Huawei/README_EN.md`](ViQu-Huawei/README_EN.md) | Overview for the jury, with an honest status table |
| [`ViQu-Huawei/REPRODUCE_EN.md`](ViQu-Huawei/REPRODUCE_EN.md) | Step-by-step reproduction of the results |
| `Instalar ViQu-Huawei.cmd`, `Abrir ViQu-Huawei.exe` | Windows installer (first time) and launcher |
| `instalar_huawei.sh`, `abrir_huawei.sh` | Linux installer and launcher |
| [`.cloudbuild/build.yml`](.cloudbuild/build.yml) | CodeArts Build task (YAML 2.0): Python tests, web app type check and build, Docker image to SWR, JUnit report. Not yet run on CodeArts |
| [`literatura/`](literatura/) | Literature review record: 625 studies read in full, one row per study and component with DOI and judgement |
| [`huawei_cloud/`](huawei_cloud/) | One-command deployment on a Huawei Cloud ECS (`desplegar_ecs.sh`) and operations (`viqu.sh`): new sites, new training data, retraining, OBS backup |
| [`salida/`](salida/) | Documents submitted: entry form (Template 1), regional-stage slides (Template 2) and the software-engineering annex (Spanish) |

## Try it

- **Offline demo, no installation:** open `ViQu-Huawei/frontend/dist/index.html` through any static web server
  (for example `python -m http.server` inside `ViQu-Huawei/frontend/dist`) and go to `?demo#/demo`. Press
  **5-min pitch** and switch to English in the "⋯" menu.
- **Full install (Windows 10/11):** double-click `Instalar ViQu-Huawei.cmd`, then use `Abrir ViQu-Huawei.exe`.
  It installs Python, the libraries and PostgreSQL 17, and loads the shipped data and trained models.
  Details: [`ViQu-Huawei/INSTALACION.md`](ViQu-Huawei/INSTALACION.md).
- **Linux:** `./instalar_huawei.sh`, then `./abrir_huawei.sh`.
- **Tests:** from `ViQu-Huawei/`, `.venv\Scripts\python -m pytest -q` (296 passed, 1 skipped on 2026-12-15).
- **Edge model:** `python -m herramientas.demo_borde` (inference demo) and
  `python -m central.modelo_borde --anidada --datos paquete/datos/borde_export/borde_entrenamiento.parquet`
  (nested validation). Training and inference logs: [`ViQu-Huawei/paquete/registros/`](ViQu-Huawei/paquete/registros/).

## Status (honest)

| Part | Status |
|---|---|
| System | TRL 3: validated in simulation, with real CEAZA-Met rainfall and simulated water level |
| Software | Working on a PC; 297 automated tests |
| Edge model | Trained with MindSpore 2.11 on CPU; validated on only 3 simulated flood events (6 sensor series), so intervals are wide |
| Ascend gateway (Orange Pi AIpro) | Code ready, not yet tested on the board |
| Huawei Cloud | One-command ECS deployment ready (`huawei_cloud/`), tested on a clean Ubuntu server; not yet deployed on a Huawei Cloud account |
| Nodes and LoRa radio | Firmware compiles for its 4 variants; bench kit (TRL 4) and field test (TRL 5) planned for January–April 2027 |
| Sites | Only Santa Gracia (rain) is configured; snowmelt, glacial-lake and volcanic rules are in the code and its tests |

## License

Code: Apache License 2.0 ([LICENSE](LICENSE)). Documents: CC BY 4.0. Data sources, templates and third-party
components: [NOTICE](NOTICE) and [`ViQu-Huawei/THIRD_PARTY_NOTICES.md`](ViQu-Huawei/THIRD_PARTY_NOTICES.md).
