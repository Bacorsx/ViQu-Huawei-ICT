# ViQu-Huawei on Huawei Cloud: deploy, operate, adapt

This folder turns a clone of this repository into the ViQu-Huawei **central server on a Huawei Cloud ECS**. That
means the API, the dashboard, the database with the processed history and the already-trained model. It runs as
systemd services that start on boot. Full guide in Spanish: [LEEME.md](LEEME.md).

```bash
git clone <repository-url> viqu && cd viqu
sudo ./huawei_cloud/desplegar_ecs.sh --https                  # 5–10 min on a fresh Ubuntu 22.04/24.04 ECS
sudo ./huawei_cloud/desplegar_ecs.sh --gateways <public-ip>   # + mTLS 1.3 intake for field gateways on 8443
sudo huawei_cloud/viqu.sh estado                              # services, /salud, active site, model freshness
```

Options:
- `--rds <postgresql-url>`: use RDS for PostgreSQL instead of the local database.
- `--redis <url>`: use DCS for Redis as the cache.
- `--sitio <id>`: choose the active site.

What `viqu.sh` covers:

| Need | Command |
|---|---|
| Add training data | `viqu.sh datos ceaza` (CEAZA-Met rain, Coquimbo), `viqu.sh datos dga <files>` (DGA flow/stage, any region) |
| Retrain | `viqu.sh reentrenar` (central XGBoost + edge MLP; only if the data changed; keeps the previous model) |
| New site / climate | `viqu.sh sitio nuevo <id>` → edit → `sitio validar` → `sitio activar` (field gateways: IoTDA device shadow) |
| Measured thresholds | `viqu.sh sitio umbrales --nodo N --seccion s.csv --cota-dano Z --escribir` |
| New field gateway | `viqu.sh gateway-cert <name>` (client certificate + `gateway.env` with the pinned fingerprint) |
| Demo | `viqu.sh simular tormenta` |
| Backup to OBS | `viqu.sh respaldo obs://<bucket>/viqu` |
| Update | `viqu.sh actualizar` |

Limits:
- A new site changes the alert rules, not the map. Sensor positions and the LoRa plan live in `config.py` and
  `geo/`, and today they cover Santa Gracia only.
- CEAZA-Met covers only the Coquimbo region.
- The water level used for training is simulated (TRL 3).
- The `--https` certificate is self-signed; use a domain with Let's Encrypt for a public demo.
