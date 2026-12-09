# ViQu · Ravine Watch — explainable edge AI for debris-flow early warning in Chilean ravines

**Team:** INACAP La Serena, Coquimbo Region, Chile. **Branch:** `ViQu-Huawei-competencia`, folder `ViQu-Huawei/` (Huawei ICT
Competition 2026-2027, Innovation track). Step-by-step reproduction: [REPRODUCE_EN.md](REPRODUCE_EN.md).

## The problem

On 18 July 2026 the Santa Gracia ravine (La Serena) turned into a debris flow. More than 100 people were affected,
200 homes were damaged and route D-201 was cut. Ravines in semi-arid Chile stay dry for years and react within minutes
to rain over their headwaters. Official stations sit in the main valleys, and the cellular network fails when it is
needed most. During the national blackout of 25 February 2025, about 2,500 cell sites were down.

## What ViQu does

```
low-cost solar nodes ──LoRa mesh (Reticulum)──► edge gateway (Orange Pi AIpro · Ascend NPU) ──mTLS──► central server
 radar level, rain,                              ├─ deterministic critical layer: Kalman + rules + signal-loss watchdog
 ground vibration,                               ├─ edge forecast 15–60 min (MindSpore Lite on Ascend) + explanation
 trip wire, soil moisture                        └─ optional copy to Huawei Cloud IoTDA
```

- **Works without the cellular network.** The gateway keeps deciding the warning level in under a second, even if the
  link to the server is lost.
- **Signal loss is treated as evidence.** If a sensor goes silent during risk (rain, a neighbour's alert or a RED
  forecast), the gateway raises "RED (signal loss)": the flow may have destroyed the sensor. The red is confirmed only
  if a neighbour sensor saw the flow or the edge forecast was red. With rain alone, or if the relay is also silent
  (lightning can cut the radio), it stays *unconfirmed* and asks for a field check.
- **Explainable AI on the edge.** Each forecast comes with integrated-gradient attributions, for example "rain in the
  last hour adds +12 cm". The central server also runs XGBoost with SHAP as the reference model.
- **Grounded in regional science.** It uses the logistic debris-flow threshold calibrated for the Coquimbo Region
  (Mardones, 2019) and 174 verified references (`Investigacion/`).
- **Decision support, by law.** Under Chilean Law 21.364, alerts go to the municipal emergency committee (COGRID) and
  SENAPRED. The system never alerts the public directly.

## Status (honest)

| Part | Status |
|---|---|
| System | **TRL 3**: validated in simulation (simulated sensors, radio and gateway; real CEAZA-Met rain) |
| Software (central, gateway, visualizer) | working; 293 automated tests passed, 1 skipped (2026-12-09) |
| Nodes and radio | firmware compiles for all 4 variants (checked 2026-12-07); bench kit (TRL 4) and field test (TRL 5) planned for Jan–Apr 2027 |
| Huawei Cloud | prepared (Docker, IoTDA client, Redis); **not deployed yet**, planned for December 2026. IoTDA tested only with simulated messages |
| Sites and climates | only Santa Gracia (rain) has a site file; snowmelt, glacial lake and volcanic are in the code and its tests, with no site yet. The edge model learned from Coquimbo rain: another climate needs its own data |
| Edge model | trained with **MindSpore 2.11.0 on CPU** and shipped in `paquete/` (`borde.npz`, `borde.mindir`); CPU latency 0.27 ms with MindSpore, 0.011 ms with numpy. The nested validation figures were computed with scikit-learn on the same network. **Ascend latency is pending** (ModelArts or the Orange Pi AIpro) |
| Forecast metrics | measured against a simulator fed with real CEAZA-Met rain (2004–2026), with only 3 simulated flood events seen by 2 sensors (6 series), so the intervals are wide; field level data from the 2027 rainy season |

## Run it

- Windows: `Instalar ViQu-Huawei.cmd` once (repository root), then `Abrir ViQu-Huawei.exe`. Linux:
  `./instalar_huawei.sh`, then `./abrir_huawei.sh`.
- Offline demo for judges, with no server: open the visualizer with `?demo#/demo`, press **5-min pitch** and switch
  the language to English in the "⋯" menu.
- Edge model: nested validation with `python -m central.modelo_borde --anidada --datos
  paquete/datos/borde_export/borde_entrenamiento.parquet`; inference demo with `python -m herramientas.demo_borde`.
- Huawei setup: [docs/HUAWEI.md](docs/HUAWEI.md). Field protocol: [docs/TERRENO.md](docs/TERRENO.md).

## License

Apache-2.0 for code (`LICENSE` at the repository root) and CC BY 4.0 for documents, as proposed by the team;
confirm with INACAP before publishing. Third-party components: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
