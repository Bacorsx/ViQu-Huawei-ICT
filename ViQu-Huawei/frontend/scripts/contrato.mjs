// Genera src/types/api.gen.ts desde el OpenAPI del servidor (fuente única: central/contrato.py).
//   npm run contrato              → lee ../datos/openapi.json (lo escribe: python -m herramientas.exportar_openapi)
//   npm run contrato -- <url>     → lee el OpenAPI de un servidor en marcha (p. ej. http://127.0.0.1:8000/openapi.json)
import openapiTS, { astToString } from "openapi-typescript";
import { writeFileSync, readFileSync } from "node:fs";

const origen = process.argv[2];
const esquema = origen ? new URL(origen) : JSON.parse(readFileSync(new URL("../../datos/openapi.json", import.meta.url), "utf8"));
const ast = await openapiTS(esquema);
const cabecera = "// GENERADO por `npm run contrato` desde el OpenAPI del servidor (central/contrato.py). No editar a mano.\n";
writeFileSync(new URL("../src/types/api.gen.ts", import.meta.url), cabecera + astToString(ast));
console.log("src/types/api.gen.ts actualizado");
