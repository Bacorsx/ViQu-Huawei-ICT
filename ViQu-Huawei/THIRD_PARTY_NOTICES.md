# Third-party notices / Avisos de terceros

ViQu uses the following open-source components. Licenses as declared by each package; verify before redistribution
(team's internal intellectual-property review). Pending: one-by-one review of the firmware libraries.

| Component | Use | License |
|---|---|---|
| Reticulum Network Stack (`rns`) | mesh networking over LoRa | Reticulum License (custom, **review before redistribution**) |
| microReticulum | Reticulum on the ESP32 | verify |
| XGBoost | forecasting model | Apache-2.0 |
| scikit-learn, NumPy, pandas, SciPy | data and ML | BSD-3-Clause |
| SHAP | explainability | MIT |
| FastAPI, Pydantic, Uvicorn | central API | MIT / BSD |
| psycopg | PostgreSQL driver | LGPL-3.0 |
| pyarrow | Parquet | Apache-2.0 |
| React, Vite, Zustand, TanStack Query | visualizer | MIT |
| ECharts | charts | Apache-2.0 |
| MapLibre GL JS | maps | BSD-3-Clause |
| lucide-react | icons | ISC |
| MindSpore / MindSpore Lite (optional, ViQu-Huawei) | edge model on Ascend | Apache-2.0 |
| paho-mqtt (optional, ViQu-Huawei) | Huawei Cloud IoTDA | EPL-2.0 / EDL-1.0 |
| RadioLib, XPowersLib, TinyGPSPlus, Adafruit and Dallas libraries, Arduino-ESP32 core | firmware | MIT / BSD / LGPL (**verify each**) |
| constiko RV-3028-C7 library v2.1.0 | RTC driver | MIT |

Data: CEAZA-Met, DGA, Copernicus DEM GLO-30 (© DLR/Airbus), OpenStreetMap (ODbL), INE Census 2024. Each under its own
terms; cited in docs/FUENTES_DATOS.md.
