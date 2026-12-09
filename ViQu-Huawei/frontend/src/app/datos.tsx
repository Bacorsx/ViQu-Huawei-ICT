// Proveedor de datos: elige la fuente UNA vez (servidor real o demo) y expone hooks de TanStack Query.
// El estado en vivo llega por la suscripción (SSE o reloj de la demo) y se escribe en la caché de ["estado"].
import { QueryClient, QueryClientProvider, useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useContext, useEffect, useMemo, type ReactNode } from "react";
import type { FuenteDatos } from "@/services/fuente";
import { ApiFuente } from "@/services/api/apiFuente";
import { MockFuente } from "@/services/mocks/mockFuente";
import { useUI } from "@/store/ui";
import type { Estado } from "@/types/dominio";

const Ctx = createContext<FuenteDatos | null>(null);

export function useFuente(): FuenteDatos {
  const f = useContext(Ctx);
  if (!f) throw new Error("Falta el proveedor de datos");
  return f;
}

export function ProveedorDatos({ demo, children }: { demo: boolean; children: ReactNode }) {
  const cliente = useMemo(
    () => new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false, staleTime: 5_000 } } }),
    [],
  );
  const fuente = useMemo<FuenteDatos>(() => (demo ? new MockFuente() : new ApiFuente()), [demo]);
  return (
    <Ctx.Provider value={fuente}>
      <QueryClientProvider client={cliente}>
        <Suscripcion />
        {children}
      </QueryClientProvider>
    </Ctx.Provider>
  );
}

function Suscripcion() {
  const fuente = useFuente();
  const qc = useQueryClient();
  const fijarConexion = useUI((s) => s.fijarConexion);
  const fijarErrorServidor = useUI((s) => s.fijarErrorServidor);
  useEffect(
    () =>
      fuente.suscribir(
        (e: Estado) => {
          const previo = qc.getQueryData<Estado>(["estado"]);
          qc.setQueryData(["estado"], e);
          // datos que dependen del instante: se vuelven a pedir cuando cambia la hora del dato
          if (!previo || previo.hora_dato !== e.hora_dato) {
            qc.invalidateQueries({ predicate: (q) => q.queryKey[0] === "vivo" });
          }
        },
        fijarConexion,
        fijarErrorServidor,
      ),
    [fuente, qc, fijarConexion, fijarErrorServidor],
  );
  return null;
}

// ------------------------------------------------------------------------------------------------- hooks
export const useContexto = () => {
  const f = useFuente();
  return useQuery({ queryKey: ["vivo", "contexto"], queryFn: () => f.contexto(), refetchInterval: 15_000 });
};
export const useEstado = () => {
  const f = useFuente();
  return useQuery({ queryKey: ["estado"], queryFn: () => f.estado(), staleTime: Infinity });
};
export const useQuebradas = () => {
  const f = useFuente();
  return useQuery({ queryKey: ["quebradas"], queryFn: () => f.quebradas(), staleTime: Infinity });
};
export const useQuebrada = (id: string) => {
  const q = useQuebradas();
  return { ...q, data: q.data?.find((x) => x.id === id) };
};
export const useCapas = (qid: string) => {
  const f = useFuente();
  return useQuery({ queryKey: ["capas", qid], queryFn: () => f.capas(qid), staleTime: Infinity });
};
export const usePerfil = (qid: string) => {
  const f = useFuente();
  return useQuery({ queryKey: ["vivo", "perfil", qid], queryFn: () => f.perfil(qid) });
};
export const useSeries = (ids: number[], horas: number, variables: string[]) => {
  const f = useFuente();
  return useQuery({
    queryKey: ["vivo", "series", ids.join(","), horas, variables.join(",")],
    queryFn: () => f.series(ids, horas, variables),
    enabled: ids.length > 0,
    placeholderData: (p) => p,
  });
};
export const useAlertas = () => {
  const f = useFuente();
  return useQuery({ queryKey: ["vivo", "alertas"], queryFn: () => f.alertas(100) });
};
export const useProtocolo = () => {
  const f = useFuente();
  return useQuery({ queryKey: ["vivo", "protocolo"], queryFn: () => f.protocolo() });
};
export const useEventos = () => {
  const f = useFuente();
  return useQuery({ queryKey: ["vivo", "eventos"], queryFn: () => f.eventos() });
};
export const useFuentesExternas = () => {
  const f = useFuente();
  return useQuery({ queryKey: ["fuentes"], queryFn: () => f.fuentes(), refetchInterval: 60_000 });
};
export const useTransporte = () => {
  const f = useFuente();
  return useQuery({ queryKey: ["vivo", "transporte"], queryFn: () => f.transporte() });
};
/** Pantalla del gateway: se refresca cada segundo (en la maqueta los escenarios duran segundos). */
export const useBorde = (cadaMs = 1000) => {
  const f = useFuente();
  return useQuery({ queryKey: ["borde"], queryFn: () => f.borde(), refetchInterval: cadaMs, retry: false,
    placeholderData: (p) => p });
};
export const useBordePerfiles = () => {
  const f = useFuente();
  return useQuery({ queryKey: ["borde", "perfiles"], queryFn: () => f.bordePerfiles(), staleTime: 60_000, retry: false });
};
export const useCalidad = () => {
  const f = useFuente();
  return useQuery({ queryKey: ["vivo", "calidad"], queryFn: () => f.calidad() });
};
