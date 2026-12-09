"""Contrato del visualizador ViQu (/api/v1): modelos Pydantic, fuente única de verdad.

FastAPI publica estos modelos en /openapi.json y `npm run contrato` (frontend/) los convierte en tipos TypeScript
(frontend/src/types/api.gen.ts). El visualizador nunca define a mano un tipo que el servidor ya tenga.

Regla de responsabilidades: todo lo que aquí es un valor calculado (tasa cm/min, severidad, ETA, frescura, previsión)
lo calcula el servidor (capas Plata/Oro). El visualizador solo lo presenta.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Severidad = Literal["VERDE", "AMARILLO", "ROJO", "ROJO_SC", "GRIS"]
Modo = Literal["operativo", "simulacion", "demo"]
Despliegue = Literal["local", "nube"]
Rol = Literal["jefatura", "cogrid", "cientifico", "analista", "tesista"]
Posicion = Literal["cabecera", "medio", "descarga"]
CanalCampo = Literal["lora_rns"]
CanalTroncal = Literal["internet", "iridium", "sin_enlace"]
CapaMedallon = Literal["bronce", "plata", "oro"]
EstadoFuente = Literal["en_vivo", "referencia", "caida", "sin_configurar"]


# ------------------------------------------------------------------------------------------------- contexto
class Ambito(BaseModel):
    """Nivel del drill-down: región → comuna → quebrada. `activo` = ya tiene sensores en la fase vigente."""
    id: str
    nombre: str
    nivel: Literal["region", "comuna", "quebrada"]
    padre: str | None = None
    activo: bool
    fase: int = Field(description="Fase de escalamiento en que entra (1 piloto … 4 región)")


class SimulacionInfo(BaseModel):
    corriendo: bool
    modo: str | None = None
    escenario: str | None = None
    factor: float | None = None
    progreso: float | None = None
    pausa: bool = False


class Contexto(BaseModel):
    modo: Modo
    despliegue: Despliegue
    trl: int
    fase_red: str
    fase_texto: str
    hora_servidor: datetime
    hora_dato: datetime | None = Field(None, description="Instante del último dato consolidado en Oro")
    ciclo_s: int = Field(description="Cada cuántos segundos el servidor consolida un ciclo (para juzgar si el dato está viejo)")
    ambitos: list[Ambito]
    encuadre: str = Field(description="Aviso legal: apoyo a la decisión, no emite órdenes de evacuación")
    simulacion: SimulacionInfo


# ------------------------------------------------------------------------------------------------- territorio
class Tramo(BaseModel):
    id: str
    nombre: str
    posicion: Posicion
    km_desde: float = Field(description="km desde la desembocadura (0 = descarga)")
    km_hasta: float


class Umbrales(BaseModel):
    amarillo_cm: float
    rojo_cm: float
    subida_amarilla_cm_15min: float
    subida_roja_cm_15min: float


class Estacion(BaseModel):
    id: int
    codigo: str
    nombre: str
    rol: Literal["sensor", "relay", "gateway"]
    quebrada_id: str | None = None
    posicion: str | None = None
    lat: float
    lon: float
    cota_m: float | None = None
    km_desembocadura: float | None = None
    tc_min: float | None = Field(None, description="Tiempo de concentración de la subcuenca aguas arriba (California/Kirpich)")
    tc_rango_min: list[float] | None = Field(None, description="Rango de Tc de tres fórmulas (California/Kirpich, Giandotti, Témez)")
    area_km2: float | None = None
    ilustrativo: bool = False
    cliente: str = "publico"
    umbrales: Umbrales | None = None


class PuntoImpacto(BaseModel):
    id: str
    nombre: str
    tipo: Literal["poblado", "vado", "puente", "camino", "industria", "infraestructura", "bocatoma"]
    lat: float
    lon: float
    km_desembocadura: float = Field(description="Posición proyectada sobre el cauce")
    distancia_cauce_m: float
    fuente: str


class Quebrada(BaseModel):
    id: str
    nombre: str
    comuna: str
    region: str
    fase: int
    largo_km: float
    area_km2: float | None = None
    tc_min: float | None = None
    tc_rango_min: list[float] | None = Field(None, description="Rango de Tc de tres fórmulas (California/Kirpich, Giandotti, Témez)")
    melton: float | None = None
    tipo_evento: str | None = None
    caja: list[float] = Field(description="[oeste, sur, este, norte]")
    tramos: list[Tramo]
    estaciones: list[Estacion]
    puntos_impacto: list[PuntoImpacto]


class MuestraPerfil(BaseModel):
    km: float
    cota_m: float


class Perfil(BaseModel):
    quebrada_id: str
    muestras: list[MuestraPerfil]
    estaciones: list[Estacion]
    puntos_impacto: list[PuntoImpacto]
    celeridad_m_s: float = Field(description="Celeridad supuesta de la onda de crecida (estimación, ver docs)")
    frente_km: float | None = Field(None, description="Posición estimada del frente de la crecida, si hay una en curso")
    metodo: str


# ------------------------------------------------------------------------------------------------- estado en vivo
class TransporteEnlace(BaseModel):
    """Cómo llegó el dato: campo (nodo → gateway por LoRa/Reticulum) y troncal (gateway → servidor)."""
    campo: CanalCampo = "lora_rns"
    troncal: CanalTroncal
    saltos: int | None = None
    via: int | None = None
    rssi_dbm: float | None = None
    snr_db: float | None = None
    latencia_s: float | None = None


class Frescura(BaseModel):
    ts: datetime | None
    edad_s: float | None
    vieja: bool = Field(description="True si la edad supera dos ciclos: el valor NO es actual")
    sin_senal: bool = Field(False, description="True si la estación calló más de seis ciclos. Si estaba en amarillo o "
                                               "rojo, conserva ese estado (no pasa a gris): puede ser el sensor "
                                               "arrastrado por el aluvión")


class Prevision(BaseModel):
    horizonte_min: int
    nivel_pred_cm: float
    banda_inf_cm: float
    banda_sup_cm: float
    alerta_roja: bool


class Eta(BaseModel):
    punto_id: str
    minutos: float = Field(description="Tiempo estimado de arribo de la onda desde esta estación")
    metodo: str


class LecturaTelemetria(BaseModel):
    """Estado consolidado (Oro) de una estación en el último ciclo."""
    node_id: int
    nivel_cm: float | None
    tasa_cm_min: float | None = Field(description="Δh/Δt en 15 min, cm/min")
    lluvia_1h_mm: float | None
    lluvia_6h_mm: float | None
    saturacion_pct: float | None
    vib_nivel: int | None
    bateria_mv: float | None
    severidad: Severidad
    senapred: str
    confirmado: bool
    motivos: str
    prevision: list[Prevision]
    eta: list[Eta]
    frescura: Frescura
    transporte: TransporteEnlace


class EstadoQuebrada(BaseModel):
    quebrada_id: str
    severidad: Severidad
    senapred: str
    tasa_max_cm_min: float | None
    eta_min_impacto: Eta | None
    accion: str


class Estado(BaseModel):
    hora_servidor: datetime
    hora_dato: datetime | None
    peor: Severidad
    troncal: CanalTroncal
    isoterma_m: float | None = Field(None, description="Cota de la isoterma 0 °C (modelo Open-Meteo, no medición)")
    quebradas: list[EstadoQuebrada]
    estaciones: list[LecturaTelemetria]
    origen_datos: Literal["simulacion", "terreno"] = Field("simulacion", description="Origen de los datos: simulación "
                                                           "(TRL 3) o equipos reales en terreno (TRL 4+)")
    fuente_umbrales: str = Field("", description="De dónde salen los umbrales del semáforo (referencia o sitio)")


class Serie(BaseModel):
    """Series sincronizadas en columnas (liviano): ts común y una lista por variable."""
    node_id: int
    ts: list[datetime]
    variables: dict[str, list[float | None]]
    unidades: dict[str, str]


# ------------------------------------------------------------------------------------------------- operación
class AlertaOperativa(BaseModel):
    ts: datetime
    node_id: int
    estado: str
    severidad: Severidad
    senapred: str
    cambio: str | None
    confirmado: bool | None
    mensaje: str | None


class LineaActa(BaseModel):
    ts: str
    accion: str
    estado: str
    usuario: str
    rol: str
    nota: str | None = None


class Protocolo(BaseModel):
    severidad: Severidad
    senapred: str
    accion: str
    pasos: list[str]
    acta: list[LineaActa]
    acta_integra: bool


class RegistroActa(BaseModel):
    accion: str
    nota: str = ""


class Evento(BaseModel):
    node_id: int
    ts_inicio: datetime
    ts_fin: datetime
    duracion_h: float
    nivel_max_cm: float
    lluvia_total_mm: float
    alerta_max: str


# ------------------------------------------------------------------------------------------------- analista
class FuenteExternaAPI(BaseModel):
    id: str
    nombre: str
    tipo: Literal["telemetria", "modelo", "reportes", "referencia"]
    estado: EstadoFuente
    ultimo_dato: datetime | None = None
    edad_s: float | None = None
    detalle: str
    url: str | None = None


class NodoRed(BaseModel):
    node_id: int
    nombre: str
    rol: str
    pdr_pct: float | None
    rssi_medio_dbm: float | None
    snr_medio_db: float | None
    latencia_p50_s: float | None
    latencia_p95_s: float | None
    bateria_ultima_mv: float | None
    saltos: int | None
    ts_ultima: datetime | None


class EnlaceRed(BaseModel):
    a: int
    b: int
    d_km: float
    margen_db: float
    rssi_dbm: float | None
    usado: bool
    cerrado: bool


class MensajeSatelital(BaseModel):
    tipo: str
    ts: datetime
    sensores: int
    bytes: int | None = None


class Transporte(BaseModel):
    troncal: CanalTroncal
    pendientes_cola: int | None
    nodos: list[NodoRed]
    enlaces: list[EnlaceRed]
    satelite: list[MensajeSatelital]
    tramas_24h: dict[str, int] = Field(description="Tramas recibidas en 24 h por troncal")


class Brecha(BaseModel):
    node_id: int
    desde: datetime
    hasta: datetime
    minutos: float


class Calidad(BaseModel):
    brechas: list[Brecha]
    flags: dict[str, int]
    cuarentena: dict[str, int]
    atipicos_24h: int
    lecturas_invalidas_24h: int


class FilaAuditoria(BaseModel):
    """Una lectura de Plata con su origen en Bronce (para la tabla auditable)."""
    node_id: int
    seq: int
    ts: datetime
    rx: datetime | None
    gateway: str | None
    nivel_crudo_cm: float | None
    nivel_kf: float | None
    lluvia_mm: float | None
    flags_txt: str | None
    lectura_valida: bool | None
    atipico: bool | None
    rssi_dbm: float | None
    snr_db: float | None
    saltos: int | None
    latencia_s: float | None


class CapaMedallonRef(BaseModel):
    capa: CapaMedallon
    tabla: str
    clave: dict[str, str | int]
    valores: dict[str, str | float | int | bool | None]


class Trazabilidad(BaseModel):
    node_id: int
    seq: int
    transporte: TransporteEnlace
    capas: list[CapaMedallonRef]


# ------------------------------------------------------------------------------------------------- sesión
class SolicitudSesion(BaseModel):
    usuario: str | None = None
    clave: str | None = None
    rol: Rol | None = Field(None, description="Solo en pruebas (config.SESION_LIBRE, sin usuarios creados)")
    nombre: str | None = None


class Sesion(BaseModel):
    token: str
    nombre: str
    rol: Rol
    prototipo: bool
