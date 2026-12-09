// GENERADO por `npm run contrato` desde el OpenAPI del servidor (central/contrato.py). No editar a mano.
export interface paths {
    "/api/v1/sesion": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Sesion
         * @description Siempre usuario y clave (comun/usuarios.py): el servidor decide el rol. Sin usuarios creados responde 409
         *     (se crean en el iniciador → Usuarios). Solo con config.SESION_LIBRE (pruebas) y sin usuarios se acepta elegir el
         *     rol sin clave, y únicamente desde este equipo. 5 intentos fallidos bloquean 15 min.
         */
        post: operations["sesion_api_v1_sesion_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/sesion/salir": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Salir
         * @description Revoca el token (cerrar sesión): deja de servir aunque no haya vencido.
         */
        post: operations["salir_api_v1_sesion_salir_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/accesos": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Accesos
         * @description Registro de accesos encadenado con HMAC (central/seguridad.py).
         */
        get: operations["accesos_api_v1_accesos_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/contexto": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Contexto */
        get: operations["contexto_api_v1_contexto_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/quebradas": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Quebradas */
        get: operations["quebradas_api_v1_quebradas_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/quebradas/{qid}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Quebrada */
        get: operations["quebrada_api_v1_quebradas__qid__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/quebradas/{qid}/capas": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Capas
         * @description GeoJSON de las capas del mapa (FeatureCollection por capa). Geometría estática: se pide una vez.
         */
        get: operations["capas_api_v1_quebradas__qid__capas_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/quebradas/{qid}/perfil": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Perfil */
        get: operations["perfil_api_v1_quebradas__qid__perfil_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/estado": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Estado */
        get: operations["estado_api_v1_estado_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/series": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Series */
        get: operations["series_api_v1_series_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/stream": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Stream
         * @description SSE: `estado` cuando cambia la hora del dato o la simulación avanza; latido cada 15 s.
         */
        get: operations["stream_api_v1_stream_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/alertas": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Alertas */
        get: operations["alertas_api_v1_alertas_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/protocolo": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Ver Protocolo */
        get: operations["ver_protocolo_api_v1_protocolo_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/protocolo/acta": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Registrar Acta */
        post: operations["registrar_acta_api_v1_protocolo_acta_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/eventos": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Eventos */
        get: operations["eventos_api_v1_eventos_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/fuentes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Ver Fuentes */
        get: operations["ver_fuentes_api_v1_fuentes_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/catalogo": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Catalogo
         * @description Catálogo investigado de fuentes chilenas e internacionales (docs/FUENTES_DATOS.md), con su estado en vivo.
         */
        get: operations["catalogo_api_v1_catalogo_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/transporte": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Transporte */
        get: operations["transporte_api_v1_transporte_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/calidad": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Calidad */
        get: operations["calidad_api_v1_calidad_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auditoria": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Auditoria */
        get: operations["auditoria_api_v1_auditoria_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/trazabilidad": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Trazabilidad */
        get: operations["trazabilidad_api_v1_trazabilidad_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/salud": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Salud */
        get: operations["salud_api_v1_salud_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/gestion/catalogo": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Gestion Catalogo */
        get: operations["gestion_catalogo_api_v1_gestion_catalogo_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/gestion/calcular": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Gestion Calcular */
        post: operations["gestion_calcular_api_v1_gestion_calcular_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/gestion/beneficio": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Gestion Beneficio */
        post: operations["gestion_beneficio_api_v1_gestion_beneficio_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/gestion/escenarios": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Gestion Escenarios */
        get: operations["gestion_escenarios_api_v1_gestion_escenarios_get"];
        put?: never;
        /** Gestion Guardar */
        post: operations["gestion_guardar_api_v1_gestion_escenarios_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/tesista/{parte}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Tesista */
        get: operations["tesista_api_v1_tesista__parte__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/borde": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Borde */
        get: operations["borde_api_v1_borde_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/borde/perfiles": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Borde Perfiles
         * @description Perfiles de sitio del modelo de borde (quebrada, maquetas, otras regiones) con su calibración y validación.
         */
        get: operations["borde_perfiles_api_v1_borde_perfiles_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/monitoreo/borde": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Monitoreo Borde
         * @description Modelo de borde (rama ViQu-Huawei): motor, métricas, formatos y latencia de inferencia y explicación.
         */
        get: operations["monitoreo_borde_api_v1_monitoreo_borde_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/monitoreo/vivo": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Monitoreo Vivo */
        get: operations["monitoreo_vivo_api_v1_monitoreo_vivo_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/monitoreo/topologia": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Monitoreo Topologia */
        get: operations["monitoreo_topologia_api_v1_monitoreo_topologia_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/monitoreo/tramas": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Monitoreo Tramas */
        get: operations["monitoreo_tramas_api_v1_monitoreo_tramas_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/monitoreo/decodificar": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Monitoreo Decodificar */
        get: operations["monitoreo_decodificar_api_v1_monitoreo_decodificar_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/monitoreo/documento/{nombre}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Monitoreo Documento */
        get: operations["monitoreo_documento_api_v1_monitoreo_documento__nombre__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/monitoreo/camino": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Monitoreo Camino */
        get: operations["monitoreo_camino_api_v1_monitoreo_camino_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/sistema/simulacion": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Sistema Simulacion */
        get: operations["sistema_simulacion_api_v1_sistema_simulacion_get"];
        put?: never;
        /** Sistema Control */
        post: operations["sistema_control_api_v1_sistema_simulacion_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/salud": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Salud */
        get: operations["salud_salud_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/nodos": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Nodos */
        get: operations["nodos_nodos_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/red": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Red */
        get: operations["red_red_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/serie": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Serie */
        get: operations["serie_serie_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/alertas/estado": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Estado Alertas */
        get: operations["estado_alertas_alertas_estado_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/alertas/registro": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Registro Alertas
         * @description Registro del operador (cadena HMAC verificada al cargarlo).
         */
        get: operations["registro_alertas_alertas_registro_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/alertas/eventos": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Eventos */
        get: operations["eventos_alertas_eventos_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/predicciones": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Predicciones
         * @description Sin `ts`: última predicción guardada. Con `ts`: recalcula para ese instante (reproducción).
         */
        get: operations["predicciones_predicciones_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/modelo/metricas": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Metricas */
        get: operations["metricas_modelo_metricas_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/modelo/shap_global": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Shap Global */
        get: operations["shap_global_modelo_shap_global_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/central/bronze": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Recibir Lote
         * @description Lote de registros de un gateway → bronze_trama. Idempotente: un lote repetido no duplica nada (clave
         *     (node_id, seq) y (node_id, ts)). Devuelve cuántos registros recibió y cuántos eran nuevos.
         */
        post: operations["recibir_lote_central_bronze_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/central/borde": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Recibir Borde
         * @description Pantalla del gateway (gateway/estado_borde.py) cuando la central está en otro equipo: se guarda la última y la
         *     sirve GET /api/v1/borde. Mismo control que /central/bronze (solo local o mTLS, central/seguridad.py).
         */
        post: operations["recibir_borde_central_borde_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** AlertaOperativa */
        AlertaOperativa: {
            /**
             * Ts
             * Format: date-time
             */
            ts: string;
            /** Node Id */
            node_id: number;
            /** Estado */
            estado: string;
            /**
             * Severidad
             * @enum {string}
             */
            severidad: "VERDE" | "AMARILLO" | "ROJO" | "ROJO_SC" | "GRIS";
            /** Senapred */
            senapred: string;
            /** Cambio */
            cambio: string | null;
            /** Confirmado */
            confirmado: boolean | null;
            /** Mensaje */
            mensaje: string | null;
        };
        /**
         * Ambito
         * @description Nivel del drill-down: región → comuna → quebrada. `activo` = ya tiene sensores en la fase vigente.
         */
        Ambito: {
            /** Id */
            id: string;
            /** Nombre */
            nombre: string;
            /**
             * Nivel
             * @enum {string}
             */
            nivel: "region" | "comuna" | "quebrada";
            /** Padre */
            padre?: string | null;
            /** Activo */
            activo: boolean;
            /**
             * Fase
             * @description Fase de escalamiento en que entra (1 piloto … 4 región)
             */
            fase: number;
        };
        /** Brecha */
        Brecha: {
            /** Node Id */
            node_id: number;
            /**
             * Desde
             * Format: date-time
             */
            desde: string;
            /**
             * Hasta
             * Format: date-time
             */
            hasta: string;
            /** Minutos */
            minutos: number;
        };
        /** Calidad */
        Calidad: {
            /** Brechas */
            brechas: components["schemas"]["Brecha"][];
            /** Flags */
            flags: {
                [key: string]: number;
            };
            /** Cuarentena */
            cuarentena: {
                [key: string]: number;
            };
            /** Atipicos 24H */
            atipicos_24h: number;
            /** Lecturas Invalidas 24H */
            lecturas_invalidas_24h: number;
        };
        /** CapaMedallonRef */
        CapaMedallonRef: {
            /**
             * Capa
             * @enum {string}
             */
            capa: "bronce" | "plata" | "oro";
            /** Tabla */
            tabla: string;
            /** Clave */
            clave: {
                [key: string]: string | number;
            };
            /** Valores */
            valores: {
                [key: string]: string | number | boolean | null;
            };
        };
        /** Contexto */
        Contexto: {
            /**
             * Modo
             * @enum {string}
             */
            modo: "operativo" | "simulacion" | "demo";
            /**
             * Despliegue
             * @enum {string}
             */
            despliegue: "local" | "nube";
            /** Trl */
            trl: number;
            /** Fase Red */
            fase_red: string;
            /** Fase Texto */
            fase_texto: string;
            /**
             * Hora Servidor
             * Format: date-time
             */
            hora_servidor: string;
            /**
             * Hora Dato
             * @description Instante del último dato consolidado en Oro
             */
            hora_dato?: string | null;
            /**
             * Ciclo S
             * @description Cada cuántos segundos el servidor consolida un ciclo (para juzgar si el dato está viejo)
             */
            ciclo_s: number;
            /** Ambitos */
            ambitos: components["schemas"]["Ambito"][];
            /**
             * Encuadre
             * @description Aviso legal: apoyo a la decisión, no emite órdenes de evacuación
             */
            encuadre: string;
            simulacion: components["schemas"]["SimulacionInfo"];
        };
        /** EnlaceRed */
        EnlaceRed: {
            /** A */
            a: number;
            /** B */
            b: number;
            /** D Km */
            d_km: number;
            /** Margen Db */
            margen_db: number;
            /** Rssi Dbm */
            rssi_dbm: number | null;
            /** Usado */
            usado: boolean;
            /** Cerrado */
            cerrado: boolean;
        };
        /** Estacion */
        Estacion: {
            /** Id */
            id: number;
            /** Codigo */
            codigo: string;
            /** Nombre */
            nombre: string;
            /**
             * Rol
             * @enum {string}
             */
            rol: "sensor" | "relay" | "gateway";
            /** Quebrada Id */
            quebrada_id?: string | null;
            /** Posicion */
            posicion?: string | null;
            /** Lat */
            lat: number;
            /** Lon */
            lon: number;
            /** Cota M */
            cota_m?: number | null;
            /** Km Desembocadura */
            km_desembocadura?: number | null;
            /**
             * Tc Min
             * @description Tiempo de concentración de la subcuenca aguas arriba (California/Kirpich)
             */
            tc_min?: number | null;
            /**
             * Tc Rango Min
             * @description Rango de Tc de tres fórmulas (California/Kirpich, Giandotti, Témez)
             */
            tc_rango_min?: number[] | null;
            /** Area Km2 */
            area_km2?: number | null;
            /**
             * Ilustrativo
             * @default false
             */
            ilustrativo: boolean;
            /**
             * Cliente
             * @default publico
             */
            cliente: string;
            umbrales?: components["schemas"]["Umbrales"] | null;
        };
        /** Estado */
        Estado: {
            /**
             * Hora Servidor
             * Format: date-time
             */
            hora_servidor: string;
            /** Hora Dato */
            hora_dato: string | null;
            /**
             * Peor
             * @enum {string}
             */
            peor: "VERDE" | "AMARILLO" | "ROJO" | "ROJO_SC" | "GRIS";
            /**
             * Troncal
             * @enum {string}
             */
            troncal: "internet" | "iridium" | "sin_enlace";
            /**
             * Isoterma M
             * @description Cota de la isoterma 0 °C (modelo Open-Meteo, no medición)
             */
            isoterma_m?: number | null;
            /** Quebradas */
            quebradas: components["schemas"]["EstadoQuebrada"][];
            /** Estaciones */
            estaciones: components["schemas"]["LecturaTelemetria"][];
            /**
             * Origen Datos
             * @description Origen de los datos: simulación (TRL 3) o equipos reales en terreno (TRL 4+)
             * @default simulacion
             * @enum {string}
             */
            origen_datos: "simulacion" | "terreno";
            /**
             * Fuente Umbrales
             * @description De dónde salen los umbrales del semáforo (referencia o sitio)
             * @default
             */
            fuente_umbrales: string;
        };
        /** EstadoQuebrada */
        EstadoQuebrada: {
            /** Quebrada Id */
            quebrada_id: string;
            /**
             * Severidad
             * @enum {string}
             */
            severidad: "VERDE" | "AMARILLO" | "ROJO" | "ROJO_SC" | "GRIS";
            /** Senapred */
            senapred: string;
            /** Tasa Max Cm Min */
            tasa_max_cm_min: number | null;
            eta_min_impacto: components["schemas"]["Eta"] | null;
            /** Accion */
            accion: string;
        };
        /** Eta */
        Eta: {
            /** Punto Id */
            punto_id: string;
            /**
             * Minutos
             * @description Tiempo estimado de arribo de la onda desde esta estación
             */
            minutos: number;
            /** Metodo */
            metodo: string;
        };
        /** Evento */
        Evento: {
            /** Node Id */
            node_id: number;
            /**
             * Ts Inicio
             * Format: date-time
             */
            ts_inicio: string;
            /**
             * Ts Fin
             * Format: date-time
             */
            ts_fin: string;
            /** Duracion H */
            duracion_h: number;
            /** Nivel Max Cm */
            nivel_max_cm: number;
            /** Lluvia Total Mm */
            lluvia_total_mm: number;
            /** Alerta Max */
            alerta_max: string;
        };
        /**
         * FilaAuditoria
         * @description Una lectura de Plata con su origen en Bronce (para la tabla auditable).
         */
        FilaAuditoria: {
            /** Node Id */
            node_id: number;
            /** Seq */
            seq: number;
            /**
             * Ts
             * Format: date-time
             */
            ts: string;
            /** Rx */
            rx: string | null;
            /** Gateway */
            gateway: string | null;
            /** Nivel Crudo Cm */
            nivel_crudo_cm: number | null;
            /** Nivel Kf */
            nivel_kf: number | null;
            /** Lluvia Mm */
            lluvia_mm: number | null;
            /** Flags Txt */
            flags_txt: string | null;
            /** Lectura Valida */
            lectura_valida: boolean | null;
            /** Atipico */
            atipico: boolean | null;
            /** Rssi Dbm */
            rssi_dbm: number | null;
            /** Snr Db */
            snr_db: number | null;
            /** Saltos */
            saltos: number | null;
            /** Latencia S */
            latencia_s: number | null;
        };
        /** Frescura */
        Frescura: {
            /** Ts */
            ts: string | null;
            /** Edad S */
            edad_s: number | null;
            /**
             * Vieja
             * @description True si la edad supera dos ciclos: el valor NO es actual
             */
            vieja: boolean;
            /**
             * Sin Senal
             * @description True si la estación calló más de seis ciclos. Si estaba en amarillo o rojo, conserva ese estado (no pasa a gris): puede ser el sensor arrastrado por el aluvión
             * @default false
             */
            sin_senal: boolean;
        };
        /** FuenteExternaAPI */
        FuenteExternaAPI: {
            /** Id */
            id: string;
            /** Nombre */
            nombre: string;
            /**
             * Tipo
             * @enum {string}
             */
            tipo: "telemetria" | "modelo" | "reportes" | "referencia";
            /**
             * Estado
             * @enum {string}
             */
            estado: "en_vivo" | "referencia" | "caida" | "sin_configurar";
            /** Ultimo Dato */
            ultimo_dato?: string | null;
            /** Edad S */
            edad_s?: number | null;
            /** Detalle */
            detalle: string;
            /** Url */
            url?: string | null;
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /**
         * LecturaTelemetria
         * @description Estado consolidado (Oro) de una estación en el último ciclo.
         */
        LecturaTelemetria: {
            /** Node Id */
            node_id: number;
            /** Nivel Cm */
            nivel_cm: number | null;
            /**
             * Tasa Cm Min
             * @description Δh/Δt en 15 min, cm/min
             */
            tasa_cm_min: number | null;
            /** Lluvia 1H Mm */
            lluvia_1h_mm: number | null;
            /** Lluvia 6H Mm */
            lluvia_6h_mm: number | null;
            /** Saturacion Pct */
            saturacion_pct: number | null;
            /** Vib Nivel */
            vib_nivel: number | null;
            /** Bateria Mv */
            bateria_mv: number | null;
            /**
             * Severidad
             * @enum {string}
             */
            severidad: "VERDE" | "AMARILLO" | "ROJO" | "ROJO_SC" | "GRIS";
            /** Senapred */
            senapred: string;
            /** Confirmado */
            confirmado: boolean;
            /** Motivos */
            motivos: string;
            /** Prevision */
            prevision: components["schemas"]["Prevision"][];
            /** Eta */
            eta: components["schemas"]["Eta"][];
            frescura: components["schemas"]["Frescura"];
            transporte: components["schemas"]["TransporteEnlace"];
        };
        /** LineaActa */
        LineaActa: {
            /** Ts */
            ts: string;
            /** Accion */
            accion: string;
            /** Estado */
            estado: string;
            /** Usuario */
            usuario: string;
            /** Rol */
            rol: string;
            /** Nota */
            nota?: string | null;
        };
        /** MensajeSatelital */
        MensajeSatelital: {
            /** Tipo */
            tipo: string;
            /**
             * Ts
             * Format: date-time
             */
            ts: string;
            /** Sensores */
            sensores: number;
            /** Bytes */
            bytes?: number | null;
        };
        /** MuestraPerfil */
        MuestraPerfil: {
            /** Km */
            km: number;
            /** Cota M */
            cota_m: number;
        };
        /** NodoRed */
        NodoRed: {
            /** Node Id */
            node_id: number;
            /** Nombre */
            nombre: string;
            /** Rol */
            rol: string;
            /** Pdr Pct */
            pdr_pct: number | null;
            /** Rssi Medio Dbm */
            rssi_medio_dbm: number | null;
            /** Snr Medio Db */
            snr_medio_db: number | null;
            /** Latencia P50 S */
            latencia_p50_s: number | null;
            /** Latencia P95 S */
            latencia_p95_s: number | null;
            /** Bateria Ultima Mv */
            bateria_ultima_mv: number | null;
            /** Saltos */
            saltos: number | null;
            /** Ts Ultima */
            ts_ultima: string | null;
        };
        /** Perfil */
        Perfil: {
            /** Quebrada Id */
            quebrada_id: string;
            /** Muestras */
            muestras: components["schemas"]["MuestraPerfil"][];
            /** Estaciones */
            estaciones: components["schemas"]["Estacion"][];
            /** Puntos Impacto */
            puntos_impacto: components["schemas"]["PuntoImpacto"][];
            /**
             * Celeridad M S
             * @description Celeridad supuesta de la onda de crecida (estimación, ver docs)
             */
            celeridad_m_s: number;
            /**
             * Frente Km
             * @description Posición estimada del frente de la crecida, si hay una en curso
             */
            frente_km?: number | null;
            /** Metodo */
            metodo: string;
        };
        /** Prevision */
        Prevision: {
            /** Horizonte Min */
            horizonte_min: number;
            /** Nivel Pred Cm */
            nivel_pred_cm: number;
            /** Banda Inf Cm */
            banda_inf_cm: number;
            /** Banda Sup Cm */
            banda_sup_cm: number;
            /** Alerta Roja */
            alerta_roja: boolean;
        };
        /** Protocolo */
        Protocolo: {
            /**
             * Severidad
             * @enum {string}
             */
            severidad: "VERDE" | "AMARILLO" | "ROJO" | "ROJO_SC" | "GRIS";
            /** Senapred */
            senapred: string;
            /** Accion */
            accion: string;
            /** Pasos */
            pasos: string[];
            /** Acta */
            acta: components["schemas"]["LineaActa"][];
            /** Acta Integra */
            acta_integra: boolean;
        };
        /** PuntoImpacto */
        PuntoImpacto: {
            /** Id */
            id: string;
            /** Nombre */
            nombre: string;
            /**
             * Tipo
             * @enum {string}
             */
            tipo: "poblado" | "vado" | "puente" | "camino" | "industria" | "infraestructura" | "bocatoma";
            /** Lat */
            lat: number;
            /** Lon */
            lon: number;
            /**
             * Km Desembocadura
             * @description Posición proyectada sobre el cauce
             */
            km_desembocadura: number;
            /** Distancia Cauce M */
            distancia_cauce_m: number;
            /** Fuente */
            fuente: string;
        };
        /** Quebrada */
        Quebrada: {
            /** Id */
            id: string;
            /** Nombre */
            nombre: string;
            /** Comuna */
            comuna: string;
            /** Region */
            region: string;
            /** Fase */
            fase: number;
            /** Largo Km */
            largo_km: number;
            /** Area Km2 */
            area_km2?: number | null;
            /** Tc Min */
            tc_min?: number | null;
            /**
             * Tc Rango Min
             * @description Rango de Tc de tres fórmulas (California/Kirpich, Giandotti, Témez)
             */
            tc_rango_min?: number[] | null;
            /** Melton */
            melton?: number | null;
            /** Tipo Evento */
            tipo_evento?: string | null;
            /**
             * Caja
             * @description [oeste, sur, este, norte]
             */
            caja: number[];
            /** Tramos */
            tramos: components["schemas"]["Tramo"][];
            /** Estaciones */
            estaciones: components["schemas"]["Estacion"][];
            /** Puntos Impacto */
            puntos_impacto: components["schemas"]["PuntoImpacto"][];
        };
        /** RegistroActa */
        RegistroActa: {
            /** Accion */
            accion: string;
            /**
             * Nota
             * @default
             */
            nota: string;
        };
        /**
         * Serie
         * @description Series sincronizadas en columnas (liviano): ts común y una lista por variable.
         */
        Serie: {
            /** Node Id */
            node_id: number;
            /** Ts */
            ts: string[];
            /** Variables */
            variables: {
                [key: string]: (number | null)[];
            };
            /** Unidades */
            unidades: {
                [key: string]: string;
            };
        };
        /** Sesion */
        Sesion: {
            /** Token */
            token: string;
            /** Nombre */
            nombre: string;
            /**
             * Rol
             * @enum {string}
             */
            rol: "jefatura" | "cogrid" | "cientifico" | "analista" | "tesista";
            /** Prototipo */
            prototipo: boolean;
        };
        /** SimulacionInfo */
        SimulacionInfo: {
            /** Corriendo */
            corriendo: boolean;
            /** Modo */
            modo?: string | null;
            /** Escenario */
            escenario?: string | null;
            /** Factor */
            factor?: number | null;
            /** Progreso */
            progreso?: number | null;
            /**
             * Pausa
             * @default false
             */
            pausa: boolean;
        };
        /** SolicitudSesion */
        SolicitudSesion: {
            /** Usuario */
            usuario?: string | null;
            /** Clave */
            clave?: string | null;
            /**
             * Rol
             * @description Solo en pruebas (config.SESION_LIBRE, sin usuarios creados)
             */
            rol?: ("jefatura" | "cogrid" | "cientifico" | "analista" | "tesista") | null;
            /** Nombre */
            nombre?: string | null;
        };
        /** Tramo */
        Tramo: {
            /** Id */
            id: string;
            /** Nombre */
            nombre: string;
            /**
             * Posicion
             * @enum {string}
             */
            posicion: "cabecera" | "medio" | "descarga";
            /**
             * Km Desde
             * @description km desde la desembocadura (0 = descarga)
             */
            km_desde: number;
            /** Km Hasta */
            km_hasta: number;
        };
        /** Transporte */
        Transporte: {
            /**
             * Troncal
             * @enum {string}
             */
            troncal: "internet" | "iridium" | "sin_enlace";
            /** Pendientes Cola */
            pendientes_cola: number | null;
            /** Nodos */
            nodos: components["schemas"]["NodoRed"][];
            /** Enlaces */
            enlaces: components["schemas"]["EnlaceRed"][];
            /** Satelite */
            satelite: components["schemas"]["MensajeSatelital"][];
            /**
             * Tramas 24H
             * @description Tramas recibidas en 24 h por troncal
             */
            tramas_24h: {
                [key: string]: number;
            };
        };
        /**
         * TransporteEnlace
         * @description Cómo llegó el dato: campo (nodo → gateway por LoRa/Reticulum) y troncal (gateway → servidor).
         */
        TransporteEnlace: {
            /**
             * Campo
             * @default lora_rns
             * @constant
             */
            campo: "lora_rns";
            /**
             * Troncal
             * @enum {string}
             */
            troncal: "internet" | "iridium" | "sin_enlace";
            /** Saltos */
            saltos?: number | null;
            /** Via */
            via?: number | null;
            /** Rssi Dbm */
            rssi_dbm?: number | null;
            /** Snr Db */
            snr_db?: number | null;
            /** Latencia S */
            latencia_s?: number | null;
        };
        /** Trazabilidad */
        Trazabilidad: {
            /** Node Id */
            node_id: number;
            /** Seq */
            seq: number;
            transporte: components["schemas"]["TransporteEnlace"];
            /** Capas */
            capas: components["schemas"]["CapaMedallonRef"][];
        };
        /** Umbrales */
        Umbrales: {
            /** Amarillo Cm */
            amarillo_cm: number;
            /** Rojo Cm */
            rojo_cm: number;
            /** Subida Amarilla Cm 15Min */
            subida_amarilla_cm_15min: number;
            /** Subida Roja Cm 15Min */
            subida_roja_cm_15min: number;
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
            /** Input */
            input?: unknown;
            /** Context */
            ctx?: Record<string, never>;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    sesion_api_v1_sesion_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SolicitudSesion"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Sesion"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    salir_api_v1_sesion_salir_post: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    accesos_api_v1_accesos_get: {
        parameters: {
            query?: {
                limite?: number;
            };
            header?: {
                authorization?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    contexto_api_v1_contexto_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Contexto"];
                };
            };
        };
    };
    quebradas_api_v1_quebradas_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Quebrada"][];
                };
            };
        };
    };
    quebrada_api_v1_quebradas__qid__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                qid: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Quebrada"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    capas_api_v1_quebradas__qid__capas_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                qid: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    perfil_api_v1_quebradas__qid__perfil_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                qid: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Perfil"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    estado_api_v1_estado_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Estado"];
                };
            };
        };
    };
    series_api_v1_series_get: {
        parameters: {
            query: {
                /** @description node_id separados por coma */
                estaciones: string;
                horas?: number;
                variables?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Serie"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    stream_api_v1_stream_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    alertas_api_v1_alertas_get: {
        parameters: {
            query?: {
                limite?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlertaOperativa"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ver_protocolo_api_v1_protocolo_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Protocolo"];
                };
            };
        };
    };
    registrar_acta_api_v1_protocolo_acta_post: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RegistroActa"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LineaActa"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    eventos_api_v1_eventos_get: {
        parameters: {
            query?: {
                limite?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Evento"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ver_fuentes_api_v1_fuentes_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FuenteExternaAPI"][];
                };
            };
        };
    };
    catalogo_api_v1_catalogo_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    transporte_api_v1_transporte_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Transporte"];
                };
            };
        };
    };
    calidad_api_v1_calidad_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Calidad"];
                };
            };
        };
    };
    auditoria_api_v1_auditoria_get: {
        parameters: {
            query?: {
                node_id?: number | null;
                horas?: number;
                limite?: number;
            };
            header?: {
                authorization?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FilaAuditoria"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    trazabilidad_api_v1_trazabilidad_get: {
        parameters: {
            query: {
                node_id: number;
                seq: number;
            };
            header?: {
                authorization?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Trazabilidad"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    salud_api_v1_salud_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    gestion_catalogo_api_v1_gestion_catalogo_get: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    gestion_calcular_api_v1_gestion_calcular_post: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": {
                    [key: string]: unknown;
                };
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    gestion_beneficio_api_v1_gestion_beneficio_post: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": {
                    [key: string]: unknown;
                };
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    gestion_escenarios_api_v1_gestion_escenarios_get: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    gestion_guardar_api_v1_gestion_escenarios_post: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": {
                    [key: string]: unknown;
                };
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    tesista_api_v1_tesista__parte__get: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string | null;
            };
            path: {
                parte: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    borde_api_v1_borde_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    borde_perfiles_api_v1_borde_perfiles_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    monitoreo_borde_api_v1_monitoreo_borde_get: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    monitoreo_vivo_api_v1_monitoreo_vivo_get: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    monitoreo_topologia_api_v1_monitoreo_topologia_get: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    monitoreo_tramas_api_v1_monitoreo_tramas_get: {
        parameters: {
            query?: {
                limite?: number;
            };
            header?: {
                authorization?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    monitoreo_decodificar_api_v1_monitoreo_decodificar_get: {
        parameters: {
            query: {
                hex: string;
            };
            header?: {
                authorization?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    monitoreo_documento_api_v1_monitoreo_documento__nombre__get: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string | null;
            };
            path: {
                nombre: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    monitoreo_camino_api_v1_monitoreo_camino_get: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sistema_simulacion_api_v1_sistema_simulacion_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    sistema_control_api_v1_sistema_simulacion_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": {
                    [key: string]: unknown;
                };
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    salud_salud_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    nodos_nodos_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    red_red_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    serie_serie_get: {
        parameters: {
            query: {
                node_id: number;
                desde?: string | null;
                hasta?: string | null;
                columnas?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    estado_alertas_alertas_estado_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    registro_alertas_alertas_registro_get: {
        parameters: {
            query?: {
                limite?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    eventos_alertas_eventos_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    predicciones_predicciones_get: {
        parameters: {
            query?: {
                node_id?: number | null;
                ts?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    metricas_modelo_metricas_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    shap_global_modelo_shap_global_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    recibir_lote_central_bronze_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": {
                    [key: string]: unknown;
                };
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    recibir_borde_central_borde_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": {
                    [key: string]: unknown;
                };
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
}
