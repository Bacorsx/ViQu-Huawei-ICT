"""Base única (PostgreSQL): lectura segura, escritura de DataFrames y tipos (comun/almacen.py). Usa la base de prueba."""
import pandas as pd
import pytest

from comun import almacen as A

pg = pytest.mark.skipif(not A.disponible(), reason="sin PostgreSQL de prueba (credenciales.json → postgres.url_prueba)")


@pytest.mark.parametrize("sql", ["DELETE FROM gold_serie_5min", "select 1; drop table x", "UPDATE gold_alerta SET estado='VERDE'",
                                 "WITH x AS (DELETE FROM silver_lecturas RETURNING *) SELECT * FROM x", "CREATE TABLE y (a int)"])
def test_consulta_lectura_rechaza_escrituras(sql):
    with pytest.raises(ValueError):
        A.consulta_lectura(sql)


def test_nombre_de_tabla_validado():
    with pytest.raises(ValueError):
        A.escribir("gold; drop table x", pd.DataFrame({"a": [1]}))


@pg
def test_escribir_y_consultar_conserva_tipos():
    df = pd.DataFrame({"ts": pd.to_datetime([1789732800, 1789733100], unit="s", utc=True), "node_id": [1, 3],
                       "nivel_cm": [12.5, float("nan")], "alerta": ["VERDE", ""], "salto": [False, True],
                       "kalman_K": [0.4, 0.5], "motivos": [["a"], None]})
    A.escribir("prueba_tipos", df)
    r = A.consultar("SELECT * FROM prueba_tipos ORDER BY node_id")
    assert str(r["ts"].dtype).startswith("datetime64") and r["ts"][0] == df["ts"][0]
    assert r["nivel_cm"].isna()[1] and r["alerta"][1] == "" and bool(r["salto"][1]) is True
    assert "kalman_K" in r and r["motivos"][0] == ["a"]
    A.escribir("prueba_tipos", df.iloc[:1], modo="append")
    assert len(A.consultar("SELECT * FROM prueba_tipos WHERE node_id = ?", [1])) == 2
    A.ejecutar("DROP TABLE prueba_tipos")
